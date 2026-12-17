"""
Modo League of Legends.

Durante uma partida, o próprio cliente do LoL abre uma API local (https://127.0.0.1:2999)
com os dados do jogo: ouro, itens, placar, tempo, abates de objetivos. É a API oficial
pra overlays e não mexe no jogo (só leitura).

- "Jarvis, quanto ouro eu tenho?"  /  "como tá a partida?"  /  "quais itens o Yasuo tem?"
- Avisos falados: 30 segundos antes do dragão e do barão nascerem (estimativa).

Os tempos de objetivo são ESTIMATIVAS pelas regras clássicas (1º dragão 5:00, volta 5 min
depois de morto; Barão 20:00, volta 6 min depois). Se um patch mudar isso, ajuste abaixo.
"""

import os
import threading
import time
import warnings

import requests

from .registro import ferramenta

URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
DRAGAO_PRIMEIRO, DRAGAO_VOLTA = 5 * 60, 5 * 60
BARAO_PRIMEIRO, BARAO_VOLTA = 20 * 60, 6 * 60
AVISAR_ANTES = 30

ao_alertar = []  # o modo voz registra aqui uma função que fala o alerta
_vigia = None

warnings.filterwarnings("ignore", message="Unverified HTTPS request")


def _dados():
    """Dados da partida atual, ou None se não estiver em jogo."""
    try:
        # o certificado da API local é do próprio jogo (autoassinado)
        r = requests.get(URL, timeout=1.5, verify=False)
        if r.status_code != 200:
            return None
        dados = r.json()
        return dados if "activePlayer" in dados else None
    except (requests.RequestException, ValueError):
        return None


def _tempo(segundos):
    segundos = max(0, int(segundos))
    return f"{segundos // 60}:{segundos % 60:02d}"


def _eu(dados):
    ativo = dados["activePlayer"]
    nomes = {ativo.get("riotId"), ativo.get("summonerName"), ativo.get("riotIdGameName")} - {None, ""}
    for j in dados.get("allPlayers", []):
        if {j.get("riotId"), j.get("summonerName"), j.get("riotIdGameName")} & nomes:
            return j
    return None


def _proximos_objetivos(dados):
    t = dados["gameData"]["gameTime"]
    eventos = dados.get("events", {}).get("Events", [])
    dragoes = [e["EventTime"] for e in eventos if e.get("EventName") == "DragonKill"]
    baroes = [e["EventTime"] for e in eventos if e.get("EventName") == "BaronKill"]
    prox_dragao = (max(dragoes) + DRAGAO_VOLTA) if dragoes else DRAGAO_PRIMEIRO
    prox_barao = (max(baroes) + BARAO_VOLTA) if baroes else BARAO_PRIMEIRO
    return t, prox_dragao, prox_barao, len(dragoes), len(baroes)


def _placar(dados, meu_time):
    kills = {"ORDER": 0, "CHAOS": 0}
    for j in dados.get("allPlayers", []):
        kills[j.get("team", "ORDER")] = kills.get(j.get("team", "ORDER"), 0) + j.get("scores", {}).get("kills", 0)
    inimigo = "CHAOS" if meu_time == "ORDER" else "ORDER"
    return kills.get(meu_time, 0), kills.get(inimigo, 0)


@ferramenta(
    "Lê a partida de League of Legends em andamento: tempo de jogo, seu campeão, nível, ouro, "
    "KDA, farm, itens, placar dos times e a estimativa do próximo dragão e Barão.",
)
def status_partida_lol():
    dados = _dados()
    if not dados:
        return "Você não está numa partida de League of Legends agora (ou o jogo ainda está carregando)."
    ativo, eu = dados["activePlayer"], _eu(dados)
    t, dragao, barao, n_drag, n_bar = _proximos_objetivos(dados)
    partes = [f"Tempo de jogo {_tempo(t)}."]
    if eu:
        s = eu.get("scores", {})
        itens = ", ".join(i.get("displayName", "") for i in eu.get("items", [])) or "nenhum"
        nosso, deles = _placar(dados, eu.get("team", "ORDER"))
        partes += [
            f"Você está de {eu.get('championName')} nível {ativo.get('level')}, com "
            f"{int(ativo.get('currentGold', 0))} de ouro.",
            f"KDA {s.get('kills', 0)}/{s.get('deaths', 0)}/{s.get('assists', 0)}, "
            f"{s.get('creepScore', 0)} de farm.",
            f"Itens: {itens}.",
            f"Placar de abates: seu time {nosso} x {deles} inimigo.",
        ]
        if eu.get("isDead"):
            partes.append(f"Você está morto, renasce em {int(eu.get('respawnTimer', 0))} segundos.")
    partes.append(f"Dragões mortos: {n_drag}. Próximo dragão por volta de {_tempo(dragao)}"
                  f"{' (já disponível)' if dragao <= t else ''}.")
    partes.append(f"Barão por volta de {_tempo(barao)}{' (já disponível)' if barao <= t else ''}. "
                  "Os tempos de objetivo são estimativas.")
    return " ".join(partes)


@ferramenta(
    "Mostra campeão, nível, KDA e itens de um jogador da partida de LoL atual (aliado ou inimigo).",
    {"campeao": {"type": "string", "description": "Nome do campeão, ex.: Yasuo"}},
    ["campeao"],
)
def jogador_lol(campeao):
    dados = _dados()
    if not dados:
        return "Você não está numa partida de League of Legends agora."
    alvo = campeao.lower().replace(" ", "").replace("'", "")
    for j in dados.get("allPlayers", []):
        if alvo in j.get("championName", "").lower().replace(" ", "").replace("'", ""):
            s = j.get("scores", {})
            itens = ", ".join(i.get("displayName", "") for i in j.get("items", [])) or "nenhum"
            lado = "aliado" if j.get("team") == (_eu(dados) or {}).get("team") else "inimigo"
            return (f"{j['championName']} ({lado}), nível {j.get('level')}, KDA {s.get('kills', 0)}/"
                    f"{s.get('deaths', 0)}/{s.get('assists', 0)}, farm {s.get('creepScore', 0)}. Itens: {itens}.")
    return f"Não tem nenhum {campeao} nesta partida."


# ---------- avisos automáticos ----------

def _vigiar():
    avisados = set()
    while True:
        dados = _dados()
        if not dados:
            avisados.clear()  # partida acabou: zera pros próximos jogos
            time.sleep(10)
            continue
        from . import coach

        if coach.ativo():  # o Coach LoL já avisa objetivos (com mais detalhe)
            time.sleep(5)
            continue
        t, dragao, barao, _, _ = _proximos_objetivos(dados)
        for nome, quando in (("dragão", dragao), ("Barão", barao)):
            chave = (nome, int(quando))
            if 0 < quando - t <= AVISAR_ANTES and chave not in avisados:
                avisados.add(chave)
                for funcao in ao_alertar:
                    try:
                        funcao(f"O {nome} nasce em uns {int(quando - t)} segundos.")
                    except Exception:
                        pass
        time.sleep(2)


def iniciar_vigia():
    """Liga os avisos de objetivo (desligue com JARVIS_ALERTAS_LOL=0 no .env)."""
    global _vigia
    if os.getenv("JARVIS_ALERTAS_LOL", "1") == "0" or _vigia:
        return
    _vigia = threading.Thread(target=_vigiar, daemon=True)
    _vigia.start()
