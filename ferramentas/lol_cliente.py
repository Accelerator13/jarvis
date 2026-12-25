"""
League of Legends por voz, pelo cliente do jogo (a mesma API local que o Coach LoL usa):

    "aceita a partida"            -> aceita a fila na hora
    "aceita as partidas sozinho"  -> fica de olho e aceita toda fila que aparecer (bom pra ir pegar água)
    "procura partida"             -> entra na fila do lobby que já está aberto
    "escolhe a Ahri" / "trava o Garen" -> escolhe e trava o campeão quando for a sua vez
    "bane o Yasuo"                -> bane na sua vez

Como funciona: o cliente do LoL abre um servidor só no próprio PC (127.0.0.1) com uma senha que muda a
cada vez que ele abre. O Jarvis lê a porta e a senha da linha de comando do LeagueClientUx.exe (ou do
arquivo lockfile na pasta do jogo; LOL_PASTA no .env se instalou em outro lugar). Nada sai do PC.
"""

import difflib
import logging
import os
import re
import threading
import time
import unicodedata
from pathlib import Path

import requests

from .registro import ferramenta

PASTAS = [r"C:\Riot Games\League of Legends", r"D:\Riot Games\League of Legends",
          r"C:\Program Files\Riot Games\League of Legends"]
_campeoes = {}   # nome normalizado -> (id, nome bonito)
_auto = {"ligado": False, "thread": None}


class SemCliente(Exception):
    pass


def _normal(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", texto)


def credenciais_da_linha(cmdline):
    """['LeagueClientUx.exe', '--app-port=51234', '--remoting-auth-token=abc'] -> (51234, 'abc')"""
    porta = token = None
    for arg in cmdline or []:
        if arg.startswith("--app-port="):
            porta = int(arg.split("=", 1)[1])
        elif arg.startswith("--remoting-auth-token="):
            token = arg.split("=", 1)[1]
    return (porta, token) if porta and token else None


def credenciais_do_lockfile(texto):
    """'LeagueClient:1234:51234:abc:https' -> (51234, 'abc')"""
    partes = (texto or "").strip().split(":")
    return (int(partes[2]), partes[3]) if len(partes) >= 5 else None


def credenciais():
    try:
        import psutil

        for p in psutil.process_iter(["name", "cmdline"]):
            if (p.info["name"] or "").lower() == "leagueclientux.exe":
                achou = credenciais_da_linha(p.info["cmdline"])
                if achou:
                    return achou
    except Exception:
        pass
    for pasta in [os.getenv("LOL_PASTA", "")] + PASTAS:
        arquivo = Path(pasta) / "lockfile" if pasta else None
        if arquivo and arquivo.is_file():
            achou = credenciais_do_lockfile(arquivo.read_text(encoding="utf-8", errors="ignore"))
            if achou:
                return achou
    raise SemCliente("O cliente do League of Legends não está aberto.")


def lcu(metodo, caminho, corpo=None):
    porta, token = credenciais()
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    # certificado próprio da Riot, só em 127.0.0.1: não dá pra validar, e não sai do PC
    r = requests.request(metodo, f"https://127.0.0.1:{porta}{caminho}", json=corpo, auth=("riot", token),
                         verify=False, timeout=5)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
    return r.json() if r.content and r.headers.get("content-type", "").startswith("application/json") else None


# ---------------------------------------------------------------- campeões

def carregar_campeoes(lista):
    """Lista do champion-summary.json -> dicionário de busca (nome e apelido, sem acento nem espaço)."""
    _campeoes.clear()
    for c in lista or []:
        if c.get("id", -1) > 0:
            _campeoes[_normal(c["name"])] = (c["id"], c["name"])
            _campeoes.setdefault(_normal(c.get("alias", "")), (c["id"], c["name"]))
    return _campeoes


APELIDOS = {"mf": "missfortune", "tf": "twistedfate", "j4": "jarvaniv", "jarvan": "jarvaniv", "asol": "aurelionsol",
            "mundo": "drmundo", "lee": "leesin", "yi": "masteryi", "kog": "kogmaw", "cait": "caitlyn",
            "nunu": "nunuwillump", "wukong": "monkeyking", "kaisa": "kaisa", "renata": "renataglasc"}


def achar_campeao(nome):
    if not _campeoes:
        carregar_campeoes(lcu("GET", "/lol-game-data/assets/v1/champion-summary.json"))
    chave = _normal(nome)
    chave = APELIDOS.get(chave, chave)
    if chave in _campeoes:
        return _campeoes[chave]
    perto = difflib.get_close_matches(chave, list(_campeoes), n=1, cutoff=0.72)
    return _campeoes[perto[0]] if perto else None


# ---------------------------------------------------------------- seleção

def minha_acao(sessao, tipo):
    """A ação (pick/ban) do jogador local: a que está em andamento, senão a próxima ainda não feita."""
    eu = sessao.get("localPlayerCellId")
    candidatas = [a for grupo in sessao.get("actions") or [] for a in grupo
                  if a.get("actorCellId") == eu and a.get("type") == tipo and not a.get("completed")]
    em_andamento = [a for a in candidatas if a.get("isInProgress")]
    return (em_andamento or candidatas or [None])[0]


def _agir(tipo, campeao):
    try:
        sessao = lcu("GET", "/lol-champ-select/v1/session")
    except SemCliente as erro:
        return str(erro)
    except RuntimeError:
        return "Não estamos na seleção de campeões, senhor."
    achado = achar_campeao(campeao)
    if not achado:
        return f"Não achei um campeão chamado {campeao}."
    id_, nome = achado
    acao = minha_acao(sessao, tipo)
    verbo = "banir" if tipo == "ban" else "escolher"
    if not acao:
        return f"Não tem mais nada para {verbo} nesta seleção."
    try:
        lcu("PATCH", f"/lol-champ-select/v1/session/actions/{acao['id']}", {"championId": id_})
        if not acao.get("isInProgress"):
            return f"Deixei {nome} marcado. Ainda não é a sua vez de {verbo}: quando for, é só dizer de novo."
        lcu("POST", f"/lol-champ-select/v1/session/actions/{acao['id']}/complete", {"championId": id_})
    except RuntimeError as erro:
        texto = str(erro)
        if "already" in texto.lower() or "banned" in texto.lower() or "picked" in texto.lower():
            return f"{nome} já foi escolhido ou banido. Quer outro?"
        return f"O cliente não deixou {verbo} {nome} ({texto[:80]})."
    return f"{nome} banido." if tipo == "ban" else f"{nome} travado. Boa partida, senhor."


@ferramenta(
    "ESCOLHE e trava um campeão na seleção de campeões do League of Legends. Use para 'escolhe a Ahri', "
    "'trava o Garen', 'pega o Lee Sin'.",
    {"campeao": {"type": "string", "description": "Nome do campeão"}},
    ["campeao"],
)
def escolher_campeao(campeao):
    return _agir("pick", campeao)


@ferramenta(
    "BANE um campeão na seleção de campeões do League of Legends. Use para 'bane o Yasuo', 'banir a Zed'.",
    {"campeao": {"type": "string", "description": "Nome do campeão"}},
    ["campeao"],
)
def banir_campeao(campeao):
    return _agir("ban", campeao)


# ---------------------------------------------------------------- fila

@ferramenta("ACEITA a partida encontrada no League of Legends (ready check). Use para 'aceita a partida', 'aceita a fila'.")
def aceitar_partida():
    try:
        lcu("POST", "/lol-matchmaking/v1/ready-check/accept")
    except SemCliente as erro:
        return str(erro)
    except RuntimeError:
        return "Não tem partida para aceitar agora."
    return "Partida aceita, senhor."


@ferramenta("Entra na FILA (procura partida) no lobby do League of Legends que já está aberto. Use para 'procura partida'.")
def procurar_partida():
    try:
        lcu("POST", "/lol-lobby/v2/lobby/matchmaking/search")
    except SemCliente as erro:
        return str(erro)
    except RuntimeError:
        return "Não consegui entrar na fila. Abra um lobby (normal, ranqueada...) primeiro."
    return "Procurando partida. Eu aviso quando achar."


def _vigiar_fila(intervalo=1.5, avisar=None):
    while _auto["ligado"]:
        try:
            fila = lcu("GET", "/lol-matchmaking/v1/ready-check")
            if fila and fila.get("state") == "InProgress" and fila.get("playerResponse") == "None":
                lcu("POST", "/lol-matchmaking/v1/ready-check/accept")
                logging.info("LOL: partida aceita sozinho")
                if avisar:
                    avisar("Partida encontrada e aceita, senhor.")
        except (SemCliente, RuntimeError):
            pass
        except Exception as erro:
            logging.info("LOL: vigia da fila falhou (%s)", erro)
        time.sleep(intervalo)


ao_aceitar = []  # o modo voz põe aqui uma função que fala


@ferramenta(
    "Liga ou desliga o AUTO-ACEITAR do League of Legends: o Jarvis aceita sozinho toda partida encontrada. "
    "Use para 'aceita as partidas sozinho', 'liga o auto aceitar', 'para de aceitar sozinho'.",
    {"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    ["ligar"],
)
def aceitar_sozinho(ligar):
    valor = ligar.strip().lower() in ("true", "sim", "1") if isinstance(ligar, str) else bool(ligar)
    _auto["ligado"] = valor
    if not valor:
        return "Certo, o senhor aceita as próximas."
    if not (_auto["thread"] and _auto["thread"].is_alive()):
        avisar = (lambda t: [f(t) for f in list(ao_aceitar)]) if ao_aceitar else None
        _auto["thread"] = threading.Thread(target=_vigiar_fila, kwargs={"avisar": avisar}, name="lol-auto-aceitar", daemon=True)
        _auto["thread"].start()
    return "Pode ir pegar sua água, senhor: aceito as partidas que aparecerem."
