"""
"Jarvis, status dos projetos": cartões holográficos com cada projeto do GitHub (último commit,
CI passando ou falhando, última versão e estrelas), e um resumo falado.

Usa a API pública do GitHub (sem chave: 60 consultas por hora, e cada consulta fica guardada
por 2 minutos). No .env:
    JARVIS_GITHUB_USUARIO=Accelerator13
    JARVIS_PROJETOS=jarvis,coach-lol,jarvis-painel
    JARVIS_GITHUB_TOKEN=...   (opcional: aumenta o limite para 5 mil por hora)
"""

import os
import time
from datetime import datetime, timezone

import requests

from . import eventos
from .registro import ferramenta

API = "https://api.github.com"
_cache = {}  # url -> (quando, dados)
VALIDADE = 120


def usuario():
    return os.getenv("JARVIS_GITHUB_USUARIO", "Accelerator13").strip()


def projetos():
    return [p.strip() for p in os.getenv("JARVIS_PROJETOS", "jarvis,coach-lol,jarvis-painel").split(",") if p.strip()]


def _get(caminho, agora=None):
    agora = time.monotonic() if agora is None else agora
    url = API + caminho
    if url in _cache and agora - _cache[url][0] < VALIDADE:
        return _cache[url][1]
    cabecalhos = {"Accept": "application/vnd.github+json", "User-Agent": "Jarvis"}
    token = os.getenv("JARVIS_GITHUB_TOKEN", "").strip()
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    r = requests.get(url, headers=cabecalhos, timeout=8)
    dados = r.json() if r.status_code == 200 else None
    if r.status_code == 403 and "rate limit" in r.text.lower():
        raise RuntimeError("limite de consultas do GitHub (tente daqui a pouco)")
    _cache[url] = (agora, dados)
    return dados


def ha_quanto(iso, agora=None):
    if not iso:
        return ""
    agora = agora or datetime.now(timezone.utc)
    segundos = (agora - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds()
    if segundos < 3600:
        return f"há {max(1, int(segundos // 60))} min"
    if segundos < 86400:
        return f"há {int(segundos // 3600)} h"
    dias = int(segundos // 86400)
    return f"há {dias} dia{'s' if dias > 1 else ''}"


def situacao_do_ci(run):
    """'ok', 'falhou', 'rodando' ou '' (sem CI)."""
    if not run:
        return ""
    if run.get("status") != "completed":
        return "rodando"
    return "ok" if run.get("conclusion") in ("success", "skipped", "neutral") else "falhou"


def ler_projeto(nome, agora=None):
    dono = usuario()
    repo = _get(f"/repos/{dono}/{nome}", agora)
    if not repo:
        return {"nome": nome, "erro": "não encontrei no GitHub"}
    commits = _get(f"/repos/{dono}/{nome}/commits?per_page=1", agora) or []
    runs = (_get(f"/repos/{dono}/{nome}/actions/runs?per_page=5&branch={repo.get('default_branch', 'main')}", agora)
            or {}).get("workflow_runs") or []
    release = _get(f"/repos/{dono}/{nome}/releases/latest", agora) or {}
    commit = commits[0] if commits else {}
    mensagem = ((commit.get("commit") or {}).get("message") or "").splitlines()[0][:80] if commit else ""
    quando = ((commit.get("commit") or {}).get("committer") or {}).get("date")
    # o CI do último commit: o pior resultado entre os workflows dele (Testes, Site, Instalador...)
    do_commit = [r for r in runs if r.get("head_sha") == commit.get("sha")] or runs[:1]
    estados = [situacao_do_ci(r) for r in do_commit]
    ci = "falhou" if "falhou" in estados else "rodando" if "rodando" in estados else ("ok" if estados else "")
    return {
        "nome": nome, "descricao": (repo.get("description") or "")[:90],
        "estrelas": repo.get("stargazers_count", 0), "linguagem": repo.get("language") or "",
        "commit": mensagem, "quando": ha_quanto(quando), "data": quando or "",
        "ci": ci, "ci_nome": ", ".join(sorted({r.get("name", "") for r in do_commit if r.get("name")})),
        "versao": release.get("tag_name", ""), "url": repo.get("html_url", ""),
    }


def ler_todos(agora=None):
    lista = []
    for nome in projetos():
        try:
            lista.append(ler_projeto(nome, agora))
        except RuntimeError as erro:
            lista.append({"nome": nome, "erro": str(erro)})
        except Exception:
            lista.append({"nome": nome, "erro": "sem resposta do GitHub"})
    return lista


def falado(lista):
    if not lista:
        return "Não tenho projetos configurados."
    erros = [p for p in lista if p.get("erro")]
    if len(erros) == len(lista):
        return f"Não consegui falar com o GitHub: {erros[0]['erro']}."
    falhou = [p["nome"] for p in lista if p.get("ci") == "falhou"]
    rodando = [p["nome"] for p in lista if p.get("ci") == "rodando"]
    frases = []
    if falhou:
        frases.append(f"Atenção: o CI de {', '.join(falhou)} falhou.")
    elif rodando:
        frases.append(f"O CI de {', '.join(rodando)} está rodando agora; o resto está passando.")
    else:
        frases.append("Todos os projetos com o CI passando, senhor.")
    recente = max((p for p in lista if p.get("data")), key=lambda p: p["data"], default=None)
    if recente:
        frases.append(f"Último commit no {recente['nome']}, {recente['quando']}: {recente['commit']}.")
    estrelas = sum(p.get("estrelas", 0) for p in lista)
    if estrelas:
        frases.append(f"Somando {estrelas} estrela{'s' if estrelas > 1 else ''}.")
    return " ".join(frases)


@ferramenta(
    "Status dos PROJETOS do usuário no GitHub (Jarvis, Coach LoL, painel): cartões holográficos com último "
    "commit, CI passando ou falhando, versão e estrelas. Use para 'status dos projetos', 'como estão meus "
    "projetos', 'o CI passou?', 'como está o GitHub'.",
)
def status_dos_projetos():
    lista = ler_todos()
    eventos.emitir("projetos", projetos=lista, usuario=usuario())
    return falado(lista)
