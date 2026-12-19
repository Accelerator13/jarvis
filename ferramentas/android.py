"""
Celular Android pelo PC, com o ADB (as ferramentas oficiais do Android, de graça).

Preparar uma vez: no celular, Opções do desenvolvedor > Depuração USB (ou Depuração por Wi-Fi) e
autorizar o PC. O ADB vem nas "platform-tools" do Android (o instalador do Jarvis não traz):
coloque a pasta em C:\\platform-tools ou aponte JARVIS_ADB para o adb.exe.

"Jarvis, lê as notificações do celular" / "quanto de bateria tem o celular?" /
"manda esse arquivo para o celular" / "tira um print do celular"
"""

import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from .registro import ferramenta

SEM_ADB = ("Não achei o ADB. Baixe as 'platform-tools' do Android (site developer.android.com), descompacte "
           "em C:\\platform-tools e ligue a Depuração USB no celular. O passo a passo está no GUIA.")


def _adb():
    candidatos = [os.getenv("JARVIS_ADB", ""), shutil.which("adb") or "",
                  r"C:\platform-tools\adb.exe",
                  os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe")]
    return next((c for c in candidatos if c and os.path.exists(c)), None)


def _rodar(*argumentos, tempo=15, binario=False):
    adb = _adb()
    if not adb:
        raise FileNotFoundError(SEM_ADB)
    resultado = subprocess.run([adb, *argumentos], capture_output=True, timeout=tempo,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if resultado.returncode != 0:
        erro = resultado.stderr.decode("utf-8", "replace").strip()
        if "no devices" in erro or "not found" in erro:
            raise ConnectionError("nenhum celular conectado (ligou a Depuração USB e autorizou o PC?)")
        if "unauthorized" in erro:
            raise ConnectionError("o celular ainda não autorizou este PC: desbloqueie a tela e toque em Permitir")
        raise RuntimeError(erro or "o ADB falhou")
    return resultado.stdout if binario else resultado.stdout.decode("utf-8", "replace")


def _tentar(funcao):
    try:
        return funcao()
    except (FileNotFoundError, ConnectionError, RuntimeError, subprocess.TimeoutExpired) as erro:
        return f"Celular: {erro}"


def ler_notificacoes(texto_dumpsys, quantidade=6):
    """Saída do 'dumpsys notification --noredact' -> [(app, título, texto)] sem repetir."""
    vistas, saida = set(), []
    app = None
    titulo = None
    for linha in texto_dumpsys.splitlines():
        m = re.search(r"NotificationRecord\(.*?pkg=([\w.]+)", linha)
        if m:
            app, titulo = m.group(1), None
            continue
        m = re.search(r"android\.title=(?:String \()?(.+?)\)?\s*$", linha)
        if m:
            titulo = m.group(1).strip()
            continue
        m = re.search(r"android\.text=(?:String \()?(.+?)\)?\s*$", linha)
        if m and titulo and app:
            texto = m.group(1).strip()
            chave = (app, titulo, texto)
            if chave not in vistas and not app.startswith(("android", "com.android.systemui")):
                vistas.add(chave)
                saida.append(chave)
            titulo = None
    return saida[:quantidade]


def _nome_app(pacote):
    conhecidos = {"com.whatsapp": "WhatsApp", "com.instagram.android": "Instagram", "com.google.android.gm": "Gmail",
                  "com.discord": "Discord", "org.telegram.messenger": "Telegram", "com.linkedin.android": "LinkedIn",
                  "com.nu.production": "Nubank", "com.google.android.youtube": "YouTube"}
    return conhecidos.get(pacote, pacote.split(".")[-1].capitalize())


@ferramenta(
    "Lê as últimas notificações do celular Android (precisa do ADB e da depuração USB). Use para 'lê as "
    "notificações do celular', 'chegou alguma mensagem no celular?'.",
)
def notificacoes_do_celular():
    def ler():
        itens = ler_notificacoes(_rodar("shell", "dumpsys", "notification", "--noredact", tempo=20))
        if not itens:
            return "Nenhuma notificação no celular."
        return "Notificações do celular: " + "; ".join(f"{_nome_app(a)}: {t} - {x}" for a, t, x in itens) + "."
    return _tentar(ler)


@ferramenta("Diz a bateria e o modelo do celular Android conectado. Use para 'quanto de bateria tem o celular?'.")
def status_do_celular():
    def ler():
        bateria = _rodar("shell", "dumpsys", "battery")
        nivel = re.search(r"level:\s*(\d+)", bateria)
        carregando = re.search(r"(AC|USB|Wireless) powered:\s*true", bateria)
        modelo = _rodar("shell", "getprop", "ro.product.model").strip()
        texto = f"{modelo or 'Celular'}: bateria em {nivel.group(1) if nivel else '?'}%"
        return texto + (", carregando." if carregando else ".")
    return _tentar(ler)


@ferramenta(
    "Manda um arquivo do PC para a pasta Download do celular Android. Use para 'manda esse arquivo para o "
    "celular'. Se o usuário não disser o caminho, use o último arquivo da pasta Downloads do PC.",
    {"caminho": {"type": "string", "description": "Caminho do arquivo no PC (opcional)"}},
)
def mandar_para_o_celular(caminho=""):
    def mandar():
        arquivo = Path(caminho).expanduser() if caminho else None
        if not arquivo or not arquivo.is_file():
            pasta = Path.home() / "Downloads"
            recentes = sorted((p for p in pasta.glob("*") if p.is_file()), key=lambda p: p.stat().st_mtime)
            if not recentes:
                return "Não achei arquivo para mandar."
            arquivo = recentes[-1]
        _rodar("push", str(arquivo), f"/sdcard/Download/{arquivo.name}", tempo=300)
        return f"Mandei {arquivo.name} para a pasta Download do celular."
    return _tentar(mandar)


@ferramenta("Tira um print da tela do celular Android e salva no PC (Imagens). Use para 'tira um print do celular'.")
def print_do_celular():
    def tirar():
        imagem = _rodar("exec-out", "screencap", "-p", binario=True, tempo=20)
        pasta = Path.home() / "Pictures"
        pasta = pasta if pasta.exists() else Path.home()
        destino = pasta / f"Celular {datetime.now():%Y-%m-%d %H-%M-%S}.png"
        destino.write_bytes(imagem)
        os.startfile(destino) if os.name == "nt" else None
        return f"Print do celular salvo em Imagens ({destino.name})."
    return _tentar(tirar)
