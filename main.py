"""
J.A.R.V.I.S. - Fase 1 (modo texto)

Rode com:  python main.py
"""

import sys

import ollama

from cerebro import Cerebro
from config import MODELO, MODELO_VISAO


def checar_ollama():
    try:
        instalados = [m.model for m in ollama.list().models]
    except Exception:
        print("Não consegui falar com o Ollama. Ele está instalado e aberto?")
        print("Baixe em https://ollama.com e deixe ele rodando (ícone da lhama perto do relógio).")
        sys.exit(1)
    if not any(m == MODELO or m.split(":")[0] == MODELO for m in instalados):
        print(f"O modelo '{MODELO}' ainda não foi baixado. Rode no terminal:")
        print(f"    ollama pull {MODELO}")
        sys.exit(1)
    if MODELO_VISAO not in instalados:
        print(f"(aviso: o modelo de visão '{MODELO_VISAO}' não foi baixado; 'ver a tela' não vai funcionar."
              f" Pra baixar: ollama pull {MODELO_VISAO})")

BANNER = r"""
     _   _    ____  __     __ ___  ____
    | | / \  |  _ \ \ \   / /|_ _|/ ___|
 _  | |/ _ \ | |_) | \ \ / /  | | \___ \
| |_| / ___ \|  _ <   \ V /   | |  ___) |
 \___/_/   \_\_| \_\   \_/   |___||____/   Fase 1 · modo texto · IA local

Comandos: 'sair' para fechar, 'limpar' para esquecer a conversa.
"""


def main():
    checar_ollama()
    print(BANNER)
    from ferramentas import lembretes

    lembretes.iniciar_vigia()
    jarvis = Cerebro()
    while True:
        try:
            texto = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAté logo.")
            break

        if not texto:
            continue
        if texto.lower() in {"sair", "exit", "tchau"}:
            print("Jarvis: Até logo.")
            break
        if texto.lower() == "limpar":
            jarvis.limpar()
            print("Jarvis: Memória da conversa limpa.")
            continue

        try:
            print(f"Jarvis: {jarvis.perguntar(texto)}\n")
        except Exception as erro:
            print(f"Jarvis: Tive um problema: {erro}\n")


if __name__ == "__main__":
    main()
