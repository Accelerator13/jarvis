"""
Rotinas: várias ações com um comando só ("Jarvis, modo jogo").

As rotinas ficam em rotinas.json, na pasta do Jarvis. Cada passo é uma ferramenta
do próprio Jarvis com os argumentos dela. Exemplo:

    "modo jogo": [
        {"ferramenta": "abrir_programa", "argumentos": {"nome": "discord"}},
        {"ferramenta": "ajustar_volume", "argumentos": {"nivel": 40}}
    ]

Por segurança, rotinas não podem usar ferramentas perigosas (organizar, desligar...).
"""

import json
import time
import unicodedata
from pathlib import Path

from .registro import FERRAMENTAS, e_perigosa, executar, ferramenta

ARQUIVO = Path(__file__).resolve().parent.parent / "rotinas.json"


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


# Rotinas que já vêm com o Jarvis. O rotinas.json do usuário não é trocado nas atualizações,
# então as novas entram por aqui; uma rotina com o mesmo nome no rotinas.json vale mais.
EMBUTIDAS = {
    "sexta a noite": [
        {"ferramenta": "cancelar_foco", "argumentos": {}},
        {"ferramenta": "controlar_casa", "argumentos": {"dispositivo": "luzes", "acao": "ligar", "cor": "roxo", "brilho": 40}},
        {"ferramenta": "abrir_programa", "argumentos": {"nome": "discord"}, "esperar": 2},
        {"ferramenta": "abrir_programa", "argumentos": {"nome": "league of legends"}, "esperar": 1},
        {"ferramenta": "ajustar_volume", "argumentos": {"nivel": 50}},
        {"ferramenta": "aceitar_sozinho", "argumentos": {"ligar": True}},
    ],
}


def _carregar():
    rotinas = dict(EMBUTIDAS)
    if ARQUIVO.exists():
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        rotinas.update({k: v for k, v in dados.items() if not k.startswith("_")})
    return rotinas


@ferramenta("Lista as rotinas disponíveis (ex.: modo jogo, modo estudo).")
def listar_rotinas():
    rotinas = _carregar()
    if not rotinas:
        return "Nenhuma rotina criada. Edite o arquivo rotinas.json na pasta do Jarvis."
    return "Rotinas: " + ", ".join(rotinas)


@ferramenta(
    "Executa uma rotina: uma sequência de ações salvas (ex.: 'modo jogo', 'modo estudo').",
    {"nome": {"type": "string", "description": "Nome da rotina"}},
    ["nome"],
)
def executar_rotina(nome):
    rotinas = _carregar()
    alvo = _normalizar(nome).replace("rotina ", "")
    escolhida = next((k for k in rotinas if _normalizar(k) == alvo), None) or next(
        (k for k in rotinas if alvo in _normalizar(k) or _normalizar(k) in alvo), None)
    if not escolhida:
        return f"Não existe a rotina '{nome}'. Rotinas: {', '.join(rotinas) or 'nenhuma'}."

    resultados = []
    for passo in rotinas[escolhida]:
        nome_ferr = passo.get("ferramenta", "")
        if nome_ferr not in FERRAMENTAS or nome_ferr in ("executar_rotina",):
            resultados.append(f"(pulei '{nome_ferr}': não existe)")
            continue
        if e_perigosa(nome_ferr):
            resultados.append(f"(pulei '{nome_ferr}': ações perigosas não rodam em rotinas)")
            continue
        resultados.append(executar(nome_ferr, passo.get("argumentos", {})))
        time.sleep(float(passo.get("esperar", 0.4)))
    if escolhida == "sexta a noite":
        return ("Protocolo sexta-feira ativado, senhor. Trabalho encerrado, luzes de jogo, Discord e LoL abertos, "
                "e eu aceito as partidas. Divirta-se. " + " ".join(resultados))
    return f"Rotina {escolhida}: " + " ".join(resultados)
