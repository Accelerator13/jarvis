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
ao_mao = []           # holograma com a mão: funções chamadas com a posição da mão (~10x por segundo)
ao_intruso = []       # modo vigilância: funções chamadas com (texto, caminho da foto)

_mao_no_holograma = {"ligado": False}
_ultimo = {"quadro": None, "quando": 0.0}  # último quadro da webcam (para o scanner e o rosto)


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


def _janela(texto):
    """'17:00-23:30' -> (1020, 1410) em minutos do dia. Padrão se vier errado."""
    try:
        inicio, fim = (p.strip() for p in str(texto).split("-"))
        h1, m1 = (int(x) for x in inicio.split(":"))
        h2, m2 = (int(x) for x in fim.split(":"))
        return h1 * 60 + m1, h2 * 60 + m2
    except (ValueError, AttributeError):
        return 17 * 60, 23 * 60 + 30


def deve_rodar_chegada(minutos_fora, quem, agora, ligada, ultimo_dia, janela="17:00-23:30", minimo_fora=120):
    """Chegada automática: é o dono (pelo rosto), ficou fora um bom tempo, está no horário de chegar
    em casa e ainda não rodou hoje. `agora` é um datetime."""
    if not ligada or quem != "dono" or minutos_fora is None or minutos_fora < minimo_fora:
        return False
    if ultimo_dia == agora.strftime("%Y-%m-%d"):
        return False
    inicio, fim = _janela(janela)
    minuto = agora.hour * 60 + agora.minute
    dentro = inicio <= minuto <= fim if inicio <= fim else (minuto >= inicio or minuto <= fim)  # passa da meia-noite
    return dentro


# ---------------------------------------------------------------- configuração salva

def _ler_estado():
    try:
        return json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_cache = {"quando": 0.0, "valor": None}


def configuracao(agora=None):
    """Lê o estado.json no máximo 1x por segundo (o laço da câmera pergunta a cada quadro)."""
    agora = time.monotonic() if agora is None else agora
    if _cache["valor"] is None or agora - _cache["quando"] >= 1.0:
        cam = _ler_estado().get("camera") or {}
        _cache["valor"] = {"presenca": bool(cam.get("presenca")), "gestos": bool(cam.get("gestos")),
                           "vigilancia": bool(cam.get("vigilancia")), "chegada_auto": bool(cam.get("chegada_auto"))}
        _cache["quando"] = agora
    return dict(_cache["valor"])


def _salvar(**mudancas):
    estado = _ler_estado()
    cam = estado.get("camera") or {}
    cam.update(mudancas)
    estado["camera"] = cam
    ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    _cache["valor"] = None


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


class Vigilancia:
    """Modo vigilância: só "arma" depois que você sai da frente do PC; aí, se aparecer um rosto,
    dispara (foto + bloqueio + aviso no celular), no máximo uma vez por minuto."""

    def __init__(self, sem_ninguem_para_armar=20.0, intervalo=60.0):
        self.sem_ninguem_para_armar = sem_ninguem_para_armar
        self.intervalo = intervalo
        self.armado = False
        self.ultimo_rosto = None
        self.ultimo_disparo = None
        self.vistos = []
        self.disparos = 0

    def ligar(self, agora):
        self.armado, self.ultimo_rosto, self.vistos = False, agora, []

    def atualizar(self, rosto, agora):
        """Devolve True quando deve disparar."""
        self.vistos = (self.vistos + [bool(rosto)])[-3:]
        if rosto:
            self.ultimo_rosto = agora
        if not self.armado:
            if self.ultimo_rosto is None or agora - self.ultimo_rosto >= self.sem_ninguem_para_armar:
                self.armado = True
            return False
        if sum(self.vistos) >= 2 and (self.ultimo_disparo is None or agora - self.ultimo_disparo >= self.intervalo):
            self.ultimo_disparo = agora
            self.disparos += 1
            return True
        return False


_vigia = {"obj": None}


def _pasta_vigilancia():
    from pathlib import Path

    base = Path.home() / "Pictures"
    if not base.exists():
        base = Path.home() / "Imagens"
    pasta = base / "Jarvis Vigilancia"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def mao_no_holograma(pontos, categoria):
    """Pontos da mão (MediaPipe) -> o que o holograma precisa: posição, pinça, tamanho e pose."""
    if not pontos:
        return None
    import math

    def dist(a, b):
        return math.hypot(pontos[a][0] - pontos[b][0], pontos[a][1] - pontos[b][1])

    tamanho = max(dist(0, 9), 1e-3)  # punho até a base do dedo médio
    pinca = dist(4, 8) / tamanho < 0.35  # polegar encostando no indicador
    x = sum(pontos[i][0] for i in (0, 5, 9, 13, 17)) / 5
    y = sum(pontos[i][1] for i in (0, 5, 9, 13, 17)) / 5
    pose = "pinca" if pinca else {"Open_Palm": "aberta", "Closed_Fist": "punho"}.get(categoria, "outra")
    return {"x": round(1 - x, 4), "y": round(y, 4), "tamanho": round(tamanho, 4), "pose": pose}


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
            mao = _mao_no_holograma["ligado"]
            if not (cfg["presenca"] or cfg["gestos"] or cfg["vigilancia"] or mao):
                break  # tudo desligado: solta a câmera (a luz apaga)

            if camera is None:
                camera = cv2.VideoCapture(indice, cv2.CAP_DSHOW if os.name == "nt" else 0)
                if not camera.isOpened():
                    camera = None
                    time.sleep(10)  # webcam ocupada por outro programa: tenta de novo depois
                    continue

            if (cfg["gestos"] or mao) and reconhecedor is None:
                import mediapipe as mp
                from mediapipe.tasks.python import BaseOptions, vision

                reconhecedor = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
                    base_options=BaseOptions(model_asset_path=str(_modelo_gestos())),
                    running_mode=vision.RunningMode.VIDEO, num_hands=1))
            elif not (cfg["gestos"] or mao) and reconhecedor is not None:
                reconhecedor.close()
                reconhecedor = None

            ok, quadro = camera.read()
            if not ok:
                camera.release()
                camera = None
                time.sleep(2)
                continue
            agora = time.monotonic()
            _ultimo["quadro"], _ultimo["quando"] = quadro, agora

            if (cfg["presenca"] or cfg["vigilancia"]) and agora >= proxima_checagem_rosto:
                proxima_checagem_rosto = agora + (1.0 if cfg["vigilancia"] else 1.5)
                cinza = cv2.cvtColor(cv2.resize(quadro, (320, 240)), cv2.COLOR_BGR2GRAY)
                rostos = rosto_detector.detectMultiScale(cinza, scaleFactor=1.15, minNeighbors=5,
                                                         minSize=(40, 40))
                if cfg["presenca"] and not cfg["vigilancia"]:
                    minutos = presenca.atualizar(len(rostos) > 0, agora)
                    if minutos is not None:
                        from . import rosto

                        quem = rosto.quem_e(quadro)
                        if quem == "visitante":
                            _avisar(ao_chegar, "Visitante detectado. Olá! Não reconheço você.")
                        elif _chegada_automatica(minutos, quem, cfg):
                            pass  # o protocolo de chegada roda em segundo plano e fala a recepção
                        else:
                            _avisar(ao_chegar, saudacao(minutos, NOME_USUARIO, time.localtime().tm_hour))
                if cfg["vigilancia"]:
                    if _vigia["obj"] is None:
                        _vigia["obj"] = Vigilancia()
                        _vigia["obj"].ligar(agora)
                    if _vigia["obj"].atualizar(len(rostos) > 0, agora):
                        from . import rosto

                        if rosto.quem_e(quadro) == "dono":  # é você: não dispara
                            _vigia["obj"].disparos -= 1
                        else:
                            _disparar_vigilancia(cv2, quadro)
                else:
                    _vigia["obj"] = None

            if reconhecedor is not None:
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
                if mao:  # controlando o holograma: a mão vira um "mouse 3D" e os gestos normais param
                    _avisar(ao_mao, mao_no_holograma(pontos, categoria))
                    time.sleep(0.07)
                    continue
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


def _chegada_automatica(minutos, quem, cfg, agora=None):
    """Se for a hora, roda o 'cheguei em casa' sozinho (uma vez por dia). True se rodou."""
    from datetime import datetime

    agora = agora or datetime.now()
    ultimo = (_ler_estado().get("camera") or {}).get("chegada_auto_dia")
    if not deve_rodar_chegada(minutos, quem, agora, cfg.get("chegada_auto"), ultimo,
                              os.getenv("JARVIS_CHEGADA_HORARIO", "17:00-23:30"),
                              float(os.getenv("JARVIS_CHEGADA_MIN_FORA", "120") or 120)):
        return False
    _salvar(chegada_auto_dia=agora.strftime("%Y-%m-%d"))

    def rodar():
        try:
            from . import protocolos

            _avisar(ao_chegar, protocolos.cheguei_em_casa())
        except Exception as erro:
            _avisar(ao_chegar, f"Bem-vindo de volta, senhor. (Não consegui rodar a chegada: {erro})")

    threading.Thread(target=rodar, daemon=True, name="chegada-automatica").start()
    return True


def foto_da_camera(espera=3.0):
    """Um quadro da webcam (BGR do OpenCV). Usa o do laço da câmera se ele estiver rodando;
    senão abre a webcam só por um instante. None se não conseguir."""
    agora = time.monotonic()
    if _thread is not None and _thread.is_alive():
        fim = agora + espera
        while time.monotonic() < fim:
            if _ultimo["quadro"] is not None and time.monotonic() - _ultimo["quando"] < 1.0:
                return _ultimo["quadro"].copy()
            time.sleep(0.1)
    import cv2

    indice = int(os.getenv("JARVIS_CAMERA", "0") or 0)
    camera = cv2.VideoCapture(indice, cv2.CAP_DSHOW if os.name == "nt" else 0)
    try:
        if not camera.isOpened():
            return None
        quadro = None
        for _ in range(8):  # os primeiros quadros vêm escuros enquanto a câmera ajusta a luz
            ok, q = camera.read()
            if ok:
                quadro = q
            time.sleep(0.05)
        return quadro
    finally:
        camera.release()


def _disparar_vigilancia(cv2, quadro):
    from datetime import datetime

    caminho = _pasta_vigilancia() / f"{datetime.now():%Y-%m-%d %H-%M-%S}.jpg"
    try:
        cv2.imwrite(str(caminho), quadro)
    except Exception:
        caminho = None
    bloqueou = False
    if os.getenv("JARVIS_VIGILANCIA_BLOQUEIA", "1") != "0" and os.name == "nt":
        try:
            import ctypes

            bloqueou = bool(ctypes.windll.user32.LockWorkStation())
        except Exception:
            pass
    texto = (f"Alguém apareceu na frente do seu PC às {datetime.now():%H:%M}."
             + (" Bloqueei a tela." if bloqueou else "") + (" Tirei uma foto." if caminho else ""))
    _avisar(ao_intruso, texto, str(caminho) if caminho else None)


def iniciar():
    """Liga a câmera se presença, gestos, vigilância ou a mão no holograma estiverem ativados."""
    global _thread
    cfg = configuracao()
    if not (cfg["presenca"] or cfg["gestos"] or cfg["vigilancia"] or _mao_no_holograma["ligado"]):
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
    "Liga ou desliga a CHEGADA AUTOMÁTICA: no horário de voltar para casa, quando a webcam reconhece o "
    "rosto do usuário depois de um tempo fora, o Jarvis roda sozinho a recepção 'cheguei em casa' "
    "(animação, status do dia e protocolo de chegada), uma vez por dia. Use para 'liga a chegada automática', "
    "'me recebe sozinho quando eu chegar', 'desliga a chegada automática'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    obrigatorios=["ligar"],
)
def chegada_automatica(ligar):
    ligar = _bool(ligar)
    if not ligar:
        _salvar(chegada_auto=False)
        return "Chegada automática desligada. Quando chegar, é só dizer 'Jarvis, estou em casa'."
    from . import rosto

    try:
        cadastrado = rosto._dono() is not None
    except Exception:
        cadastrado = False
    if not cadastrado:
        return ("Para a chegada automática eu preciso reconhecer você: diga primeiro 'Jarvis, aprende o meu "
                "rosto'. Depois peça de novo para ligar a chegada automática.")
    _salvar(presenca=True, chegada_auto=True)
    iniciar()
    inicio, fim = (f"{m // 60:02d}:{m % 60:02d}" for m in _janela(os.getenv("JARVIS_CHEGADA_HORARIO", "17:00-23:30")))
    return (f"Chegada automática ligada: entre {inicio} e {fim}, quando eu reconhecer você depois de um "
            "tempo fora, eu mesmo rodo a recepção de chegada, uma vez por dia. O modo presença ficou ligado "
            "e a luz da webcam vai ficar acesa.")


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


@ferramenta(
    "Liga ou desliga o modo vigilância: quando você sai, a webcam fica de olho; se alguém aparecer na "
    "frente do PC, o Jarvis bloqueia a tela, tira uma foto (fica só no seu PC, em Imagens/Jarvis "
    "Vigilancia) e avisa no celular. Ele só começa a vigiar depois que você sai da frente. "
    "Use para 'liga o modo vigilância', 'vigia meu PC', 'desliga a vigilância'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    obrigatorios=["ligar"],
)
def modo_vigilancia(ligar):
    ligar = _bool(ligar)
    disparos = _vigia["obj"].disparos if _vigia["obj"] else 0
    _salvar(vigilancia=ligar)
    if ligar:
        _vigia["obj"] = None
        iniciar()
        return ("Modo vigilância ligado. Começo a vigiar uns 20 segundos depois que você sair da frente do PC. "
                "Se alguém aparecer, bloqueio a tela, tiro uma foto e te aviso no celular.")
    _vigia["obj"] = None
    resumo = (f" Enquanto você esteve fora, alguém apareceu {disparos} vez(es): as fotos estão em "
              f"Imagens, pasta Jarvis Vigilancia." if disparos else " Ninguém apareceu enquanto você esteve fora.")
    return "Modo vigilância desligado." + resumo


def relatorio_vigilancia_e_desligar():
    """Usado pelo 'estou em casa': desliga a vigilância e diz se alguém apareceu."""
    if not configuracao()["vigilancia"]:
        return None
    return modo_vigilancia(False)


@ferramenta(
    "Liga ou desliga o controle do holograma 3D com a mão pela webcam (vale para o reator, o globo e o PC em 3D): "
    "pinça (polegar no indicador) e "
    "arrastar gira o holograma, mão aberta aproximando ou afastando dá zoom, punho fechado volta à posição "
    "inicial. Enquanto estiver ligado, os outros gestos ficam pausados. Use para 'controla o holograma com a "
    "mão', 'quero mexer no holograma', 'solta o holograma'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    obrigatorios=["ligar"],
)
def holograma_com_a_mao(ligar):
    ligar = _bool(ligar)
    _mao_no_holograma["ligado"] = ligar
    if ligar:
        iniciar()
        return ("Holograma na sua mão (reator, globo ou PC em 3D): faça pinça e arraste para girar, abra a mão e aproxime ou afaste para "
                "dar zoom, feche o punho para centralizar. Diga 'solta o holograma' para sair.")
    _avisar(ao_mao, None)
    return "Holograma solto. Os gestos normais voltaram."
