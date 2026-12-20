"""
"Jarvis, escaneia isso": mostra um objeto para a webcam, o HUD faz a varredura e a IA de visão
(local) diz o que é. Se parecer uma peça de PC, procura no catálogo da loja e já fala preço e estoque.
A foto não é salva: vai da memória para o modelo, no seu PC.
"""

import base64
import re

from . import eventos
from .registro import ferramenta

CONTEXTO_WEBCAM = ("Isto é uma foto da webcam. ", "")

PERGUNTA = ("O usuário está mostrando um objeto para a câmera. Diga em português, "
            "em no máximo duas frases curtas, o que é o objeto (ignore a pessoa e o fundo). Se for uma peça ou "
            "acessório de computador, diga a marca e o modelo se der para ler. Na ÚLTIMA linha escreva "
            "'BUSCA: ' seguido de 2 a 4 palavras para procurar esse produto no catálogo de uma loja de "
            "informática (ex.: 'BUSCA: ssd kingston 1tb'), ou 'BUSCA: nada' se não for produto de informática.")


def _jpeg(quadro, largura=640):
    import cv2

    altura = int(quadro.shape[0] * largura / quadro.shape[1])
    pequeno = cv2.resize(quadro, (largura, altura))
    ok, dados = cv2.imencode(".jpg", pequeno, [cv2.IMWRITE_JPEG_QUALITY, 80])
    if not ok:
        raise RuntimeError("não consegui converter a imagem")
    return dados.tobytes()


def separar_busca(resposta):
    """'É um SSD...\\nBUSCA: ssd kingston 1tb' -> ('É um SSD...', 'ssd kingston 1tb' ou None)."""
    m = re.search(r"(?im)^\s*\**busca\**\s*:\s*(.+)$", resposta or "")
    busca = m.group(1).strip(" .*\"'") if m else ""
    texto = re.sub(r"(?im)^\s*\**busca\**\s*:.*$", "", resposta or "").strip()
    if busca.lower() in ("", "nada", "nenhum", "nenhuma", "n/a"):
        busca = None
    return texto, busca


@ferramenta(
    "Escaneia pela webcam o objeto que o usuário está mostrando: a IA de visão diz o que é e, se for peça "
    "de PC, procura no catálogo da loja (preço e estoque). Use para 'escaneia isso', 'o que é isso que eu "
    "estou segurando', 'analisa esse objeto', 'quanto custa essa peça'.",
)
def escanear_objeto():
    from . import camera, orcamentos, visao

    quadro = camera.foto_da_camera()
    if quadro is None:
        return "Não consegui usar a webcam (ela está ligada e livre?)."
    imagem = _jpeg(quadro)
    eventos.emitir("scan", fase="inicio", imagem="data:image/jpeg;base64," + base64.b64encode(imagem).decode())
    try:
        resposta = visao._perguntar_ao_modelo(imagem, PERGUNTA, contexto=CONTEXTO_WEBCAM)
    except Exception as erro:
        eventos.emitir("scan", fase="fim", texto="Falha na análise.")
        return f"Não consegui analisar a imagem: {erro}"
    texto, busca = separar_busca(resposta)
    if busca:
        try:
            catalogo = orcamentos.buscar_produto(busca)
            if not catalogo.startswith(("Não achei", "Não achei nenhum backup")):
                texto += " No catálogo da loja: " + catalogo.split(" (Dados do backup")[0]
        except Exception:
            pass
    eventos.emitir("scan", fase="fim", texto=texto)
    return f"Escaneamento concluído. {texto}"
