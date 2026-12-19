"""
Escrever por você: "Jarvis, escreve uma resposta educada dizendo que chego às 8".

O Jarvis escreve o texto e cola onde o cursor estava (WhatsApp Web, e-mail, Word, VS Code...).
Ele lembra qual foi a última janela que você usou ANTES de falar com ele (para não colar no
próprio HUD), cola com Ctrl+V e devolve a área de transferência como estava.
Ele NUNCA aperta Enter: quem envia é você, depois de conferir.
"""

import os
import threading
import time

from .registro import ferramenta

_ultima = {"janela": None, "titulo": ""}
_rastreando = False


def _user32():
    import ctypes

    return ctypes.windll.user32


def _titulo(hwnd):
    import ctypes

    u = _user32()
    tamanho = u.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(tamanho + 1)
    u.GetWindowTextW(hwnd, buffer, tamanho + 1)
    return buffer.value


def _do_jarvis(hwnd):
    """Janelas do próprio Jarvis (HUD e o terminal dele) não contam como destino."""
    import ctypes

    pid = ctypes.c_ulong()
    _user32().GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    console = ctypes.windll.kernel32.GetConsoleWindow()
    return pid.value == os.getpid() or (console and hwnd == console)


def _rastrear():
    while True:
        try:
            hwnd = _user32().GetForegroundWindow()
            if hwnd and not _do_jarvis(hwnd):
                titulo = _titulo(hwnd)
                if titulo.strip():
                    _ultima.update(janela=hwnd, titulo=titulo)
        except Exception:
            pass
        time.sleep(0.4)


def iniciar_rastreio():
    """Começa a lembrar qual janela você está usando (só no Windows)."""
    global _rastreando
    if os.name == "nt" and not _rastreando:
        _rastreando = True
        threading.Thread(target=_rastrear, daemon=True).start()


def _focar(hwnd):
    u = _user32()
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)  # restaura se estiver minimizada
    # o Windows só deixa trocar o foco depois de uma tecla: um "Alt" solto resolve
    u.keybd_event(0x12, 0, 0, 0)
    u.keybd_event(0x12, 0, 2, 0)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.25)
    return u.GetForegroundWindow() == hwnd


def _colar():
    u = _user32()
    u.keybd_event(0x11, 0, 0, 0)       # Ctrl
    u.keybd_event(0x56, 0, 0, 0)       # V
    u.keybd_event(0x56, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)


@ferramenta(
    "Escreve um texto onde o cursor do usuário estava (no programa que ele usava antes de falar com o "
    "Jarvis): mensagens, e-mails, respostas, códigos. Passe o TEXTO FINAL e completo, pronto para "
    "colar, sem explicações nem aspas em volta. Nunca envia: o usuário confere e aperta Enter. "
    "Use para 'escreve...', 'digita...', 'responde dizendo que...'. NUNCA use para comandos como "
    "'abrir o navegador', 'fechar', 'tocar': para isso existem outras ferramentas.",
    {"texto": {"type": "string", "description": "O texto final, exatamente como deve aparecer"}},
    ["texto"],
)
def digitar_texto(texto):
    import pyperclip

    texto = str(texto or "").strip().strip('"“”')
    if not texto:
        return "Não tenho o que escrever."
    if os.name != "nt":
        return "Escrever em outros programas só funciona no Windows."
    alvo, titulo = _ultima["janela"], _ultima["titulo"]
    if not alvo:
        return "Clique no lugar onde quer o texto e me peça de novo."
    anterior = None
    try:
        anterior = pyperclip.paste()
    except Exception:
        pass
    pyperclip.copy(texto)
    if not _focar(alvo):
        return (f"Não consegui voltar para '{titulo}'. Deixei o texto copiado: é só colar com Ctrl+V.")
    _colar()
    time.sleep(0.4)
    if anterior is not None:
        try:
            pyperclip.copy(anterior)  # devolve o que você tinha copiado antes
        except Exception:
            pass
    resumo = texto if len(texto) <= 80 else texto[:77] + "..."
    return f"Escrevi em '{titulo}': {resumo} (não enviei: confira e aperte Enter)."
