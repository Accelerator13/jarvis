"""
Protocolos: "Jarvis, protocolo noite".

Como as rotinas, mas com cara de filme e podendo ter passos que pedem confirmação
(como desligar o PC). O Jarvis lê todos os passos e pede UM "sim" para o protocolo inteiro.

Ficam em protocolos.json, na pasta do Jarvis (edite à vontade). Exemplo:

    "noite": {
        "frase": "Protocolo noite ativado. Bom descanso, senhor.",
        "passos": [
            {"ferramenta": "controlar_casa", "argumentos": {"dispositivo": "luzes", "acao": "desligar"}},
            {"ferramenta": "desligar_pc", "argumentos": {"minutos": 30}}
        ]
    }
"""

import json
import re
import unicodedata
from pathlib import Path

from .registro import FERRAMENTAS, e_perigosa, executar, ferramenta

ARQUIVO = Path(__file__).resolve().parent.parent / "protocolos.json"
PROIBIDOS = {"executar_protocolo", "organizar_pasta", "desfazer_organizacao"}  # nada que mexa em arquivos


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def carregar():
    try:
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in dados.items() if not k.startswith("_") and isinstance(v, dict)}


def achar(nome):
    protocolos = carregar()
    alvo = _normalizar(nome).removeprefix("protocolo ").strip()
    for chave in protocolos:
        if _normalizar(chave) == alvo:
            return chave, protocolos[chave]
    for chave in protocolos:  # "protocolo saindo" -> "saindo de casa"
        if alvo and (alvo in _normalizar(chave) or _normalizar(chave) in alvo):
            return chave, protocolos[chave]
    return None, None


def _descrever_passo(passo):
    from .gestos import descrever

    nome = passo.get("ferramenta", "")
    args = passo.get("argumentos") or {}
    especiais = {
        "desligar_pc": lambda a: f"{'reiniciar' if a.get('acao') == 'reiniciar' else 'desligar'} o PC em "
                                 f"{a.get('minutos', 1)} minuto(s)",
        "fechar_programa": lambda a: f"fechar {a.get('nome', 'um programa')}",
        "ajustar_volume": lambda a: f"volume em {a.get('nivel')}%" if a.get("nivel") is not None else "ajustar o volume",
        "modo_foco": lambda a: f"modo foco por {a.get('minutos', 50)} minutos",
        "abrir_orcamentos": lambda a: "abrir o sistema de orçamentos",
        "controlar_casa": lambda a: " ".join(x for x in (a.get("acao") or ("deixar" if a.get("cor") else ""),
                                                         a.get("dispositivo", ""), a.get("cor", "")) if x),
    }
    if nome in especiais:
        return especiais[nome](args)
    return descrever({"ferramenta": nome, "argumentos": args})


def _passos_validos(protocolo):
    validos, ignorados = [], []
    for passo in protocolo.get("passos") or []:
        nome = (passo or {}).get("ferramenta")
        if nome in FERRAMENTAS and nome not in PROIBIDOS:
            validos.append(passo)
        else:
            ignorados.append(str(nome))
    return validos, ignorados


def _prever(nome=""):
    chave, protocolo = achar(nome)
    if not chave:
        lista = ", ".join(carregar()) or "nenhum"
        return False, f"Não conheço o protocolo '{nome}'. Protocolos: {lista}."
    passos, ignorados = _passos_validos(protocolo)
    if not passos:
        return False, f"O protocolo {chave} não tem passos válidos."
    itens = "; ".join(f"{i}) {_descrever_passo(p)}" for i, p in enumerate(passos, 1))
    extra = f" (vou pular: {', '.join(ignorados)})" if ignorados else ""
    return True, f"Protocolo {chave}: {itens}{extra}."


@ferramenta(
    "Executa um protocolo (sequência de ações, ex.: noite, trabalho, saindo de casa, festa). Pede "
    "confirmação uma vez para todos os passos. Use para 'protocolo noite', 'ativa o protocolo festa'.",
    {"nome": {"type": "string", "description": "Nome do protocolo"}},
    ["nome"],
    perigosa=True,
    prever=_prever,
)
def executar_protocolo(nome):
    chave, protocolo = achar(nome)
    if not chave:
        return _prever(nome)[1]
    passos, _ = _passos_validos(protocolo)
    falhas = []
    for passo in passos:
        resultado = executar(passo["ferramenta"], passo.get("argumentos") or {})
        if resultado.startswith("Erro"):
            falhas.append(_descrever_passo(passo))
    frase = protocolo.get("frase") or f"Protocolo {chave} concluído."
    if falhas:
        frase += f" Não consegui: {', '.join(falhas)}."
    return frase


@ferramenta("Lista os protocolos disponíveis e o que cada um faz. Use para 'quais protocolos existem?'.")
def listar_protocolos():
    protocolos = carregar()
    if not protocolos:
        return "Nenhum protocolo criado. Edite o arquivo protocolos.json na pasta do Jarvis."
    linhas = []
    for chave, protocolo in protocolos.items():
        passos, _ = _passos_validos(protocolo)
        linhas.append(f"{chave}: " + ", ".join(_descrever_passo(p) for p in passos))
    return "Protocolos: " + " | ".join(linhas)


def tem_perigo(nome):
    """True se algum passo do protocolo pede confirmação sozinho (ex.: desligar o PC)."""
    _, protocolo = achar(nome)
    return bool(protocolo) and any(e_perigosa(p["ferramenta"]) for p in _passos_validos(protocolo)[0])


# ---------- "Jarvis, estou em casa" ----------

PROTOCOLO_CHEGADA = "chegando em casa"
ao_chegar = []  # o HUD toca a animação de inicialização


def _status_da_chegada():
    from datetime import datetime

    partes = []
    hora = datetime.now().hour
    saudacao = "Bom dia" if 5 <= hora < 12 else "Boa tarde" if 12 <= hora < 18 else "Boa noite"
    partes.append(f"{saudacao}, senhor. Bem-vindo de volta. Todos os sistemas online.")
    try:
        from . import info

        clima = info.clima()
        if clima and not clima.lower().startswith(("erro", "não")):
            partes.append(f"Lá fora: {clima.split('.')[0]}.")
    except Exception:
        pass
    try:
        from . import briefing

        hoje = briefing._lembretes_de_hoje()
        if hoje:
            partes.append(f"Lembretes de hoje: {'; '.join(hoje[:3])}.")
    except Exception:
        pass
    for modulo, prefixo in (("gmail", "E-mail: "), ("orcamentos", "")):
        try:
            texto = __import__(f"ferramentas.{modulo}", fromlist=["x"]).resumo_para_briefing()
            if texto:
                partes.append(f"{prefixo}{texto}.")
        except Exception:
            pass
    return partes


@ferramenta(
    "Recepção quando o usuário chega em casa: animação de inicialização no HUD, status do dia "
    "(clima, lembretes, e-mails, clientes para cobrar) e o protocolo 'chegando em casa', se existir. "
    "Use para 'Jarvis, estou em casa', 'cheguei', 'voltei'.",
)
def cheguei_em_casa():
    for funcao in list(ao_chegar):
        try:
            funcao()
        except Exception:
            pass
    partes = _status_da_chegada()
    try:  # estava vigiando o PC? desliga e conta se alguém apareceu
        from . import camera

        vigilancia = camera.relatorio_vigilancia_e_desligar()
        if vigilancia:
            partes.append(vigilancia)
    except Exception:
        pass
    from .stark import musica_de_entrada

    entrada = musica_de_entrada()
    chave, protocolo = achar(PROTOCOLO_CHEGADA)
    if chave and not tem_perigo(chave):
        passos, _ = _passos_validos(protocolo)
        if entrada:  # a música de entrada manda: tira a música do protocolo
            passos = [p for p in passos if p["ferramenta"] != "tocar_musica"]
        falhas = [_descrever_passo(p) for p in passos
                  if executar(p["ferramenta"], p.get("argumentos") or {}).startswith("Erro")]
        frase = protocolo.get("frase") or "Protocolo de chegada ativado."
        if entrada:  # a música do protocolo não tocou: não fala da playlist
            frase = re.sub(r"\s*e (a |sua )?playlist tocando", "", frase, flags=re.I)
        partes.append(frase)
        if falhas:
            partes.append(f"Não consegui: {', '.join(falhas)}.")
    elif chave:
        partes.append(f"Diga 'protocolo {chave}' quando quiser que eu prepare a casa.")
    if entrada:
        executar("tocar_musica", {"busca": entrada, "tipo": "musica"})
        partes.append(f"Tocando sua música de entrada: {entrada}.")
    return " ".join(partes)
