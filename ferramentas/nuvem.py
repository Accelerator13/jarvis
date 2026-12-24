"""
IA na nuvem, de graça: Google Gemini e Groq, com a IA local (Ollama) de reserva.

Pra que serve: o qwen3:8b ocupa a placa de vídeo. Jogando, isso pesa. No modo automático
(o padrão), quando um jogo abre o Jarvis passa a pensar na nuvem e tira o modelo local da placa
de vídeo; quando o jogo fecha, volta a pensar no PC (privado e sem limite).

Se a nuvem falhar ou o limite grátis acabar, ele tenta o próximo serviço e, por último, a IA local.
Os atalhos ("abre o painel", "desliga o PC"...) nem passam pela IA, então funcionam igual.

No .env (as chaves são grátis):
    JARVIS_GEMINI_CHAVE=...        aistudio.google.com -> Get API key
    JARVIS_GROQ_CHAVE=...          console.groq.com -> API Keys
    JARVIS_IA=auto                 auto (nuvem só jogando) | nuvem (sempre) | local (nunca)
    JARVIS_NUVEM_ORDEM=gemini,groq quem tenta primeiro
    JARVIS_GEMINI_MODELO=gemini-3.5-flash-lite
    JARVIS_GROQ_MODELO=openai/gpt-oss-20b

Atenção: na nuvem, o que você pede (e o que as ferramentas respondem) vai para o Google ou a Groq.
No plano grátis do Gemini, o Google pode usar esses dados para melhorar os produtos dele.
"""

import json
import logging
import os
import threading
import time
from types import SimpleNamespace

from .registro import ferramenta

PROVEDORES = {
    "gemini": {
        "nome": "Gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "chave": "JARVIS_GEMINI_CHAVE",
        "modelo": ("JARVIS_GEMINI_MODELO", "gemini-3.5-flash-lite"),
        "extras": True,  # devolve a "thought signature" das chamadas (o Gemini 3 exige)
    },
    "groq": {
        "nome": "Groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "chave": "JARVIS_GROQ_CHAVE",
        "modelo": ("JARVIS_GROQ_MODELO", "openai/gpt-oss-20b"),
    },
}
MODOS = ("auto", "nuvem", "local")
PAUSA_LIMITE = 60   # segundos sem tentar um serviço que disse "limite atingido" (sem Retry-After)
PAUSA_ERRO = 30     # segundos sem tentar um serviço que deu erro
_estado = {"modo": None, "pausados": {}, "jogando": (0.0, False), "ultimo": "local", "descarregou": False}


class SemNuvem(Exception):
    """Nenhum serviço da nuvem respondeu (sem chave, limite, sem internet...)."""


# ---------------------------------------------------------------- quando usar

def modo():
    m = _estado["modo"] or os.getenv("JARVIS_IA", "auto").strip().lower()
    return m if m in MODOS else "auto"


def configurados():
    """Serviços com chave no .env, na ordem do JARVIS_NUVEM_ORDEM."""
    ordem = [p.strip().lower() for p in os.getenv("JARVIS_NUVEM_ORDEM", "gemini,groq").split(",")]
    ordem += [p for p in PROVEDORES if p not in ordem]
    return [p for p in ordem if p in PROVEDORES and os.getenv(PROVEDORES[p]["chave"], "").strip()]


def jogando(agora=None):
    """Tem um jogo aberto? (mesma lista do resumo da semana; olha no máximo a cada 15 s)"""
    agora = time.monotonic() if agora is None else agora
    quando, resultado = _estado["jogando"]
    if quando and agora - quando < 15:
        return resultado
    try:
        import psutil

        from . import semana

        nomes = [p.info["name"] or "" for p in psutil.process_iter(["name"])]
        resultado = bool(semana.jogos_abertos(nomes))
    except Exception:
        resultado = False
    _estado["jogando"] = (agora, resultado)
    return resultado


def usar_nuvem():
    if not configurados():
        return False
    m = modo()
    return m == "nuvem" or (m == "auto" and jogando())


# ---------------------------------------------------------------- conversão de mensagens

def _campo(obj, nome, padrao=None):
    if isinstance(obj, dict):
        return obj.get(nome, padrao)
    return getattr(obj, nome, padrao)


def para_openai(mensagens, extras=False):
    """Mensagens no formato do Ollama -> formato OpenAI (o que o Gemini e a Groq entendem).

    O Ollama liga o resultado à chamada pelo nome da ferramenta; a OpenAI exige um id.
    Aqui cada chamada ganha um id e cada resultado pega o id da chamada pendente.
    extras=True devolve o extra_content que o Gemini mandou em cada chamada (a assinatura do raciocínio)."""
    saida, pendentes, n = [], [], 0

    def fechar_pendentes():
        while pendentes:
            id_, nome = pendentes.pop(0)
            saida.append({"role": "tool", "tool_call_id": id_, "content": "(sem resultado)"})

    for m in mensagens:
        papel = _campo(m, "role")
        conteudo = _campo(m, "content") or ""
        if papel == "tool":
            nome = _campo(m, "tool_name") or _campo(m, "name") or ""
            par = next((p for p in pendentes if p[1] == nome), pendentes[0] if pendentes else None)
            if par is None:  # o pedido que chamou a ferramenta saiu do histórico
                saida.append({"role": "user", "content": f"[resultado de {nome or 'uma ferramenta'}]: {conteudo}"})
                continue
            pendentes.remove(par)
            saida.append({"role": "tool", "tool_call_id": par[0], "content": str(conteudo)})
            continue
        fechar_pendentes()
        chamadas = _campo(m, "tool_calls") or []
        if papel == "assistant" and chamadas:
            lista = []
            for c in chamadas:
                f = _campo(c, "function")
                n += 1
                id_ = f"call_{n}"
                nome = _campo(f, "name")
                args = _campo(f, "arguments") or {}
                item = {"id": id_, "type": "function", "function": {
                    "name": nome, "arguments": args if isinstance(args, str) else json.dumps(dict(args), ensure_ascii=False)}}
                if extras and _campo(c, "extra_content"):
                    item["extra_content"] = _campo(c, "extra_content")
                lista.append(item)
                pendentes.append((id_, nome))
            saida.append({"role": "assistant", "content": conteudo or None, "tool_calls": lista})
        else:
            saida.append({"role": papel or "user", "content": conteudo})
    fechar_pendentes()
    return saida


def _resposta(dados, provedor):
    """Resposta OpenAI -> objeto parecido com o do Ollama (message.content, message.tool_calls)."""
    msg = (dados.get("choices") or [{}])[0].get("message") or {}
    chamadas = []
    for c in msg.get("tool_calls") or []:
        f = c.get("function") or {}
        args = f.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                args = {}
        chamada = SimpleNamespace(function=SimpleNamespace(name=f.get("name", ""), arguments=args))
        if c.get("extra_content"):
            chamada.extra_content = c["extra_content"]
        chamadas.append(chamada)
    mensagem = SimpleNamespace(role="assistant", content=msg.get("content") or "", tool_calls=chamadas or None)
    return SimpleNamespace(message=mensagem, provedor=provedor)


# ---------------------------------------------------------------- chamada

def _pausa(resposta):
    try:
        return max(5, min(3600, int(float(resposta.headers.get("retry-after", "")))))
    except (TypeError, ValueError):
        return PAUSA_LIMITE


def _post(url, chave, corpo):
    import httpx

    return httpx.post(url, json=corpo, headers={"Authorization": f"Bearer {chave}"}, timeout=25)


def chat(mensagens, tools=None, temperatura=0.3, agora=None):
    agora = time.monotonic() if agora is None else agora
    erros = []
    for nome in configurados():
        if _estado["pausados"].get(nome, 0) > agora:
            erros.append(f"{nome} em pausa")
            continue
        p = PROVEDORES[nome]
        corpo = {"model": os.getenv(*p["modelo"]), "messages": para_openai(mensagens, p.get("extras", False)), "temperature": temperatura}
        if tools:
            corpo["tools"] = tools
        try:
            r = _post(p["url"], os.getenv(p["chave"], "").strip(), corpo)
        except Exception as erro:  # sem internet, tempo esgotado...
            _estado["pausados"][nome] = agora + PAUSA_ERRO
            erros.append(f"{nome}: {erro.__class__.__name__}")
            continue
        if r.status_code == 429:
            _estado["pausados"][nome] = agora + _pausa(r)
            erros.append(f"{nome}: limite grátis")
            logging.info("NUVEM %s: limite atingido, pausa de %ss", nome, int(_estado["pausados"][nome] - agora))
            continue
        if r.status_code >= 400:
            _estado["pausados"][nome] = agora + PAUSA_ERRO
            erros.append(f"{nome}: HTTP {r.status_code}")
            logging.warning("NUVEM %s: HTTP %s %s", nome, r.status_code, r.text[:300])
            continue
        _estado["ultimo"] = nome
        return _resposta(r.json(), nome)
    raise SemNuvem("; ".join(erros) or "nenhuma chave no .env")


# ---------------------------------------------------------------- liberar a placa de vídeo

def descarregar_local():
    """Tira o modelo do Ollama da placa de vídeo (ele volta sozinho no próximo pedido local)."""
    try:
        import ollama

        from config import MODELO

        ollama.generate(model=MODELO, prompt="", keep_alive=0)
        logging.info("NUVEM: modelo local descarregado da placa de vídeo")
        return True
    except Exception as erro:
        logging.info("NUVEM: não consegui descarregar o modelo local (%s)", erro)
        return False


def verificar(aviso=None):
    """Um passo do vigia: se a nuvem entrou em uso, libera a placa de vídeo uma vez."""
    if usar_nuvem():
        if not _estado["descarregou"]:
            _estado["descarregou"] = descarregar_local()
            if aviso:
                aviso("Jogo aberto: passei a pensar na nuvem e liberei a placa de vídeo.")
        return True
    _estado["descarregou"] = False
    return False


def iniciar_vigia(aviso=None, intervalo=15):
    if not configurados():
        return None

    def laco():
        while True:
            try:
                verificar(aviso)
            except Exception as erro:
                logging.info("NUVEM: vigia falhou (%s)", erro)
            time.sleep(intervalo)

    t = threading.Thread(target=laco, name="vigia-nuvem", daemon=True)
    t.start()
    return t


# ---------------------------------------------------------------- ferramenta

def _situacao():
    servicos = configurados()
    if not servicos:
        return ("Estou pensando só no PC. Pra usar a nuvem de graça, coloque JARVIS_GEMINI_CHAVE "
                "e/ou JARVIS_GROQ_CHAVE no .env.")
    nomes = " e ".join(PROVEDORES[s]["nome"] for s in servicos)
    m = modo()
    if m == "nuvem":
        agora = "na nuvem"
    elif m == "local":
        agora = "no PC"
    else:
        agora = "na nuvem, porque tem um jogo aberto" if jogando() else "no PC, porque nenhum jogo está aberto"
    explica = {"auto": "modo automático (nuvem só enquanto você joga)", "nuvem": "modo nuvem (sempre)",
               "local": "modo local (nunca usa a nuvem)"}[m]
    return f"Estou no {explica}, com {nomes} configurado. Agora estou pensando {agora}."


@ferramenta(
    "Mostra ou troca ONDE o Jarvis pensa: 'nuvem' (Gemini/Groq, grátis, deixa o PC leve para jogar), "
    "'local' (só no PC, privado) ou 'auto' (nuvem só enquanto um jogo está aberto). Use para 'modo nuvem', "
    "'modo local', 'usa a IA da nuvem', 'onde você está pensando', 'qual IA você está usando'.",
    parametros={"modo": {"type": "string", "enum": ["", *MODOS],
                         "description": "auto, nuvem ou local; vazio só mostra a situação"}},
)
def modo_da_ia(modo=""):
    modo_ = (modo or "").strip().lower()
    if modo_ in MODOS:
        if modo_ != "local" and not configurados():
            return _situacao()
        _estado["modo"] = modo_
        _estado["jogando"] = (0.0, False)
        if usar_nuvem() and not _estado["descarregou"]:
            _estado["descarregou"] = descarregar_local()
        elif not usar_nuvem():
            _estado["descarregou"] = False
    return _situacao()


# ---------------------------------------------------------------- teste rápido ("Testar Nuvem.bat")

def testar():
    """Manda um pedido com uma ferramenta para cada serviço configurado e mostra o que voltou."""
    ferramenta_teste = [{"type": "function", "function": {
        "name": "ver_clima", "description": "Mostra o clima de uma cidade",
        "parameters": {"type": "object", "properties": {"cidade": {"type": "string"}}, "required": ["cidade"]}}}]
    pedido = [{"role": "user", "content": "Como está o clima em Uberlândia?"}]
    servicos = configurados()
    if not servicos:
        print("Nenhuma chave no .env. Coloque JARVIS_GEMINI_CHAVE e/ou JARVIS_GROQ_CHAVE.")
        return False
    tudo_certo = True
    for nome in servicos:
        os.environ["JARVIS_NUVEM_ORDEM"] = nome
        _estado["pausados"].clear()
        inicio = time.monotonic()
        try:
            r = chat(pedido, ferramenta_teste)
            chamadas = r.message.tool_calls or []
            ok = bool(chamadas) and chamadas[0].function.name == "ver_clima"
            print(f"{PROVEDORES[nome]['nome']}: {'OK' if ok else 'respondeu, mas sem chamar a ferramenta'} "
                  f"em {time.monotonic() - inicio:.1f}s -> "
                  f"{[(c.function.name, c.function.arguments) for c in chamadas] or r.message.content[:80]}")
            tudo_certo &= ok
        except SemNuvem as erro:
            print(f"{PROVEDORES[nome]['nome']}: FALHOU ({erro})")
            tudo_certo = False
    return tudo_certo


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    testar()
