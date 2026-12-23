"""
Resumo da semana: domingo à noite (a partir das 20h, na primeira vez que o Jarvis estiver
aberto), ele resume a sua semana por voz e manda no celular:

- quanto tempo você jogou (e o quê), quantos minutos de foco, quantas vezes falou com ele
- vendas da semana (sistema de orçamentos) e gastos (planilha financeira), se houver
- a agenda da semana que vem

A qualquer hora: "Jarvis, como foi a minha semana?".
As contagens ficam em estatisticas.json (só no seu PC). No .env:
    JARVIS_JOGOS=valorant,league of legends,cs2   (processos contados como jogo)
    JARVIS_RESUMO_SEMANA=0                         (desliga o resumo automático de domingo)
"""

import json
import os
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_ESTATISTICAS = PASTA / "estatisticas.json"
ARQ_ESTADO = PASTA / "estado.json"
JOGOS_PADRAO = {
    "valorant-win64-shipping": "Valorant", "league of legends": "League of Legends", "cs2": "Counter-Strike 2",
    "fortniteclient-win64-shipping": "Fortnite", "minecraft": "Minecraft", "javaw": "Minecraft",
    "gta5": "GTA V", "rocketleague": "Rocket League", "eldenring": "Elden Ring", "r5apex": "Apex Legends",
    "overwatch": "Overwatch", "dota2": "Dota 2",
}
ao_resumo = []  # funções chamadas com o texto do resumo de domingo
_trava = threading.Lock()


def _ler(arquivo):
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def registrar(tipo, quantidade=1, nome=None, dia=None):
    """Soma numa estatística do dia. Com nome, conta por nome: 'jogo' (minutos por jogo),
    'ferramenta' (usos por ferramenta), 'hora' (pedidos por hora do dia). Sem nome: 'foco', 'comandos'."""
    dia = (dia or date.today()).isoformat()
    with _trava:
        dados = _ler(ARQ_ESTATISTICAS)
        hoje = dados.setdefault(dia, {})
        if nome is not None:
            contagem = hoje.setdefault(tipo, {})
            contagem[str(nome)] = contagem.get(str(nome), 0) + quantidade
        else:
            hoje[tipo] = hoje.get(tipo, 0) + quantidade
        limite = (date.today() - timedelta(days=60)).isoformat()  # guarda só os últimos 60 dias
        dados = {k: v for k, v in dados.items() if k >= limite}
        ARQ_ESTATISTICAS.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def historico(dias=30, hoje=None):
    """Os últimos N dias (do mais antigo ao de hoje), para o painel web: pedidos, ferramentas, horas, foco."""
    hoje = hoje or date.today()
    dados = _ler(ARQ_ESTATISTICAS)
    saida = []
    for i in range(dias - 1, -1, -1):
        dia = (hoje - timedelta(days=i)).isoformat()
        d = dados.get(dia, {})
        saida.append({
            "dia": dia,
            "pedidos": int(d.get("comandos", 0)),
            "foco": int(d.get("foco", 0)),
            "ferramentas": {k: int(v) for k, v in (d.get("ferramenta") or {}).items()},
            "horas": {k: int(v) for k, v in (d.get("hora") or {}).items()},
            "jogos": {k: int(v) for k, v in (d.get("jogo") or {}).items()},
        })
    return saida


def _jogos_configurados():
    extra = os.getenv("JARVIS_JOGOS", "")
    jogos = dict(JOGOS_PADRAO)
    for nome in extra.split(","):
        if nome.strip():
            jogos[nome.strip().lower()] = nome.strip().title()
    return jogos


def jogos_abertos(nomes_processos):
    jogos = _jogos_configurados()
    achados = set()
    for processo in nomes_processos:
        p = processo.lower().removesuffix(".exe")
        if p in jogos:
            achados.add(jogos[p])
    return achados


def _contar_jogo():
    import psutil

    while True:
        time.sleep(60)
        try:
            nomes = [p.info["name"] or "" for p in psutil.process_iter(["name"])]
            for jogo in jogos_abertos(nomes):
                registrar("jogo", 1, jogo)
        except Exception:
            pass


def _horas(minutos):
    h, m = divmod(int(minutos), 60)
    return f"{h}h{m:02d}" if h else f"{m} min"


def numeros_da_semana(hoje=None):
    hoje = hoje or date.today()
    dados = _ler(ARQ_ESTATISTICAS)
    jogos, foco, comandos = defaultdict(int), 0, 0
    for i in range(7):
        dia = dados.get((hoje - timedelta(days=i)).isoformat(), {})
        for nome, minutos in (dia.get("jogo") or {}).items():
            jogos[nome] += minutos
        foco += dia.get("foco", 0)
        comandos += dia.get("comandos", 0)
    return dict(jogos), foco, comandos


@ferramenta(
    "Resumo da semana do usuário (últimos 7 dias): tempo de jogo por jogo, minutos de foco, vezes que "
    "falou com o Jarvis, vendas, gastos e a agenda da próxima semana. Use para 'como foi minha semana?', "
    "'quanto eu joguei essa semana?'.",
)
def resumo_da_semana():
    from . import agenda, orcamentos

    jogos, foco, comandos = numeros_da_semana()
    partes = []
    if jogos:
        total = sum(jogos.values())
        detalhe = ", ".join(f"{n} {_horas(m)}" for n, m in sorted(jogos.items(), key=lambda x: -x[1]))
        partes.append(f"Jogos: {_horas(total)} no total ({detalhe}).")
    else:
        partes.append("Jogos: nenhum registrado.")
    partes.append(f"Foco: {_horas(foco)}." if foco else "Foco: nenhum modo foco completo.")
    if comandos:
        partes.append(f"Você falou comigo {comandos} vezes.")
    try:
        vendas = orcamentos.resumo_vendas("semana")
        if not vendas.startswith(("Não achei", "Nenhum")):
            partes.append("Vendas: " + vendas.split(" (Dados")[0])
    except Exception:
        pass
    try:
        gastos = _gastos_da_semana()
        if gastos:
            partes.append(gastos)
    except Exception:
        pass
    try:
        prox = agenda.ver_agenda("semana")
        if prox and "não está conectad" not in prox.lower():
            partes.append("Agenda: " + prox)
    except Exception:
        pass
    return " ".join(partes) + " (Fale isso em tom de resumo de domingo, em até 7 frases.)"


def _gastos_da_semana():
    from . import financas

    lista, arquivo = financas.lancamentos()
    if not arquivo:
        return None
    inicio = (date.today() - timedelta(days=6)).isoformat()
    total = sum(l["valor"] for l in lista if l["tipo"] == "D" and l["data"] >= inicio)
    return f"Gastos dos últimos 7 dias: {financas._moeda(total)}." if total else None


def hora_do_resumo(agora=None):
    """Domingo a partir das 20h (ou madrugada de segunda até 4h), uma vez por semana."""
    if os.getenv("JARVIS_RESUMO_SEMANA", "1") == "0":
        return False
    agora = agora or datetime.now()
    domingo_noite = agora.weekday() == 6 and agora.hour >= 20
    madrugada = agora.weekday() == 0 and agora.hour < 4
    if not (domingo_noite or madrugada):
        return False
    semana = (agora - timedelta(hours=4)).strftime("%G-W%V")
    return _ler(ARQ_ESTADO).get("resumo_semana") != semana


def marcar_resumo(agora=None):
    agora = agora or datetime.now()
    estado = _ler(ARQ_ESTADO)
    estado["resumo_semana"] = (agora - timedelta(hours=4)).strftime("%G-W%V")
    ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")


def _vigiar_domingo(perguntar):
    while True:
        try:
            if hora_do_resumo():
                marcar_resumo()
                texto = perguntar("Jarvis, é domingo à noite: me dá o resumo da minha semana.")
                for funcao in list(ao_resumo):
                    funcao(texto)
        except Exception:
            pass
        time.sleep(300)


def iniciar(perguntar):
    """Começa a contar o tempo de jogo e a esperar o domingo. perguntar: função do cérebro."""
    threading.Thread(target=_contar_jogo, daemon=True).start()
    threading.Thread(target=_vigiar_domingo, args=(perguntar,), daemon=True).start()
