"""
"Jarvis, fica de olho nos erros": enquanto o senhor programa, ele olha a tela de vez em quando e, se aparecer
um erro no VS Code ou no terminal, pergunta se quer que ele explique ("que erro é esse?" explica).

Pra não pesar: só olha quando a janela da frente é o VS Code ou um terminal, pula se a tela não mudou,
só chama o modelo de visão quando a tela tem bastante vermelho (o jeito que editores e terminais mostram
erro) e nunca com um jogo aberto. Avisa no máximo uma vez a cada 3 minutos. O print não é salvo.
"""

import hashlib
import io
import logging
import re
import threading
import time

from .registro import ferramenta

JANELAS = re.compile(r"visual studio code|vs ?code|cursor|terminal|powershell|prompt de comando|cmd\.exe|"
                     r"windows terminal|git bash|pycharm|webstorm|intellij", re.I)
PERGUNTA = ("Esta tela mostra uma MENSAGEM DE ERRO de programação (erro de compilação, exceção, stack trace, "
            "teste falhando, 'error', 'failed')? Responda só 'NAO' se não houver; se houver, responda "
            "'SIM: ' e o erro em até 12 palavras em português.")
ao_avisar = []
_estado = {"ligado": False, "thread": None, "ultimo_hash": None, "ultimo_aviso": 0.0, "ultimo_erro": ""}


def janela_de_codigo(titulo):
    return bool(JANELAS.search(titulo or ""))


def tem_vermelho(imagem, minimo=0.0015):
    """Proporção de pixels 'vermelho de erro' (texto e sublinhados vermelhos)."""
    pequena = imagem.convert("RGB").resize((320, int(320 * imagem.height / max(1, imagem.width)) or 1))
    dados = pequena.tobytes()
    total = len(dados) // 3
    vermelhos = sum(1 for i in range(0, len(dados), 3) if dados[i] > 190 and dados[i + 1] < 110 and dados[i + 2] < 110)
    return vermelhos / max(1, total) >= minimo


def ler_resposta(texto):
    """'SIM: falta fechar parêntese' -> 'falta fechar parêntese'; 'NAO' -> None."""
    texto = (texto or "").strip()
    achou = re.match(r"^\W*sim\W*[:\-]?\s*(.*)$", texto, re.I | re.S)
    if not achou:
        return None
    resumo = achou.group(1).strip().splitlines()[0] if achou.group(1).strip() else "um erro"
    return resumo.rstrip(".")[:120]


def _titulo_da_frente():
    try:
        from .escrita import _titulo, _user32

        return _titulo(_user32().GetForegroundWindow())
    except Exception:
        return ""


def passo(titulo, capturar, perguntar, jogando=False, agora=None):
    """Uma olhada. Devolve o texto do aviso ou None. (capturar() -> imagem PIL; perguntar(png) -> texto)"""
    agora = time.monotonic() if agora is None else agora
    if jogando or not janela_de_codigo(titulo) or agora - _estado["ultimo_aviso"] < 180:
        return None
    imagem = capturar()
    impressao = hashlib.md5(imagem.convert("L").resize((96, 54)).tobytes()).hexdigest()
    if impressao == _estado["ultimo_hash"]:
        return None
    _estado["ultimo_hash"] = impressao
    if not tem_vermelho(imagem):
        return None
    buffer = io.BytesIO()
    imagem.convert("RGB").save(buffer, format="PNG")
    resumo = ler_resposta(perguntar(buffer.getvalue()))
    if not resumo or resumo == _estado["ultimo_erro"]:
        return None
    _estado.update(ultimo_aviso=agora, ultimo_erro=resumo)
    programa = "no terminal" if re.search(r"terminal|powershell|cmd|prompt|bash", titulo, re.I) else "no código"
    return f"Senhor, apareceu um erro {programa}: {resumo}. Quer que eu explique? É só dizer 'que erro é esse?'."


def _laco(intervalo=12):
    from PIL import ImageGrab

    from . import nuvem, visao

    def perguntar(png):
        return visao._perguntar_ao_modelo(png, PERGUNTA, ("", ""))

    while _estado["ligado"]:
        try:
            aviso = passo(_titulo_da_frente(), ImageGrab.grab, perguntar, jogando=nuvem.jogando())
            if aviso:
                for funcao in list(ao_avisar):
                    funcao(aviso)
        except Exception as erro:
            logging.info("OLHO: falhou (%s)", erro)
        time.sleep(intervalo)


@ferramenta(
    "Liga ou desliga o OLHO NOS ERROS: enquanto o usuário programa, o Jarvis olha a tela do VS Code/terminal e "
    "avisa quando aparece um erro, oferecendo explicar. Use para 'fica de olho nos erros', 'me avisa se der "
    "erro no código', 'para de olhar os erros'.",
    {"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    ["ligar"],
)
def olho_nos_erros(ligar):
    valor = ligar.strip().lower() in ("true", "sim", "1") if isinstance(ligar, str) else bool(ligar)
    _estado["ligado"] = valor
    if not valor:
        return "Certo, parei de olhar a tela."
    if not (_estado["thread"] and _estado["thread"].is_alive()):
        _estado["thread"] = threading.Thread(target=_laco, name="olho-erros", daemon=True)
        _estado["thread"].start()
    return ("Fico de olho, senhor. Quando aparecer um erro no VS Code ou no terminal, eu aviso. "
            "O print não é salvo e não sai do PC.")
