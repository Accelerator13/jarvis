"""Lê CPU, RAM e GPU (NVIDIA) a cada 2 segundos e manda pro HUD.

A placa de vídeo é lida pela NVML (biblioteca da NVIDIA, dentro do próprio processo). Abrir o
nvidia-smi a cada leitura gastava processador à toa; ele fica só de reserva."""

import os
import shutil
import subprocess
import threading
import time

import psutil

INTERVALO = 2.0          # com o HUD aberto
INTERVALO_SEM_TELA = 10  # ninguém olhando: só o vigia do PC precisa, bem de vez em quando

_nvml = {"ok": None, "placa": None}


def _gpu_nvml():
    if _nvml["ok"] is False:
        return None
    try:
        import pynvml

        if _nvml["ok"] is None:
            pynvml.nvmlInit()
            _nvml["placa"] = pynvml.nvmlDeviceGetHandleByIndex(0)
            _nvml["ok"] = True
        placa = _nvml["placa"]
        nome = pynvml.nvmlDeviceGetName(placa)
        nome = nome.decode() if isinstance(nome, bytes) else nome
        uso = pynvml.nvmlDeviceGetUtilizationRates(placa).gpu
        temp = pynvml.nvmlDeviceGetTemperature(placa, pynvml.NVML_TEMPERATURE_GPU)
        memoria = pynvml.nvmlDeviceGetMemoryInfo(placa)
        return {"nome": nome.replace("NVIDIA GeForce ", ""), "uso": float(uso), "temp": float(temp),
                "vram_usada": memoria.used / 2**30, "vram_total": memoria.total / 2**30}
    except Exception:
        _nvml["ok"] = False  # sem a biblioteca ou sem placa NVIDIA: usa o nvidia-smi
        return None


def _gpu():
    leitura = _gpu_nvml()
    if leitura:
        return leitura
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


def _disco():
    try:
        uso = psutil.disk_usage("C:\\" if os.name == "nt" else "/")
        return uso.percent, uso.total / 2**30
    except Exception:
        return None, None


def ler():
    ram = psutil.virtual_memory()
    disco, disco_total = _disco()
    return {
        "cpu": psutil.cpu_percent(interval=None),
        "ram_usada": ram.used / 2**30,
        "ram_total": ram.total / 2**30,
        "disco": disco,              # % usado do C: (o PC em 3D mostra no SSD)
        "disco_total": disco_total,
        "gpu": _gpu(),
    }


def iniciar(hud):
    psutil.cpu_percent(interval=None)  # a primeira leitura sempre vem zerada

    def laco():
        while True:
            olhando = bool(getattr(hud, "_clientes", True))
            try:
                hud.telemetria(ler())
            except Exception:
                pass
            time.sleep(INTERVALO if olhando else INTERVALO_SEM_TELA)

    threading.Thread(target=laco, daemon=True).start()
