"""
Painel web: "Jarvis, abre o painel"

Abre no navegador o painel em React (telemetria, timers, conversa e estatísticas ao vivo),
servido pelo próprio HUD em http://127.0.0.1:8765/painel/. Código do painel:
github.com/Accelerator13/jarvis-painel (o build fica em hud/web/painel).
"""

import webbrowser

from .registro import ferramenta

endereco = {"base": "http://127.0.0.1:8765/"}  # o HUD troca pela porta real ao abrir


@ferramenta(
    "Abre o PAINEL WEB do Jarvis no navegador: telemetria do PC, timers, a conversa com as ferramentas usadas e "
    "estatísticas da sessão, ao vivo. Use para 'abre o painel', 'mostra o painel', 'abre o dashboard'.",
    {},
)
def abrir_painel():
    url = endereco["base"].rstrip("/") + "/painel/"
    webbrowser.open(url)
    return f"Painel aberto no navegador ({url})."
