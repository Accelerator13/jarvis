"""Hora, clima e status do PC."""

import re
import shutil
import subprocess
from datetime import datetime

import psutil
import requests

import os
from pathlib import Path

import config
from .registro import ferramenta

ARQ_ENV = Path(__file__).resolve().parent.parent / ".env"


def cidade_padrao():
    return os.getenv("JARVIS_CIDADE", "").strip() or config.CIDADE_PADRAO


def gravar_no_env(chave, valor, arquivo=None):
    """Troca (ou acrescenta) uma linha CHAVE=valor no .env, sem mexer no resto."""
    arquivo = Path(arquivo or ARQ_ENV)
    linhas = arquivo.read_text(encoding="utf-8").splitlines() if arquivo.exists() else []
    nova = f"{chave}={valor}"
    for i, linha in enumerate(linhas):
        if linha.strip().startswith(f"{chave}="):
            linhas[i] = nova
            break
    else:
        linhas.append(nova)
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    os.environ[chave] = valor

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
CODIGOS_CLIMA = {
    0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado",
    45: "neblina", 48: "neblina", 51: "garoa fraca", 53: "garoa", 55: "garoa forte",
    61: "chuva fraca", 63: "chuva", 65: "chuva forte", 80: "pancadas de chuva",
    81: "pancadas de chuva", 82: "temporal", 95: "trovoadas", 96: "trovoadas com granizo",
}


@ferramenta(
    "Muda a cidade padrão do usuário (usada no clima, no bom dia e na busca de vagas) e salva. "
    "Use para 'minha cidade é Uberlândia', 'eu moro em Uberlândia', 'o clima está na cidade errada'.",
    {"cidade": {"type": "string", "description": "Nome da cidade, ex.: Uberlândia"}},
    ["cidade"],
)
def definir_cidade(cidade):
    cidade = " ".join(str(cidade or "").split()).strip(" .,")
    if not cidade:
        return "Qual é a sua cidade?"
    resultado = clima(cidade)
    if resultado.startswith("Não encontrei"):
        return resultado + " Tente o nome com o estado, por exemplo 'Uberlândia, MG'."
    gravar_no_env("JARVIS_CIDADE", cidade)
    config.CIDADE_PADRAO = cidade
    return f"Pronto, sua cidade agora é {cidade}. {resultado}"


@ferramenta("Informa a data e a hora atuais.")
def hora_e_data():
    agora = datetime.now()
    return f"{DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, {agora:%H:%M}."


@ferramenta(
    "Informa o clima atual e a previsão de hoje para uma cidade: temperatura e chance de chuva. "
    "Use para 'vai chover?', 'como tá o tempo?', 'preciso de guarda-chuva?'.",
    {"cidade": {"type": "string", "description": "Nome da cidade. Se omitido, usa a cidade padrão."}},
)
def clima(cidade=None):
    cidade = (cidade or cidade_padrao()).strip()
    # "Uberlândia - MG" ou "Uberlândia, MG" -> tenta também só "Uberlândia"
    tentativas = [cidade, re.split(r"\s*[-,/]\s*", cidade)[0]]
    lugar = None
    for nome in dict.fromkeys(tentativas):
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": nome, "count": 5, "language": "pt", "countryCode": "BR"},
            timeout=10,
        ).json()
        if not geo.get("results"):  # talvez seja uma cidade fora do Brasil
            geo = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": nome, "count": 1, "language": "pt"},
                timeout=10,
            ).json()
        if geo.get("results"):
            lugar = geo["results"][0]
            break
    if not lugar:
        return f"Não encontrei a cidade '{cidade}'."

    dados = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lugar["latitude"],
            "longitude": lugar["longitude"],
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 1,
        },
        timeout=10,
    ).json()

    atual = dados["current"]
    dia = dados["daily"]
    condicao = CODIGOS_CLIMA.get(atual["weather_code"], "tempo variável")
    return (
        f"{lugar['name']}: {atual['temperature_2m']:.0f}°C, {condicao}. "
        f"Hoje mín. {dia['temperature_2m_min'][0]:.0f}°C, máx. {dia['temperature_2m_max'][0]:.0f}°C, "
        f"{dia['precipitation_probability_max'][0]}% de chance de chuva."
    )


def _gpu():
    if not shutil.which("nvidia-smi"):
        return None
    saida = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        timeout=5,
    ).stdout.strip()
    if not saida:
        return None
    nome, uso, temp, mem_usada, mem_total = [x.strip() for x in saida.split(",")]
    return f"GPU {nome}: {uso}% de uso, {temp}°C, VRAM {mem_usada}/{mem_total} MB"


@ferramenta("Mostra o status do PC: uso de CPU, RAM, GPU (uso, temperatura, VRAM) e disco.")
def status_pc():
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    disco = psutil.disk_usage("C:\\")
    linhas = [
        f"CPU: {cpu:.0f}%",
        f"RAM: {ram.used / 2**30:.1f}/{ram.total / 2**30:.1f} GB ({ram.percent:.0f}%)",
        f"Disco C: {disco.free / 2**30:.0f} GB livres de {disco.total / 2**30:.0f} GB",
    ]
    gpu = _gpu()
    if gpu:
        linhas.insert(2, gpu)
    return " | ".join(linhas)
