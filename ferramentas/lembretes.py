"""
Lembretes e timers.

- "me lembra em 20 minutos de tirar a pizza"        -> daqui a X minutos
- "me avisa às 18h30 de ligar pro João"             -> num horário (hoje, ou amanhã se já passou)
- "me lembra amanhã às 9h da reunião"                -> num dia e horário

Ficam salvos em lembretes.json: se você fechar o Jarvis, eles continuam lá.
Se algum venceu com o Jarvis fechado, ele avisa assim que abrir.
"""

import json
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from .registro import ferramenta

ARQUIVO = Path(__file__).resolve().parent.parent / "lembretes.json"
ao_disparar = []  # funções extras chamadas quando um lembrete dispara (o modo voz fala o lembrete)
_trava = threading.Lock()
_vigia = None


def _carregar():
    if not ARQUIVO.exists():
        return []
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []


def _salvar(lista):
    ARQUIVO.write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")


def _disparar(texto, atrasado=False):
    if atrasado:
        texto = f"{texto} (era para {atrasado}, mas o Jarvis estava fechado)"
    print(f"\n🔔 LEMBRETE: {texto}\n", flush=True)
    try:
        from plyer import notification

        notification.notify(title="Jarvis", message=texto[:250], timeout=10)
    except Exception:
        pass
    try:
        import winsound

        winsound.MessageBeep()
    except Exception:
        pass
    for funcao in ao_disparar:
        try:
            funcao(texto)
        except Exception:
            pass


def _vigiar():
    """Confere a cada 2 segundos se algum lembrete venceu."""
    primeira = True
    while True:
        agora = datetime.now()
        vencidos = []
        with _trava:
            lista = _carregar()
            restantes = []
            for item in lista:
                quando = datetime.fromisoformat(item["quando"])
                if quando <= agora:
                    atraso = (agora - quando).total_seconds() > 60
                    vencidos.append((item["texto"], quando.strftime("%d/%m %H:%M") if atraso else False))
                else:
                    restantes.append(item)
            if vencidos:
                _salvar(restantes)
        for texto, atrasado in vencidos:
            if primeira and atrasado:
                time.sleep(4)  # dá tempo do Jarvis terminar de iniciar antes de falar
            _disparar(texto, atrasado)
        primeira = False
        time.sleep(2)


def iniciar_vigia():
    global _vigia
    if _vigia is None:
        _vigia = threading.Thread(target=_vigiar, daemon=True)
        _vigia.start()


def _interpretar_horario(horario, dia=None):
    """'18:30', '18h', '18h30', '9' + dia ('hoje', 'amanhã', 'sexta', '25/12') -> datetime."""
    m = re.search(r"(\d{1,2})\s*(?:[:h]\s*(\d{2})?)?", horario or "")
    if not m:
        raise ValueError(f"não entendi o horário '{horario}'")
    hora, minuto = int(m.group(1)), int(m.group(2) or 0)
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        raise ValueError(f"horário inválido '{horario}'")

    hoje = datetime.now()
    data = hoje.date()
    d = (dia or "").strip().lower()
    dias_semana = ["segunda", "terca", "terça", "quarta", "quinta", "sexta", "sabado", "sábado", "domingo"]
    indices = [0, 1, 1, 2, 3, 4, 5, 5, 6]
    if d in ("amanha", "amanhã"):
        data = data + timedelta(days=1)
    elif d in ("depois de amanha", "depois de amanhã"):
        data = data + timedelta(days=2)
    elif any(d.startswith(s) for s in dias_semana):
        alvo = indices[next(i for i, s in enumerate(dias_semana) if d.startswith(s))]
        data = data + timedelta(days=(alvo - hoje.weekday()) % 7 or 7)
    elif re.match(r"\d{1,2}/\d{1,2}", d):
        dd, mm = map(int, d.split("/")[:2])
        data = data.replace(month=mm, day=dd)
        if data < hoje.date():
            data = data.replace(year=data.year + 1)

    quando = datetime.combine(data, datetime.min.time()).replace(hour=hora, minute=minuto)
    if quando <= hoje and not d:  # "às 8h" e já passou das 8h -> amanhã
        quando += timedelta(days=1)
    if quando <= hoje:
        raise ValueError("esse horário já passou")
    return quando


@ferramenta(
    "Cria um lembrete. Use 'minutos' para 'daqui a X minutos' OU 'horario' (formato HH:MM, 24h) "
    "para um horário, com 'dia' opcional (hoje, amanhã, um dia da semana ou DD/MM).",
    {
        "texto": {"type": "string", "description": "O que lembrar"},
        "minutos": {"type": "number", "description": "Daqui a quantos minutos (opcional)"},
        "horario": {"type": "string", "description": "Horário no formato HH:MM, ex.: 18:30 (opcional)"},
        "dia": {"type": "string", "description": "hoje, amanhã, sexta, 25/12... (opcional)"},
    },
    ["texto"],
)
def criar_lembrete(texto, minutos=None, horario=None, dia=None):
    if horario:
        quando = _interpretar_horario(str(horario), dia)
    elif minutos is not None:
        quando = datetime.now() + timedelta(minutes=float(minutos))
    else:
        return "Preciso de 'minutos' ou de um 'horario' para criar o lembrete."
    with _trava:
        lista = _carregar()
        lista.append({"texto": texto, "quando": quando.isoformat(timespec="seconds")})
        lista.sort(key=lambda x: x["quando"])
        _salvar(lista)
    iniciar_vigia()
    if quando.date() == datetime.now().date():
        return f"Lembrete criado para hoje às {quando:%H:%M}: {texto}."
    return f"Lembrete criado para {quando:%d/%m} às {quando:%H:%M}: {texto}."


@ferramenta("Lista os lembretes que ainda vão disparar, com o número de cada um.")
def listar_lembretes():
    lista = _carregar()
    if not lista:
        return "Nenhum lembrete pendente."
    return " | ".join(
        f"#{i} {datetime.fromisoformat(x['quando']):%d/%m %H:%M} - {x['texto']}"
        for i, x in enumerate(lista, start=1))


@ferramenta(
    "Cancela um lembrete pelo número (veja com listar_lembretes).",
    {"numero": {"type": "integer", "description": "Número do lembrete"}},
    ["numero"],
)
def cancelar_lembrete(numero):
    with _trava:
        lista = _carregar()
        i = int(numero) - 1
        if not 0 <= i < len(lista):
            return f"Não existe o lembrete número {numero}."
        removido = lista.pop(i)
        _salvar(lista)
    return f"Lembrete cancelado: {removido['texto']}."
