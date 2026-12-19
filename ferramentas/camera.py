"""
Câmera: reconhece quando você chega no PC e entende gestos com a mão.

Tudo roda no seu PC. A imagem da webcam é analisada na hora e descartada: nada é gravado,
salvo ou enviado. As duas funções vêm DESLIGADAS; ligue por voz:
    "Jarvis, liga o modo presença"     -> "Bem-vindo de volta, senhor" quando você volta ao PC
    "Jarvis, liga os gestos"           -> controle de música e volume com a mão
Enquanto alguma das duas estiver ligada, a luz da webcam fica acesa.

Gestos: são 14 (mão aberta, V, joinha, rock, OK, três dedos, passar a mão para o lado...).
"Jarvis, me mostra os gestos" abre um guia ilustrado, e dá para trocar o que cada um faz
por voz. Detalhes em ferramentas/gestos.py.

Presença usa o detector de rostos que já vem no OpenCV. Gestos usam o MediaPipe
(o modelo, uns 8 MB, é baixado na primeira vez para a pasta "modelos").

No .env: JARVIS_CAMERA=1 escolhe outra webcam (0 é a primeira),
         JARVIS_AUSENCIA_MIN=5 minutos fora para contar como "chegou de novo".
"""

import json
import os
import threading
import time
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_ESTADO = PASTA / "estado.json"
PASTA_MODELOS = PASTA / "modelos"
URLS_MODELO_GESTOS = [
    "https://huggingface.co/litert-community/MediaPipe-GestureRecognizer/resolve/main/gesture_recognizer.task",
    "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/"
    "gesture_recognizer.task",
]

ao_chegar = []        # funções chamadas com o texto da saudação
ao_gesto = []         # funções chamadas com (gesto, descrição) para o HUD mostrar


# ---------------------------------------------------------------- lógica (testável sem câmera)

class Presenca:
    """Decide quando você 'chegou': rosto visto depois de um tempo sem ninguém na frente do PC."""

    def __init__(self, ausencia_min=5.0):
        self.ausencia = ausencia_min * 60
        self.ultimo_rosto = None   # última vez que viu um rosto
        self.presente = None       # None = ainda não sabe (acabou de ligar)
        self.saiu_em = None
        self.vistos = []           # últimas leituras (True/False), para não se enganar com um quadro só

    def atualizar(self, rosto, agora):
        """Recebe se viu um rosto agora. Devolve os minutos fora quando você chegou; senão None."""
        self.vistos = (self.vistos + [bool(rosto)])[-3:]
        if rosto:
            self.ultimo_rosto = agora
        confirmado = sum(self.vistos) >= 2

        if self.presente is None:  # ao ligar, só aprende o estado atual (não cumprimenta)
            if confirmado:
                self.presente = True
            elif len(self.vistos) == 3 and not any(self.vistos):
                self.presente, self.saiu_em = False, agora
            return None

        if self.presente:
            if self.ultimo_rosto is not None and agora - self.ultimo_rosto >= self.ausencia:
                self.presente, self.saiu_em = False, self.ultimo_rosto
            return None

        if confirmado:
            self.presente = True
            return (agora - (self.saiu_em or agora)) / 60
        return None


def saudacao(minutos_fora, nome, hora):
    periodo = "Bom dia" if 5 <= hora < 12 else "Boa tarde" if hora < 18 else "Boa noite"
    texto = f"Bem-vindo de volta, {nome}."
    if minutos_fora >= 120:
        texto = f"{periodo}, {nome}. Bem-vindo de volta: foram {minutos_fora / 60:.0f} horas fora."
    elif minutos_fora >= 15:
        texto += f" Você ficou {minutos_fora:.0f} minutos fora."
    return texto


# ---------------------------------------------------------------- configuração salva

def _ler_estado():
    try:
        return json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def configuracao():
    cam = _ler_estado().get("camera") or {}
    return {"presenca": bool(cam.get("presenca")), "gestos": bool(cam.get("gestos"))}


def _salvar(**mudancas):
    estado = _ler_estado()
    cam = estado.get("camera") or {}
    cam.update(mudancas)
    estado["camera"] = cam
    ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")


# ---------------------------------------------------------------- câmera de verdade

_thread = None
_trava = threading.Lock()


def _modelo_gestos():
    import requests

    destino = PASTA_MODELOS / "gesture_recognizer.task"
    if destino.exists() and destino.stat().st_size > 1_000_000:
        return destino
    PASTA_MODELOS.mkdir(exist_ok=True)
    for url in URLS_MODELO_GESTOS:
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            if len(r.content) > 1_000_000:
                destino.write_bytes(r.content)
                return destino
        except Exception:
            continue
    raise RuntimeError("não consegui baixar o modelo de gestos (confira a internet)")


def _avisar(lista, *args):
    for funcao in list(lista):
        try:
            funcao(*args)
        except Exception:
            pass


def _laco():
    import cv2

    from config import NOME_USUARIO

    indice = int(os.getenv("JARVIS_CAMERA", "0") or 0)
    rosto_detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    presenca = Presenca(float(os.getenv("JARVIS_AUSENCIA_MIN", "5") or 5))
    from . import gestos as catalogo

    gestos = catalogo.Gestos()
    deslize = catalogo.Deslize()
    reconhecedor = None
    camera = None
    proxima_checagem_rosto = 0.0
    inicio = time.monotonic()

    try:
        while True:
            cfg = configuracao()
            if not (cfg["presenca"] or cfg["gestos"]):
                break  # as duas desligadas: solta a câmera (a luz apaga)

            if camera is None:
                camera = cv2.VideoCapture(indice, cv2.CAP_DSHOW if os.name == "nt" else 0)
                if not camera.isOpened():
                    camera = None
                    time.sleep(10)  # webcam ocupada por outro programa: tenta de novo depois
                    continue

            if cfg["gestos"] and reconhecedor is None:
                import mediapipe as mp
                from mediapipe.tasks.python import BaseOptions, vision

                reconhecedor = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
                    base_options=BaseOptions(model_asset_path=str(_modelo_gestos())),
                    running_mode=vision.RunningMode.VIDEO, num_hands=1))
            elif not cfg["gestos"] and reconhecedor is not None:
                reconhecedor.close()
                reconhecedor = None

            ok, quadro = camera.read()
            if not ok:
                camera.release()
                camera = None
                time.sleep(2)
                continue
            agora = time.monotonic()

            if cfg["presenca"] and agora >= proxima_checagem_rosto:
                proxima_checagem_rosto = agora + 1.5
                cinza = cv2.cvtColor(cv2.resize(quadro, (320, 240)), cv2.COLOR_BGR2GRAY)
                rostos = rosto_detector.detectMultiScale(cinza, scaleFactor=1.15, minNeighbors=5,
                                                         minSize=(40, 40))
                minutos = presenca.atualizar(len(rostos) > 0, agora)
                if minutos is not None:
                    _avisar(ao_chegar, saudacao(minutos, NOME_USUARIO, time.localtime().tm_hour))

            if reconhecedor is not None:
                import mediapipe as mp

                rgb = cv2.cvtColor(quadro, cv2.COLOR_BGR2RGB)
                imagem = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                resultado = reconhecedor.recognize_for_video(imagem, int((agora - inicio) * 1000))
                categoria, pontos = None, None
                if resultado.gestures and resultado.gestures[0]:
                    melhor = resultado.gestures[0][0]
                    if (melhor.score or 0) >= 0.5:
                        categoria = melhor.category_name
                if resultado.hand_landmarks:
                    pontos = [(p.x, p.y) for p in resultado.hand_landmarks[0]]
                gesto = catalogo.classificar(categoria, pontos)
                centro = (sum(pontos[i][0] for i in (0, 5, 9, 13, 17)) / 5) if pontos else None

                disparo = None
                movimento = deslize.atualizar(centro, gesto == "mao_aberta", agora)
                if movimento:
                    disparo = gestos.disparar_movimento(movimento, agora)
                elif not deslize.movendo(agora):  # mão passando não conta como "mão aberta parada"
                    disparo = gestos.atualizar(gesto, agora, catalogo.repete(gesto))
                else:
                    gestos.atualizar(None, agora)
                if disparo:
                    try:
                        descricao = catalogo.executar(disparo)
                        if descricao:
                            _avisar(ao_gesto, disparo, descricao)
                    except Exception:
                        pass
                time.sleep(0.05)  # uns 12 quadros por segundo
            else:
                time.sleep(0.5)  # só presença: não precisa de mais
    finally:
        if camera is not None:
            camera.release()
        if reconhecedor is not None:
            reconhecedor.close()


def iniciar():
    """Liga a câmera se presença ou gestos estiverem ativados (chamado ao abrir e ao mudar)."""
    global _thread
    cfg = configuracao()
    if not (cfg["presenca"] or cfg["gestos"]):
        return
    with _trava:
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_rodar_com_seguranca, daemon=True)
            _thread.start()


def _rodar_com_seguranca():
    try:
        _laco()
    except ImportError:
        _avisar(ao_chegar, "Para usar a câmera, rode o Jarvis HUD.bat de novo para instalar o OpenCV e o MediaPipe.")
    except Exception as erro:
        _avisar(ao_gesto, "erro", f"Câmera: {erro}")


def _bool(valor):
    return valor.lower() in ("true", "sim", "1", "liga", "ligar") if isinstance(valor, str) else bool(valor)


@ferramenta(
    "Liga ou desliga o modo presença: pela webcam, o Jarvis percebe quando o usuário volta ao PC e diz "
    "'bem-vindo de volta'. A imagem não é gravada nem sai do PC. Use para 'liga o modo presença'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    obrigatorios=["ligar"],
)
def modo_presenca(ligar):
    ligar = _bool(ligar)
    _salvar(presenca=ligar)
    if ligar:
        iniciar()
        return ("Modo presença ligado: quando você voltar ao PC depois de um tempo fora, eu te recebo. "
                "A luz da webcam vai ficar acesa; a imagem não é gravada nem sai do PC.")
    return "Modo presença desligado." + ("" if configuracao()["gestos"] else " A câmera foi liberada.")


@ferramenta(
    "Liga ou desliga o controle por gestos com a mão pela webcam (14 gestos: mão aberta pausa, V passa "
    "a música, joinha muda o volume, indicador faz o Jarvis ouvir, rock, OK, três dedos...). "
    "Use para 'modo gestos', 'gestos', 'liga os gestos', 'ativa o controle por gestos', 'desliga os gestos'. "
    "Para ver todos, use guia_de_gestos.",
    parametros={"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    obrigatorios=["ligar"],
)
def controle_por_gestos(ligar):
    ligar = _bool(ligar)
    _salvar(gestos=ligar)
    if ligar:
        iniciar()
        return ("Gestos ligados: mão aberta pausa, V passa a música, joinha muda o volume e o indicador "
                "me faz ouvir. São 14 no total: diga 'me mostra os gestos' para ver o guia. "
                "Na primeira vez eu baixo o modelo de gestos, uns 8 MB.")
    return "Gestos desligados." + ("" if configuracao()["presenca"] else " A câmera foi liberada.")
