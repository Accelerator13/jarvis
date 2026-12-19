"""
"Bom dia, Jarvis": o resumo do dia.

Junta numa resposta só: data, clima, compromissos de hoje (Google Agenda), lembretes
de hoje e as principais notícias. Na primeira vez que o Jarvis abre de manhã, ele fala
esse resumo sozinho (desligue com JARVIS_BOM_DIA=0 no .env).
"""

import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import requests

from .registro import ferramenta

ARQUIVO_ESTADO = Path(__file__).resolve().parent.parent / "estado.json"
RSS_NOTICIAS = "https://g1.globo.com/rss/g1/"


# Manchetes de crime e tragédia local não servem para começar o dia (dá para ligar de volta com
# JARVIS_NOTICIAS_POLICIAIS=1)
POLICIAIS = re.compile(r"\b(morre|morrem|morreu|morte|mortes|morto|morta|mortos|assassin\w*|homic[ií]dio\w*|"
                       r"tiros?|baleado\w*|esfaque\w*|crime|preso|presa|presos|pris[aã]o|acidente\w*|"
                       r"corpo|cad[aá]ver|estupr\w*|tr[aá]fico|feminic[ií]dio|atropel\w*|afogad\w*)\b", re.I)


def _irrelevante(titulo):
    """Manchetes que não servem para um resumo falado (loteria, crime e tragédia local)."""
    t = titulo.lower()
    if any(p in t for p in ("loteria", "mega-sena", "quina", "lotofácil", "lotomania",
                            "dupla sena", "timemania", "dia de sorte", "+milionária")):
        return True
    return os.getenv("JARVIS_NOTICIAS_POLICIAIS", "0") != "1" and bool(POLICIAIS.search(titulo))


def _noticias(quantidade=4):
    """Manchetes do g1 (RSS público). Se falhar, tenta o DuckDuckGo Notícias."""
    try:
        r = requests.get(RSS_NOTICIAS, timeout=8, headers={"User-Agent": "Mozilla/5.0 Jarvis"})
        itens = ET.fromstring(r.content).findall(".//item")
        titulos = [i.findtext("title", "").strip() for i in itens]
        titulos = [t for t in titulos if t and not _irrelevante(t)][:quantidade]  # o feed tem ~50: sobra
        if titulos:
            return titulos
    except Exception:
        pass
    try:
        from ddgs import DDGS

        return [n["title"] for n in DDGS().news("Brasil", region="br-pt", timelimit="d",
                                                 max_results=quantidade + 3)
                if not _irrelevante(n["title"])][:quantidade]
    except Exception:
        return []


def _lembretes_de_hoje():
    from . import lembretes

    hoje = date.today()
    saida = []
    for item in lembretes._carregar():
        quando = datetime.fromisoformat(item["quando"])
        if quando.date() == hoje:
            saida.append(f"{quando:%H:%M} {item['texto']}")
    return saida


@ferramenta(
    "Resumo do dia: data, clima, compromissos de hoje, lembretes e principais notícias. "
    "Use quando o usuário disser 'bom dia', 'boa tarde', 'boa noite, me atualiza', 'resumo do dia', "
    "'como vai ser meu dia' ou parecido. Para só o clima ('vai chover?'), use clima.",
)
def resumo_do_dia():
    from . import agenda, info

    partes = [f"Agora: {info.hora_e_data()}"]
    try:
        partes.append(f"Clima: {info.clima()}")
    except Exception:
        partes.append("Clima: indisponível agora.")
    try:
        if agenda._agenda():
            partes.append(f"Agenda: {agenda.ver_agenda('hoje')}")
    except Exception:
        pass
    lembretes_hoje = _lembretes_de_hoje()
    if lembretes_hoje:
        partes.append("Lembretes de hoje: " + "; ".join(lembretes_hoje))
    try:
        from . import gmail

        emails = gmail.resumo_para_briefing()
        if emails:
            partes.append(f"E-mail: {emails}")
    except Exception:
        pass
    try:
        from . import orcamentos

        cobrar = orcamentos.resumo_para_briefing()
        if cobrar:
            partes.append(f"Trabalho: {cobrar}")
    except Exception:
        pass
    noticias = _noticias()
    if noticias:
        partes.append("Manchetes: " + " | ".join(noticias))
    hora = datetime.now().hour
    saudacao = "Bom dia" if 5 <= hora < 12 else "Boa tarde" if 12 <= hora < 18 else "Boa noite"
    partes.append(f"(Fale esse resumo de forma natural, em até seis frases curtas, começando com "
                  f"'{saudacao}' (é a saudação certa para agora, {hora}h). "
                  "Das manchetes, cite só as duas mais relevantes.)")
    return "\n".join(partes)


# ---------- controle do "bom dia" automático ----------

def _ler_estado():
    try:
        return json.loads(ARQUIVO_ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def deve_dar_bom_dia():
    """True na primeira vez que o Jarvis abre no dia, entre 5h e 12h."""
    agora = datetime.now()
    return 5 <= agora.hour < 12 and _ler_estado().get("ultimo_bom_dia") != agora.date().isoformat()


def marcar_bom_dia():
    estado = _ler_estado()
    estado["ultimo_bom_dia"] = datetime.now().date().isoformat()
    ARQUIVO_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
