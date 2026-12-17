"""
A voz do Jarvis.

Usa o Edge TTS (vozes neurais da Microsoft, grátis, precisa de internet),
com um efeito de "voz de IA" por cima. Sem internet, cai para a voz do Windows.
"""

import asyncio
import logging
import os
import re
import tempfile
import threading

import sounddevice as sd

from . import efeito

TAXA_FALA = 24000

EMOJIS = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\uFE0F\u200d]+"
)


def limpar_para_fala(texto):
    """Tira emojis e marcações que soariam estranho em voz alta."""
    texto = EMOJIS.sub("", texto)
    texto = re.sub(r"[*_#`>|]+", "", texto)
    texto = re.sub(r"^\s*[-•]\s*", "", texto, flags=re.MULTILINE)
    texto = texto.replace("°C", " graus").replace("%", " por cento")
    return " ".join(texto.split())


def envelope(audio, taxa, passo=0.03):
    """Volume da fala a cada 30 ms, de 0 a 1 (o HUD usa pra pulsar junto com a voz)."""
    import numpy as np

    n = max(1, int(passo * taxa))
    blocos = len(audio) // n
    if blocos == 0:
        return []
    rms = np.sqrt(np.mean(audio[: blocos * n].reshape(blocos, n) ** 2, axis=1))
    pico = float(rms.max()) or 1.0
    return [round(float(v), 3) for v in rms / pico]


def ler_mp3(caminho, taxa):
    """Lê o mp3 gerado pelo Edge TTS e devolve o áudio mono em float32."""
    import av
    import numpy as np

    partes = []
    with av.open(caminho) as arquivo:
        conversor = av.AudioResampler(format="s16", layout="mono", rate=taxa)
        for quadro in arquivo.decode(audio=0):
            for q in conversor.resample(quadro):
                partes.append(q.to_ndarray().reshape(-1))
        for q in conversor.resample(None):  # esvazia o que sobrou no conversor
            partes.append(q.to_ndarray().reshape(-1))
    if not partes:
        raise ValueError("o arquivo de áudio veio vazio")
    return np.concatenate(partes).astype(np.float32) / 32768.0


class Fala:
    def __init__(self, voz="pt-BR-AntonioNeural", velocidade="-4%", tom="-6Hz", efeito_ia=0.6):
        self.voz = voz
        self.velocidade = velocidade
        self.tom = tom
        self.efeito_ia = efeito_ia
        self.trava = threading.Lock()  # evita duas falas ao mesmo tempo (ex.: lembrete + resposta)
        self.ao_falar = None  # o HUD recebe o "desenho" do volume da fala pra animar o reator

    def _gerar_edge(self, texto, caminho):
        import edge_tts

        async def gerar():
            await edge_tts.Communicate(
                texto, self.voz, rate=self.velocidade, pitch=self.tom
            ).save(caminho)

        asyncio.run(gerar())

    def _falar_windows(self, texto):
        import pyttsx3

        motor = pyttsx3.init()
        for v in motor.getProperty("voices"):
            if "portug" in v.name.lower() or "brazil" in v.name.lower():
                motor.setProperty("voice", v.id)
                break
        motor.say(texto)
        motor.runAndWait()

    def falar(self, texto):
        texto = limpar_para_fala(texto)
        if not texto:
            return
        with self.trava:
            caminho = os.path.join(tempfile.gettempdir(), "jarvis_fala.mp3")
            etapa = "gerar a voz da Microsoft (Edge TTS)"
            try:
                self._gerar_edge(texto, caminho)
                etapa = "ler o áudio gerado"
                audio = ler_mp3(caminho, TAXA_FALA)
                etapa = "aplicar o efeito de IA"
                try:
                    audio = efeito.aplicar(audio, TAXA_FALA, self.efeito_ia)
                except Exception as erro:  # efeito falhou: fala sem efeito mesmo
                    self._avisar("aplicar o efeito de IA", erro, reserva=False)
                etapa = "tocar o áudio"
                if self.ao_falar:
                    try:
                        self.ao_falar(envelope(audio, TAXA_FALA), 0.03)
                    except Exception:
                        pass
                sd.play(audio, TAXA_FALA)
                sd.wait()
            except Exception as erro:
                self._avisar(etapa, erro)
                try:
                    self._falar_windows(texto)
                except Exception as erro2:
                    print(f"(não consegui falar: {erro2})")

    def _avisar(self, etapa, erro, reserva=True):
        if not getattr(self, "_avisou", False):
            print(f"⚠ Falhou ao {etapa}: {type(erro).__name__}: {erro}")
            if reserva:
                print("  Usando a voz reserva do Windows.")
            print("  Manda um print desta mensagem pro Claude.")
            self._avisou = True
        logging.exception("Falha na voz ao %s", etapa)


def listar_vozes():
    """Mostra as vozes que falam português bem (as pt-BR e as multilíngues)."""
    import edge_tts

    vozes = asyncio.run(edge_tts.list_voices())
    pt = [v for v in vozes if v["Locale"].startswith("pt-")]
    multi = [v for v in vozes if "Multilingual" in v["ShortName"]]
    print("Vozes em português:")
    for v in pt:
        print(f"  {v['ShortName']:40} {v['Gender']}")
    print("\nVozes multilíngues (falam português com sotaque do país de origem):")
    for v in multi:
        print(f"  {v['ShortName']:40} {v['Gender']}  [{v['Locale']}]")
    print("\nTeste uma com:  python jarvis_voz.py --testar-voz <nome-da-voz>")
    print("Gostou? Coloque no .env:  JARVIS_VOZ=<nome-da-voz>")
