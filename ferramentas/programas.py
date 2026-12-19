"""
Abrir e fechar programas no Windows.

O Jarvis descobre sozinho o que está instalado, lendo:
  - os atalhos do Menu Iniciar (seu usuário e todos os usuários)
  - os atalhos da Área de Trabalho
  - os apps da Microsoft Store (WhatsApp, Spotify da Store etc.)

Ou seja: instalou um programa novo, ele já sabe abrir. Não precisa cadastrar nada.
"""

import difflib
import json
import os
import subprocess
import unicodedata
from pathlib import Path

import psutil

from .registro import ferramenta

# Jeitos de falar -> nome real do programa. Adicione os seus apelidos aqui.
APELIDOS = {
    "chrome": "google chrome",
    "vscode": "visual studio code",
    "vs code": "visual studio code",
    "code": "visual studio code",
    "lol": "league of legends",
    "low": "league of legends",  # o Whisper às vezes ouve "low" ou "lou" no lugar de "LoL"
    "lou": "league of legends",
    "liga": "league of legends",
    "cs": "counter strike 2",
    "cs2": "counter strike 2",
    "cs 2": "counter strike 2",
    "counter": "counter strike 2",
    "counter strike": "counter strike 2",
    "conter": "counter strike 2",
    "zap": "whatsapp",
    "zapzap": "whatsapp",
    "calculadora": "calculadora",
}

# "navegador" abre o primeiro destes que estiver instalado
NAVEGADORES = ["brave", "google chrome", "opera gx browser", "opera", "firefox", "microsoft edge"]

# Programas do próprio Windows que não têm atalho no Menu Iniciar
SISTEMA = {
    "explorador": "explorer",
    "explorador de arquivos": "explorer",
    "arquivos": "explorer",
    "bloco de notas": "notepad",
    "notepad": "notepad",
    "gerenciador de tarefas": "taskmgr",
    "terminal": "wt",
    "prompt de comando": "cmd",
    "painel de controle": "control",
    "configurações": "ms-settings:",
    "configuracoes": "ms-settings:",
}

# Atalhos que não são programas de verdade
IGNORAR = ("uninstall", "desinstalar", "readme", "leia-me", "help", "ajuda",
           "website", "manual", "documentation", "release notes", "license")

_indice = None


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.replace("_", " ").replace("-", " ").split())


def _pastas_de_atalhos():
    env = os.environ
    pastas = [
        Path(env.get("PROGRAMDATA", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
        Path(env.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
        Path(env.get("PUBLIC", r"C:\Users\Public")) / "Desktop",
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "OneDrive" / "Área de Trabalho",
    ]
    return [p for p in pastas if p.is_dir()]


def _apps_da_store():
    """Lista todos os apps do Menu Iniciar via PowerShell, incluindo os da Microsoft Store."""
    comando = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "Get-StartApps | ConvertTo-Json -Compress"
    )
    try:
        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command", comando],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
        apps = json.loads(saida) if saida else []
        if isinstance(apps, dict):
            apps = [apps]
        return {a["Name"]: "shell:AppsFolder\\" + a["AppID"] for a in apps if a.get("Name") and a.get("AppID")}
    except Exception:
        return {}


def _montar_indice():
    """Retorna {nome normalizado: (nome bonito, como abrir)}."""
    indice = {}

    # 1) Atalhos de verdade (.lnk, .url, .exe) têm prioridade
    for pasta in _pastas_de_atalhos():
        for arquivo in pasta.rglob("*"):
            if arquivo.suffix.lower() not in (".lnk", ".url", ".exe"):
                continue
            nome = arquivo.stem
            chave = _normalizar(nome)
            if any(p in chave for p in IGNORAR):
                continue
            indice.setdefault(chave, (nome, str(arquivo)))

    # 2) Apps da Store e o que mais estiver no Menu Iniciar
    for nome, destino in _apps_da_store().items():
        chave = _normalizar(nome)
        if any(p in chave for p in IGNORAR):
            continue
        indice.setdefault(chave, (nome, destino))

    return indice


def _obter_indice(recarregar=False):
    global _indice
    if _indice is None or recarregar:
        _indice = _montar_indice()
    return _indice


def _encontrar(pedido, indice):
    """Acha o programa mais parecido com o que foi pedido."""
    alvo = _normalizar(APELIDOS.get(_normalizar(pedido), pedido))
    if alvo in indice:
        return indice[alvo]

    candidatos = sorted(indice, key=len)  # nomes mais curtos primeiro ("discord" antes de "discord ptb")
    for chave in candidatos:
        if chave.startswith(alvo):
            return indice[chave]
    for chave in candidatos:
        if alvo in chave.split() or (len(alvo) >= 4 and alvo in chave):
            return indice[chave]

    parecidos = difflib.get_close_matches(alvo, indice.keys(), n=1, cutoff=0.75)
    return indice[parecidos[0]] if parecidos else None


def encontrar_certeiro(pedido):
    """Como _encontrar, mas sem "chute" por semelhança: só nome exato, apelido, começo do
    nome ou palavra inteira. Usado pelo atalho do cérebro, que abre sem perguntar à IA."""
    alvo = _normalizar(APELIDOS.get(_normalizar(pedido), pedido))
    if not alvo:
        return None
    if alvo in SISTEMA:
        return (pedido, SISTEMA[alvo])
    if alvo in ("navegador", "browser", "internet"):  # abre o primeiro navegador instalado
        indice = _obter_indice()
        for opcao in NAVEGADORES:
            if _normalizar(opcao) in indice:
                return indice[_normalizar(opcao)]
    for recarregar in (False, True):
        indice = _obter_indice(recarregar)
        if alvo in indice:
            return indice[alvo]
        candidatos = sorted(indice, key=len)
        for chave in candidatos:
            if chave.startswith(alvo + " ") or (len(alvo) >= 4 and chave.startswith(alvo)):
                return indice[chave]
        for chave in candidatos:
            if alvo in chave.split():
                return indice[chave]
    return None


def _abrir(destino):
    if destino.startswith("shell:AppsFolder"):
        subprocess.Popen(["explorer.exe", destino])
    elif destino.endswith(":") or destino.startswith("ms-"):
        os.startfile(destino)
    elif os.path.exists(destino):
        os.startfile(destino)
    else:
        subprocess.Popen(destino, shell=True)


@ferramenta(
    "Abre qualquer programa instalado no PC pelo nome ou apelido "
    "(ex.: 'discord', 'spotify', 'valorant', 'obs', 'whatsapp', 'vscode'). Durante o modo foco, "
    "distrações só abrem com mesmo_assim=true (quando o usuário diz 'mesmo assim').",
    {"nome": {"type": "string", "description": "Nome ou apelido do programa"},
     "mesmo_assim": {"type": "boolean", "description": "true para abrir mesmo durante o modo foco"}},
    ["nome"],
)
def abrir_programa(nome, mesmo_assim=False):
    from . import foco

    if foco.bloqueia(nome) and mesmo_assim not in (True, "true", "sim"):
        return (f"Você está no modo foco (faltam {foco.minutos_restantes()} minutos), então não abri "
                f"{nome}. Se quiser mesmo, diga 'abre {nome} mesmo assim' ou 'cancela o foco'.")
    pedido = _normalizar(nome)
    if pedido in SISTEMA:
        _abrir(SISTEMA[pedido])
        return f"Abrindo {nome}."

    if pedido in ("navegador", "browser", "internet"):
        indice = _obter_indice()
        for opcao in NAVEGADORES:
            if _normalizar(opcao) in indice:
                nome_real, destino = indice[_normalizar(opcao)]
                _abrir(destino)
                return f"Abrindo {nome_real}."

    achado = _encontrar(nome, _obter_indice())
    if not achado:  # talvez tenha instalado algo agora: procura de novo
        achado = _encontrar(nome, _obter_indice(recarregar=True))
    if not achado:
        return f"Não encontrei nenhum programa instalado chamado '{nome}'."

    nome_real, destino = achado
    _abrir(destino)
    return f"Abrindo {nome_real}."


@ferramenta(
    "Lista os programas instalados que o Jarvis sabe abrir. Use um filtro para procurar.",
    {"filtro": {"type": "string", "description": "Parte do nome para filtrar (opcional)"}},
)
def listar_programas(filtro=None):
    indice = _obter_indice(recarregar=True)
    nomes = sorted({bonito for bonito, _ in indice.values()}, key=str.lower)
    if filtro:
        f = _normalizar(filtro)
        nomes = [n for n in nomes if f in _normalizar(n)]
    if not nomes:
        return "Nenhum programa encontrado com esse filtro."
    extra = f" (mostrando 60 de {len(nomes)})" if len(nomes) > 60 else ""
    return f"{len(nomes)} programas{extra}: " + ", ".join(nomes[:60])


# ---------- Fechar ----------

PROCESSOS = {
    "google chrome": ["chrome.exe"],
    "visual studio code": ["code.exe"],
    "league of legends": ["leagueclient.exe", "league of legends.exe", "leagueclientux.exe"],
    "valorant": ["valorant-win64-shipping.exe", "valorant.exe"],
    "whatsapp": ["whatsapp.exe", "whatsapp.root.exe"],
    "obs studio": ["obs64.exe"],
    "obs": ["obs64.exe"],
    "calculadora": ["calculatorapp.exe"],
    "bloco de notas": ["notepad.exe"],
    "steam": ["steam.exe"],
    "discord": ["discord.exe"],
    "spotify": ["spotify.exe"],
}

# Nunca fecha processos que fazem o Windows (ou o próprio Jarvis) funcionar
PROTEGIDOS = {"explorer.exe", "python.exe", "pythonw.exe", "ollama.exe", "ollama app.exe",
              "svchost.exe", "csrss.exe", "winlogon.exe", "dwm.exe", "lsass.exe", "services.exe"}


def _compacto(texto):
    return _normalizar(texto).replace(" ", "").replace(".exe", "")


@ferramenta(
    "Fecha um programa aberto pelo nome ou apelido.",
    {"nome": {"type": "string", "description": "Nome ou apelido do programa"}},
    ["nome"],
)
def fechar_programa(nome):
    alvo = _normalizar(APELIDOS.get(_normalizar(nome), nome))
    nomes_exatos = set(PROCESSOS.get(alvo, []))
    alvo_compacto = _compacto(alvo)
    pasta_windows = os.environ.get("WINDIR", r"C:\Windows").lower()

    fechados = set()
    for p in psutil.process_iter(["name", "exe", "pid"]):
        nome_proc = (p.info["name"] or "").lower()
        exe = (p.info["exe"] or "").lower()
        if not nome_proc or nome_proc in PROTEGIDOS or p.info["pid"] == os.getpid():
            continue
        if exe.startswith(pasta_windows) and nome_proc not in nomes_exatos:
            continue  # não mexe em programas do sistema, a menos que pedido explicitamente

        bate = (
            nome_proc in nomes_exatos
            or (len(alvo_compacto) >= 3 and alvo_compacto in _compacto(nome_proc))
            or (len(alvo_compacto) >= 4 and alvo_compacto in exe.replace(" ", ""))
        )
        if bate:
            try:
                p.terminate()
                fechados.add(p.info["name"])
            except psutil.Error:
                pass

    if not fechados:
        return f"{nome} não parece estar aberto."
    return f"{nome} fechado ({', '.join(sorted(fechados))})."
