"""
Atualização automática (só na versão instalada pelo Jarvis-Setup.exe).

Uma vez por dia, ao abrir, o Jarvis olha a última versão publicada em
github.com/Accelerator13/jarvis/releases. Se houver uma mais nova, ele avisa:
"Senhor, há uma atualização disponível: versão 1.1.0. Quer que eu instale?"
e só instala depois do seu "sim".

Para instalar, ele baixa o instalador oficial do GitHub, fecha, roda o instalador em
modo silencioso (mantendo suas opções e seus dados) e abre de novo sozinho.

A cópia de desenvolvimento (rodando pelo código, sem versao.txt) nunca se atualiza sozinha:
nela você usa o git. No .env: JARVIS_ATUALIZAR=0 desliga a checagem.
"""

import json
import os
import re
import subprocess
import tempfile
import threading
from datetime import date
from pathlib import Path

import requests

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_VERSAO = PASTA / "versao.txt"  # escrito pelo instalador
ARQ_ESTADO = PASTA / "estado.json"
API = "https://api.github.com/repos/Accelerator13/jarvis/releases/latest"
ORIGEM_PERMITIDA = "https://github.com/Accelerator13/jarvis/releases/download/"


def versao_instalada():
    try:
        texto = ARQ_VERSAO.read_text(encoding="utf-8").strip()
        return texto if re.fullmatch(r"\d+\.\d+\.\d+", texto) else None
    except OSError:
        return None


def _numeros(versao):
    return tuple(int(x) for x in versao.lstrip("v").split("."))


def mais_nova(remota, local):
    try:
        return _numeros(remota) > _numeros(local)
    except (ValueError, AttributeError):
        return False


def ultima_publicada():
    """{'versao': '1.1.0', 'url': ..., 'novidades': ...} ou None."""
    r = requests.get(API, timeout=10, headers={"Accept": "application/vnd.github+json",
                                                "User-Agent": "Jarvis"})
    r.raise_for_status()
    dados = r.json()
    instalador = next((a for a in dados.get("assets", [])
                       if a.get("name", "").lower().endswith(".exe")), None)
    if not instalador:
        return None
    url = instalador.get("browser_download_url", "")
    if not url.startswith(ORIGEM_PERMITIDA):  # só aceita o instalador do repositório oficial
        return None
    return {"versao": dados.get("tag_name", "").lstrip("v"), "url": url,
            "tamanho_mb": instalador.get("size", 0) / 2**20}


def _ler_estado():
    try:
        return json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def checar_no_inicio():
    """Devolve a versão nova (dict) se for para avisar hoje; senão None. Nunca lança erro."""
    if os.getenv("JARVIS_ATUALIZAR", "1") == "0":
        return None
    local = versao_instalada()
    if not local:
        return None
    estado = _ler_estado()
    hoje = date.today().isoformat()
    if estado.get("atualizacao_checada") == hoje:
        return None
    try:
        nova = ultima_publicada()
    except Exception:
        return None
    estado["atualizacao_checada"] = hoje
    try:
        ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    except OSError:
        pass
    return nova if nova and mais_nova(nova["versao"], local) else None


def _prever(**_):
    local = versao_instalada()
    if not local:
        return False, ("Esta cópia do Jarvis roda pelo código, não pelo instalador. "
                       "Para atualizar, use o git (Pull no GitHub Desktop).")
    try:
        nova = ultima_publicada()
    except Exception as erro:
        return False, f"Não consegui ver se há versão nova agora ({erro})."
    if not nova or not mais_nova(nova["versao"], local):
        return False, f"Você já está na versão mais recente ({local})."
    return True, (f"Vou baixar a versão {nova['versao']} ({nova['tamanho_mb']:.0f} MB), fechar o Jarvis, "
                  f"instalar mantendo suas configurações e abrir de novo. Você está na {local}.")


def _executar_instalador(caminho):
    """Espera este Jarvis fechar, roda o instalador em silêncio (ele reabre o Jarvis no fim)."""
    script = (
        f"$p = {os.getpid()}; "
        "while (Get-Process -Id $p -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 500 }; "
        f"Start-Process -FilePath '{caminho}' -ArgumentList '/SILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait"
    )
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
         "-Command", script],
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0),
        close_fds=True,
    )


@ferramenta(
    "Atualiza o Jarvis para a última versão publicada no GitHub (baixa o instalador oficial, fecha, "
    "instala e abre de novo). Pede confirmação. Use para 'atualiza o Jarvis', 'tem versão nova?'.",
    perigosa=True,
    prever=_prever,
)
def atualizar_jarvis():
    if os.name != "nt":
        return "A atualização automática só funciona no Windows."
    nova = ultima_publicada()
    if not nova:
        return "Não achei o instalador da última versão."
    destino = Path(tempfile.gettempdir()) / f"Jarvis-Setup-{nova['versao']}.exe"
    with requests.get(nova["url"], stream=True, timeout=30) as r:
        r.raise_for_status()
        with open(destino, "wb") as arquivo:
            for pedaco in r.iter_content(1 << 20):
                arquivo.write(pedaco)
    _executar_instalador(destino)
    # fecha logo depois de responder, para o instalador poder trocar os arquivos
    threading.Timer(6, lambda: os._exit(0)).start()
    return f"Baixei a versão {nova['versao']}. Vou fechar para instalar e já volto."


@ferramenta("Diz qual versão do Jarvis está instalada e se existe uma mais nova.")
def versao_do_jarvis():
    local = versao_instalada()
    if not local:
        return "Esta cópia roda pelo código (sem número de versão do instalador)."
    try:
        nova = ultima_publicada()
    except Exception:
        return f"Versão instalada: {local}. Não consegui consultar o GitHub agora."
    if nova and mais_nova(nova["versao"], local):
        return f"Versão instalada: {local}. Já existe a {nova['versao']}: diga 'atualiza o Jarvis'."
    return f"Versão {local}, a mais recente."
