"""
Projetos: acha as pastas dos seus projetos e abre no VS Code.

Por padrão procura na Área de Trabalho, Documentos e em pastas comuns de projeto.
Pra adicionar outras, coloque no .env (separadas por ;):
    JARVIS_PROJETOS=C:\\Users\\User\\Projetos;D:\\Dev
"""

import difflib
import os
import shutil
import subprocess
import unicodedata
from pathlib import Path

from .pastas import caminho_conhecido
from .registro import ferramenta

IGNORAR = {"node_modules", "venv", ".venv", "__pycache__", "desktop.ini"}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.replace("_", " ").replace("-", " ").replace(".", " ").split())


def _raizes():
    home = Path.home()
    raizes = [caminho_conhecido("area de trabalho"), caminho_conhecido("documentos"),
              home / "Projetos", home / "projetos", home / "projects", home / "dev",
              home / "source" / "repos", home / "Documents" / "GitHub"]
    extras = os.getenv("JARVIS_PROJETOS", "")
    raizes += [Path(p.strip()) for p in extras.split(";") if p.strip()]
    vistas, saida = set(), []
    for r in raizes:
        if r and r.is_dir() and str(r).lower() not in vistas:
            vistas.add(str(r).lower())
            saida.append(r)
    return saida


def encontrar_projetos():
    projetos = {}
    for raiz in _raizes():
        try:
            for pasta in raiz.iterdir():
                if pasta.is_dir() and not pasta.name.startswith(".") and pasta.name not in IGNORAR:
                    projetos.setdefault(_normalizar(pasta.name), pasta)
        except OSError:
            continue
    return projetos


def _melhor(pedido, projetos):
    alvo = _normalizar(pedido)
    for termo in ("projeto ", "o projeto ", "pasta "):
        if alvo.startswith(termo):
            alvo = alvo[len(termo):]
    if alvo in projetos:
        return projetos[alvo]
    nomes = sorted(projetos, key=len)
    for n in nomes:
        if n.startswith(alvo) or alvo in n:
            return projetos[n]
    compactos = {n.replace(" ", ""): n for n in nomes}
    alvo_c = alvo.replace(" ", "")
    for c, n in compactos.items():
        if alvo_c and (c.startswith(alvo_c) or alvo_c in c):
            return projetos[n]
    parecido = difflib.get_close_matches(alvo, nomes, n=1, cutoff=0.6)
    return projetos[parecido[0]] if parecido else None


@ferramenta(
    "Abre a pasta de um projeto de programação do usuário no VS Code (ex.: 'coach lol', 'jarvis').",
    {"nome": {"type": "string", "description": "Nome ou parte do nome do projeto"}},
    ["nome"],
)
def abrir_projeto(nome):
    pasta = _melhor(nome, encontrar_projetos())
    if not pasta:
        return f"Não achei nenhum projeto parecido com '{nome}'. Use listar_projetos pra ver os que eu conheço."
    code = shutil.which("code") or shutil.which("code.cmd")
    if code:
        subprocess.Popen([code, str(pasta)], shell=False)
        return f"Abrindo o projeto {pasta.name} no VS Code."
    os.startfile(str(pasta))
    return f"Não achei o VS Code, então abri a pasta {pasta.name} no Explorador."


@ferramenta("Lista as pastas de projetos que o Jarvis encontrou no PC.")
def listar_projetos():
    projetos = encontrar_projetos()
    if not projetos:
        return "Não encontrei pastas de projeto."
    nomes = sorted({p.name for p in projetos.values()}, key=str.lower)
    return f"{len(nomes)} projetos: " + ", ".join(nomes[:50])
