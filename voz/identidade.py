"""
"Só obedece a sua voz": o Jarvis aprende como você fala e ignora outras vozes (TV, visitas,
um vídeo no YouTube) que digam "Jarvis".

- "Jarvis, aprende a minha voz": você fala 3 frases e ele guarda a sua "impressão de voz".
- "Jarvis, só obedece a minha voz" / "obedece qualquer voz": liga e desliga.
Digitar no HUD, o celular e a tecla Ctrl+Alt+J continuam funcionando sempre (assim você
nunca fica trancado para fora).

Como funciona: um modelo pequeno (CAM++, uns 28 MB, baixado na primeira vez) transforma
cada fala num vetor de 512 números que descreve a VOZ, não as palavras. Se o vetor da fala
for parecido o bastante com o seu (similaridade de cosseno), o Jarvis atende.

A impressão de voz fica em voz_dono.json, só no seu PC (fora do Git). Nenhum áudio é salvo.
No .env: JARVIS_LIMITE_VOZ=0.4 força um limite (0 a 1; maior = mais rígido).
"""

import json
import os
import threading
from pathlib import Path

import numpy as np

PASTA = Path(__file__).resolve().parent.parent
ARQ_DONO = PASTA / "voz_dono.json"
PASTA_MODELOS = PASTA / "modelos"
NOME_MODELO = "wespeaker_en_voxceleb_CAM++.onnx"
URL_MODELO = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
              + NOME_MODELO)
TAXA = 16000
FRASES = ["Jarvis, que horas são agora?",
          "Jarvis, toca uma música pra mim e aumenta o volume.",
          "Jarvis, como vai estar o tempo hoje à tarde?"]

_extrator = None
_trava = threading.Lock()


def _modelo():
    destino = PASTA_MODELOS / NOME_MODELO
    if destino.exists() and destino.stat().st_size > 1_000_000:
        return destino
    import requests

    PASTA_MODELOS.mkdir(exist_ok=True)
    r = requests.get(URL_MODELO, timeout=120)
    r.raise_for_status()
    destino.write_bytes(r.content)
    return destino


def _extrair(audio):
    """Vetor de voz (normalizado) de um áudio float32 a 16 kHz."""
    global _extrator
    import sherpa_onnx

    with _trava:
        if _extrator is None:
            _extrator = sherpa_onnx.SpeakerEmbeddingExtractor(
                sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(_modelo()), num_threads=2))
        fluxo = _extrator.create_stream()
        fluxo.accept_waveform(TAXA, np.asarray(audio, dtype=np.float32))
        fluxo.input_finished()
        vetor = np.array(_extrator.compute(fluxo), dtype=np.float32)
    return vetor / (np.linalg.norm(vetor) or 1.0)


def similaridade(a, b):
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return float(np.dot(a, b) / ((np.linalg.norm(a) * np.linalg.norm(b)) or 1.0))


# ---------------------------------------------------------------- dono

def _ler():
    try:
        dados = json.loads(ARQ_DONO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) and dados.get("vetor") else None
    except (OSError, ValueError):
        return None


def cadastrado():
    return _ler() is not None


def ligado():
    dados = _ler()
    return bool(dados and dados.get("ligado"))


def limite_de(vetores):
    """Limite de aceitação a partir das suas próprias falas: quanto mais parecidas entre si,
    mais rígido ele pode ser. Fica sempre entre 0,30 e 0,50."""
    manual = os.getenv("JARVIS_LIMITE_VOZ", "").strip()
    if manual:
        try:
            return max(0.0, min(1.0, float(manual)))
        except ValueError:
            pass
    pares = [similaridade(a, b) for i, a in enumerate(vetores) for b in vetores[i + 1:]]
    media = sum(pares) / len(pares) if pares else 0.7
    return round(max(0.30, min(0.50, media - 0.30)), 3)


def cadastrar(audios):
    """Recebe as falas do dono (float32, 16 kHz) e salva a impressão de voz. Devolve o limite."""
    vetores = [_extrair(a) for a in audios if a is not None and len(a) >= TAXA * 0.8]
    if len(vetores) < 2:
        raise ValueError("preciso de pelo menos duas falas de quase 1 segundo")
    media = np.mean(vetores, axis=0)
    media = media / (np.linalg.norm(media) or 1.0)
    limite = limite_de(vetores)
    ARQ_DONO.write_text(json.dumps({"vetor": [round(float(x), 6) for x in media], "limite": limite,
                                    "ligado": True, "modelo": NOME_MODELO, "falas": len(vetores)}),
                        encoding="utf-8")
    return limite


def ajustar_limite(passo):
    """Deixa mais rígido (passo > 0) ou mais tolerante (passo < 0). Devolve o novo limite."""
    dados = _ler()
    if not dados:
        return None
    dados["limite"] = round(max(0.15, min(0.85, float(dados.get("limite", 0.4)) + passo)), 2)
    ARQ_DONO.write_text(json.dumps(dados), encoding="utf-8")
    return dados["limite"]


def definir_ligado(valor):
    dados = _ler()
    if not dados:
        return False
    dados["ligado"] = bool(valor)
    ARQ_DONO.write_text(json.dumps(dados), encoding="utf-8")
    return True


def verificar(audio):
    """(aceito, nota). Sem cadastro, desligado ou se algo falhar: aceita (nunca te tranca fora)."""
    dados = _ler()
    if not dados or not dados.get("ligado") or audio is None or len(audio) < TAXA * 0.3:
        return True, None
    try:
        nota = similaridade(_extrair(audio), dados["vetor"])
    except Exception:
        return True, None
    return nota >= float(dados.get("limite", 0.4)), round(nota, 2)
