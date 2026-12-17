"""
Pesquisa na internet: o Jarvis busca, lê as páginas e responde com informação atual.

Usa o DuckDuckGo (sem chave de API) e lê o texto das melhores páginas com o trafilatura.
"""

import concurrent.futures
import warnings

from .registro import ferramenta

warnings.filterwarnings("ignore", module="ddgs")
MAX_POR_PAGINA = 1800


def _buscar(consulta, noticias=False, quantidade=5):
    from ddgs import DDGS

    busca = DDGS()
    if noticias:
        return busca.news(consulta, region="br-pt", max_results=quantidade, timelimit="w")
    return busca.text(consulta, region="br-pt", max_results=quantidade)


def _ler_pagina(url):
    import trafilatura

    html = trafilatura.fetch_url(url)
    if not html:
        return ""
    texto = trafilatura.extract(html, include_comments=False, include_tables=True,
                                favor_precision=True) or ""
    return " ".join(texto.split())[:MAX_POR_PAGINA]


@ferramenta(
    "Pesquisa na internet e lê as páginas pra responder perguntas sobre coisas atuais ou que você "
    "não sabe com certeza: notícias, resultados de jogos, preços, lançamentos, pessoas, eventos, "
    "documentação. Responda com base no que voltar e diga de onde veio a informação.",
    {
        "consulta": {"type": "string", "description": "O que pesquisar, como se digitasse no Google"},
        "noticias": {"type": "boolean", "description": "true pra buscar só notícias da última semana"},
    },
    ["consulta"],
)
def pesquisar_na_internet(consulta, noticias=False):
    if isinstance(noticias, str):
        noticias = noticias.lower() in ("true", "sim", "1")
    try:
        resultados = _buscar(consulta, noticias=noticias)
    except Exception as erro:
        return f"A pesquisa falhou ({erro}). Pode ser a internet ou o buscador limitando acessos."
    if not resultados:
        return f"Não encontrei nada sobre '{consulta}'."

    links = [r.get("href") or r.get("url") for r in resultados]
    # lê as 3 primeiras páginas em paralelo, com tempo limite
    textos = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futuros = {executor.submit(_ler_pagina, u): u for u in links[:3] if u}
        for futuro in concurrent.futures.as_completed(futuros, timeout=20):
            try:
                textos[futuros[futuro]] = futuro.result()
            except Exception:
                pass

    partes = []
    for i, r in enumerate(resultados, start=1):
        url = r.get("href") or r.get("url") or ""
        site = url.split("/")[2] if url.count("/") >= 2 else url
        data = f" ({r['date'][:10]})" if r.get("date") else ""
        partes.append(f"[{i}] {r.get('title', '')}{data} — {site}\n{r.get('body', '')}")
        if textos.get(url):
            partes.append(f"Trecho da página: {textos[url]}")
    return "\n\n".join(partes)[:7000]
