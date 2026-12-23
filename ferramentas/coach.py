"""
Ponte com o seu Coach LoL (projeto em Node.js).

O Jarvis abre o coach escondido, no modo terminal, e o coach manda cada aviso
(objetivos, ganks, abates, scout dos inimigos) pro Jarvis falar com a voz dele
e mostrar no HUD. Assim fica um assistente só, com uma voz só.

A pasta do coach é achada sozinha: um clone do GitHub na Área de Trabalho (até numa subpasta, como
Desktop\\projetos\\coach-lol) ou em Documentos\\GitHub; pra usar outra, coloque
JARVIS_COACH_PASTA=C:\\caminho\\do\\coach-lol no .env. A chave da Riot (pro scout)
vem da configuração do app do coach (%APPDATA%\\coach-lol\\config.json).
"""

import os
import shutil
import subprocess
import threading
from collections import deque
from pathlib import Path

from .registro import ferramenta

PASTA_LOG = Path(__file__).resolve().parent.parent

ao_falar = []        # o modo voz registra aqui quem fala os avisos
_url_jarvis = None   # definido pelo modo HUD: pra onde o coach manda os avisos
_processo = None
_trava = threading.Lock()
_scout = []
_falas = deque(maxlen=30)
_estado = {"partida": False, "campeao": None}


def candidatos_coach(casa=None):
    """Onde procurar o Coach: o .env, depois um clone do GitHub (tem .git), depois a pasta antiga."""
    casa = Path(casa) if casa else Path.home()
    area = casa / "Desktop"
    lista = [os.getenv("JARVIS_COACH_PASTA", "")]
    clones = [area / "coach-lol", casa / "Documents" / "GitHub" / "coach-lol"]
    try:
        clones += sorted(p / "coach-lol" for p in area.iterdir() if p.is_dir())  # Desktop\qualquer\coach-lol
    except OSError:
        pass
    lista += [str(c) for c in clones if (c / ".git").is_dir()]
    lista += [str(area / "coach-lol" / "coach-lol"), str(area / "coach-lol")]
    return lista


def pasta_coach(casa=None):
    for c in candidatos_coach(casa):
        if c and (Path(c) / "src" / "index.js").is_file():
            return Path(c)
    return None


def ativo():
    return _processo is not None and _processo.poll() is None


def configurar(url_jarvis):
    global _url_jarvis
    _url_jarvis = url_jarvis


def iniciar(simular=False):
    """Abre o coach. Devolve um texto dizendo o que aconteceu."""
    global _processo
    with _trava:
        if ativo():
            return "O coach já está ligado."
        if not _url_jarvis:
            return "O coach integrado só funciona com o HUD aberto (Jarvis HUD.bat)."
        pasta = pasta_coach()
        if not pasta:
            return "Não achei a pasta do Coach LoL. Coloque JARVIS_COACH_PASTA no .env."
        node = shutil.which("node")
        if not node:
            return "Não achei o Node.js instalado, que o coach precisa."
        ambiente = dict(os.environ, JARVIS_URL=_url_jarvis, JARVIS_PID=str(os.getpid()))
        config_app = Path(os.environ.get("APPDATA", "")) / "coach-lol" / "config.json"
        if config_app.is_file():
            ambiente["COACH_CONFIG"] = str(config_app)
        comando = [node, "src/index.js"] + (["--simulador"] if simular else [])
        log = open(PASTA_LOG / "coach.log", "a", encoding="utf-8")
        _processo = subprocess.Popen(
            comando, cwd=str(pasta), env=ambiente, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if simular:
        return "Coach ligado com uma partida simulada de uns dois minutos e meio."
    return "Coach ligado. Ele começa a falar assim que uma partida começar."


def parar():
    global _processo
    with _trava:
        if ativo():
            _processo.terminate()
        _processo = None


def receber(evento):
    """Chamado pelo servidor do HUD quando o coach manda algo (POST /coach)."""
    tipo = evento.get("tipo")
    if tipo == "fala" and evento.get("texto"):
        _falas.append(evento["texto"])
        for funcao in ao_falar:
            try:
                funcao(evento["texto"], evento.get("categoria", "coach"))
            except Exception:
                pass
    elif tipo == "scout" and evento.get("itens"):
        _scout[:] = evento["itens"]
    elif tipo == "partidaInicio":
        _estado.update(partida=True, campeao=evento.get("campeao"))
        _scout.clear()
    elif tipo == "partidaFim":
        _estado.update(partida=False)


# ---------- ferramentas ----------

@ferramenta(
    "Liga o Coach LoL (avisos por voz de objetivos, ganks, abates e scout dos inimigos). "
    "Use simular=true pra testar com uma partida falsa, sem abrir o jogo.",
    {"simular": {"type": "boolean", "description": "true = partida simulada de teste"}},
)
def ligar_coach_lol(simular=False):
    if isinstance(simular, str):
        simular = simular.lower() in ("true", "sim", "1")
    if simular and ativo():
        parar()
    return iniciar(simular=bool(simular))


@ferramenta("Desliga o Coach LoL.")
def desligar_coach_lol():
    if not ativo():
        return "O coach já estava desligado."
    parar()
    return "Coach desligado."


@ferramenta(
    "Diz o elo, a taxa de vitórias e o desempenho recente dos inimigos da partida de LoL atual "
    "(scout do Coach LoL). Use pra 'como tá o elo deles?', 'o mid deles é bom?'.",
    {"campeao": {"type": "string", "description": "Filtrar por um campeão (opcional)"}},
)
def scout_inimigos(campeao=None):
    if not ativo():
        return "O coach está desligado; ligue com ligar_coach_lol."
    if not _scout:
        return ("Ainda não tenho o scout desta partida. Ele chega uns segundos depois do jogo começar, "
                "e precisa da chave da Riot configurada no app do coach.")
    itens = _scout
    if campeao:
        alvo = campeao.lower().replace(" ", "")
        itens = [i for i in _scout if alvo in (i.get("campeao") or "").lower().replace(" ", "")] or _scout
    partes = []
    for i in itens:
        texto = f"{i.get('campeao')} ({i.get('lane') or 'lane?'}{', seu oponente' if i.get('seuOponente') else ''}): {i.get('elo')}"
        if i.get("pct") is not None:
            texto += f", {i['pct']}% de vitórias na temporada"
        rec = i.get("recentes") or {}
        if rec.get("total"):
            texto += f", venceu {rec.get('vitorias')} das últimas {rec['total']}"
        cc = i.get("comCampeao") or {}
        if cc.get("jogos"):
            texto += f", com esse campeão venceu {cc.get('vitorias')} de {cc['jogos']}"
        if i.get("sequencia"):
            texto += ", em sequência de vitórias"
        partes.append(texto + ".")
    return " ".join(partes)


@ferramenta("Repete os últimos avisos que o Coach LoL deu na partida.")
def ultimos_avisos_coach():
    if not _falas:
        return "O coach ainda não deu nenhum aviso."
    return " | ".join(list(_falas)[-6:])
