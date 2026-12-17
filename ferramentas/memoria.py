"""
Memória: coisas que você pede pro Jarvis lembrar ("anota que...", "lembra que...").

Fica em memoria.json, na pasta do Jarvis, e vai junto em toda conversa
(o Jarvis "sabe" o que está anotado, mesmo depois de reiniciar).
"""

import json
import time
from pathlib import Path

from .registro import ferramenta

ARQUIVO = Path(__file__).resolve().parent.parent / "memoria.json"
MAX_NO_CONTEXTO = 40


def _carregar():
    if not ARQUIVO.exists():
        return []
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []


def _salvar(notas):
    ARQUIVO.write_text(json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")


def resumo_para_contexto():
    """Texto que o cérebro coloca no começo de cada conversa."""
    notas = _carregar()[-MAX_NO_CONTEXTO:]
    if not notas:
        return ""
    linhas = "\n".join(f"- ({n['quando']}) {n['texto']}" for n in notas)
    return f"\n\nAnotações que o usuário pediu pra você lembrar:\n{linhas}"


@ferramenta(
    "Guarda uma informação que o usuário pediu pra lembrar (ex.: 'anota que a reunião é sexta', "
    "'lembra que a senha do wi-fi da casa da minha mãe está na geladeira'). Não use para "
    "lembretes com horário: para isso use criar_lembrete.",
    {"texto": {"type": "string", "description": "A informação, escrita de forma clara e completa"}},
    ["texto"],
)
def anotar(texto):
    notas = _carregar()
    notas.append({"texto": texto.strip(), "quando": time.strftime("%d/%m/%Y %H:%M")})
    _salvar(notas)
    return f"Anotado. Agora tenho {len(notas)} anotaç{'ão' if len(notas) == 1 else 'ões'}."


@ferramenta(
    "Mostra as anotações guardadas, opcionalmente filtrando por uma palavra.",
    {"busca": {"type": "string", "description": "Palavra pra filtrar (opcional)"}},
)
def ver_anotacoes(busca=None):
    notas = _carregar()
    if busca:
        notas = [n for n in notas if busca.lower() in n["texto"].lower()]
    if not notas:
        return "Nenhuma anotação encontrada."
    todas = _carregar()
    return " | ".join(f"#{todas.index(n) + 1} ({n['quando']}) {n['texto']}" for n in notas)


def _prever_apagar(numero):
    notas = _carregar()
    i = int(numero) - 1
    if not 0 <= i < len(notas):
        return False, f"Não existe a anotação número {numero}."
    return True, f"Vou apagar a anotação {numero}: '{notas[i]['texto']}'."


@ferramenta(
    "Apaga uma anotação pelo número (veja os números com ver_anotacoes). Pede confirmação.",
    {"numero": {"type": "integer", "description": "Número da anotação"}},
    ["numero"],
    perigosa=True,
    prever=_prever_apagar,
)
def apagar_anotacao(numero):
    notas = _carregar()
    removida = notas.pop(int(numero) - 1)
    _salvar(notas)
    return f"Anotação apagada: '{removida['texto']}'."
