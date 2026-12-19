"""
O ouvido do Jarvis: microfone, palavra de ativação ("Hey Jarvis") e gravação do comando.
"""

import queue
import threading
import time
from collections import deque

import numpy as np
import sounddevice as sd

from config import LIMIAR_VOZ_MINIMO, SILENCIO_FIM

TAXA = 16000          # Whisper e openWakeWord trabalham em 16 kHz
BLOCO = 1280          # 80 ms por bloco (o tamanho que o openWakeWord espera)
SEG_POR_BLOCO = BLOCO / TAXA


def listar_microfones():
    print("Microfones encontrados:\n")
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            padrao = "  <- padrão" if i == sd.default.device[0] else ""
            print(f"  [{i}] {d['name']}{padrao}")
    print("\nPara escolher, diga 'Jarvis, usa o microfone do headset' ou coloque JARVIS_MICROFONE=<nome> no .env")


class Ouvido:
    def __init__(self, microfone=None, limiar_ativacao=0.5):
        from openwakeword import utils
        from openwakeword.model import Model

        print("Carregando a palavra de ativação...")
        utils.download_models(model_names=["hey_jarvis"])  # só baixa na primeira vez
        self.detector = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        self.limiar_ativacao = limiar_ativacao

        self.fila = queue.Queue()
        self.pausado = False
        self.ao_nivel = None  # o HUD recebe o volume da sua voz enquanto você fala
        self._forcar = threading.Event()  # tecla de atalho / botão: ativa sem "Hey Jarvis"
        self.dispositivo = microfone
        self.stream = sd.InputStream(
            samplerate=TAXA, channels=1, dtype="int16", blocksize=BLOCO,
            device=microfone, callback=self._ao_receber_audio,
        )
        self.stream.start()
        self.limiar_voz = self._calibrar()

    # ---------- microfone ----------

    def _ao_receber_audio(self, dados, frames, tempo, status):
        if not self.pausado:
            self.fila.put(dados[:, 0].copy())

    def _bloco(self):
        return self.fila.get()

    def _limpar_fila(self):
        while not self.fila.empty():
            try:
                self.fila.get_nowait()
            except queue.Empty:
                break

    def trocar_microfone(self, dispositivo):
        """Troca o microfone na hora (None = padrão do Windows) e mede o ruído de novo."""
        novo = sd.InputStream(
            samplerate=TAXA, channels=1, dtype="int16", blocksize=BLOCO,
            device=dispositivo, callback=self._ao_receber_audio,
        )
        antigo, self.stream = self.stream, novo
        try:
            antigo.stop()
            antigo.close()
        except Exception:
            pass
        self._limpar_fila()
        novo.start()
        try:  # alguns microfones abrem mas não mandam som (desligados, em uso exclusivo...)
            self.fila.put(self.fila.get(timeout=3))
        except queue.Empty:
            novo.stop()
            novo.close()
            self.stream = sd.InputStream(
                samplerate=TAXA, channels=1, dtype="int16", blocksize=BLOCO,
                device=self.dispositivo, callback=self._ao_receber_audio,
            )
            self.stream.start()
            raise RuntimeError("esse microfone não mandou som nenhum; continuei com o anterior")
        self.dispositivo = dispositivo
        self.limiar_voz = self._calibrar()

    def forcar_ativacao(self):
        """Faz o Jarvis começar a ouvir agora, como se você tivesse dito 'Hey Jarvis'."""
        self._forcar.set()

    def pausar(self):
        """Para de ouvir (enquanto o Jarvis fala, pra ele não ouvir a própria voz)."""
        self.pausado = True

    def retomar(self):
        time.sleep(0.15)
        self._limpar_fila()
        self.detector.reset()
        self.pausado = False

    @staticmethod
    def _volume(bloco):
        return float(np.sqrt(np.mean(bloco.astype(np.float32) ** 2)))

    def _calibrar(self, segundos=1.5):
        print("Medindo o barulho do ambiente, fique em silêncio um instante...")
        niveis = [self._volume(self._bloco()) for _ in range(int(segundos / SEG_POR_BLOCO))]
        ruido = float(np.median(niveis))
        # mínimo mais baixo = percebe voz mais baixa (microfones com supressão de ruído medem quase 0)
        limiar = max(ruido * 2.5, LIMIAR_VOZ_MINIMO)
        print(f"Ruído ambiente: {ruido:.0f} | limiar de voz: {limiar:.0f}")
        return limiar

    # ---------- palavra de ativação ----------

    def esperar_ativacao(self, verificar=None, ouvir_nome=None):
        """
        Bloqueia até o Jarvis ser chamado. Devolve:
          - um número: ouviu "Hey Jarvis" (ou a tecla de atalho / botão do HUD)
          - um texto: comando digitado no HUD (vem de `verificar`)
          - ("nome", resto): ouviu "Jarvis" numa frase (vem de `ouvir_nome`); `resto` é o
            pedido que veio junto, ex.: "Jarvis, que horas são?" -> "que horas são?"
        """
        self.detector.reset()
        fala, antes = [], deque(maxlen=int(0.4 / SEG_POR_BLOCO))
        recentes = deque(maxlen=int(2.0 / SEG_POR_BLOCO))  # últimos 2 s (para conferir de quem é a voz)
        falando, altos, silencio = False, 0, 0.0
        self.ultimo_audio, self.ultima_forcada = None, False
        while True:
            bloco = self._bloco()
            recentes.append(bloco)
            pontuacao = self.detector.predict(bloco)["hey_jarvis"]
            if self._forcar.is_set():
                self._forcar.clear()
                self.detector.reset()
                self.ultima_forcada = True  # tecla, botão ou gesto: não é voz para conferir
                return 1.0
            if pontuacao >= self.limiar_ativacao:
                self.detector.reset()
                self.ultimo_audio = np.concatenate(recentes).astype(np.float32) / 32768.0
                return float(pontuacao)
            if verificar:
                texto = verificar()
                if texto:
                    return texto
            if not ouvir_nome:
                continue

            # Junta cada fala curta e pergunta se tem "Jarvis" nela
            alto = self._volume(bloco) > self.limiar_voz
            if not falando:
                antes.append(bloco)
                altos = altos + 1 if alto else 0
                if altos >= 2:
                    falando, fala, silencio = True, list(antes), 0.0
                continue
            fala.append(bloco)
            silencio = 0.0 if alto else silencio + SEG_POR_BLOCO
            duracao = len(fala) * SEG_POR_BLOCO
            if silencio >= 0.7 or duracao >= 7.0:
                falando, altos = False, 0
                if 0.4 <= duracao - silencio:
                    audio = np.concatenate(fala).astype(np.float32) / 32768.0
                    achou, resto = ouvir_nome(audio)
                    if achou:
                        self.detector.reset()
                        return ("nome", resto)

    # ---------- gravação do comando ----------

    def gravar_comando(self, espera_inicio=6.0, silencio_fim=None, duracao_max=15.0):
        """
        Grava a fala do usuário até ele parar de falar.
        Retorna o áudio (float32, 16 kHz) ou None se ninguém falou a tempo.
        """
        silencio_fim = silencio_fim or SILENCIO_FIM
        antes = deque(maxlen=int(0.5 / SEG_POR_BLOCO))  # guarda um pouquinho antes da fala começar
        gravado = []
        falando = False
        blocos_altos = 0
        silencio = 0.0
        esperado = 0.0

        while True:
            bloco = self._bloco()
            volume = self._volume(bloco)
            alto = volume > self.limiar_voz
            if self.ao_nivel:
                self.ao_nivel(min(1.0, volume / (self.limiar_voz * 5)))

            if not falando:
                antes.append(bloco)
                esperado += SEG_POR_BLOCO
                blocos_altos = blocos_altos + 1 if alto else 0
                if blocos_altos >= 2:  # 160 ms de voz seguidos: começou a falar
                    falando = True
                    gravado.extend(antes)
                elif esperado > espera_inicio:
                    return None
                continue

            gravado.append(bloco)
            silencio = 0.0 if alto else silencio + SEG_POR_BLOCO
            duracao = len(gravado) * SEG_POR_BLOCO
            if silencio >= silencio_fim or duracao >= duracao_max:
                break

        audio = np.concatenate(gravado).astype(np.float32) / 32768.0
        return audio

    def fechar(self):
        self.stream.stop()
        self.stream.close()
