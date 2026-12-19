"""
Transforma a fala em texto com o Whisper, rodando na placa de vídeo
(ou no processador, se a placa não estiver disponível).
"""

import os
import re
import warnings

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "0")
warnings.filterwarnings("ignore", module="huggingface_hub")

from .gpu import preparar_cuda

preparar_cuda()

from faster_whisper import WhisperModel  # noqa: E402

# Frases que o Whisper às vezes "inventa" quando escuta só barulho
ALUCINACOES = re.compile(
    r"(legendas? (pela|por)|amara\.org|inscreva-se|obrigad[oa] por assistir|^\W*$)",
    re.IGNORECASE,
)

DICA = ("Jarvis, abre o Discord, Spotify, Valorant, Counter-Strike 2, CS2, League of Legends, LoL, "
        "YouTube, Brave, navegador. Modo gestos, modo foco, holograma, solta o holograma, protocolo noite, Friday. "
        "Volume, lembrete, "
        "minutos, clima, status do PC, desliga o PC, sim, não, cancela.")


class Transcritor:
    def __init__(self, modelo="large-v3-turbo"):
        print(f"Carregando o Whisper ({modelo})... na primeira vez ele baixa o modelo, aguarde.")
        try:
            self.modelo = self._abrir(modelo, device="cuda", compute_type="int8_float16")
            self.dispositivo = "GPU"
        except Exception as erro:
            print(f"Não consegui usar a GPU ({erro}).")
            print("Usando o processador com um modelo menor. Veja o README para ativar a GPU.")
            self.modelo = self._abrir("small", device="cpu", compute_type="int8")
            self.dispositivo = "CPU"
        print(f"Whisper pronto na {self.dispositivo}.")

    @staticmethod
    def _abrir(modelo, **opcoes):
        """Usa o modelo já baixado sem consultar a internet (abre mais rápido e funciona offline);
        só baixa se ainda não tiver."""
        try:
            return WhisperModel(modelo, local_files_only=True, **opcoes)
        except Exception as erro:
            if "cuda" in str(erro).lower() or "cublas" in str(erro).lower() or "cudnn" in str(erro).lower():
                raise  # problema da placa de vídeo, não de download
            return WhisperModel(modelo, **opcoes)

    def transcrever_rapido(self, audio):
        """Versão ligeira (sem busca em feixe), usada pra perceber o nome "Jarvis" em frases curtas."""
        segmentos, _ = self.modelo.transcribe(
            audio, language="pt", beam_size=1, best_of=1, vad_filter=True,  # barulho de jogo/música: pula
            max_new_tokens=60,
            initial_prompt="Jarvis.", condition_on_previous_text=False, without_timestamps=True,
        )
        texto = " ".join(s.text.strip() for s in segmentos).strip()
        return "" if not texto or ALUCINACOES.search(texto) else texto

    def transcrever(self, audio):
        ingles = getattr(self, "idioma", "pt") == "en"  # treino de inglês
        segmentos, _ = self.modelo.transcribe(
            audio,
            language="en" if ingles else "pt",
            beam_size=5,
            vad_filter=True,
            initial_prompt="Jarvis." if ingles else DICA,
            condition_on_previous_text=False,
        )
        texto = " ".join(s.text.strip() for s in segmentos).strip()
        if not texto or (not ingles and ALUCINACOES.search(texto)):
            return ""
        return texto
