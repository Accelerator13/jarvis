"""
Conecta o Jarvis ao seu Google Agenda (só precisa fazer uma vez).

Rode com:  python conectar_agenda.py   (ou duplo clique em "Conectar Agenda.bat")
"""

import sys
import webbrowser

from ferramentas import agenda

PASSOS = """
Antes de conectar, falta o arquivo google_credentials.json na pasta do Jarvis.
Ele é o "cadastro" do seu Jarvis no Google. É grátis e leva uns 5 minutos:

 1. Abra https://console.cloud.google.com e entre com a sua conta Google.
 2. Crie um projeto (nome: Jarvis).
 3. Em "APIs e serviços" > "Biblioteca", procure "Google Calendar API" e clique em Ativar.
 4. Em "APIs e serviços" > "Tela de permissão OAuth" (ou "Google Auth Platform"):
    - Tipo de usuário: Externo. Nome do app: Jarvis. Use o seu e-mail.
    - Em "Público-alvo" / "Usuários de teste", adicione O SEU e-mail.
 5. Em "Credenciais" (ou "Clientes"): Criar credenciais > ID do cliente OAuth >
    Tipo: "App para computador" > Criar > Baixar JSON.
 6. Renomeie o arquivo baixado para  google_credentials.json  e coloque na pasta do Jarvis.
 7. Rode este programa de novo.
"""


def main():
    if not agenda.CREDENCIAIS.exists():
        print(PASSOS)
        if input("Abrir o Google Cloud Console agora? (s/n) ").strip().lower().startswith("s"):
            webbrowser.open("https://console.cloud.google.com/apis/library/calendar-json.googleapis.com")
        sys.exit(1)

    print("Abrindo o navegador pra você autorizar o acesso aos eventos da sua agenda...")
    print("(O Google vai avisar que o app não foi verificado: é o seu próprio app. "
          "Clique em 'Continuar'.)\n")
    servico = agenda.conectar(abrir_navegador=True)
    if not servico:
        print("Não consegui conectar.")
        sys.exit(1)
    agenda._servico = servico
    print("Agenda conectada! Testando...\n")
    print("Próximo compromisso:", agenda.proximo_compromisso())
    print("\nPronto. Agora é só pedir: 'Jarvis, o que eu tenho amanhã?'")


if __name__ == "__main__":
    main()
