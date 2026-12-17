"""
Ícone na bandeja (perto do relógio), iniciar com o Windows e tecla de atalho pra falar.
"""

import os
from pathlib import Path

PASTA_JARVIS = Path(__file__).resolve().parent.parent
NOME_ATALHO_INICIO = "Jarvis.vbs"


# ---------- iniciar com o Windows ----------

def _pasta_inicializar():
    return Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"


def inicio_automatico_ativo():
    return (_pasta_inicializar() / NOME_ATALHO_INICIO).exists()


def alternar_inicio_automatico():
    """Liga/desliga. Cria (ou apaga) um script na pasta Inicializar do Windows que abre o
    Jarvis escondido na bandeja quando você faz login."""
    arquivo = _pasta_inicializar() / NOME_ATALHO_INICIO
    if arquivo.exists():
        arquivo.unlink()
        return False
    lancador = PASTA_JARVIS / "Jarvis.vbs"
    if lancador.exists():
        # versão instalada: o Jarvis.vbs decide se abre como administrador (permissão total)
        linha = f'CreateObject("WScript.Shell").Run "wscript.exe ""{lancador}"" --bandeja", 0, False\r\n'
    else:
        bat = PASTA_JARVIS / "Jarvis HUD.bat"
        # janela 0 = sem tela preta do terminal
        linha = f'CreateObject("WScript.Shell").Run """{bat}"" --bandeja", 0, False\r\n'
    arquivo.write_text(linha, encoding="mbcs" if os.name == "nt" else "utf-8")
    return True


# ---------- tecla de atalho ----------

def registrar_atalho(tecla, funcao):
    """Ex.: 'ctrl+alt+j'. Funciona mesmo com outro programa em foco."""
    try:
        import keyboard

        keyboard.add_hotkey(tecla, funcao)
        return True
    except Exception as erro:
        print(f"(não consegui registrar o atalho {tecla}: {erro})")
        return False


# ---------- ícone ----------

def _desenhar_icone():
    from PIL import Image, ImageDraw

    tam = 64
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, tam - 3, tam - 3), fill=(3, 12, 20, 255), outline=(79, 216, 255, 255), width=3)
    d.ellipse((14, 14, tam - 15, tam - 15), outline=(79, 216, 255, 200), width=3)
    d.ellipse((23, 23, tam - 24, tam - 24), fill=(190, 245, 255, 255))
    return img


def iniciar_bandeja(ao_mostrar, ao_falar, ao_sair, atalho):
    import pystray

    def sair(icone, _item):
        icone.stop()
        ao_sair()

    menu = pystray.Menu(
        pystray.MenuItem("Mostrar / esconder o HUD", lambda i, _: ao_mostrar(), default=True),
        pystray.MenuItem(f"Falar agora ({atalho})", lambda i, _: ao_falar()),
        pystray.MenuItem("Iniciar com o Windows", lambda i, _: alternar_inicio_automatico(),
                         checked=lambda _: inicio_automatico_ativo()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Desligar o Jarvis", sair),
    )
    icone = pystray.Icon("jarvis", _desenhar_icone(), "J.A.R.V.I.S.", menu)
    icone.run_detached()
    return icone
