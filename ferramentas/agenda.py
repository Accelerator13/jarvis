"""
Agenda: lê e cria eventos no seu Google Agenda.

- "o que eu tenho amanhã?"  /  "como tá minha semana?"  /  "qual meu próximo compromisso?"
- "marca dentista sexta às 14h"  (pede confirmação antes de criar)

Pra conectar (uma vez só): veja "Conectar Agenda.bat" e o guia em docs/GUIA.md.
O acesso pedido ao Google é só de EVENTOS da agenda (calendar.events): nada de e-mail,
contatos ou arquivos. O Jarvis não apaga eventos.

Arquivos (ficam só no seu PC, fora do Git):
  google_credentials.json  -> o "app" que você cria no Google Cloud (passo a passo no guia)
  google_token.json        -> a autorização, criada ao conectar
"""

import re
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
CREDENCIAIS = PASTA / "google_credentials.json"
TOKEN = PASTA / "google_token.json"
ESCOPOS = ["https://www.googleapis.com/auth/calendar.events"]

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
DIAS_SEM_ACENTO = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]

_servico = None

NAO_CONECTADA = ("A agenda ainda não está conectada. Dê duplo clique em 'Conectar Agenda.bat', "
                 "na pasta do Jarvis, e siga os passos.")


# ---------- conexão com o Google ----------

def conectar(abrir_navegador=True):
    """Faz a autorização (abre o navegador na primeira vez) e devolve o serviço do Google Agenda."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    cred = None
    if TOKEN.exists():
        cred = Credentials.from_authorized_user_file(str(TOKEN), ESCOPOS)
    if cred and cred.expired and cred.refresh_token:
        try:
            cred.refresh(Request())
        except Exception:
            cred = None
    if not cred or not cred.valid:
        if not abrir_navegador or not CREDENCIAIS.exists():
            return None
        from google_auth_oauthlib.flow import InstalledAppFlow

        fluxo = InstalledAppFlow.from_client_secrets_file(str(CREDENCIAIS), ESCOPOS)
        cred = fluxo.run_local_server(
            port=0, open_browser=True,
            authorization_prompt_message="Abrindo o navegador pra você autorizar o Jarvis...",
            success_message="Pronto! O Jarvis já pode ver e criar eventos na sua agenda. Pode fechar esta aba.",
        )
    TOKEN.write_text(cred.to_json(), encoding="utf-8")
    return build("calendar", "v3", credentials=cred, cache_discovery=False)


def _agenda():
    global _servico
    if _servico is None:
        _servico = conectar(abrir_navegador=False)
    return _servico


# ---------- datas ----------

def _fuso():
    return datetime.now().astimezone().tzinfo


def interpretar_dia(texto):
    """'hoje', 'amanhã', 'sexta', '25/12', '2026-12-25' -> date. Dias da semana = o próximo."""
    t = (texto or "hoje").strip().lower()
    hoje = date.today()
    if t in ("hoje", ""):
        return hoje
    if t in ("amanha", "amanhã"):
        return hoje + timedelta(days=1)
    if t in ("depois de amanha", "depois de amanhã"):
        return hoje + timedelta(days=2)
    for i, (com, sem) in enumerate(zip(DIAS, DIAS_SEM_ACENTO)):
        if t.startswith(com) or t.startswith(sem):
            return hoje + timedelta(days=(i - hoje.weekday()) % 7)
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", t)
    if m:
        ano = int(m.group(3)) if m.group(3) else hoje.year
        ano = ano + 2000 if ano < 100 else ano
        d = date(ano, int(m.group(2)), int(m.group(1)))
        if not m.group(3) and d < hoje:
            d = d.replace(year=d.year + 1)
        return d
    raise ValueError(f"não entendi o dia '{texto}'")


def interpretar_horario(texto):
    m = re.search(r"(\d{1,2})\s*(?:[:h]\s*(\d{2})?)?", texto or "")
    if not m:
        raise ValueError(f"não entendi o horário '{texto}'")
    hora, minuto = int(m.group(1)), int(m.group(2) or 0)
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        raise ValueError(f"horário inválido '{texto}'")
    return time(hora, minuto)


def _nome_dia(d):
    hoje = date.today()
    if d == hoje:
        return "hoje"
    if d == hoje + timedelta(days=1):
        return "amanhã"
    return f"{DIAS[d.weekday()]}, {d:%d/%m}"


def _descrever(evento):
    inicio, fim = evento["start"], evento["end"]
    titulo = evento.get("summary") or "(sem título)"
    local = f" em {evento['location']}" if evento.get("location") else ""
    if "date" in inicio:  # dia inteiro
        return f"{titulo} (dia inteiro){local}"
    a = datetime.fromisoformat(inicio["dateTime"]).astimezone(_fuso())
    b = datetime.fromisoformat(fim["dateTime"]).astimezone(_fuso())
    return f"{a:%H:%M} às {b:%H:%M}: {titulo}{local}"


def _listar(inicio, fim, maximo=30):
    resposta = _agenda().events().list(
        calendarId="primary", timeMin=inicio.isoformat(), timeMax=fim.isoformat(),
        singleEvents=True, orderBy="startTime", maxResults=maximo,
    ).execute()
    return resposta.get("items", [])


def _dia_do_evento(evento):
    inicio = evento["start"]
    if "date" in inicio:
        return date.fromisoformat(inicio["date"])
    return datetime.fromisoformat(inicio["dateTime"]).astimezone(_fuso()).date()


# ---------- ferramentas ----------

@ferramenta(
    "Lê os compromissos do Google Agenda do usuário num dia (hoje, amanhã, sexta, 25/12...) "
    "ou na semana (dia='semana').",
    {"dia": {"type": "string", "description": "hoje, amanhã, um dia da semana, DD/MM ou 'semana'. Padrão: hoje"}},
)
def ver_agenda(dia="hoje"):
    if not _agenda():
        return NAO_CONECTADA
    fuso = _fuso()
    if (dia or "").strip().lower() in ("semana", "esta semana", "a semana", "proximos 7 dias"):
        comeco = datetime.combine(date.today(), time.min, fuso)
        eventos = _listar(comeco, comeco + timedelta(days=7), 50)
        if not eventos:
            return "Nada na agenda nos próximos 7 dias."
        por_dia = {}
        for e in eventos:
            por_dia.setdefault(_dia_do_evento(e), []).append(_descrever(e))
        return " | ".join(f"{_nome_dia(d).capitalize()}: " + "; ".join(itens) for d, itens in por_dia.items())
    try:
        d = interpretar_dia(dia)
    except ValueError as erro:
        return str(erro)
    comeco = datetime.combine(d, time.min, fuso)
    eventos = _listar(comeco, comeco + timedelta(days=1))
    if not eventos:
        return f"Nada na agenda para {_nome_dia(d)}."
    return f"{_nome_dia(d).capitalize()}: " + "; ".join(_descrever(e) for e in eventos) + "."


@ferramenta("Diz qual é o próximo compromisso do Google Agenda do usuário.")
def proximo_compromisso():
    if not _agenda():
        return NAO_CONECTADA
    agora = datetime.now(_fuso())
    eventos = _listar(agora, agora + timedelta(days=60), 5)
    eventos = [e for e in eventos if "dateTime" in e["start"]] or eventos
    if not eventos:
        return "Nenhum compromisso nos próximos 60 dias."
    e = eventos[0]
    return f"{_nome_dia(_dia_do_evento(e)).capitalize()}, {_descrever(e)}."


def _montar_evento(titulo, dia, horario, duracao_minutos=60, local=None):
    d = interpretar_dia(dia)
    inicio = datetime.combine(d, interpretar_horario(horario), _fuso())
    if inicio < datetime.now(_fuso()) - timedelta(minutes=5):
        raise ValueError("esse horário já passou")
    duracao = max(5, min(24 * 60, int(float(duracao_minutos or 60))))
    fim = inicio + timedelta(minutes=duracao)
    evento = {"summary": titulo.strip(), "start": {"dateTime": inicio.isoformat()},
              "end": {"dateTime": fim.isoformat()}}
    if local:
        evento["location"] = local
    return evento, inicio, fim


def _prever_evento(titulo, dia, horario, duracao_minutos=60, local=None):
    if not _agenda():
        return False, NAO_CONECTADA
    try:
        _, inicio, fim = _montar_evento(titulo, dia, horario, duracao_minutos, local)
    except ValueError as erro:
        return False, f"Não criei o evento: {erro}."
    onde = f", em {local}" if local else ""
    return True, (f"Vou criar '{titulo}' na sua agenda: {_nome_dia(inicio.date())}, "
                  f"das {inicio:%H:%M} às {fim:%H:%M}{onde}.")


@ferramenta(
    "Cria um compromisso no Google Agenda do usuário. Pede confirmação antes de criar.",
    {
        "titulo": {"type": "string", "description": "Nome do compromisso, ex.: 'Dentista'"},
        "dia": {"type": "string", "description": "hoje, amanhã, um dia da semana ou DD/MM"},
        "horario": {"type": "string", "description": "Horário de início, formato HH:MM (24h)"},
        "duracao_minutos": {"type": "number", "description": "Duração em minutos. Padrão: 60"},
        "local": {"type": "string", "description": "Local (opcional)"},
    },
    ["titulo", "dia", "horario"],
    perigosa=True,
    prever=_prever_evento,
)
def criar_evento(titulo, dia, horario, duracao_minutos=60, local=None):
    evento, inicio, _ = _montar_evento(titulo, dia, horario, duracao_minutos, local)
    _agenda().events().insert(calendarId="primary", body=evento).execute()
    return f"'{titulo}' marcado para {_nome_dia(inicio.date())} às {inicio:%H:%M}."
