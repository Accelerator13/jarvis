"""
Sistema: print da tela, área de transferência, janelas, bloquear e desligar o PC.
"""

import os
import subprocess
import time
import unicodedata

from .pastas import caminho_conhecido
from .registro import ferramenta


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


# ---------- print ----------

@ferramenta("Tira um print da tela inteira e salva na pasta Imagens\\Jarvis.")
def tirar_print():
    import pyautogui

    pasta = (caminho_conhecido("imagens") or os.path.expanduser("~/Pictures")) / "Jarvis"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"print_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
    pyautogui.screenshot().save(arquivo)
    return f"Print salvo em Imagens\\Jarvis\\{arquivo.name}."


# ---------- área de transferência ----------

@ferramenta(
    "Lê o texto que está copiado na área de transferência (Ctrl+C), pra você resumir, "
    "traduzir ou explicar quando o usuário pedir."
)
def ler_area_transferencia():
    import pyperclip

    texto = (pyperclip.paste() or "").strip()
    if not texto:
        return "A área de transferência está vazia (ou não tem texto)."
    if len(texto) > 3000:
        return texto[:3000] + "\n[...texto cortado, era muito longo]"
    return texto


@ferramenta(
    "Copia um texto para a área de transferência, pro usuário colar com Ctrl+V.",
    {"texto": {"type": "string", "description": "Texto a copiar"}},
    ["texto"],
)
def copiar_texto(texto):
    import pyperclip

    pyperclip.copy(texto)
    return "Texto copiado. É só colar com Ctrl+V."


# ---------- janelas ----------

def _janelas():
    import pygetwindow as gw

    return [j for j in gw.getAllWindows() if j.title.strip() and j.visible and j.width > 50]


@ferramenta("Lista as janelas abertas no PC.")
def listar_janelas():
    titulos = sorted({j.title.strip() for j in _janelas()})
    return f"{len(titulos)} janelas abertas: " + " | ".join(titulos[:30])


def _achar_janela(nome):
    alvo = _normalizar(nome)
    janelas = _janelas()
    for j in janelas:
        if alvo in _normalizar(j.title):
            return j
    return None


@ferramenta(
    "Traz uma janela aberta para a frente, maximiza ou minimiza (ex.: 'discord', 'vs code').",
    {
        "nome": {"type": "string", "description": "Parte do título da janela"},
        "acao": {"type": "string", "enum": ["focar", "maximizar", "minimizar"],
                 "description": "O que fazer. Padrão: focar"},
    },
    ["nome"],
)
def controlar_janela(nome, acao="focar"):
    janela = _achar_janela(nome)
    if not janela:
        return f"Não achei nenhuma janela com '{nome}' no título."
    titulo = janela.title.strip()
    if acao == "minimizar":
        janela.minimize()
        return f"Janela {titulo} minimizada."
    if janela.isMinimized:
        janela.restore()
    if acao == "maximizar":
        janela.maximize()
    try:
        janela.activate()
    except Exception:  # o Windows às vezes recusa; minimizar e restaurar resolve
        janela.minimize()
        janela.restore()
    return f"Janela {titulo} {'maximizada' if acao == 'maximizar' else 'em primeiro plano'}."


@ferramenta("Minimiza todas as janelas e mostra a área de trabalho.")
def mostrar_area_de_trabalho():
    import pyautogui

    pyautogui.hotkey("win", "d")
    return "Área de trabalho à vista."


# ---------- bloquear / desligar ----------

@ferramenta("Bloqueia o PC (tela de senha do Windows). Não fecha nada.")
def bloquear_pc():
    subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
    return "PC bloqueado."


ACOES_ENERGIA = {"desligar": "/s", "reiniciar": "/r"}


def segundos_de_espera(minutos=0):
    """0 = 'agora': espera só JARVIS_DESLIGAR_SEGUNDOS (padrão 10 s) pra dar tempo de cancelar."""
    try:
        minutos = float(minutos or 0)
    except (TypeError, ValueError):
        minutos = 0
    if minutos <= 0:
        try:
            return max(0, min(600, int(os.getenv("JARVIS_DESLIGAR_SEGUNDOS", "10"))))
        except ValueError:
            return 10
    return int(min(240, minutos) * 60)


def _tempo_falado(segundos):
    if segundos < 60:
        return "agora" if segundos == 0 else f"em {segundos} segundos"
    m = segundos // 60
    return f"em {m} minuto{'s' if m > 1 else ''}"


def _prever_energia(acao="desligar", minutos=0):
    verbo = "desligar" if acao != "reiniciar" else "reiniciar"
    return True, (f"Vou {verbo} o PC {_tempo_falado(segundos_de_espera(minutos))}. "
                  "Salve o que estiver aberto. Dá pra cancelar dizendo 'cancela o desligamento'.")


@ferramenta(
    "Desliga ou reinicia ESTE computador, o PC do usuário (padrão: agora, em poucos segundos). Pede confirmação. "
    "Use para 'desliga o computador', 'desliga o PC', 'reinicia o PC em 10 minutos'.",
    {
        "acao": {"type": "string", "enum": list(ACOES_ENERGIA), "description": "desligar ou reiniciar"},
        "minutos": {"type": "number", "description": "Daqui a quantos minutos. 0 ou vazio = agora"},
    },
    perigosa=True,
    prever=_prever_energia,
)
def desligar_pc(acao="desligar", minutos=0):
    segundos = segundos_de_espera(minutos)
    subprocess.run(["shutdown", ACOES_ENERGIA.get(acao, "/s"), "/t", str(segundos)],
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return f"PC vai {'reiniciar' if acao == 'reiniciar' else 'desligar'} {_tempo_falado(segundos)}."


@ferramenta("Cancela um desligamento ou reinicialização agendados.")
def cancelar_desligamento():
    r = subprocess.run(["shutdown", "/a"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return "Desligamento cancelado." if r.returncode == 0 else "Não havia nenhum desligamento agendado."
