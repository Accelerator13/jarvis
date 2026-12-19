"""
Reconhecimento do rosto do dono, 100% local (OpenCV: YuNet acha o rosto, SFace compara).

"Jarvis, aprende o meu rosto": tira algumas fotos pela webcam e guarda só a "impressão" do rosto
(128 números) em rosto_dono.npy, no seu PC. Nenhuma foto é salva.
Com isso:
  - o modo presença diz "bem-vindo de volta" só para você e "visitante detectado" para os outros;
  - o modo vigilância não dispara quando é você que senta no PC.
"""

import os
import time
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
PASTA_MODELOS = PASTA / "modelos"
ARQ_ROSTO = PASTA / "rosto_dono.npy"
LIMIAR = float(os.getenv("JARVIS_ROSTO_LIMIAR", "0.40"))  # cosseno; o SFace recomenda 0.363
MODELOS = {
    "face_detection_yunet_2023mar.onnx": [
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/"
        "face_detection_yunet_2023mar.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    ],
    "face_recognition_sface_2021dec.onnx": [
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/"
        "face_recognition_sface_2021dec.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    ],
}

_cache = {"detector": None, "comparador": None, "dono": None, "dono_mtime": None}


def _baixar(nome):
    import requests

    destino = PASTA_MODELOS / nome
    if destino.exists() and destino.stat().st_size > 100_000:
        return destino
    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    for url in MODELOS[nome]:
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and len(r.content) > 100_000:  # não é um "ponteiro" do Git LFS
                destino.write_bytes(r.content)
                return destino
        except Exception:
            continue
    raise RuntimeError(f"não consegui baixar o modelo de rosto {nome}")


def _modelos():
    import cv2

    if _cache["detector"] is None:
        _cache["detector"] = cv2.FaceDetectorYN.create(str(_baixar("face_detection_yunet_2023mar.onnx")),
                                                        "", (320, 320), 0.8, 0.3, 5000)
        _cache["comparador"] = cv2.FaceRecognizerSF.create(str(_baixar("face_recognition_sface_2021dec.onnx")), "")
    return _cache["detector"], _cache["comparador"]


def impressao(quadro):
    """Quadro da webcam -> 'impressão' do maior rosto (vetor), ou None se não tiver rosto."""
    if quadro is None:
        return None
    detector, comparador = _modelos()
    altura, largura = quadro.shape[:2]
    detector.setInputSize((largura, altura))
    _, rostos = detector.detect(quadro)
    if rostos is None or len(rostos) == 0:
        return None
    maior = max(rostos, key=lambda r: r[2] * r[3])
    alinhado = comparador.alignCrop(quadro, maior)
    return comparador.feature(alinhado)


def _dono():
    import numpy as np

    if not ARQ_ROSTO.exists():
        return None
    mtime = ARQ_ROSTO.stat().st_mtime
    if _cache["dono_mtime"] != mtime:
        _cache["dono"], _cache["dono_mtime"] = np.load(ARQ_ROSTO), mtime
    return _cache["dono"]


def semelhanca(a, b):
    import numpy as np

    a, b = np.asarray(a, dtype=np.float32).ravel(), np.asarray(b, dtype=np.float32).ravel()
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def quem_e(quadro):
    """'dono', 'visitante' ou None (sem rosto cadastrado, sem rosto na imagem ou sem modelo)."""
    try:
        dono = _dono()
        if dono is None:
            return None
        rosto = impressao(quadro)
        if rosto is None:
            return None
        return "dono" if semelhanca(rosto, dono) >= LIMIAR else "visitante"
    except Exception:
        return None


@ferramenta(
    "Aprende o rosto do usuário pela webcam (uns 5 segundos olhando para a câmera) para o Jarvis "
    "reconhecer você: 'bem-vindo de volta' só para você, 'visitante detectado' para os outros, e o modo "
    "vigilância não dispara com você. Guarda só a impressão do rosto, nenhuma foto. "
    "Use para 'aprende o meu rosto', 'cadastra meu rosto'.",
)
def aprender_meu_rosto():
    import numpy as np

    from . import camera

    impressoes = []
    fim = time.monotonic() + 8
    while len(impressoes) < 6 and time.monotonic() < fim:
        try:
            rosto = impressao(camera.foto_da_camera())
        except Exception as erro:
            return f"Não consegui usar o reconhecimento de rosto: {erro}."
        if rosto is not None:
            impressoes.append(np.asarray(rosto, dtype=np.float32).ravel())
        time.sleep(0.4)
    if len(impressoes) < 3:
        return "Não consegui ver bem o seu rosto. Fique de frente para a webcam, com luz no rosto, e tente de novo."
    media = np.mean(impressoes, axis=0)
    np.save(ARQ_ROSTO, media / np.linalg.norm(media))
    return (f"Pronto, senhor: aprendi o seu rosto com {len(impressoes)} imagens. Agora eu sei quando é você "
            "e quando é visita. Só a impressão do rosto fica salva, no seu PC.")


def _prever_esquecer():
    if not ARQ_ROSTO.exists():
        return False, "Não tinha nenhum rosto cadastrado."
    return True, "Vou apagar a impressão do seu rosto (o arquivo rosto_dono.npy) e deixar de te reconhecer pela câmera."


@ferramenta("Apaga o rosto cadastrado (o Jarvis deixa de reconhecer você pela câmera). Use para 'esquece meu rosto'.",
            perigosa=True, prever=_prever_esquecer)
def esquecer_meu_rosto():
    if ARQ_ROSTO.exists():
        ARQ_ROSTO.unlink()
        _cache["dono"], _cache["dono_mtime"] = None, None
        return "Esqueci o seu rosto. Para cadastrar de novo, diga 'aprende o meu rosto'."
    return "Não tinha nenhum rosto cadastrado."
