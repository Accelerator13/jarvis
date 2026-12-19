"""
"Jarvis, relatório": briefing estilo Stark Industries. O HUD mostra cartões holográficos (clima,
agenda, e-mails, trabalho, vagas, tecnologia, PC) e o Jarvis resume falando.
"""

import json
import xml.etree.ElementTree as ET

import requests

from . import eventos
from .registro import ferramenta

RSS_TECNOLOGIA = "https://g1.globo.com/rss/g1/tecnologia/"


def _tecnologia(quantidade=3):
    try:
        r = requests.get(RSS_TECNOLOGIA, timeout=6, headers={"User-Agent": "Mozilla/5.0 Jarvis"})
        titulos = [i.findtext("title", "").strip() for i in ET.fromstring(r.content).findall(".//item")]
        return [t for t in titulos if t][:quantidade]
    except Exception:
        return []


def _vagas(quantidade=3):
    from .carreira import ARQ_VAGAS

    try:
        dados = json.loads(ARQ_VAGAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    linhas = []
    for v in dados.get("vagas", [])[:quantidade]:
        nota = f" ({v['nota']}%)" if v.get("nota") is not None else ""
        linhas.append(f"{v.get('titulo', 'vaga')}{nota}")
    return linhas


def _tentar(funcao, *args):
    try:
        return funcao(*args)
    except Exception:
        return None


def montar_cartoes():
    from . import briefing, info, orcamentos

    cartoes = []
    clima = _tentar(info.clima)
    if clima and not clima.startswith("Não"):
        cartoes.append({"titulo": "Clima", "icone": "clima", "linhas": [clima]})
    try:
        from . import agenda

        if agenda._agenda():
            cartoes.append({"titulo": "Agenda de hoje", "icone": "agenda", "linhas": [agenda.ver_agenda("hoje")]})
    except Exception:
        pass
    lembretes = _tentar(briefing._lembretes_de_hoje) or []
    if lembretes:
        cartoes.append({"titulo": "Lembretes", "icone": "lembrete", "linhas": lembretes[:3]})
    try:
        from . import gmail

        emails = gmail.resumo_para_briefing()
        if emails:
            cartoes.append({"titulo": "E-mail", "icone": "email", "linhas": [emails]})
    except Exception:
        pass
    cobrar = _tentar(orcamentos.resumo_para_briefing)
    if cobrar:
        cartoes.append({"titulo": "Trabalho", "icone": "trabalho", "linhas": [cobrar]})
    vagas = _tentar(_vagas) or []
    if vagas:
        cartoes.append({"titulo": "Vagas salvas", "icone": "vagas", "linhas": vagas})
    tecnologia = _tentar(_tecnologia) or []
    if tecnologia:
        cartoes.append({"titulo": "Tecnologia", "icone": "noticia", "linhas": tecnologia})
    pc = _tentar(info.status_pc)
    if pc:
        cartoes.append({"titulo": "Sistemas", "icone": "pc", "linhas": [pc]})
    return cartoes


@ferramenta(
    "Relatório estilo Stark Industries: o HUD mostra cartões holográficos com clima, agenda, lembretes, "
    "e-mails, clientes para cobrar, vagas salvas, notícias de tecnologia e o estado do PC. "
    "Use para 'Jarvis, relatório', 'me dá um relatório', 'briefing', 'status geral'.",
)
def relatorio_stark():
    cartoes = montar_cartoes()
    eventos.emitir("relatorio", cartoes=cartoes)
    if not cartoes:
        return "Relatório: não consegui reunir nada agora (sem internet?)."
    return falado(cartoes)


def _curto(texto, limite=140):
    texto = " ".join(str(texto).split())
    if len(texto) <= limite:
        return texto.rstrip(".")
    corte = texto[:limite].rsplit(" ", 1)[0]
    return corte.rstrip(".,;:")


def falado(cartoes):
    """O que o Jarvis fala (curto: os detalhes ficam nos cartões da tela)."""
    frases = ["Relatório, senhor."]
    for c in cartoes:
        if c["titulo"] == "Tecnologia":
            frases.append(f"Em tecnologia: {_curto(c['linhas'][0], 110)}.")
        elif c["titulo"] == "Vagas salvas":
            frases.append(f"Você tem {len(c['linhas'])} vagas salvas, a melhor é {_curto(c['linhas'][0], 80)}.")
        elif c["titulo"] == "Lembretes":
            frases.append(f"Lembretes de hoje: {_curto('; '.join(c['linhas']), 120)}.")
        else:
            frases.append(f"{c['titulo']}: {_curto(c['linhas'][0])}.")
    frases.append("Os detalhes estão na tela.")
    return " ".join(frases)
