"""
Timers holográficos: "timer de 10 minutos pra pizza" mostra uma contagem regressiva no HUD
(anel que esvazia) e, no fim, o Jarvis avisa por voz e no celular.
"""

import itertools
import threading
import time

from . import eventos
from .registro import ferramenta

ao_terminar = []  # funções chamadas com o texto do aviso (fala e celular)
_ativos = {}      # id -> {"nome", "fim", "timer"}
_ids = itertools.count(1)
_trava = threading.Lock()


def _publicar():
    eventos.emitir("timers", lista=[{"id": i, "nome": t["nome"], "fim": t["fim"], "total": t["total"]}
                                    for i, t in sorted(_ativos.items())])


def _acabou(numero):
    with _trava:
        timer = _ativos.pop(numero, None)
    if not timer:
        return
    _publicar()
    texto = f"Senhor, o timer {timer['nome']} terminou." if timer["nome"] != "timer" else "Senhor, o tempo acabou."
    for funcao in list(ao_terminar):
        try:
            funcao(texto)
        except Exception:
            pass


def _duracao(minutos, segundos):
    try:
        total = float(minutos or 0) * 60 + float(segundos or 0)
    except (TypeError, ValueError):
        return None
    return total if 1 <= total <= 24 * 3600 else None


@ferramenta(
    "Cria um timer com contagem regressiva holográfica no HUD; no fim o Jarvis avisa por voz e no "
    "celular. Use para 'timer de 10 minutos', 'me avisa em 30 segundos', 'cronômetro de 5 minutos pro miojo'.",
    {"minutos": {"type": "number", "description": "Minutos (pode ser 0 se usar segundos)"},
     "segundos": {"type": "number", "description": "Segundos a mais (opcional)"},
     "nome": {"type": "string", "description": "Para que é o timer, ex.: pizza (opcional)"}},
    ["minutos"],
)
def criar_timer(minutos, segundos=0, nome="timer"):
    total = _duracao(minutos, segundos)
    if total is None:
        return "Diga uma duração entre 1 segundo e 24 horas."
    nome = " ".join(str(nome or "timer").split())[:40] or "timer"
    numero = next(_ids)
    temporizador = threading.Timer(total, _acabou, args=(numero,))
    temporizador.daemon = True
    with _trava:
        _ativos[numero] = {"nome": nome, "fim": time.time() + total, "total": total, "timer": temporizador}
    temporizador.start()
    _publicar()
    m, s = divmod(int(total), 60)
    duracao = (f"{m} minuto{'s' if m != 1 else ''}" if m else "") + (" e " if m and s else "") + \
              (f"{s} segundo{'s' if s != 1 else ''}" if s else "")
    return f"Timer {nome if nome != 'timer' else ''} de {duracao} iniciado.".replace("  ", " ")


@ferramenta("Lista os timers ativos e quanto falta em cada. Use para 'quanto falta no timer?'.")
def listar_timers():
    agora = time.time()
    with _trava:
        itens = sorted(_ativos.items())
    if not itens:
        return "Nenhum timer ativo."
    partes = []
    for _, t in itens:
        m, s = divmod(max(0, int(t["fim"] - agora)), 60)
        partes.append(f"{t['nome']}: faltam {m}min{s:02d}s")
    return "; ".join(partes) + "."


@ferramenta(
    "Cancela um timer (pelo nome) ou todos. Use para 'cancela o timer', 'cancela o timer da pizza'.",
    {"nome": {"type": "string", "description": "Nome do timer, ou 'todos' (padrão: o mais recente)"}},
)
def cancelar_timer(nome=""):
    with _trava:
        if not _ativos:
            return "Nenhum timer ativo."
        alvo = str(nome or "").lower().strip()
        if alvo in ("todos", "tudo"):
            escolhidos = list(_ativos)
        elif alvo:
            escolhidos = [i for i, t in _ativos.items() if alvo in t["nome"].lower()][:1]
        else:
            escolhidos = [max(_ativos)]
        for i in escolhidos:
            _ativos.pop(i)["timer"].cancel()
    _publicar()
    if not escolhidos:
        return f"Não achei timer '{nome}'."
    return "Timers cancelados." if len(escolhidos) > 1 else "Timer cancelado."
