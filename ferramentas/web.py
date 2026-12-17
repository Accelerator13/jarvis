"""Pesquisas no navegador."""

import webbrowser
from urllib.parse import quote_plus

from .registro import ferramenta

SITES = {
    "google": "https://www.google.com/search?q={}",
    "youtube": "https://www.youtube.com/results?search_query={}",
}


@ferramenta(
    "Abre uma pesquisa no navegador, no Google ou no YouTube, pro usuário ver. Só use quando ele pedir pra abrir/mostrar a pesquisa; pra responder uma pergunta, use pesquisar_na_internet.",
    {
        "termo": {"type": "string", "description": "O que pesquisar"},
        "site": {"type": "string", "enum": list(SITES), "description": "google ou youtube"},
    },
    ["termo"],
)
def pesquisar(termo, site="google"):
    webbrowser.open(SITES[site].format(quote_plus(termo)))
    return f"Pesquisando '{termo}' no {site.capitalize()}."
