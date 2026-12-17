"""
Efeito de "voz de IA" estilo Jarvis: limpa os graves, dá brilho na voz,
um leve tom metálico e um eco curtinho, como se viesse do sistema da casa.

Tudo feito com numpy/scipy, sem depender de programa externo.
intensidade: 0 = voz pura, 1 = efeito forte. O padrão (0.6) é sutil.
"""

import numpy as np
from scipy.signal import butter, sosfilt


def _filtro(audio, taxa, tipo, frequencia, ordem=2):
    sos = butter(ordem, frequencia, btype=tipo, fs=taxa, output="sos")
    return sosfilt(sos, audio)


def _atrasar(audio, amostras):
    saida = np.zeros_like(audio)
    if amostras < len(audio):
        saida[amostras:] = audio[:-amostras] if amostras else audio
    return saida


def aplicar(audio, taxa, intensidade=0.6):
    if intensidade <= 0:
        return audio
    x = audio.astype(np.float64)
    x = np.concatenate([x, np.zeros(int(0.25 * taxa))])  # espaço pro eco terminar

    # 1) Tira o "embolado" dos graves e realça a presença (2-5 kHz) -> voz limpa de sistema
    x = _filtro(x, taxa, "highpass", 110)
    presenca = _filtro(x, taxa, "bandpass", [2000, 5000])
    x = x + 0.35 * intensidade * presenca

    # 2) Tom metálico: cópias muito próximas (comb filter), bem sutil
    metal = 0.5 * _atrasar(x, int(0.0045 * taxa)) + 0.3 * _atrasar(x, int(0.0071 * taxa))
    x = x + 0.25 * intensidade * metal

    # 3) Eco curto de "sala" (várias reflexões que vão sumindo)
    eco = np.zeros_like(x)
    for ms, ganho in [(23, 0.42), (37, 0.33), (53, 0.25), (79, 0.17), (113, 0.10)]:
        eco += ganho * _atrasar(x, int(ms / 1000 * taxa))
    eco = _filtro(eco, taxa, "lowpass", 6000)
    x = x + 0.35 * intensidade * eco

    # 4) Normaliza pra não estourar
    pico = np.max(np.abs(x)) or 1.0
    x = x / pico * 0.92
    return x.astype(np.float32)
