"""
Modo demonstração: o HUD funciona sozinho, sem microfone e sem IA.
Bom pra testar o visual e gravar vídeo pro portfólio.

Rode com:  python jarvis_hud.py --demo
"""

import math
import random
import time

from config import NOME_USUARIO

CENAS = [
    ("Toca Linkin Park",
     [("tocar_musica", {"busca": "Linkin Park"}, "Tocando Numb, de Linkin Park.")],
     "Tocando Numb, do Linkin Park. Depois sigo com músicas parecidas."),
    ("Apaga a luz do quarto e deixa a sala azul",
     [("controlar_casa", {"dispositivo": "luz do quarto", "acao": "desligar"}, "Luz do Quarto: desligado."),
      ("controlar_casa", {"dispositivo": "sala", "cor": "azul"}, "Luz da Sala: ligado, azul.")],
     "Pronto. Quarto apagado e a sala em azul."),
    ("Procura vagas de front-end pra mim",
     [("buscar_vagas", {"cargo": "desenvolvedor front-end"},
       "6 vaga(s) via Gupy: 1) Desenvolvedor Front-end Júnior (remoto, 83% compatível); "
       "2) Estágio em Desenvolvimento Web (presencial em Uberlândia, 80% compatível)...")],
     "Achei seis vagas. A melhor é de front-end júnior remoto, oitenta e três por cento compatível. "
     "Quer que eu adapte seu currículo pra ela?"),
    ("Que erro é esse na minha tela?",
     [("ver_tela", {"pergunta": "que erro é esse?"},
       "VS Code: NameError: name 'resultado' is not defined, linha 42 de app.py.")],
     "É um NameError na linha 42 do app.py: a variável resultado foi usada antes de ser criada."),
    ("Quem eu preciso cobrar hoje?",
     [("clientes_para_cobrar", {}, "2 para cobrar: ORC-002 - Clínica Y, R$ 1.000,50, há 5 dias; "
                                    "ORC-004 - João, R$ 99,90, validade vencida.")],
     "Dois clientes: a Clínica Y, parada há cinco dias, e o João, com a validade vencida."),
]


def _envelope_falso(segundos, passo=0.03):
    valores, fase = [], random.random() * 6
    for i in range(int(segundos / passo)):
        t = i * passo
        silaba = abs(math.sin(t * 7.5 + fase)) ** 0.6
        frase = 0.55 + 0.45 * math.sin(t * 1.3 + fase)
        pausa = 0.15 if (t % 2.4) > 2.15 else 1.0
        valores.append(round(max(0.03, silaba * frase * pausa * random.uniform(0.8, 1.0)), 3))
    return valores


def _falar(hud, texto):
    hud.resposta(texto)
    hud.estado("falando")
    duracao = max(2.0, len(texto) * 0.065)
    hud.envelope_fala(_envelope_falso(duracao), 0.03)
    time.sleep(duracao + 0.3)


def _ouvir(hud, segundos=2.2, texto=None):
    hud.estado("ouvindo", texto)
    inicio = time.time()
    while time.time() - inicio < segundos:
        t = time.time() - inicio
        hud.nivel(min(1.0, abs(math.sin(t * 9)) * random.uniform(0.4, 1.0) * (0.3 if t < 0.3 else 1)))
        time.sleep(0.05)


def _esperar(hud, segundos):
    """Espera, mas responde se você digitar algo no HUD."""
    fim = time.time() + segundos
    while time.time() < fim:
        texto = hud.esperar_comando(timeout=0.2)
        if texto:
            hud.usuario(texto)
            hud.estado("pensando")
            time.sleep(1.0)
            _falar(hud, f"Estou no modo demonstração, {NOME_USUARIO}. "
                        "Abra o Jarvis normal para eu executar isso de verdade.")
            hud.estado("aguardando")


def rodar(hud):
    hud.estado("iniciando", "Inicializando sistemas")
    time.sleep(2.5)
    _falar(hud, f"Sistemas online. Às suas ordens, {NOME_USUARIO}.")
    while True:
        for pedido, ferramentas, resposta in CENAS:
            hud.estado("aguardando")
            _esperar(hud, 3.5)
            _ouvir(hud)
            hud.estado("transcrevendo")
            time.sleep(0.6)
            hud.usuario(pedido)
            hud.estado("pensando")
            time.sleep(1.1)
            for nome, argumentos, resultado in ferramentas:
                hud.ferramenta(nome, argumentos, resultado)
                time.sleep(0.5)
            _falar(hud, resposta)

        # gestos pela webcam: ✌ passa a música, sem falar nada
        hud.estado("aguardando")
        _esperar(hud, 2.5)
        hud.aviso("✌ Próxima música (gesto)")
        hud.ferramenta("controlar_midia", {"acao": "proxima"}, "Mídia: proxima.")
        _esperar(hud, 1.5)

        # vigia do PC: avisa sozinho quando a placa de vídeo esquenta
        _falar(hud, f"{NOME_USUARIO}, a placa de vídeo está a 84 graus. Vale conferir a ventilação.")

        # modo presença: reconhece quando você volta ao PC
        hud.estado("aguardando")
        _esperar(hud, 2.5)
        _falar(hud, f"Bem-vindo de volta, {NOME_USUARIO}. Você ficou 42 minutos fora.")

        # cena com confirmação (Fase 4): o Jarvis pergunta antes de mexer em arquivos
        hud.estado("aguardando")
        _esperar(hud, 3.5)
        _ouvir(hud)
        hud.estado("transcrevendo"); time.sleep(0.6)
        hud.usuario("Organiza a minha pasta de downloads")
        hud.estado("pensando"); time.sleep(1.1)
        _falar(hud, "Vou mover 23 arquivos da pasta Downloads para subpastas: 9 em Imagens, "
                    "6 em Documentos, 5 em Instaladores e 3 em Outros. Confirma?")
        _ouvir(hud, 1.4, "Aguardando sua confirmação: sim ou não")
        hud.usuario("Sim, pode")
        hud.ferramenta("organizar_pasta", {"pasta": "downloads"}, "23 arquivos organizados em Downloads.")
        _falar(hud, "Feito. Vinte e três arquivos organizados. Se quiser, eu desfaço.")
