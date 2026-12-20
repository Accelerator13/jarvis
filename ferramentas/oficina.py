"""
Modo oficina: "Jarvis, o que é essa peça?" / "essa memória serve no meu PC?"

Você mostra uma peça para a webcam (memória, SSD, placa, cooler, fonte, cabo...) e a IA de visão local
explica como um técnico: o que é, para que serve, o que dá para ler dela (modelo, padrão, conectores),
se é compatível com o SEU PC e um cuidado na hora de instalar ou testar. Se a loja tiver o produto no
catálogo, já fala preço e estoque. O HUD mostra a foto com a varredura.

A foto não é salva: vai da memória para o modelo, no seu PC.
No .env: JARVIS_MEU_PC="Ryzen 5 8500G, RTX 3060, 16 GB DDR5" descreve o PC se a detecção errar.
"""

import base64
import os
import platform

from . import eventos
from .registro import ferramenta

CONTEXTO_OFICINA = ("Isto é uma foto da webcam: o usuário está mostrando uma peça para a câmera. ", "")


def _nome_do_processador():
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as chave:
                return str(winreg.QueryValueEx(chave, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    return platform.processor() or ""


def meu_pc():
    """'AMD Ryzen 5 8500G, NVIDIA GeForce RTX 3060, 32 GB de RAM' (o que der para detectar)."""
    manual = os.getenv("JARVIS_MEU_PC", "").strip()
    if manual:
        return manual
    partes = []
    try:
        cpu = _nome_do_processador()
        if cpu:
            partes.append(cpu)
    except Exception:
        pass
    try:
        from hud import telemetria

        gpu = telemetria._gpu()
        if gpu and gpu.get("nome"):
            partes.append(gpu["nome"])
    except Exception:
        pass
    try:
        import psutil

        partes.append(f"{round(psutil.virtual_memory().total / 2**30)} GB de RAM")
    except Exception:
        pass
    return ", ".join(partes)


def montar_pergunta(pergunta="", pc=""):
    pedido = (pergunta or "").strip()
    texto = ("Você é um técnico de informática experiente explicando para um vendedor de loja de informática. "
             "Ignore a pessoa e o fundo e olhe só a peça. Responda em português do Brasil, em no máximo 5 frases "
             "curtas e faladas (sem listas, sem markdown): o que é a peça; marca e modelo se der para ler; para que "
             "serve; as especificações que dá para ver (padrão, capacidade, conectores, socket, encaixe); e um "
             "cuidado na hora de instalar ou testar. Se não tiver certeza de algo, diga que não dá para ver na foto.")
    if pc:
        texto += f" O PC do usuário é: {pc}. Diga em uma frase se a peça é compatível com esse PC, se der para saber."
    if pedido:
        texto += f" O usuário perguntou: \"{pedido}\". Responda isso primeiro."
    texto += (" Na ÚLTIMA linha escreva 'BUSCA: ' seguido de 2 a 4 palavras para procurar esse produto no catálogo "
              "de uma loja de informática (ex.: 'BUSCA: memoria ddr4 8gb'), ou 'BUSCA: nada' se não for produto de "
              "informática.")
    return texto


@ferramenta(
    "MODO OFICINA: o usuário mostra uma peça de computador para a webcam e o Jarvis explica como um técnico "
    "(o que é, para que serve, modelo, especificações, se é compatível com o PC dele e cuidados ao instalar). "
    "Use para 'modo oficina', 'que peça é essa', 'explica essa peça', 'essa memória serve no meu PC', "
    "'essa placa é compatível'.",
    {"pergunta": {"type": "string", "description": "A dúvida do usuário sobre a peça, com as palavras dele (opcional)"}},
)
def modo_oficina(pergunta=""):
    from . import camera, orcamentos, scanner, visao

    quadro = camera.foto_da_camera()
    if quadro is None:
        return "Não consegui usar a webcam (ela está ligada e livre?)."
    imagem = scanner._jpeg(quadro, largura=800)  # um pouco maior: ajuda a ler etiqueta de peça
    eventos.emitir("scan", fase="inicio", titulo="Modo oficina",
                   imagem="data:image/jpeg;base64," + base64.b64encode(imagem).decode())
    try:
        resposta = visao._perguntar_ao_modelo(imagem, montar_pergunta(pergunta, meu_pc()),
                                              contexto=CONTEXTO_OFICINA)
    except Exception as erro:
        eventos.emitir("scan", fase="fim", titulo="Modo oficina", texto="Falha na análise.")
        return f"Não consegui analisar a peça: {erro}"
    texto, busca = scanner.separar_busca(resposta)
    if not texto:
        texto = "Não consegui identificar a peça. Aproxime da câmera, com a etiqueta virada para ela e boa luz."
    if busca:
        try:
            catalogo = orcamentos.buscar_produto(busca)
            if not catalogo.startswith("Não achei"):
                texto += " No catálogo da loja: " + catalogo.split(" (Dados do backup")[0]
        except Exception:
            pass
    eventos.emitir("scan", fase="fim", titulo="Análise da peça", texto=texto)
    return texto
