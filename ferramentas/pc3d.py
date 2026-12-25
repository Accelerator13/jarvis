"""
"Jarvis, mostra o PC em 3D": o seu PC desmontado em 3D no HUD (gabinete, placa-mãe, processador com
o water cooler, memórias, placa de vídeo, SSD e fonte), com o uso e a temperatura ao vivo em cada
peça, como o diagnóstico da armadura do Tony Stark. Peça que esquenta fica âmbar ou vermelha.

Os nomes das peças são lidos do Windows (processador e placa de vídeo). O que o Windows não sabe
dá pra escrever no .env: JARVIS_PC_GABINETE=Hayom GB1710 e JARVIS_PC_COOLER=DeepCool LP240.
Quem desenha é o HUD (hud/web/cenas.js); os números chegam pela telemetria de 2 em 2 segundos.
"""

import os
import platform

from . import eventos
from .registro import ferramenta


def nome_do_processador():
    try:
        import winreg

        chave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        nome = winreg.QueryValueEx(chave, "ProcessorNameString")[0]
        return " ".join(nome.split())
    except Exception:
        return platform.processor() or "Processador"


def pecas():
    from hud import telemetria

    leitura = telemetria.ler()
    gpu = leitura.get("gpu") or {}
    return {
        "cpu": nome_do_processador().replace("with Radeon Graphics", "").strip(),
        "gpu": gpu.get("nome") or "Placa de vídeo",
        "ram": f"{leitura['ram_total']:.0f} GB",
        "vram": f"{gpu['vram_total']:.0f} GB" if gpu.get("vram_total") else "",
        "disco": f"{leitura['disco_total']:.0f} GB" if leitura.get("disco_total") else "SSD",
        "gabinete": os.getenv("JARVIS_PC_GABINETE", "Gabinete"),
        "cooler": os.getenv("JARVIS_PC_COOLER", "Water cooler"),
    }, leitura


def falado(info, leitura):
    gpu = leitura.get("gpu") or {}
    partes = [f"processador a {leitura['cpu']:.0f}%",
              f"memória com {leitura['ram_usada']:.1f} de {leitura['ram_total']:.0f} GB"]
    if gpu:
        partes.append(f"placa de vídeo a {gpu['uso']:.0f}% e {gpu['temp']:.0f} graus")
    alerta = ""
    if gpu.get("temp", 0) >= 83:
        alerta = " A placa de vídeo está quente, senhor."
    return "Sistemas na tela: " + ", ".join(partes) + "." + alerta


@ferramenta(
    "Mostra o PC do usuário em 3D no HUD (vista explodida: processador, water cooler, memórias, placa de vídeo, "
    "SSD, fonte), com uso e temperatura AO VIVO em cada peça, estilo diagnóstico da armadura do Tony Stark. "
    "Use para 'mostra o PC em 3D', 'mostra meu computador', 'raio-x do PC', 'diagnóstico da armadura'.",
)
def mostrar_pc_3d():
    info, leitura = pecas()
    eventos.emitir("pc3d", pecas=info)
    return falado(info, leitura)
