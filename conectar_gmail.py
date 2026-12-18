"""
Conecta o Jarvis ao seu Gmail, só para LER (não envia, não apaga, não marca como lido).

Rode com:  python conectar_gmail.py   (ou duplo clique em "Conectar Gmail.bat")
Usa o mesmo google_credentials.json da agenda.
"""

import sys
import webbrowser

from ferramentas import gmail

PASSOS = """
Falta o arquivo google_credentials.json (o mesmo da agenda). Conecte a agenda primeiro:
duplo clique em "Conectar Agenda.bat".
"""

ATIVAR_API = """
Antes, ative a Gmail API no mesmo projeto do Google Cloud da agenda (1 minuto):
  1. Vai abrir a página da "Gmail API". Confira se o projeto selecionado no topo é o do Jarvis.
  2. Clique em "Ativar".
  3. Volte aqui e aperte Enter.
"""


def main():
    if not gmail.CREDENCIAIS.exists():
        print(PASSOS)
        sys.exit(1)
    print(ATIVAR_API)
    webbrowser.open("https://console.cloud.google.com/apis/library/gmail.googleapis.com")
    input("Aperte Enter depois de ativar a Gmail API... ")
    print("\nAbrindo o navegador para você autorizar a LEITURA dos e-mails...")
    print("(O Google avisa que o app não foi verificado: é o seu próprio app. Clique em 'Continuar'.)\n")
    servico = gmail.conectar(abrir_navegador=True)
    if not servico:
        print("Não consegui conectar.")
        sys.exit(1)
    gmail._servico = servico
    print("Gmail conectado! Testando...\n")
    print(gmail.ler_emails(3))
    print("\nPronto. Agora é só pedir: 'Jarvis, tenho e-mail novo?'")


if __name__ == "__main__":
    main()
