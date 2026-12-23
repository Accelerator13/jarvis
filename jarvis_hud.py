"""
J.A.R.V.I.S. - Fase 3 (HUD)

Abre a interface estilo Homem de Ferro numa janela própria e liga o modo voz por trás.

Rode com:        python jarvis_hud.py
Demonstração:    python jarvis_hud.py --demo   (sem microfone e sem IA, só o visual)
No navegador:    python jarvis_hud.py --navegador
Escondido:       python jarvis_hud.py --bandeja (abre só o ícone perto do relógio)

Fechar a janela (X) só esconde o HUD: o Jarvis continua ouvindo. Pra desligar de vez,
use "Desligar o Jarvis" no ícone perto do relógio, ou diga "pode desligar".
"""

import os
import shutil
import subprocess
import sys
import threading
import traceback
import webbrowser

from hud import telemetria
from hud.servidor import Hud


def nucleo(hud, demo):
    """Roda o Jarvis. Devolve True se terminou normalmente (ex.: 'pode desligar')."""
    try:
        if demo:
            from hud import demo as modo_demo

            modo_demo.rodar(hud)
            return True
        import jarvis_voz

        return jarvis_voz.main(hud=hud) is not False
    except Exception as erro:
        traceback.print_exc()
        hud.aviso(f"Erro: {type(erro).__name__}: {erro}")
        hud.estado("iniciando", "Erro: veja o terminal")
        return False


def abrir_no_navegador(url):
    """Abre em 'modo aplicativo' (sem abas nem barra) no Brave, Chrome ou Edge, se tiver."""
    candidatos = [
        r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%PROGRAMFILES%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        r"%PROGRAMFILES(X86)%\Microsoft\Edge\Application\msedge.exe",
    ]
    for caminho in candidatos:
        caminho = os.path.expandvars(caminho)
        if os.path.exists(caminho):
            subprocess.Popen([caminho, f"--app={url}", "--window-size=1440,900"])
            return
    for nome in ("brave", "chrome", "msedge", "chromium"):
        if shutil.which(nome):
            subprocess.Popen([shutil.which(nome), f"--app={url}"])
            return
    webbrowser.open(url)


def main():
    demo = "--demo" in sys.argv
    celular = os.getenv("JARVIS_CELULAR", "1") != "0"
    hud = Hud(celular=celular)
    url = hud.iniciar()
    try:
        from ferramentas import painel

        painel.endereco["base"] = url
    except Exception:
        pass
    if hud.url_celular():
        print("Celular: escaneie o QR code no HUD (botão do celular, no topo).")
    telemetria.iniciar(hud)
    print(f"HUD rodando em {url}")

    webview = None
    if "--navegador" not in sys.argv:
        try:
            import webview  # pywebview: janela própria, sem cara de navegador
        except ImportError:
            print("pywebview não instalado: abrindo no navegador.")

    if webview:
        from config import ATALHO
        from hud import bandeja

        escondido = "--bandeja" in sys.argv
        janela = webview.create_window(
            "J.A.R.V.I.S.", url, width=1440, height=900, min_size=(1000, 640),
            background_color="#02060b", text_select=True, hidden=escondido,
        )
        estado = {"visivel": not escondido, "saindo": False}

        class Api:
            def tela_cheia(self):
                janela.toggle_fullscreen()

        janela.expose(Api().tela_cheia)

        def mostrar_ou_esconder():
            if estado["visivel"]:
                janela.hide()
            else:
                janela.show()
                janela.restore()
            estado["visivel"] = not estado["visivel"]

        def sair():
            estado["saindo"] = True
            try:
                from ferramentas import coach

                coach.parar()
            except Exception:
                pass
            janela.destroy()

        def ao_fechar():
            if estado["saindo"]:
                return True
            # o X só esconde; o Jarvis continua rodando na bandeja.
            # (esconde logo depois, fora do evento, pra não travar a janela)
            threading.Timer(0.05, janela.hide).start()
            estado["visivel"] = False
            return False

        janela.events.closing += ao_fechar

        # Modo combate: janelinha transparente, sem borda e sempre por cima do jogo (canto superior direito)
        combate = {"janela": None}

        def alternar_combate(ligar):
            if ligar and combate["janela"] is None:
                largura = 260
                try:
                    tela = webview.screens[0]
                    x = tela.width - largura - 20
                except Exception:
                    x = 1600
                opcoes = dict(width=largura, height=190, x=x, y=60, frameless=True, on_top=True,
                              easy_drag=True, background_color="#02060b")
                endereco = url.rstrip("/") + "/combate.html"
                try:  # focus=False: clicar no painel não tira o foco do jogo (pywebview mais novo)
                    combate["janela"] = webview.create_window("Jarvis Combate", endereco, focus=False, **opcoes)
                except TypeError:
                    combate["janela"] = webview.create_window("Jarvis Combate", endereco, **opcoes)
            elif not ligar and combate["janela"] is not None:
                combate["janela"].destroy()
                combate["janela"] = None

        from ferramentas import lol

        lol.ao_combate.append(alternar_combate)
        icone = None
        try:
            icone = bandeja.iniciar_bandeja(mostrar_ou_esconder, hud.pedir_ativacao, sair, ATALHO.upper())
        except Exception as erro:  # sem bandeja, o X volta a fechar de verdade
            print(f"(sem ícone na bandeja: {erro})")
            estado["saindo"] = True

        def alvo():
            if nucleo(hud, demo):
                sair()

        webview.start(alvo)
        if icone:
            icone.stop()
    else:
        abrir_no_navegador(url)
        nucleo(hud, demo)
        input("\nPressione Enter para fechar o servidor do HUD...")
    os._exit(0)


if __name__ == "__main__":
    main()
