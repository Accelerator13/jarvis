"""
"Jarvis, mostra o globo": a Terra em 3D no HUD (pontos de luz, estilo holograma), girando até a
sua cidade, com o clima e a hora de cada cidade marcada.

As cidades do mundo vêm do .env (JARVIS_GLOBO_CIDADES=Nova York,Londres,Tóquio) ou do pedido
("mostra o globo com Lisboa e Dubai"). O clima é do Open-Meteo (grátis, sem chave), num pedido só.
Quem desenha é o HUD (hud/web/cenas.js).
"""

import os
import re
from datetime import datetime, timedelta, timezone

import requests

from . import eventos
from .registro import ferramenta

_lugares = {}  # cache do geocoding: nome -> lugar


def _lugar(nome):
    chave = nome.strip().lower()
    if chave in _lugares:
        return _lugares[chave]
    lugar = None
    for nome_busca in dict.fromkeys([nome, re.split(r"\s*[-,/]\s*", nome)[0]]):
        for extra in ({"countryCode": "BR"}, {}):
            geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                               params={"name": nome_busca, "count": 1, "language": "pt", **extra},
                               timeout=8).json()
            if geo.get("results"):
                lugar = geo["results"][0]
                break
        if lugar:
            break
    _lugares[chave] = lugar
    return lugar


def _hora_local(offset_segundos, agora=None):
    agora = agora or datetime.now(timezone.utc)
    return (agora + timedelta(seconds=offset_segundos or 0)).strftime("%H:%M")


def cidades_do_globo(extras=""):
    from .info import cidade_padrao

    mundo = extras or os.getenv("JARVIS_GLOBO_CIDADES", "Nova York,Londres,Tóquio")
    nomes = [cidade_padrao()] + [c.strip() for c in re.split(r",|\be\b", mundo) if c.strip()]
    return list(dict.fromkeys(nomes))[:8]


def montar(nomes, agora=None):
    from .info import CODIGOS_CLIMA

    lugares = []
    for n, nome in enumerate(nomes):
        try:
            lugar = _lugar(nome)
        except Exception:
            lugar = None
        if lugar:
            lugares.append((n == 0, lugar))
    if not lugares:
        return []
    try:
        dados = requests.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": ",".join(str(l["latitude"]) for _, l in lugares),
            "longitude": ",".join(str(l["longitude"]) for _, l in lugares),
            "current": "temperature_2m,weather_code", "timezone": "auto", "forecast_days": 1,
        }, timeout=10).json()
        dados = dados if isinstance(dados, list) else [dados]
    except Exception:
        dados = [{}] * len(lugares)
    cidades = []
    for (casa, lugar), clima in zip(lugares, dados):
        atual = (clima or {}).get("current") or {}
        temp = atual.get("temperature_2m")
        cidades.append({
            "nome": lugar["name"], "pais": lugar.get("country_code", ""),
            "lat": round(lugar["latitude"], 3), "lon": round(lugar["longitude"], 3),
            "temp": None if temp is None else round(temp),
            "condicao": CODIGOS_CLIMA.get(atual.get("weather_code"), ""),
            "hora": _hora_local((clima or {}).get("utc_offset_seconds"), agora) if clima else "",
            "casa": casa,
        })
    return cidades


def falado(cidades):
    if not cidades:
        return "Não consegui montar o globo agora (sem internet?)."
    partes = []
    for c in cidades:
        temp = f", {c['temp']} graus" if c["temp"] is not None else ""
        hora = f" são {c['hora'].replace(':', 'h')}" if c["hora"] else ""
        partes.append(f"em {c['nome']}{hora}{temp}")
    frase = "; ".join(partes)
    return "Globo na tela, senhor. " + frase[0].upper() + frase[1:] + "."


@ferramenta(
    "Mostra o GLOBO holográfico da Terra em 3D no HUD, girando até a cidade do usuário, com o clima e a hora "
    "de outras cidades do mundo. Use para 'mostra o globo', 'mostra a Terra', 'globo holográfico', "
    "'que horas são em Tóquio no globo', 'mostra o mundo'.",
    {"cidades": {"type": "string", "description": "Cidades extras separadas por vírgula (opcional)"}},
)
def mostrar_globo(cidades=""):
    lista = montar(cidades_do_globo(cidades))
    eventos.emitir("globo", cidades=lista)
    return falado(lista)
