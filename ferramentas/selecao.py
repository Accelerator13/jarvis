"""
Escolhe quais ferramentas mandar para a IA em cada pedido.

Mandar as 87 de uma vez custa uns 9.500 tokens por rodada: a IA local fica lenta (a placa de vídeo
processa tudo isso a cada pergunta) e se confunde mais. Aqui o pedido é comparado com o nome e a
descrição de cada ferramenta e vão só as que têm a ver, mais um núcleo que vale para quase tudo.
Se a IA disser que não tem como fazer, o cérebro tenta de novo com todas.
"""

import re
import unicodedata

from .registro import FERRAMENTAS

# Sempre vão: pedidos comuns e genéricos
NUCLEO = ("hora_e_data", "clima", "pesquisar_na_internet", "abrir_programa", "fechar_programa",
          "tocar_musica", "controlar_midia", "ajustar_volume", "criar_lembrete", "anotar", "status_pc")
MAXIMO = 26

PARADAS = set("""
para pelo pela pelos pelas como qual quais quando onde quem esse essa isso este esta isto aquele aquela
sobre entre depois antes ainda tambem muito pouco mais menos cada todo toda todos todas outro outra
usuario usuarios jarvis ferramenta use usar quer querer diga dizer fala falar pedido pedidos exemplo
padrao opcional numero texto nome favor voce minha meu meus minhas dele dela seus suas tudo nada
""".split())


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _raizes(texto):
    """'desligar o computador' -> {'desli', 'compu'} (5 primeiras letras: pega desliga/desligar/desligue)."""
    palavras = re.findall(r"[a-z0-9]+", _normalizar(texto))
    return {p[:5] for p in palavras if len(p) >= 3 and p not in PARADAS}


# Modo inglês: palavras comuns dos pedidos em inglês -> a palavra em português que as ferramentas usam
INGLES = {
    "open": "abrir", "launch": "abrir", "start": "abrir", "close": "fechar", "quit": "fechar", "kill": "fechar",
    "play": "tocar", "music": "musica", "song": "musica", "songs": "musica", "playlist": "playlist",
    "pause": "pausar", "skip": "proxima", "next": "proxima", "previous": "anterior",
    "volume": "volume", "louder": "volume", "quieter": "volume", "mute": "volume",
    "weather": "clima", "rain": "chover", "temperature": "temperatura", "time": "hora", "date": "data",
    "remind": "lembrete", "reminder": "lembrete", "reminders": "lembrete", "note": "anotar", "notes": "anotar",
    "search": "pesquisar", "google": "pesquisar", "look": "pesquisar", "screen": "tela", "read": "ler",
    "shutdown": "desligar", "shut": "desligar", "restart": "reiniciar", "lock": "bloquear", "sleep": "suspender",
    "lights": "luz", "light": "luz", "lamp": "luz", "fan": "ventilador", "house": "casa", "home": "casa",
    "timer": "timer", "timers": "timer", "alarm": "timer", "minutes": "minutos", "seconds": "segundos",
    "email": "mail", "emails": "mail", "inbox": "mail", "news": "noticias", "calendar": "agenda",
    "schedule": "agenda", "meeting": "agenda", "events": "agenda", "camera": "camera", "webcam": "camera",
    "scan": "escanear", "part": "peca", "component": "peca", "protocol": "protocolo", "phone": "celular",
    "battery": "bateria", "notifications": "notificacoes", "jobs": "vagas", "job": "vagas", "resume": "curriculo",
    "budget": "orcamento", "quote": "orcamento", "money": "financas", "expenses": "gastos", "spent": "gastos",
    "folder": "pasta", "files": "arquivos", "organize": "organizar", "window": "janela", "type": "digitar",
    "write": "escrever", "copy": "copiar", "clipboard": "transferencia", "focus": "foco", "gestures": "gestos",
    "hologram": "holograma", "diagnostic": "diagnostico", "diagnostics": "diagnostico", "report": "relatorio",
    "security": "seguranca", "game": "jogo", "match": "partida", "interview": "entrevista", "english": "ingles",
    "portuguese": "portugues", "presentation": "apresentacao", "introduce": "apresenta", "week": "semana",
    "memory": "memoria", "remember": "lembrar", "forget": "esquecer", "message": "mensagem", "whatsapp": "whatsapp",
    "send": "mandar", "workout": "treino", "practice": "treino", "party": "festa", "arrival": "chegada",
}

_indice = {}


def _raizes_da_ferramenta(nome):
    if nome not in _indice:
        f = FERRAMENTAS[nome]["schema"]
        partes = nome.replace("_", " ")
        propriedades = " ".join((f.get("input_schema") or {}).get("properties", {}).keys())
        _indice[nome] = (_raizes(partes), _raizes(f.get("description", "") + " " + propriedades))
    return _indice[nome]


def escolher(texto, recentes=(), extras=()):
    """Nomes das ferramentas relevantes para o pedido (núcleo + as que combinam + as usadas há pouco)."""
    pedido = _raizes(" ".join(INGLES.get(p, p) for p in re.findall(r"[a-z0-9]+", _normalizar(texto))))
    pontos = {}
    for nome in FERRAMENTAS:
        do_nome, da_descricao = _raizes_da_ferramenta(nome)
        nota = 3 * len(pedido & do_nome) + len(pedido & da_descricao)
        if nota:
            pontos[nome] = nota
    escolhidas = [n for n in NUCLEO if n in FERRAMENTAS]
    for nome in list(recentes) + list(extras):
        if nome in FERRAMENTAS and nome not in escolhidas:
            escolhidas.append(nome)
    for nome in sorted(pontos, key=lambda n: -pontos[n]):
        if len(escolhidas) >= MAXIMO:
            break
        if nome not in escolhidas:
            escolhidas.append(nome)
    return escolhidas
