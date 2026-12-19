"""
"Jarvis, modo apresentação": uma demonstração de ~1 minuto, narrada por ele, para gravar a tela
(vídeo do LinkedIn) ou mostrar o projeto ao vivo numa entrevista.

Cada passo é (o que fazer, o que falar). O modo voz registra `ao_apresentar` para falar cada passo;
sem ele (modo texto), a ferramenta só devolve o roteiro.
"""

from . import eventos
from .registro import FERRAMENTAS, executar, ferramenta

ao_apresentar = []  # o modo voz registra: recebe a lista de passos e executa falando


def roteiro():
    total = len(FERRAMENTAS)
    return [
        ("chegada", None,
         "Iniciando o modo apresentação. Eu sou o J.A.R.V.I.S., um assistente de voz que roda inteiro neste "
         "computador: sem nuvem e sem pagar nenhuma API."),
        ("ferramenta", ("modo_holograma", {"ligar": True}),
         "Este é o meu núcleo em 3D, feito com Three.js. Ele reage à minha voz, e os medidores mostram o "
         "processador e a placa de vídeo em tempo real."),
        ("ferramenta", ("diagnostico_completo", {}),
         "Com um comando, eu faço um diagnóstico completo do PC: processador, memória, disco, internet, "
         "a inteligência artificial local e o microfone."),
        ("ferramenta", ("relatorio_stark", {}),
         "Também monto um relatório do dia, no estilo Stark Industries: clima, agenda, e-mails, vagas "
         "salvas e notícias de tecnologia."),
        ("falar", None,
         "Eu entendo gestos pela webcam, posso mexer neste holograma com a mão, reconheço o rosto do "
         "meu dono, vigio o PC quando ele sai e controlo as luzes da casa."),
        ("falar", None,
         f"Por baixo, uma IA local escolhe entre {total} ferramentas, e tudo é coberto por mais de "
         "quatrocentos testes automáticos, com instalador gerado no GitHub Actions."),
        ("ferramenta", ("modo_holograma", {"ligar": False}),
         "Fim da apresentação. Às suas ordens, senhor."),
    ]


def executar_passo(passo):
    tipo, acao, _ = passo
    if tipo == "chegada":
        eventos.emitir("chegada")
    elif tipo == "ferramenta" and acao:
        nome, argumentos = acao
        executar(nome, argumentos)


@ferramenta(
    "Modo apresentação: o Jarvis faz sozinho uma demonstração narrada de ~1 minuto (holograma, "
    "diagnóstico, relatório e um resumo do que ele sabe fazer), ideal para gravar a tela ou mostrar numa "
    "entrevista. Use para 'modo apresentação', 'se apresenta', 'mostra o que você sabe fazer'.",
)
def modo_apresentacao():
    passos = roteiro()
    if ao_apresentar:
        for funcao in list(ao_apresentar):
            funcao(passos)
        return "Apresentação concluída."
    return "Roteiro da apresentação: " + " ".join(fala for _, _, fala in passos)
