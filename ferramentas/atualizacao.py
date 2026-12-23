"""
Atualização automática (só na versão instalada pelo Jarvis-Setup.exe).

Ao abrir e depois a cada 30 minutos, o Jarvis olha a última versão publicada em
github.com/Accelerator13/jarvis/releases. Se houver uma mais nova, ele avisa por voz, no HUD
(com os botões "Atualizar agora" e "Depois") e no celular, já falando as novidades:
"Senhor, há uma atualização: versão 1.8.0. Novidades: modo oficina... Quer que eu instale?"
e só instala depois do seu "sim". Cada versão é anunciada no máximo uma vez por dia.
Depois de atualizar, ao abrir ele conta o que mudou.

As versões saem sozinhas: um push que muda o NOVIDADES.md com uma versão nova no topo faz o
GitHub Actions rodar os testes, gerar o instalador e publicar.

Para instalar, ele baixa o instalador oficial do GitHub, fecha, roda o instalador em
modo silencioso (mantendo suas opções e seus dados) e abre de novo sozinho.

A cópia de desenvolvimento (rodando pelo código, sem versao.txt) nunca se atualiza sozinha:
nela você usa o git. No .env: JARVIS_ATUALIZAR=0 desliga a checagem e
JARVIS_ATUALIZAR_MIN=30 muda de quanto em quanto tempo ele olha (em minutos).
"""

import base64
import logging
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from datetime import date
from pathlib import Path

import requests

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_VERSAO = PASTA / "versao.txt"  # escrito pelo instalador
ARQ_ESTADO = PASTA / "estado.json"
ARQ_NOVIDADES = PASTA / "NOVIDADES.md"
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
            "tamanho_mb": instalador.get("size", 0) / 2**20,
            "novidades": novidades_do_texto(dados.get("body") or "")}


def _limpar_item(linha):
    texto = re.sub(r"^\s*[-*•]\s+", "", linha)
    texto = re.sub(r"[*_`]", "", texto)               # sem markdown na voz
    texto = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", texto)  # [texto](link) -> texto
    return texto.strip()


def novidades_do_texto(texto, versao=None):
    """Itens da lista de novidades. Nas notas do GitHub: a seção '## Novidades'.
    No NOVIDADES.md: a seção '## <versao>' (ou a primeira, sem versao)."""
    itens, dentro = [], False
    for linha in (texto or "").splitlines():
        cabecalho = re.match(r"^##\s+(.*)", linha)
        if cabecalho:
            if dentro:
                break
            titulo = cabecalho.group(1).strip().lower()
            if versao:
                dentro = versao in titulo
            else:
                dentro = titulo.startswith("novidades") or bool(re.match(r"v?\d+\.\d+\.\d+", titulo))
            continue
        if dentro and re.match(r"^\s*[-*•]\s+", linha):
            item = _limpar_item(linha)
            if item:
                itens.append(item)
    return itens


def resumo_das_novidades(itens, maximo=3):
    """Os primeiros itens, cada um só até o primeiro ':' (para falar rápido)."""
    curtos = [i.split(":")[0].rstrip(".") for i in itens[:maximo]]
    if not curtos:
        return ""
    extra = f" e mais {len(itens) - maximo}" if len(itens) > maximo else ""
    return "Novidades: " + "; ".join(curtos) + extra + "."


def _ler_estado():
    try:
        return json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _salvar_estado(estado):
    try:
        ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    except OSError:
        pass


def checar_versao_nova(hoje=None):
    """A versão nova (dict) se for para avisar agora; senão None. Nunca lança erro.
    Cada versão é anunciada no máximo uma vez por dia (se você disser 'depois', ele lembra amanhã)."""
    if os.getenv("JARVIS_ATUALIZAR", "1") == "0":
        return None
    local = versao_instalada()
    if not local:
        return None
    try:
        nova = ultima_publicada()
    except Exception:
        return None
    if not nova or not mais_nova(nova["versao"], local):
        return None
    hoje = hoje or date.today().isoformat()
    marca = f"{nova['versao']}|{hoje}"
    estado = _ler_estado()
    if estado.get("atualizacao_avisada") == marca:
        return None
    estado["atualizacao_avisada"] = marca
    _salvar_estado(estado)
    return nova


checar_no_inicio = checar_versao_nova  # nome antigo


def frase_de_aviso(nova, nome="senhor"):
    texto = f"{nome}, há uma atualização disponível: versão {nova['versao']}."
    resumo = resumo_das_novidades(nova.get("novidades") or [])
    if resumo:
        texto += f" {resumo}"
    return texto + " Quer que eu instale agora?"


def recem_atualizado():
    """Logo depois de uma atualização: 'Atualização concluída...' com as novidades (uma vez). Senão None."""
    local = versao_instalada()
    if not local:
        return None
    estado = _ler_estado()
    anterior = estado.get("versao_anunciada")
    if anterior == local:
        return None
    estado["versao_anunciada"] = local
    _salvar_estado(estado)
    if not anterior:  # primeira vez que abre com este recurso: só guarda a versão
        return None
    try:
        itens = novidades_do_texto(ARQ_NOVIDADES.read_text(encoding="utf-8"), local)
    except OSError:
        itens = []
    resumo = resumo_das_novidades(itens)
    return f"Atualização concluída: agora estou na versão {local}." + (f" {resumo}" if resumo else "")


ao_ter_versao_nova = []  # o modo voz registra: recebe o dict da versão nova
_vigia = {"thread": None}


def iniciar_vigia(espera_inicial=20):
    """Olha o GitHub ao abrir e depois a cada JARVIS_ATUALIZAR_MIN minutos (padrão 30)."""
    if _vigia["thread"] is not None or not versao_instalada() or os.getenv("JARVIS_ATUALIZAR", "1") == "0":
        return

    def laco():
        time.sleep(espera_inicial)
        while True:
            nova = checar_versao_nova()
            if nova:
                for funcao in list(ao_ter_versao_nova):
                    try:
                        funcao(nova)
                    except Exception:
                        pass
            minutos = max(5.0, float(os.getenv("JARVIS_ATUALIZAR_MIN", "30") or 30))
            time.sleep(minutos * 60)

    _vigia["thread"] = threading.Thread(target=laco, daemon=True, name="vigia-atualizacao")
    _vigia["thread"].start()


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


log = logging.getLogger("jarvis")
ARQ_LOG_INSTALADOR = Path(tempfile.gettempdir()) / "Jarvis-Setup.log"
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def _ps(texto):
    """Texto dentro de aspas simples do PowerShell."""
    return str(texto).replace("'", "''")


def script_do_instalador(caminho, pid, log=None):
    """Espera o Jarvis (pid) fechar e roda o instalador em silêncio. O instalador reabre o Jarvis no fim."""
    log = log or ARQ_LOG_INSTALADOR
    return (
        f"$p = {int(pid)}; "
        "while (Get-Process -Id $p -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 500 }; "
        f"Start-Process -FilePath '{_ps(caminho)}' "
        f"-ArgumentList '/SILENT','/SUPPRESSMSGBOXES','/NORESTART','/LOG=\"{_ps(log)}\"' -Wait"
    )


def comando_fora_da_tarefa(script):
    """O Jarvis com "permissão total" roda dentro de uma tarefa agendada, e o Windows mata tudo o que a tarefa
    abriu quando ela termina (inclusive quem ia rodar o instalador). Criar o processo pelo WMI
    (Win32_Process.Create) deixa ele fora dessa tarefa, e ele sobrevive ao Jarvis fechar."""
    codificado = base64.b64encode(script.encode("utf-16-le")).decode()
    linha = ("powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden "
             f"-EncodedCommand {codificado}")
    return ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
            f"-Arguments @{{CommandLine='{linha}'}}; Write-Output $r.ReturnValue")


def _executar_instalador(caminho):
    """Agenda a instalação para depois que este Jarvis fechar. True se deu certo."""
    script = script_do_instalador(caminho, os.getpid())
    try:
        saida = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
             "-Command", comando_fora_da_tarefa(script)],
            capture_output=True, text=True, timeout=40, creationflags=CREATE_NO_WINDOW,
        )
        if saida.stdout.strip().splitlines()[-1:] == ["0"]:
            log.info("ATUALIZACAO: instalador agendado pelo WMI (%s)", caminho)
            return True
        log.warning("ATUALIZACAO: WMI recusou (%s %s)", saida.stdout.strip(), saida.stderr.strip()[:200])
    except Exception as erro:
        log.warning("ATUALIZACAO: WMI falhou: %s", erro)
    # Plano B: tenta sair da tarefa direto pelo Windows (funciona quando a tarefa permite)
    for flags in (CREATE_BREAKAWAY_FROM_JOB | DETACHED_PROCESS | CREATE_NO_WINDOW, DETACHED_PROCESS | CREATE_NO_WINDOW):
        try:
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                 "-Command", script],
                creationflags=flags, close_fds=True,
            )
            log.info("ATUALIZACAO: instalador agendado pelo plano B (flags %s)", hex(flags))
            return True
        except OSError:
            continue
    return False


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
    if not _executar_instalador(destino):
        return (f"Baixei a versão {nova['versao']}, mas o Windows não deixou eu rodar o instalador. "
                f"Abra este arquivo para instalar: {destino}")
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
        resumo = resumo_das_novidades(nova.get("novidades") or [])
        return (f"Versão instalada: {local}. Já existe a {nova['versao']}." + (f" {resumo}" if resumo else "")
                + " Diga 'atualiza o Jarvis'.")
    return f"Versão {local}, a mais recente."
