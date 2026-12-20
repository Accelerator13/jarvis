"""
Visão: o Jarvis tira um print e um modelo de visão local (Qwen3-VL, no Ollama) olha a tela.

"Jarvis, o que tem na minha tela?"  /  "que erro é esse no VS Code?"  /  "lê esse texto pra mim"

O print NÃO é salvo: vai direto da memória pro modelo, que roda no seu PC.
"""

import io

from config import MODELO_VISAO
from .registro import ferramenta

LARGURA_MAX = 1366  # reduz o print pra ficar rápido sem perder leitura de texto


def _capturar():
    from PIL import ImageGrab

    imagem = ImageGrab.grab()  # tela principal
    if imagem.width > LARGURA_MAX:
        altura = int(imagem.height * LARGURA_MAX / imagem.width)
        imagem = imagem.resize((LARGURA_MAX, altura))
    buffer = io.BytesIO()
    imagem.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


CONTEXTO_TELA = ("Isto é um print da tela do computador do usuário. ", "Responda em português do Brasil, "
                 "de forma objetiva. Se houver texto importante (como uma mensagem de erro), transcreva a parte "
                 "relevante.")


def _perguntar_ao_modelo(imagem, pergunta, contexto=CONTEXTO_TELA):
    """contexto = (texto antes da pergunta, texto depois). A webcam usa outro (scanner, oficina)."""
    import ollama

    antes, depois = contexto
    mensagens = [{
        "role": "user",
        "content": f"{antes}{pergunta}\n{depois}".strip(),
        "images": [imagem],
    }]
    opcoes = {"temperature": 0.2, "num_predict": 700}
    try:
        resposta = ollama.chat(model=MODELO_VISAO, messages=mensagens, think=False,
                               options=opcoes, keep_alive="1m")
    except Exception as erro:
        if "think" not in str(erro).lower():
            raise
        resposta = ollama.chat(model=MODELO_VISAO, messages=mensagens, options=opcoes, keep_alive="1m")
    texto = _limpar(resposta.message.content)
    if not texto:
        # O Qwen3-VL às vezes gasta tudo "pensando" e devolve a resposta vazia: tenta de novo com folga
        resposta = ollama.chat(model=MODELO_VISAO, messages=mensagens, keep_alive="1m",
                               options={"temperature": 0.2, "num_predict": 2500})
        texto = _limpar(resposta.message.content)
    return texto


def _limpar(texto):
    import re

    texto = re.sub(r"<think>.*?</think>", "", texto or "", flags=re.DOTALL)
    if "</think>" in texto:
        texto = texto.rsplit("</think>", 1)[1]
    return texto.strip()


@ferramenta(
    "Olha a tela do usuário agora (tira um print e analisa com um modelo de visão). Use quando o "
    "usuário perguntar o que tem na tela, pedir pra ler algo, explicar um erro que está aparecendo, "
    "descrever uma imagem ou ajudar com algo que ele está vendo.",
    {"pergunta": {"type": "string",
                  "description": "O que o usuário quer saber sobre a tela, com as palavras dele"}},
    ["pergunta"],
)
def ver_tela(pergunta="O que aparece nesta tela?"):
    try:
        imagem = _capturar()
    except Exception as erro:
        return f"Não consegui capturar a tela: {erro}"
    try:
        descricao = _perguntar_ao_modelo(imagem, pergunta)
    except Exception as erro:
        texto = str(erro).lower()
        if "not found" in texto or "pull" in texto:
            return (f"O modelo de visão ({MODELO_VISAO}) ainda não foi baixado. "
                    f"Rode no terminal: ollama pull {MODELO_VISAO}")
        return f"O modelo de visão falhou: {erro}"
    return descricao[:2500] or "Não consegui interpretar a tela."
