"""
O cérebro: conversa com o modelo local (Ollama) e executa as ferramentas
que ele pedir, em loop, até ele ter a resposta final.
"""

import json
import time
import logging
import re
import unicodedata
from datetime import datetime

import ollama

import ferramentas
from config import CONTEXTO, INSTRUCAO_VOZ, MANTER_IA, MODELO, PERSONALIDADE
from ferramentas import memoria

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

# Registro que guarda as últimas sessões (antes ele era apagado a cada vez que o Jarvis abria)
from logging.handlers import RotatingFileHandler  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[RotatingFileHandler("jarvis.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")],
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # tira o barulho do log
logging.getLogger("faster_whisper").setLevel(logging.WARNING)  # "Processing audio..." a cada barulho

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
    "mandar_whatsapp": ("manda", "mandar", "envia", "enviar", "pode"),
    "esquecer_meu_rosto": ("apaga", "apagar", "esquece", "esquecer"),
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
    if atalho_direto(texto) is not None:  # "abre o painel", "abre o holograma"...: é do Jarvis, não um programa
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

# Ferramentas que a IA local às vezes chama "no chute" quando o Whisper entende uma frase sem sentido
# ("Abilirsa S2" virou trocar para a Friday). Só rodam se o pedido tiver a ver com elas.
GUARDAS = {
    "digitar_texto": PEDE_ESCRITA,
    "trocar_assistente": re.compile(r"\b(friday|fraide|sexta|jarvis|jair|assistente|personalidade|voz)\b"),
    "encerrar_treino": re.compile(r"\b(trein\w*|entrevista\w*|ingles|english|simulad\w*|encerr\w*|termin\w*|acab\w*|"
                                  r"chega|finaliz\w*|stop|end|finish)\b"),
    "iniciar_entrevista": re.compile(r"\b(entrevista\w*|simul\w*|trein\w*|perguntas?)\b"),
    "iniciar_ingles": re.compile(r"\b(ingles|english|trein\w*|pratic\w*)\b"),
    "registrar_nota_entrevista": re.compile(r".", re.S),  # a própria IA dá a nota durante a entrevista
    "modo_foco": re.compile(r"\b(foco|foca\w*|focar|concentr\w*|estud\w*|produtiv\w*|distra\w*|pomodoro|"
                            r"trabalh\w*)\b"),
    "cancelar_foco": re.compile(r"\b(foco|foca\w*|distra\w*|cancel\w*|para|parar|chega|encerr\w*)\b"),
    "reconhecer_so_minha_voz": re.compile(r"\b(voz|vozes|reconhec\w*|locutor|so eu|so a minha)\b"),
    "aprender_minha_voz": re.compile(r"\b(voz|aprend\w*|grav\w*)\b"),
    "ajustar_reconhecimento_de_voz": re.compile(r"\b(voz|rigor\w*|sensib\w*|reconhec\w*)\b"),
    "controle_por_gestos": re.compile(r"\b(gestos?|mao|maos|camera|webcam)\b"),
    "modo_presenca": re.compile(r"\b(presenca|camera|webcam|rosto|bem vindo)\b"),
    "executar_protocolo": re.compile(r"\b(protocolo\w*)\b"),
    "desligar_pc": re.compile(r"\b(deslig\w*|reinici\w*|suspend\w*|hibern\w*|pc|computador|maquina)\b"),
    "cheguei_em_casa": re.compile(r"\b(cheg\w*|volt\w*|casa)\b"),
    "ligar_pc_pelo_celular": re.compile(r"\b(ligar?|celular|wake|wol|remot\w*)\b"),
    "definir_cidade": re.compile(r"\b(cidade|moro|morar|sou de|clima)\b"),
    "modo_vigilancia": re.compile(r"\b(vigi\w*|segur\w*|proteg\w*|sai\w*|guarda\w*)\b"),
    "holograma_com_a_mao": re.compile(r"\b(holograma|mao|maos|solta|pega|segura|mexer)\b"),
    "modo_combate": re.compile(r"\b(combate|painel|jogo|lol|partida|overlay)\b"),
    "mandar_whatsapp": re.compile(r"\b(whats\w*|zap\w*|mensagem|manda\w*|envia\w*|avisa\w*|fala pr\w*)\b"),
    "festa_de_luzes": re.compile(r"\b(festa|party|luz\w*|ritmo|balada)\b"),
    "escanear_objeto": re.compile(r"\b(escane\w*|scan\w*|analis\w*|isso|objeto|segurando|peca|camera)\b"),
    "aprender_meu_rosto": re.compile(r"\b(rosto|cara|face|reconhec\w*)\b"),
    "ajustar_humor": re.compile(r"\b(humor|sarcas\w*|piada\w*|ironi\w*|engracad\w*|serio)\b"),
}

# Atalhos diretos (sem passar pela IA) para os comandos "de filme": frase -> (ferramenta, argumentos)
ATALHOS = [
    (re.compile(r"^(?:faz|faca|roda|rodar|inicia|iniciar|executa|executar|quero)?\s*(?:um |o |uma )?"
                r"(?:diagnostico|checagem|varredura)(?: completo| completa| geral)?(?: dos sistemas| do pc)?$"),
     "diagnostico_completo", {}),
    (re.compile(r"^(?:me )?(?:da |de |manda |quero )?(?:um |o )?(?:relatorio|briefing)(?: completo| geral| do dia)?$"),
     "relatorio_stark", {}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|entra|entrar|abre|abrir)?\s*(?:o )?modo combate$"),
     "modo_combate", {"ligar": True}),
    (re.compile(r"^(?:desliga|desligar|desativa|desativar|sai|sair|fecha|fechar)\s+(?:do |o )?modo combate$"),
     "modo_combate", {"ligar": False}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|entra|entrar)?\s*(?:o )?modo (?:de )?vigilancia$|^vigia (?:o |meu )?pc$"),
     "modo_vigilancia", {"ligar": True}),
    (re.compile(r"^(?:desliga|desligar|desativa|desativar|sai|sair)\s+(?:do |o |a )?(?:modo (?:de )?)?vigilancia$"),
     "modo_vigilancia", {"ligar": False}),
    (re.compile(r"^(?:quero )?(?:controla|controlar|mexer|mexe|pega|pegar|segura|segurar)\s+(?:no |o )?holograma"
                r"(?: com a mao| na mao)?$|^holograma (?:com a|na) mao$"),
     "holograma_com_a_mao", {"ligar": True}),
    (re.compile(r"^(?:solta|soltar|larga|largar)\s+(?:o )?holograma$"), "holograma_com_a_mao", {"ligar": False}),
    (re.compile(r"^(?:escaneia|escanear|escaneie|scan|analisa|analisar)\s*(?:isso|isto|esse objeto|este objeto|"
                r"essa peca|esta peca|aqui)?$|^o que (?:e|eh) isso(?: que eu (?:to|estou) segurando)?$"),
     "escanear_objeto", {}),
    (re.compile(r"^(?:aprende|aprender|cadastra|cadastrar|grava|gravar|memoriza)\s+(?:o )?(?:meu )?rosto$"),
     "aprender_meu_rosto", {}),
    (re.compile(r"^(?:ativa|ativar|liga|ligar|inicia|iniciar)?\s*(?:o )?house party(?: protocol)?$|"
                r"^(?:protocolo )?(?:house party|festa na casa)$|^luzes no ritmo(?: da musica)?$"),
     "festa_de_luzes", {"ligar": True}),
    (re.compile(r"^(?:para|parar|desliga|desligar|encerra|encerrar)\s+(?:o |a )?(?:house party|festa das luzes|"
                r"luzes da festa)$"),
     "festa_de_luzes", {"ligar": False}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|entra|entrar|abre|abrir|mostra)?\s*(?:o )?(?:modo )?holograma(?: 3d)?$|"
                r"^(?:liga|ativa)\s+o 3d$"),
     "modo_holograma", {"ligar": True}),
    (re.compile(r"^(?:desliga|desligar|desativa|desativar|sai|sair|fecha|fechar)\s+(?:do |o )?(?:modo )?holograma$|"
                r"^volta (?:pro|para o) reator(?: normal)?$"),
     "modo_holograma", {"ligar": False}),
    (re.compile(r"^(?:modo apresentacao|(?:se )?apresenta(?:cao)?|faz (?:uma |a )?apresentacao|"
                r"mostra o que (?:voce|vc) sabe fazer)$"),
     "modo_apresentacao", {}),
    (re.compile(r"^cancela(?:r)? (?:o |os )?(?:timer|timers|cronometro)(?: todos)?$"), "cancelar_timer", {}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|entra|entrar)?\s*(?:o )?modo ingles$|"
                r"^(?:fala|falar|conversa|conversar) (?:em|no) ingles(?: comigo)?$|"
                r"^(?:turn on |switch to |activate )?(?:the )?english mode(?: on)?$|^(?:speak|talk) english(?: with me)?$"),
     "modo_ingles", {"ligar": True}),
    (re.compile(r"^(?:desliga|desligar|desativa|desativar|sai|sair)\s+(?:do |o )?modo ingles$|"
                r"^volta(?:r)? (?:pro|para o|ao|pra) portugues$|^(?:fala|falar) (?:em )?portugues$|"
                r"^(?:switch to |back to |turn on |go back to )?portuguese(?: mode)?$|^(?:speak|talk) portuguese$|"
                r"^(?:turn off|stop|disable) (?:the )?english mode$|^english mode off$"),
     "modo_ingles", {"ligar": False}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|entra|entrar|abre|abrir)?\s*(?:o )?modo oficina$|"
                r"^(?:que|qual) (?:peca|componente) (?:e|eh) (?:essa|esse|essa aqui|esse aqui)$|"
                r"^(?:explica|analisa) (?:essa|esse) (?:peca|componente)(?: aqui)?$"),
     "modo_oficina", {}),
    (re.compile(r"^(?:abre|abrir|mostra|mostrar)\s+(?:o )?(?:painel|dashboard)(?: web| do jarvis)?$"), "abrir_painel", {}),
    (re.compile(r"^(?:mostra|mostrar|abre|abrir|liga)\s+(?:o |a )?(?:globo|terra|mundo|planeta)(?: holografico| em 3d| 3d)?$|"
                r"^globo holografico$"), "mostrar_globo", {}),
    (re.compile(r"^(?:mostra|mostrar|abre|abrir)\s+(?:o |meu |o meu )?(?:pc|computador)(?: em 3d| 3d| desmontado)$|"
                r"^(?:raio[- ]x|diagnostico) (?:do pc|da armadura)$"), "mostrar_pc_3d", {}),
    (re.compile(r"^(?:status|situacao) dos (?:meus )?projetos$|^como (?:estao|tao) (?:os )?meus projetos$|"
                r"^(?:o )?ci passou$"), "status_dos_projetos", {}),
    (re.compile(r"^(?:para|pare|parar) de puxar assunto$|^(?:fica|fique) quieto$"), "jarvis_proativo", {"ligar": False}),
    (re.compile(r"^(?:fica|fique) de olho n(?:os|o) erros?$|^me avisa se der erro(?: no codigo)?$"), "olho_nos_erros", {"ligar": True}),
    (re.compile(r"^(?:para|pare|parar) de olhar (?:os erros|a tela)$"), "olho_nos_erros", {"ligar": False}),
    (re.compile(r"^(?:modo |protocolo |rotina )?sexta(?:-feira| feira)?(?: a noite)?$|^(?:modo|protocolo) sextou$|^sextou$"),
     "executar_rotina", {"nome": "sexta a noite"}),
    (re.compile(r"^(?:aceita|aceitar|aceite) (?:a )?(?:partida|fila|queue)$"), "aceitar_partida", {}),
    (re.compile(r"^(?:aceita|aceitar) (?:as )?partidas sozinho$|^(?:liga|ativa) (?:o )?auto[- ]?aceitar$"),
     "aceitar_sozinho", {"ligar": True}),
    (re.compile(r"^(?:para|pare|parar) de aceitar (?:as partidas )?sozinho$|^(?:desliga|desativa) (?:o )?auto[- ]?aceitar$"),
     "aceitar_sozinho", {"ligar": False}),
    (re.compile(r"^(?:procura|procurar|busca|buscar|entra na) (?:uma )?(?:partida|fila)(?: no lol)?$"), "procurar_partida", {}),
    (re.compile(r"^(?:bane|banir|bana|ban)(?! (?:o |a )?(?:uma |um ))(?: o| a)? ([a-z'. ]{2,20}?)(?: no lol)?$"), "banir_campeao",
     lambda m: {"campeao": m.group(1)}),
    (re.compile(r"^(?:escolhe|escolher|trava|travar|pick)(?! (?:o |a )?(?:uma |um |musica|filme|playlist|algo|"
                r"outr|o que|qual|pc|computador|tela|celular|porta|janela))(?: o| a)? ([a-z'. ]{2,20}?)(?: no lol| pra mim)?$"), "escolher_campeao",
     lambda m: {"campeao": m.group(1)}),
    (re.compile(r"^(?:pode|volta a) puxar assunto$|^volta a me avisar das coisas$"), "jarvis_proativo", {"ligar": True}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|usa|usar|entra|entrar)?\s*(?:o |a )?(?:modo nuvem|ia (?:da|na) nuvem)$|"
                r"^(?:pensa|pense) na nuvem$"), "modo_da_ia", {"modo": "nuvem"}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|usa|usar|volta|voltar|entra|entrar)?\s*(?:pro |para o |o |a )?"
                r"(?:modo local|ia local)$|^(?:pensa|pense) (?:no pc|local)$"), "modo_da_ia", {"modo": "local"}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar|volta|voltar)?\s*(?:pro |para o |o )?modo (?:automatico|auto)(?: da ia)?$"),
     "modo_da_ia", {"modo": "auto"}),
    (re.compile(r"^(?:onde|aonde) (?:voce|vc) (?:esta|ta) pensando$|^(?:qual|que) ia (?:voce|vc) (?:esta|ta) usando$"),
     "modo_da_ia", {}),
    (re.compile(r"^(?:liga|ligar|ativa|ativar)\s+(?:a )?chegada automatica$"), "chegada_automatica", {"ligar": True}),
    (re.compile(r"^(?:desliga|desligar|desativa|desativar)\s+(?:a )?chegada automatica$"),
     "chegada_automatica", {"ligar": False}),
    (re.compile(r"^(?:quanto falta (?:no|pro|para o) timer|quanto tempo falta)$"), "listar_timers", {}),
    (re.compile(r"^(?:status de seguranca|sistemas de defesa|status dos sistemas de defesa|"
                r"(?:o )?meu pc (?:esta|ta) seguro)$"),
     "status_de_seguranca", {}),
]


def pedido_de_musica_de_entrada(texto):
    """'minha música de entrada é Back in Black' -> 'Back in Black' (senão None)."""
    t = " ".join((texto or "").replace(",", " ").split()).strip(" .!")
    m = re.match(r"(?i)^(?:jarvis\s+)?(?:a\s+)?(?:minha\s+)?m[uú]sica de entrada\s+(?:(?:é|e|eh|vai ser|será|sera)\s+)?"
                 r"(?:a\s+|o\s+)?(.{2,80})$", t)
    if not m:
        m = re.match(r"(?i)^(?:jarvis\s+)?quando eu chegar(?: em casa)?\s+toca\s+(?:a\s+|o\s+)?(.{2,80})$", t)
    return m.group(1).strip() if m else None


NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
           "oito": 8, "nove": 9, "dez": 10, "quinze": 15, "vinte": 20, "trinta": 30, "quarenta": 40,
           "quarenta e cinco": 45, "meia": 0.5}


def pedido_de_timer(texto):
    """'timer de 10 minutos pra pizza' -> {'minutos': 10, 'segundos': 0, 'nome': 'pizza'} (senão None)."""
    t = " ".join(p for p in _normalizar(texto).split() if p not in ("jarvis", "friday"))
    m = re.match(r"^(?:(?:coloca|poe|cria|faz|liga|marca|inicia)\s+)?(?:um |o )?(?:timer|cronometro|temporizador)"
                 r"\s+(?:de\s+)?(.+?)\s*(minutos?|min|segundos?|seg|horas?)(?:\s+(?:pra|para|pro|do|da|de)\s+(?:o |a )?(.+))?$", t)
    if not m:
        m = re.match(r"^me avisa (?:em|daqui a|daqui)\s+(.+?)\s*(minutos?|min|segundos?|seg|horas?)"
                     r"(?:\s+(?:pra|para|pro)\s+(?:o |a )?(.+))?$", t)
    if not m:
        return None
    bruto = m.group(1).strip()
    try:
        valor = float(bruto.replace(",", "."))
    except ValueError:
        valor = NUMEROS.get(bruto)
    if not valor:
        return None
    unidade = m.group(2)
    minutos = valor * 60 if unidade.startswith("hora") else (valor if unidade.startswith("min") else 0)
    segundos = valor if unidade.startswith("seg") else 0
    return {"minutos": minutos, "segundos": segundos, "nome": (m.group(3) or "timer").strip()}


def atalho_direto(texto):
    """'Jarvis, faz um diagnóstico completo' -> ('diagnostico_completo', {}). Senão None."""
    palavras = [p for p in _normalizar(texto).split() if p not in ("jarvis", "friday", "por", "favor", "ai")]
    t = " ".join(palavras)
    for padrao, nome, argumentos in ATALHOS:
        achou = padrao.search(t)
        if achou:  # argumentos pode ser uma função que lê o que o padrão capturou (ex.: o nome do campeão)
            return nome, argumentos(achou) if callable(argumentos) else dict(argumentos)
    return None


def ferramenta_fora_de_contexto(nome, texto):
    """True se a IA chamou uma ferramenta que não tem nada a ver com o que o usuário disse."""
    guarda = GUARDAS.get(nome)
    return bool(guarda) and not guarda.search(_normalizar(texto))


# Palavras que o Whisper costuma ouvir errado nos comandos -> o que a pessoa disse
CORRECOES = [
    (re.compile(r"(?i)\b(modo|os|liga|ligar|ativa|ativar|desliga|desligar|desativa|desativar|cancela|cancelar)"
                r"(\s+(?:o|os|de|do|dos))?\s+just(?:o|os|as?)\b"), r"\1\2 gestos"),
    (re.compile(r"(?i)\bmodo\s+ou\s+gestos\b"), "modo gestos"),
    (re.compile(r"(?i)\b(?:a\s+)?brick\s+(?:o\s+)?(?:auto|counter)[- ]?strike\w*"), "abre o counter-strike"),
    (re.compile(r"(?i)\bauto[- ]strike\b"), "counter-strike"),
    (re.compile(r"(?i)\b(retornar|retorna|volta|voltar|chama|chamar)\s+(?:ao|o|pro|para o)\s+jair\b"), r"\1 o jarvis"),
    (re.compile(r"(?i)^\W*(?:sato|solta|solto|salta)\s*-?\s*(?:o\s*)?(?:holo|lo)?gram[ao]?\W*$"), "solta o holograma"),
    (re.compile(r"(?i)^\W*(?:control[ao]|controla-?o)\s*,?\s*(?:o\s*)?(?:holo|lo)gra(?:m[ao]?)?\W*$"),
     "controla o holograma com a mão"),
]


def corrigir_transcricao(texto):
    for padrao, troca in CORRECOES:
        texto = padrao.sub(troca, texto)
    return texto


# A IA disse que não tem como fazer: talvez só faltou a ferramenta entre as escolhidas
NAO_TEM_COMO = re.compile(r"\b(nao (esta|estao|esta mais|tenho|tem|consigo|posso|existe|ha)\b.{0,40}"
                          r"\b(disponive\w*|ferramenta\w*|funcao|funcoes|funcionalidade\w*|acesso|como)|"
                          r"nao (tenho|tem|ha) (uma |nenhuma )?(ferramenta|funcao|opcao))")


# "Pronto, senhor. Defini/ativei/liguei..." — frases de quem diz que executou uma ação
DISSE_QUE_FEZ = re.compile(r"\b(defini|definida|definido|ativei|ativado|ativada|liguei|desliguei|configurei|"
                           r"ajustei|salvei|coloquei|abri|toquei|mandei|enviei|esta (agora )?(ligad|ativad|definid)\w*)\b")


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
    if re.search(r"\b(desliga|desligar|desative|desativa|desativar|para|parar|tira|sai|sair|chega|cancela|cancelar|"
                 r"encerra|encerrar|fecha|fechar)\b", t):
        return False
    if len(palavras) <= 3 or re.search(
            r"\b(liga|ligar|ativa|ativar|ative|abre|abrir|inicia|iniciar|entra|entrar|usar|usa|quero)\b", t):
        return True
    return None


def pedido_de_persona(texto):
    """'troca para a Friday' -> 'friday'; 'volta o Jarvis' -> 'jarvis'; senão None."""
    palavras = _normalizar(texto).split()
    while palavras and palavras[0] in ("jarvis", "friday", "ei", "hey", "ok"):
        palavras.pop(0)  # o nome no começo é só o chamado
    if not palavras or len(palavras) > 7:
        return None
    t = " ".join(palavras)
    verbo = re.search(r"\b(troca|trocar|muda|mudar|ativa|ativar|chama|chamar|quero|coloca|bota|liga|"
                      r"volta|voltar|retorna|retornar|modo|vem|cade)\b", t)
    if not verbo:
        return None
    if re.search(r"\b(friday|fraide|fraidei|sexta feira)\b", t):
        return "friday"
    if re.search(r"\b(jarvis|jair)\b", t) and re.search(r"\b(volta|voltar|retorna|retornar|troca|trocar|muda|"
                                                         r"mudar|quero|chama|chamar|cade)\b", t):
        return "jarvis"
    return None


def pedido_de_agenda(texto):
    """'abre a agenda' / 'minha agenda' -> 'hoje' (ou 'amanha'/'semana'); senão None."""
    t = " ".join(p for p in _normalizar(texto).split() if p not in ("jarvis", "friday"))
    m = re.fullmatch(r"(?:abre|abrir|abra|mostra|mostrar|ve|ver|le|ler|como esta|como ta)?\s*(?:a |minha |a minha )?"
                     r"agenda(?: (?:de |da |pra |para )?(hoje|amanha|semana|esta semana|da semana))?", t)
    if not m:
        return None
    dia = m.group(1) or "hoje"
    return "semana" if "semana" in dia else dia


def pedido_de_microfone(texto):
    """'quais microfones eu tenho?' -> ('listar', None); 'usa o microfone 2' -> ('escolher', '2')."""
    t = " ".join(p for p in _normalizar(texto).split() if p not in ("jarvis", "friday"))
    if not re.search(r"\bmicrofones?\b", t) or len(t.split()) > 10:
        return None
    m = re.search(r"\b(?:usa|usar|use|troca|trocar|muda|mudar|escolhe|escolher|seleciona|coloca|bota|liga)\b.*?"
                  r"\bmicrofone\b(?:\s+(?:para|pra|pro|o|a|do|da|de|numero|n|que|e))*\s+(.+)$", t)
    if m and m.group(1).strip() not in ("", "eu tenho", "tenho"):
        return ("escolher", m.group(1).strip())
    if re.search(r"\b(quais|qual|lista|listar|mostra|mostrar|ver|tenho|troca|trocar|muda|mudar|escolher)\b", t):
        return ("listar", None)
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
    minutos = 0  # sem tempo dito = agora (espera só os segundos do JARVIS_DESLIGAR_SEGUNDOS)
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
        self._recentes = []  # ferramentas usadas há pouco (vão junto no próximo pedido)

    def _sistema_agora(self):
        """Personalidade + data/hora atual + anotações (montado a cada pedido)."""
        return f"{self.sistema}\n\n{self._contexto()}"

    def _contexto(self):
        """O que muda a cada pedido: hora, anotações, persona e treino."""
        agora = datetime.now()
        from ferramentas import idioma, personalidade, stark, treinos

        return (f"Agora é {DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, {agora:%H:%M}."
                f"{memoria.resumo_para_contexto()}{personalidade.instrucao()}{treinos.instrucao()}{idioma.instrucao()}"
                f"{stark.instrucao_humor(agora.hour)}")

    def _mensagens(self, inicio, so_o_pedido_atual=False):
        """Mensagens para a IA. O texto do sistema é sempre IGUAL (o Ollama reaproveita o que já calculou
        e responde bem mais rápido); a hora e o contexto vão junto do pedido atual. Resultados de
        ferramentas de pedidos antigos vão resumidos, para não lotar a memória da IA."""
        mensagens = [{"role": "system", "content": self.sistema}]
        for i, m in enumerate(self.historico):
            if so_o_pedido_atual and i < inicio:
                continue  # com todas as ferramentas na mesa, não sobra espaço para a conversa antiga
            if i < inicio and isinstance(m, dict) and m.get("role") == "tool" and len(m.get("content", "")) > 700:
                m = {**m, "content": m["content"][:700] + "..."}
            if i == inicio:
                m = {**m, "content": f"{m['content']}\n\n[Contexto, não comente: {self._contexto()}]"}
            mensagens.append(m)
        return mensagens

    def _chat(self, mensagens, tools):
        """Pensa na nuvem quando ela está em uso (jogando, ou modo nuvem); se ela falhar, no PC."""
        from ferramentas import nuvem

        if nuvem.usar_nuvem():
            try:
                resposta = nuvem.chat(mensagens, tools)
                self.onde = resposta.provedor
                return resposta
            except nuvem.SemNuvem as erro:
                logging.info("NUVEM indisponível (%s): usando a IA local", erro)
        self.onde = "local"
        return ollama.chat(
            model=MODELO,
            messages=mensagens,
            tools=tools,
            think=False,  # resposta mais rápida, sem o "pensamento" do Qwen3
            options={"temperature": 0.3, "num_ctx": CONTEXTO},
            keep_alive=MANTER_IA,
        )

    def aquecer(self):
        """Carrega o modelo na placa de vídeo antes do primeiro pedido (com o mesmo tamanho de
        contexto dos pedidos, senão o Ollama recarrega tudo na primeira pergunta)."""
        from ferramentas import nuvem

        if nuvem.usar_nuvem():
            return  # vai pensar na nuvem: não ocupa a placa de vídeo à toa
        ollama.chat(model=MODELO, messages=[{"role": "system", "content": self.sistema},
                                            {"role": "user", "content": "oi"}],
                    think=False, options={"num_predict": 1, "num_ctx": CONTEXTO}, keep_alive=MANTER_IA)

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
        try:
            from ferramentas import semana

            semana.registrar("ferramenta", 1, nome)  # para o histórico do painel web
        except Exception:
            pass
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
        corrigido = corrigir_transcricao(texto)
        if corrigido != texto:
            logging.info("PEDIDO: %s (corrigido: %s)", texto, corrigido)
            texto = corrigido
        else:
            logging.info("PEDIDO: %s", texto)
        if self.pendente:
            resposta = self._responder_confirmacao(texto)
            if resposta is not None:
                return resposta

        self._encurtar_historico()
        try:
            from ferramentas import semana

            semana.registrar("comandos")
            semana.registrar("hora", 1, time.strftime("%H"))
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

        timer = pedido_de_timer(texto)
        if timer:  # "timer de 10 minutos pra pizza"
            saida = self._executar("criar_timer", timer)
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        entrada = pedido_de_musica_de_entrada(texto)
        if entrada:  # "minha música de entrada é Back in Black"
            saida = self._executar("definir_musica_de_entrada", {"musica": entrada})
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        direto = atalho_direto(texto)
        if direto:  # diagnóstico, relatório, modo combate, vigilância, holograma com a mão
            saida = self._executar(*direto)
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        mic = pedido_de_microfone(texto)
        if mic:  # "usa o microfone 2" / "quais microfones eu tenho?"
            acao, qual = mic
            saida = (self._executar("escolher_microfone", {"microfone": qual}) if acao == "escolher"
                     else self._executar("listar_microfones", {}))
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        persona = pedido_de_persona(texto)
        if persona:  # "volta o Jarvis" / "chama a Friday"
            saida = self._executar("trocar_assistente", {"nome": persona})
            self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": saida}]
            return saida

        dia = pedido_de_agenda(texto)
        if dia:  # "abre a agenda": lê os compromissos
            saida = self._executar("ver_agenda", {"dia": dia})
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

        inicio = len(self.historico)
        self.historico.append({"role": "user", "content": texto})
        feitas = {}  # ações já executadas neste pedido -> resultado
        from ferramentas import selecao, treinos

        extras = ("registrar_nota_entrevista", "encerrar_treino") if treinos.ativo() else ()
        nomes = selecao.escolher(texto, recentes=self._recentes, extras=extras)
        todas = False
        avisou_sem_acao = False
        inicio_ia = time.monotonic()

        for _ in range(8):  # limite de rodadas de ferramentas por pedido
            resposta = self._chat(self._mensagens(inicio, so_o_pedido_atual=todas),
                                  ferramentas.schemas(None if todas else nomes, curtas=todas))
            mensagem = resposta.message
            if mensagem.content:
                mensagem.content = sem_pensamento(mensagem.content)

            if mensagem.tool_calls:
                chamadas = [(c.function.name, dict(c.function.arguments or {})) for c in mensagem.tool_calls]
                self.historico.append(mensagem)
            else:
                chamadas = chamadas_no_texto(mensagem.content)
                if not chamadas:
                    if not todas and not feitas and NAO_TEM_COMO.search(_normalizar(mensagem.content)):
                        # disse que não tem como: talvez a ferramenta certa não estava entre as escolhidas
                        logging.info("SEM A FERRAMENTA CERTA? tentando com todas: %s", (mensagem.content or "")[:120])
                        todas = True
                        continue
                    if not feitas and not avisou_sem_acao and DISSE_QUE_FEZ.search(_normalizar(mensagem.content)):
                        # disse "pronto, defini/ativei..." sem chamar nada: a IA local às vezes inventa
                        logging.info("DISSE QUE FEZ SEM FAZER: %s", (mensagem.content or "")[:120])
                        avisou_sem_acao = True
                        self.historico.append(mensagem)
                        self.historico.append({"role": "user", "content": (
                            "(Aviso do sistema: você disse que fez algo, mas não chamou nenhuma ferramenta, então "
                            "nada aconteceu. Chame agora a ferramenta certa ou diga em uma frase que não conseguiu.)")})
                        continue
                    self.historico.append(mensagem)
                    logging.info("RESPOSTA em %.1fs (%d ferramentas, %s): %s", time.monotonic() - inicio_ia,
                                 len(nomes), getattr(self, "onde", "local"), (mensagem.content or "")[:160])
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
                elif ferramenta_fora_de_contexto(nome, texto):
                    # a IA chamou algo sem relação com o pedido (ex.: digitar "Abrir o navegador",
                    # trocar para a Friday porque o Whisper entendeu "Abilirsa S2")
                    logging.info("BLOQUEADO (fora de contexto): %s %s", nome, json.dumps(args, ensure_ascii=False))
                    saida = (f"Erro: o pedido do usuário não tem relação com {nome}. Não execute nada no chute: "
                             "se não entendeu o pedido, diga em uma frase curta que não entendeu e peça para repetir.")
                elif (nome, json.dumps(args, sort_keys=True, ensure_ascii=False)) in feitas:
                    # a mesma ação de novo no mesmo pedido: não repete, já responde com o resultado
                    repetida = feitas[(nome, json.dumps(args, sort_keys=True, ensure_ascii=False))]
                    self.historico.append({"role": "tool", "content": repetida, "tool_name": nome})
                    self.historico.append({"role": "assistant", "content": repetida})
                    return repetida
                else:
                    saida = self._executar(nome, args)
                    feitas[(nome, json.dumps(args, sort_keys=True, ensure_ascii=False))] = saida
                    self._recentes = ([nome] + [n for n in self._recentes if n != nome])[:4]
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
