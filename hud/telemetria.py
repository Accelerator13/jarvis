"""Lê CPU, RAM e GPU (NVIDIA) a cada segundo e meio e manda pro HUD."""

import shutil
import subprocess
import threading
import time

import psutil

INTERVALO = 1.5


def _gpu():
    if not shutil.which("nvidia-smi"):
        return None
    try:
        saida = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip().splitlines()
        nome, uso, temp, usada, total = [x.strip() for x in saida[0].split(",")]
        return {"nome": nome.replace("NVIDIA GeForce ", ""), "uso": float(uso), "temp": float(temp),
                "vram_usada": float(usada) / 1024, "vram_total": float(total) / 1024}
    except Exception:
        return None


def ler():
    ram = psutil.virtual_memory()
    return {
        "cpu": psutil.cpu_percent(interval=None),
        "ram_usada": ram.used / 2**30,
        "ram_total": ram.total / 2**30,
        "gpu": _gpu(),
    }


def iniciar(hud):
    psutil.cpu_percent(interval=None)  # a primeira leitura sempre vem zerada

    def laco():
        while True:
            try:
                hud.telemetria(ler())
            except Exception:
                pass
            time.sleep(INTERVALO)

    threading.Thread(target=laco, daemon=True).start()
