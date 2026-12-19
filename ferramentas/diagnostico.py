"""
"Jarvis, faz um diagnóstico completo": confere peça por peça e o HUD mostra a varredura animada.
Cada item tem um estado: ok, atencao ou falha.
"""

import os
import shutil
import time

from . import eventos
from .registro import ferramenta

verificar_microfone = None  # o modo voz registra aqui uma função que diz se o microfone está ok


def _item(nome, estado, detalhe, valor=None):
    return {"nome": nome, "estado": estado, "detalhe": detalhe, "valor": valor}


def _processador():
    import psutil

    uso = psutil.cpu_percent(interval=0.4)
    estado = "falha" if uso >= 95 else "atencao" if uso >= 80 else "ok"
    return _item("Processador", estado, f"{uso:.0f}% de uso", uso)


def _memoria():
    import psutil

    ram = psutil.virtual_memory()
    estado = "falha" if ram.percent >= 95 else "atencao" if ram.percent >= 85 else "ok"
    return _item("Memória RAM", estado, f"{ram.used / 2**30:.1f} de {ram.total / 2**30:.0f} GB", ram.percent)


def _placa_de_video():
    from hud import telemetria

    gpu = telemetria._gpu()
    if not gpu:
        return _item("Placa de vídeo", "atencao", "não consegui ler (sem NVIDIA?)")
    temp = gpu["temp"]
    estado = "falha" if temp >= 88 else "atencao" if temp >= 80 else "ok"
    vram = 100 * gpu["vram_usada"] / max(gpu["vram_total"], 0.1)
    return _item("Placa de vídeo", estado, f"{gpu['nome']}, {temp:.0f} °C, VRAM {vram:.0f}%", vram)


def _disco():
    raiz = os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else "/"
    total, usado, livre = shutil.disk_usage(raiz)
    pct_livre = 100 * livre / total
    estado = "falha" if pct_livre < 5 else "atencao" if pct_livre < 12 else "ok"
    return _item("Disco", estado, f"{livre / 2**30:.0f} GB livres ({pct_livre:.0f}%)", 100 - pct_livre)


def _internet():
    import requests

    inicio = time.monotonic()
    try:
        requests.get("https://www.google.com/generate_204", timeout=4)
        ms = (time.monotonic() - inicio) * 1000
        return _item("Internet", "atencao" if ms > 800 else "ok", f"respondeu em {ms:.0f} ms", min(100, ms / 10))
    except Exception:
        return _item("Internet", "falha", "sem conexão")


def _ia():
    import ollama

    from config import MODELO

    try:
        lista = ollama.list()
        brutos = getattr(lista, "models", None)
        if brutos is None:
            brutos = lista.get("models", []) if isinstance(lista, dict) else []
        modelos = [getattr(m, "model", None) or (m.get("model") or m.get("name") if isinstance(m, dict) else "")
                   for m in brutos]
    except Exception:
        return _item("IA local (Ollama)", "falha", "o Ollama não está respondendo")
    if not any(str(m).startswith(MODELO.split(":")[0]) for m in modelos):
        return _item("IA local (Ollama)", "atencao", f"o modelo {MODELO} não está baixado")
    return _item("IA local (Ollama)", "ok", f"{MODELO} pronto")


def _microfone():
    if verificar_microfone is None:
        return _item("Microfone", "atencao", "modo texto: microfone não está em uso")
    ok, detalhe = verificar_microfone()
    return _item("Microfone", "ok" if ok else "falha", detalhe)


VERIFICACOES = [_processador, _memoria, _placa_de_video, _disco, _internet, _ia, _microfone]


def resumo(itens):
    problemas = [i for i in itens if i["estado"] != "ok"]
    if not problemas:
        return "Diagnóstico completo: todos os sistemas nominais, senhor."
    partes = [f"{i['nome']}: {i['detalhe']}" for i in problemas]
    rotulo = "Atenção" if all(i["estado"] == "atencao" for i in problemas) else "Encontrei problemas"
    return f"Diagnóstico completo. {rotulo} em {len(problemas)} de {len(itens)} sistemas. " + "; ".join(partes) + "."


@ferramenta(
    "Faz um diagnóstico completo do PC e do Jarvis (processador, memória, placa de vídeo, disco, "
    "internet, IA local e microfone) com uma varredura animada no HUD. Use para 'faz um diagnóstico', "
    "'roda um diagnóstico completo', 'checagem dos sistemas'.",
)
def diagnostico_completo():
    itens = []
    eventos.emitir("diagnostico", fase="inicio", total=len(VERIFICACOES))
    for verificar in VERIFICACOES:
        try:
            item = verificar()
        except Exception as erro:
            item = _item(verificar.__name__.strip("_").replace("_", " ").capitalize(), "atencao", f"erro: {erro}")
        itens.append(item)
        eventos.emitir("diagnostico", fase="item", item=item)
    texto = resumo(itens)
    eventos.emitir("diagnostico", fase="fim", resumo=texto)
    return texto
