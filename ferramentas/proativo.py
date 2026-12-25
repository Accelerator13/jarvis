"""
Jarvis proativo: ele puxa assunto sozinho, como o J.A.R.V.I.S. do filme.

- Jogo: "Senhor, 3 horas de LoL. Que tal esticar as pernas?" (e de novo a cada hora a mais).
- Madrugada: uma vez por noite, se o senhor ainda estiver no PC depois das 2h.
- CI: se o último commit de um projeto quebrar o CI no GitHub, ele avisa (e avisa quando voltar a passar).
- Agenda: 10 minutos antes de um compromisso do Google Agenda.

Com o modo foco ligado, só a agenda fala. "Para de puxar assunto" desliga; "pode puxar assunto" liga.
No .env: JARVIS_PROATIVO=0 desliga de vez; JARVIS_PROATIVO_JOGO_MIN=180, JARVIS_PROATIVO_MADRUGADA=02:00,
JARVIS_PROATIVO_AGENDA_MIN=10 e JARVIS_PROATIVO_CI_MIN=10 (de quantos em quantos minutos olha o GitHub).
"""

import logging
import os
import threading
import time
from datetime import datetime, timedelta

from .registro import ferramenta

ao_avisar = []  # funções chamadas com (texto, importante); o modo voz fala e manda pro celular
_estado = {"ligado": None}


def _int(nome, padrao):
    try:
        return int(os.getenv(nome, str(padrao)))
    except ValueError:
        return padrao


def ligado():
    if _estado["ligado"] is None:
        return os.getenv("JARVIS_PROATIVO", "1").strip().lower() not in ("0", "false", "nao", "não")
    return _estado["ligado"]


def _horas(minutos):
    h, m = divmod(int(minutos), 60)
    if not m:
        return f"{h} hora{'s' if h > 1 else ''}"
    return f"{h}h{m:02d}" if h else f"{m} minutos"


class Proativo:
    """Decide o que falar. Sem relógio nem rede aqui dentro: tudo chega pelo `passo` (fácil de testar)."""

    def __init__(self):
        self.jogo_inicio = None      # quando a sessão de jogo começou
        self.jogo_visto = None       # última vez que viu um jogo aberto
        self.jogo_avisos = 0         # quantos avisos de jogo nesta sessão
        self.noite_avisada = None    # data da noite já avisada
        self.ci = {}                 # projeto -> (commit, situação) já conhecida
        self.agenda_avisada = set()

    # --- jogo ---
    def _jogo(self, agora, jogo):
        if jogo:
            if self.jogo_inicio is None or (self.jogo_visto and (agora - self.jogo_visto).total_seconds() > 600):
                self.jogo_inicio, self.jogo_avisos = agora, 0  # fechou por mais de 10 min: sessão nova
            self.jogo_visto = agora
            minutos = (agora - self.jogo_inicio).total_seconds() / 60
            limite = _int("JARVIS_PROATIVO_JOGO_MIN", 180) + 60 * self.jogo_avisos
            if minutos >= limite:
                self.jogo_avisos += 1
                nome = jogo if isinstance(jogo, str) else "jogo"
                return (f"Senhor, já são {_horas(limite)} de {nome}. Que tal esticar as pernas e beber uma água? "
                        "Eu seguro o forte.")
        return None

    # --- madrugada ---
    def _madrugada(self, agora, ativo):
        try:
            h, m = (int(x) for x in os.getenv("JARVIS_PROATIVO_MADRUGADA", "02:00").split(":"))
        except ValueError:
            h, m = 2, 0
        inicio = agora.replace(hour=h, minute=m, second=0, microsecond=0)
        if not (inicio <= agora < agora.replace(hour=5, minute=0, second=0, microsecond=0)) or not ativo:
            return None
        noite = agora.date()
        if self.noite_avisada == noite:
            return None
        self.noite_avisada = noite
        return (f"São {agora.strftime('%H:%M').replace(':', 'h')}, senhor. Até o Homem de Ferro dormia de vez em "
                "quando. Amanhã o senhor me agradece.")

    # --- CI ---
    def _ci(self, projetos):
        falas = []
        for p in projetos or []:
            if p.get("erro") or not p.get("ci") or p["ci"] == "rodando":
                continue
            chave = p.get("data") or p.get("commit")
            antes = self.ci.get(p["nome"])
            self.ci[p["nome"]] = (chave, p["ci"])
            if antes is None:  # primeira olhada: só aprende como está
                continue
            if p["ci"] == "falhou" and antes != (chave, "falhou"):
                falas.append(f"Senhor, o CI do {p['nome']} falhou no último commit: \"{p.get('commit', '')}\". "
                             "Quer que eu dê uma olhada?")
            elif p["ci"] == "ok" and antes[1] == "falhou":
                falas.append(f"Boa notícia: o CI do {p['nome']} voltou a passar.")
        return falas

    # --- agenda ---
    def _agenda(self, agora, eventos):
        minutos = _int("JARVIS_PROATIVO_AGENDA_MIN", 10)
        falas = []
        for ev in eventos or []:
            inicio, titulo, id_ = ev.get("inicio"), ev.get("titulo", "compromisso"), ev.get("id") or ev.get("titulo")
            if not inicio or id_ in self.agenda_avisada:
                continue
            falta = (inicio - agora).total_seconds() / 60
            if 0 < falta <= minutos + 1:
                self.agenda_avisada.add(id_)
                falas.append(f"Senhor, em {max(1, round(falta))} minutos: {titulo}.")
        return falas

    def passo(self, agora, jogo=None, ativo=False, foco=False, projetos=None, eventos=None):
        """Devolve [(texto, importante)]. jogo: nome do jogo aberto (ou None)."""
        falas = [(t, True) for t in self._agenda(agora, eventos)]
        sociais = [self._jogo(agora, jogo), self._madrugada(agora, ativo or bool(jogo))] + self._ci(projetos)
        if not foco:
            falas += [(t, False) for t in sociais if t]
        return falas


# ---------------------------------------------------------------- fontes reais (Windows, GitHub, Google)

def _jogo_aberto():
    try:
        import psutil

        from . import semana

        nomes = [p.info["name"] or "" for p in psutil.process_iter(["name"])]
        jogos = sorted(semana.jogos_abertos(nomes))
        return jogos[0] if jogos else None
    except Exception:
        return None


def segundos_ocioso():
    """Há quanto tempo ninguém mexe no mouse ou teclado (só no Windows; fora dele, None)."""
    try:
        import ctypes

        class Info(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = Info(ctypes.sizeof(Info), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000
    except Exception:
        return None


def _eventos_da_agenda(agora):
    try:
        from . import agenda

        if not agenda._agenda():
            return []
        lista = []
        fuso = agenda._fuso()
        inicio = agora.astimezone(fuso) if agora.tzinfo else agora.replace(tzinfo=fuso)
        for ev in agenda._listar(inicio, inicio + timedelta(minutes=30), maximo=10):
            quando = (ev.get("start") or {}).get("dateTime")
            if quando:  # eventos de dia inteiro não têm hora: não avisa
                lista.append({"id": ev.get("id"), "titulo": ev.get("summary", "compromisso"),
                              "inicio": datetime.fromisoformat(quando).astimezone(fuso).replace(tzinfo=None)})
        return lista
    except Exception:
        return []


def _avisar(texto, importante):
    logging.info("PROATIVO: %s", texto)
    for funcao in list(ao_avisar):
        try:
            funcao(texto, importante)
        except Exception:
            pass


def _laco(cerebro=None, intervalo=60):
    from . import foco, projetos_github

    p = Proativo()
    ultimo_ci = ultima_agenda = 0.0
    projetos = eventos = None
    while True:
        time.sleep(intervalo)
        if not ligado():
            continue
        agora = datetime.now()
        relogio = time.monotonic()
        try:
            if relogio - ultimo_ci >= 60 * _int("JARVIS_PROATIVO_CI_MIN", 10):
                ultimo_ci = relogio
                projetos = projetos_github.ler_todos()
            else:
                projetos = None
            if relogio - ultima_agenda >= 120:
                ultima_agenda = relogio
                eventos = _eventos_da_agenda(agora)
            ocioso = segundos_ocioso()
            ativo = ocioso is not None and ocioso < 300
            for texto, importante in p.passo(agora, jogo=_jogo_aberto(), ativo=ativo, foco=foco.ativo(),
                                             projetos=projetos, eventos=eventos):
                _avisar(texto, importante)
        except Exception as erro:
            logging.info("PROATIVO: falhou (%s)", erro)


def iniciar_vigia():
    t = threading.Thread(target=_laco, name="vigia-proativo", daemon=True)
    t.start()
    return t


@ferramenta(
    "Liga ou desliga o JARVIS PROATIVO: ele puxar assunto sozinho (horas de jogo, madrugada, CI do GitHub que "
    "falhou, compromisso da agenda chegando). Use para 'para de puxar assunto', 'fica quieto', 'pode puxar "
    "assunto', 'volta a me avisar das coisas'.",
    {"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    ["ligar"],
)
def jarvis_proativo(ligar):
    valor = ligar.strip().lower() in ("true", "sim", "1", "liga") if isinstance(ligar, str) else bool(ligar)
    _estado["ligado"] = valor
    if valor:
        return ("Pode deixar, senhor: aviso das horas de jogo, da madrugada, do CI dos projetos e da agenda.")
    return "Certo, fico quieto. Só falo quando o senhor chamar (lembretes e timers continuam)."
