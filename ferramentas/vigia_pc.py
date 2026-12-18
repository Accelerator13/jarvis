"""
Vigia do PC: avisa por voz quando algo passa do limite.

- placa de vídeo quente (padrão: 83 °C)
- memória RAM quase cheia (padrão: 92%) por mais de 30 segundos
- processador a 100% por mais de 1 minuto (com o nome do programa que mais está usando)
- disco C: com pouco espaço (padrão: menos de 10 GB)

Cada aviso só se repete depois de 10 minutos, e só volta a avisar depois que o valor
baixar de novo (para não ficar repetindo enquanto a GPU oscila entre 82 e 84 °C).

No .env:  JARVIS_VIGIA_PC=0 desliga tudo
          JARVIS_LIMITE_GPU=83   JARVIS_LIMITE_RAM=92   JARVIS_LIMITE_DISCO_GB=10
Por voz:  "para de me avisar da temperatura" / "volta a vigiar o PC"
"""

import os
import shutil
import threading
import time

import psutil

from .registro import ferramenta

INTERVALO = 10          # segundos entre leituras
REPETIR_DEPOIS = 600    # segundos até poder repetir o mesmo aviso
ao_alertar = []         # funções chamadas com o texto do aviso (o modo voz fala)

_ligado = os.getenv("JARVIS_VIGIA_PC", "1") != "0"
_vigia = None


def _limite(nome, padrao):
    try:
        return float(os.getenv(nome, padrao))
    except ValueError:
        return float(padrao)


class Regra:
    """Um tipo de aviso, com tempo mínimo acima do limite e intervalo entre repetições."""

    def __init__(self, segundos_acima=0):
        self.segundos_acima = segundos_acima
        self.desde = None       # quando passou do limite
        self.avisado = False    # já avisou desta vez (só rearma quando baixar)
        self.ultimo = float("-inf")  # nunca avisou

    def avaliar(self, acima, agora):
        """Devolve True quando é hora de avisar."""
        if not acima:
            self.desde = None
            self.avisado = False
            return False
        if self.desde is None:
            self.desde = agora
        if self.avisado or agora - self.ultimo < REPETIR_DEPOIS:
            return False
        if agora - self.desde >= self.segundos_acima:
            self.avisado = True
            self.ultimo = agora
            return True
        return False


_regras = {"gpu": Regra(0), "ram": Regra(30), "cpu": Regra(60), "disco": Regra(0)}


def _programa_mais_pesado():
    """Nome do programa que mais usa o processador agora (mede por meio segundo)."""
    try:
        processos = [p for p in psutil.process_iter(["name"]) if p.pid not in (0, 4)]
        for p in processos:
            try:
                p.cpu_percent(None)  # a primeira medida sempre vem zerada
            except psutil.Error:
                pass
        time.sleep(0.5)
        medidas = []
        for p in processos:
            try:
                medidas.append((p.cpu_percent(None), p.info["name"] or ""))
            except psutil.Error:
                pass
        uso, nome = max(medidas)
        return nome.removesuffix(".exe") if uso > 5 else None
    except Exception:
        return None


def verificar(leitura, disco_livre_gb=None, agora=None):
    """Recebe uma leitura (formato do hud.telemetria) e devolve a lista de avisos a falar."""
    from config import NOME_USUARIO

    agora = time.time() if agora is None else agora
    avisos = []
    gpu = leitura.get("gpu") or {}
    temp = gpu.get("temp")
    limite_gpu = _limite("JARVIS_LIMITE_GPU", 83)
    if _regras["gpu"].avaliar(temp is not None and temp >= limite_gpu, agora):
        avisos.append(f"{NOME_USUARIO}, a placa de vídeo está a {temp:.0f} graus. "
                      "Vale conferir a ventilação.")

    ram_total = leitura.get("ram_total") or 0
    ram_pct = 100 * leitura.get("ram_usada", 0) / ram_total if ram_total else 0
    if _regras["ram"].avaliar(ram_pct >= _limite("JARVIS_LIMITE_RAM", 92), agora):
        avisos.append(f"{NOME_USUARIO}, a memória está {ram_pct:.0f}% cheia. "
                      "Fechar algumas abas do navegador deve ajudar.")

    if _regras["cpu"].avaliar(leitura.get("cpu", 0) >= 97, agora):
        pesado = _programa_mais_pesado()
        extra = f" O que mais está pesando é o {pesado}." if pesado else ""
        avisos.append(f"{NOME_USUARIO}, o processador está no limite há mais de um minuto.{extra}")

    if disco_livre_gb is not None:
        limite_disco = _limite("JARVIS_LIMITE_DISCO_GB", 10)
        if _regras["disco"].avaliar(disco_livre_gb < limite_disco, agora):
            avisos.append(f"{NOME_USUARIO}, o disco C está com só {disco_livre_gb:.0f} GB livres.")
    return avisos


def _disco_livre_gb():
    try:
        raiz = os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else "/"
        return shutil.disk_usage(raiz).free / 2**30
    except OSError:
        return None


def _vigiar():
    from hud import telemetria

    psutil.cpu_percent(interval=None)
    rodada = 0
    while True:
        time.sleep(INTERVALO)
        if not _ligado:
            continue
        try:
            disco = _disco_livre_gb() if rodada % 60 == 0 else None  # disco: a cada 10 minutos
            rodada += 1
            for texto in verificar(telemetria.ler(), disco):
                for funcao in list(ao_alertar):
                    try:
                        funcao(texto)
                    except Exception:
                        pass
        except Exception:
            pass


def iniciar_vigia():
    global _vigia
    if _vigia is None:
        _vigia = threading.Thread(target=_vigiar, daemon=True)
        _vigia.start()


@ferramenta(
    "Liga ou desliga os avisos automáticos de temperatura da placa de vídeo, memória cheia, "
    "processador no limite e disco cheio. Use para 'para de me avisar da temperatura' ou "
    "'volta a vigiar o PC'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga os avisos, false desliga"}},
    obrigatorios=["ligar"],
)
def vigiar_pc(ligar):
    global _ligado
    _ligado = bool(ligar) if not isinstance(ligar, str) else ligar.lower() in ("true", "sim", "1")
    if _ligado:
        return (f"Vigia ligado: aviso se a placa de vídeo passar de {_limite('JARVIS_LIMITE_GPU', 83):.0f} °C, "
                f"a memória de {_limite('JARVIS_LIMITE_RAM', 92):.0f}% ou o processador ficar no limite.")
    return "Vigia desligado: não aviso mais sobre temperatura e memória até você pedir."
