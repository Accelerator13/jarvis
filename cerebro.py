"""
O cérebro: conversa com o modelo local (Ollama) e executa as ferramentas
que ele pedir, em loop, até ele ter a resposta final.
"""

import json
import logging
import re
import unicodedata
from datetime import datetime

import ollama

import ferramentas
from config import INSTRUCAO_VOZ, MODELO, PERSONALIDADE
from ferramentas import memoria

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

logging.basicConfig(
    filename="jarvis.log",
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    encoding="utf-8",
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # tira o barulho do log

AFIRMATIVOS = ("sim", "confirmo", "confirma", "confirmar", "confirmado", "pode", "manda", "faz", "faca",
               "ok", "okay", "beleza", "isso", "claro", "positivo", "afirmativo", "autorizo", "vai", "bora",
               "yes", "s", "certo", "fechou", "fechado", "uhum", "aham", "exato", "perfeito", "executa",
               "segue", "prossiga", "prossegue", "continua", "quero")
NEGATIVOS = ("nao", "cancela", "cancelar", "cancelado", "deixa", "esquece", "negativo", "pare", "parar",
             "no", "nunca", "espera", "aguarda")


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in texto).split())


# Verbos que, repetidos logo depois do "Confirma?", também valem como "sim"
# (ex.: "Vou desligar o PC... Confirma?" -> "Desliga!").
VERBOS_DA_ACAO = {
    "desligar_pc": ("desliga", "desligar", "desligue", "reinicia", "reiniciar", "reinicie", "suspende",
                    "suspender", "hiberna", "hibernar"),
    "organizar_pasta": ("organiza", "organizar", "organize"),
    "desfazer_organizacao": ("desfaz", "desfazer", "desfaca"),
    "executar_protocolo": ("ativa", "ativar", "ative", "executa", "roda", "rodar", "liga", "manda"),
    "criar_evento": ("marca", "marcar", "agenda", "agendar", "cria", "criar"),
    "atualizar_jarvis": ("atualiza", "atualizar", "atualize", "instala", "instalar"),
    "apagar_anotacao": ("apaga", "apagar", "apague", "remove", "remover", "tira"),
}


ENCHIMENTO_CONFIRMACAO = ("o", "a", "os", "as", "pc", "computador", "agora", "mesmo", "ai", "ae", "la", "logo",
                          "ja", "entao", "tudo", "bem", "ver", "com", "certeza", "pasta", "downloads",
                          "arquivos", "evento", "protocolo", "isso", "pode", "sim", "e", "assim", "esse",
                          "essa", "favor", "obrigado", "valeu")


def resposta_de_confirmacao(texto, acao=None):
    """'sim' -> True, 'não' -> False, qualquer outra coisa -> None (é um pedido novo).
    Com a ação pendente, repetir o verbo dela ("desliga!") também confirma."""
    palavras = [p for p in _normalizar(texto).split() if p not in ("jarvis", "friday", "senhor", "por", "favor")]
    if not palavras or len(palavras) > 6:
        return None
    if any(p in NEGATIVOS for p in palavras) or palavras[:2] == ["para", "com"] or palavras == ["para"]:
        return False
    verbos = VERBOS_DA_ACAO.get(acao, ())
    # Sobrou alguma palavra que não é "sim", enchimento ou o próprio verbo da ação? Então é outro pedido
    # ("pode tocar música" não pode confirmar um desligamento).
    outras = [p for p in palavras if p not in AFIRMATIVOS and p not in ENCHIMENTO_CONFIRMACAO and p not in verbos]
    if outras:
        return None
    if palavras[0] in AFIRMATIVOS or palavras[-1] in AFIRMATIVOS:
        return True
    if acao and any(p in verbos for p in palavras):
        return True
    return None


# Atalho para "abre o X": abre direto, sem depender da IA (que às vezes responde
# "não consigo abrir" sem nem tentar). Pedidos compostos ou de outras coisas vão para a IA.
VERBOS_ABRIR = ("abre", "abra", "abrir", "abri", "inicia", "inicie", "iniciar", "executa",
                "execute", "executar", "roda", "rode", "rodar")
NAO_E_PROGRAMA = ("vaga", "projeto", "pasta", "orcamento", "sistema de orcamento", "site", "link",
                  "pagina", "arquivo", "documento", "rotina", "modo", "lista", "agenda", "lembrete")
ENCHIMENTO = ("jarvis", "por", "favor", "pra", "para", "mim", "ai", "ae", "ali", "o", "a", "os",
              "as", "pfv", "pf")


def alvo_de_abrir(texto):
    """'Jarvis, abre o Valorant pra mim' -> 'valorant'. None se não for um 'abre X' simples."""
    palavras = _normalizar(texto).split()
    while palavras and palavras[0] in ("jarvis", "por", "favor", "ei", "hey", "ok"):
        palavras.pop(0)
    if not palavras or palavras[0] not in VERBOS_ABRIR:
        return None
    resto = palavras[1:]
    while resto and resto[0] in ENCHIMENTO:
        resto.pop(0)
    while resto and resto[-1] in ENCHIMENTO:
        resto.pop()
    if not resto or len(resto) > 4 or "e" in resto:
        return None
    alvo = " ".join(resto)
    if any(alvo.startswith(n) for n in NAO_E_PROGRAMA):
        return None
    return alvo


def sem_pensamento(texto):
    """O Qwen3 às vezes 'pensa em voz alta' mesmo com think=False: tira o <think>...</think>
    e, se sobrou só o fechamento, tudo o que veio antes dele."""
    texto = re.sub(r"<think>.*?</think>", "", texto or "", flags=re.DOTALL)
    if "</think>" in texto:
        texto = texto.rsplit("</think>", 1)[1]
    return texto.replace("<think>", "").strip()


PEDE_ESCRITA = re.compile(r"\b(escrev\w*|digit\w*|respond\w*|redig\w*|cola\w*|mensagem|e ?mail|texto)\b")


def chamadas_no_texto(texto):
    """O Qwen3 às vezes escreve a chamada de ferramenta como TEXTO em vez de chamar de verdade:
    '{"name": "clima", "arguments": {...}}' (às vezes dentro de <tool_call> ou ```json).
    Devolve [(nome, argumentos)] se o texto for só isso; senão, lista vazia."""
    bruto = sem_pensamento(texto)
    bruto = re.sub(r"</?tool_call>", "", bruto)
    bruto = re.sub(r"^```(?:json)?|```$", "", bruto.strip()).strip()
    if not bruto.startswith(("{", "[")):
        return []
    try:
        dados = json.loads(bruto)
    except ValueError:
        # várias chamadas, uma por linha
        dados = []
        for linha in bruto.splitlines():
            linha = linha.strip()
            if not linha:
                continue
            try:
                dados.append(json.loads(linha))
            except ValueError:
                return []
    if isinstance(dados, dict):
        dados = [dados]
    chamadas = []
    for d in dados if isinstance(dados, list) else []:
        if not isinstance(d, dict):
            return []
        nome = d.get("name") or (d.get("function") or {}).get("name")
        args = d.get("arguments", d.get("parameters", (d.get("function") or {}).get("arguments", {})))
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if nome not in ferramentas.registro.FERRAMENTAS:
            return []
        chamadas.append((nome, args if isinstance(args, dict) else {}))
    return chamadas


NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "cinco": 5, "dez": 10, "quinze": 15,
           "vinte": 20, "trinta": 30, "quarenta": 40, "sessenta": 60}


def pedido_de_gestos(texto):
    """'Modo gestos' / 'liga os gestos' -> True; 'desliga os gestos' -> False; senão None.
    (Mostrar/trocar gestos continua com a IA.)"""
    palavras = [p for p in _normalizar(texto).split() if p not in ("jarvis", "friday", "por", "favor")]
    t = " ".join(palavras)
    if len(palavras) > 6 or not re.search(r"\bgestos?\b", t):
        return None
    if re.search(r"\b(mostra|quais|guia|lista|troca|muda|quando|faz|fizer|mais|opcoes|padrao)\b", t):
        return None
    if re.search(r"\b(desliga|desligar|desative|desativa|desativar|para|parar|tira|sai|sair|chega)\b", t):
        return False
    if re.fullmatch(r"(o |a )?(modo (de |por )?gestos?|gestos?|controle (de |por )?gestos?)", t) or re.search(
            r"\b(liga|ligar|ativa|ativar|ative|abre|abrir|inicia|iniciar|entra|entrar|usar|usa|quero)\b", t):
        return True
    return None


def pedido_de_cidade(texto):
    """'minha cidade é Uberlândia' / 'eu moro em Uberlândia' -> 'Uberlândia' (senão None)."""
    t = " ".join((texto or "").replace(",", " ").split()).strip(" .!")
    m = re.match(r"(?i)^(?:jarvis\s+)?(?:a\s+)?(?:minha cidade (?:é|e|eh)|eu moro em|moro em|eu sou de|"
                 r"muda a cidade para|muda minha cidade para|troca a cidade para)\s+(.{2,40})$", t)
    return m.group(1).strip() if m else None


def pedido_de_energia(texto):
    """'desliga o computador', 'reinicia o PC em 10 minutos' -> {'acao': ..., 'minutos': ...}."""
    t = _normalizar(texto)
    m = re.search(r"\b(deslig|reinici)\w*\s+(?:o |a |esse |este |meu |minha )?"
                  r"(computador|pc|maquina|notebook|note)\b(?:.*?\bem\s+(\w+)\s+(minuto|hora))?", t)
    if not m or re.search(r"\b(cancela|nao)\b", t):
        return None
    if "meia hora" in t:
        return {"acao": "reiniciar" if m.group(1) == "reinici" else "desligar", "minutos": 30}
    if re.search(r"\b(em|daqui|depois|as|às)\b", t[m.end(2):]) and not m.group(3):
        return None  # tem um horário que não entendi: deixa a IA interpretar
    minutos = 1
    if m.group(3):
        n = int(m.group(3)) if m.group(3).isdigit() else NUMEROS.get(m.group(3))
        if n:
            minutos = n * (60 if m.group(4) == "hora" else 1)
        else:
            return None
    return {"acao": "reiniciar" if m.group(1) == "reinici" else "desligar", "minutos": minutos}


def pedido_de_protocolo(texto):
    """'Jarvis, ativa o protocolo noite' -> 'noite' (só se o protocolo existir)."""
    m = re.search(r"\bprotocolo\s+(.+?)[.!?]*$", _normalizar(texto))
    if not m or re.search(r"\b(quais|lista|existem|cria|criar|edita|editar)\b", _normalizar(texto)):
        return None
    from ferramentas import protocolos

    chave, _ = protocolos.achar(m.group(1))
    return chave


def pedido_de_chegada(texto):
    """'Jarvis, estou em casa' / 'cheguei' / 'voltei' (frases curtas, para não pegar 'cheguei atrasado')."""
    t = _normalizar(texto)
    palavras = [p for p in t.split() if p not in ("jarvis", "friday")]
    if len(palavras) > 7:
        return False
    return bool(re.search(r"\b(cheguei|voltei|(estou|to|ja estou|ja to) (em|de volta em|de volta a) casa|"
                          r"to de volta|estou de volta|cheguei em casa|acabei de chegar|to chegando|"
                          r"estou chegando|chegando em casa)\b", " ".join(palavras))) and not re.search(
        r"\b(atrasad|tarde|cedo|ontem|quando)\w*", " ".join(palavras))


MAX_HISTORICO = 30  # mensagens guardadas; acima disso as mais antigas são esquecidas


class Cerebro:
    def __init__(self, modo_voz=False):
        self.historico = []
        self.ao_usar_ferramenta = None  # o HUD mostra cada ferramenta usada
        self.pendente = None  # ação perigosa esperando o seu "sim": (nome, argumentos, descrição)
        self.sistema = PERSONALIDADE + (INSTRUCAO_VOZ if modo_voz else "")

    def _sistema_agora(self):
        """Personalidade + data/hora atual + anotações (montado a cada pedido)."""
        agora = datetime.now()
        from ferramentas import personalidade, treinos

        return (f"{self.sistema}\n\nAgora é {DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, {agora:%H:%M}."
                f"{memoria.resumo_para_contexto()}{personalidade.instrucao()}{treinos.instrucao()}")

    def aquecer(self):
        """Carrega o modelo na placa de vídeo antes do primeiro pedido."""
        ollama.chat(model=MODELO, messages=[{"role": "user", "content": "oi"}],
                    think=False, options={"num_predict": 1})

    def _encurtar_historico(self):
        if len(self.historico) <= MAX_HISTORICO:
            return
        self.historico = self.historico[-MAX_HISTORICO:]
        # começa sempre num pedido do usuário, nunca no meio de uma chamada de ferramenta
        while self.historico and not (
            isinstance(self.historico[0], dict)
            and self.historico[0].get("role") == "user"
            and isinstance(self.historico[0].get("content"), str)
        ):
            self.historico.pop(0)

    def _executar(self, nome, args):
        saida = ferramentas.executar(nome, args)
        logging.info("%s %s -> %s", nome, json.dumps(args, ensure_ascii=False), saida)
        print(f"  ⚙ {nome}({args}) → {saida}")
        if self.ao_usar_ferramenta:
            self.ao_usar_ferramenta(nome, dict(args), saida)
        return saida

    def _responder_confirmacao(self, texto):
        """Trata a resposta a um 'Confirma?'. Devolve None se não for uma resposta (pedido novo)."""
        nome, args, descricao = self.pendente
        decisao = resposta_de_confirmacao(texto, nome)
        self.pendente = None
        if decisao is None:
            logging.info("CONFIRMAÇÃO ignorada (pedido novo): %s", descricao)
            return None
        if decisao is False:
            logging.info("CANCELADO pelo usuário: %s", descricao)
            resposta = "Cancelado. Não mexi em nada."
        else:
            logging.info("CONFIRMADO pelo usuário: %s", descricao)
            resposta = f"Feito. {self._executar(nome, args)}"
        self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": resposta}]
        return resposta

    def perguntar(self, texto):
        logging.info("PEDIDO: %s", texto)
        if self.pendente:
            resposta = self._responder_confirmacao(texto)
            if resposta is not None:
                return resposta

        self._encurtar_historico()
        try:
            from ferramentas import semana

            semana.registrar("comandos")
        except Exception:
            pass

        alvo = alvo_de_abrir(texto)
        if alvo:
            from ferramentas import programas

            mesmo_assim = alvo.endswith(" mesmo assim")
            alvo = alvo.removesuffix(" mesmo assim")
            if programas.encontrar_certeiro(alvo):
                argumentos = {"nome": alvo, "mesmo_assim": True} if mesmo_assim else {"nome": alvo}
                saida = self._executar("abrir_programa", argumentos)
                self.historico += [{"role": "user", "content": texto},
                                   {"role": "assistant", "content": saida}]
                return saida

        protocolo = pedido_de_protocolo(texto)
        if protocolo:  # "protocolo noite": vai direto para a confirmação, sem depender da IA
            precisa, descricao = ferramentas.prever("executar_protocolo", {"nome": protocolo})
            resposta = f"{descricao} Confirma?" if precisa else descricao
            if precisa:
                self.pendente = ("executar_protocolo", {"nome": protocolo}, descricao)
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": resposta}]
            return resposta

        cidade = pedido_de_cidade(texto)
        if cidade:  # "minha cidade é Uberlândia": salva direto
            saida = self._executar("definir_cidade", {"cidade": cidade})
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        gestos = pedido_de_gestos(texto)
        if gestos is not None:  # "modo gestos": liga direto, sem depender da IA
            saida = self._executar("controle_por_gestos", {"ligar": gestos})
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        if pedido_de_chegada(texto):  # "estou em casa": recepção completa, sem esperar a IA
            saida = self._executar("cheguei_em_casa", {})
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        energia = pedido_de_energia(texto)
        if energia:  # "desliga o computador": vai direto para a confirmação, sem depender da IA
            precisa, descricao = ferramentas.prever("desligar_pc", energia)
            resposta = f"{descricao} Confirma?" if precisa else descricao
            if precisa:
                self.pendente = ("desligar_pc", energia, descricao)
                logging.info("PEDINDO CONFIRMAÇÃO: desligar_pc %s", json.dumps(energia))
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": resposta}]
            return resposta

        self.historico.append({"role": "user", "content": texto})
        feitas = {}  # ações já executadas neste pedido -> resultado

        for _ in range(8):  # limite de rodadas de ferramentas por pedido
            resposta = ollama.chat(
                model=MODELO,
                messages=[{"role": "system", "content": self._sistema_agora()}] + self.historico,
                tools=ferramentas.schemas(),
                think=False,  # resposta mais rápida, sem o "pensamento" do Qwen3
                options={"temperature": 0.3},
            )
            mensagem = resposta.message
            if mensagem.content:
                mensagem.content = sem_pensamento(mensagem.content)

            if mensagem.tool_calls:
                chamadas = [(c.function.name, dict(c.function.arguments or {})) for c in mensagem.tool_calls]
                self.historico.append(mensagem)
            else:
                chamadas = chamadas_no_texto(mensagem.content)
                if not chamadas:
                    self.historico.append(mensagem)
                    return (mensagem.content or "").strip()
                # escreveu a chamada como texto: guarda como chamada de verdade e executa
                logging.info("CHAMADA EM TEXTO corrigida: %s", (mensagem.content or "")[:200])
                self.historico.append({"role": "assistant", "content": "", "tool_calls": [
                    {"function": {"name": n, "arguments": a}} for n, a in chamadas]})

            pergunta = None
            for nome, args in chamadas:

                if pergunta:  # já tem uma ação esperando confirmação: não executa mais nada agora
                    saida = "Não executado: aguardando a confirmação da ação anterior."
                elif ferramentas.e_perigosa(nome):
                    precisa, descricao = ferramentas.prever(nome, args)
                    if precisa:
                        # A IA NÃO consegue confirmar sozinha: só o próximo pedido do usuário confirma.
                        self.pendente = (nome, args, descricao)
                        pergunta = f"{descricao} Confirma?"
                        logging.info("PEDINDO CONFIRMAÇÃO: %s %s", nome, json.dumps(args, ensure_ascii=False))
                        saida = "Aguardando confirmação do usuário. A ação ainda NÃO foi executada."
                    else:
                        saida = descricao  # nada a fazer (ex.: pasta já organizada)
                elif nome == "digitar_texto" and not PEDE_ESCRITA.search(_normalizar(texto)):
                    # a IA às vezes "escreve" o próprio pedido (ex.: digitar "Abrir o navegador")
                    saida = ("Erro: o usuário não pediu para escrever um texto. Use a ferramenta certa "
                             "para o pedido ou responda em palavras.")
                elif (nome, json.dumps(args, sort_keys=True, ensure_ascii=False)) in feitas:
                    # a mesma ação de novo no mesmo pedido: não repete, já responde com o resultado
                    repetida = feitas[(nome, json.dumps(args, sort_keys=True, ensure_ascii=False))]
                    self.historico.append({"role": "tool", "content": repetida, "tool_name": nome})
                    self.historico.append({"role": "assistant", "content": repetida})
                    return repetida
                else:
                    saida = self._executar(nome, args)
                    feitas[(nome, json.dumps(args, sort_keys=True, ensure_ascii=False))] = saida
                self.historico.append({"role": "tool", "content": saida, "tool_name": nome})

            if pergunta:
                self.historico.append({"role": "assistant", "content": pergunta})
                return pergunta

        if feitas:  # fez alguma coisa mas não fechou a resposta: conta o que fez
            return " ".join(dict.fromkeys(feitas.values()))
        return "Desculpe, me enrolei nesse pedido. Pode repetir de outro jeito?"

    def limpar(self):
        self.historico = []
        self.pendente = None
