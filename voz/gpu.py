"""
Deixa as bibliotecas da NVIDIA (instaladas pelo pip) visíveis para o Whisper.
Precisa rodar ANTES de importar o faster_whisper.
"""

import os
import site
import sys
from pathlib import Path


def preparar_cuda():
    if sys.platform != "win32":
        return
    pastas = []
    for base in site.getsitepackages() + [site.getusersitepackages()]:
        nvidia = Path(base) / "nvidia"
        if nvidia.is_dir():
            pastas += [p for p in nvidia.glob("*/bin") if p.is_dir()]
    for pasta in pastas:
        os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")
        try:
            os.add_dll_directory(str(pasta))
        except OSError:
            pass
