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
    ("Que erro é esse na minha tela?",
     [("ver_tela", {"pergunta": "que erro é esse?"},
       "VS Code: NameError: name 'resultado' is not defined, linha 42 de app.py.")],
     "É um NameError na linha 42 do app.py: a variável resultado foi usada antes de ser criada."),
    ("Como está o PC?",
     [("status_pc", {}, "CPU: 6% | RAM: 9.4/31.1 GB | GPU RTX 3060: 4%, 46°C")],
     "Todos os sistemas estáveis. Processador em seis por cento e a placa de vídeo a quarenta e seis graus."),
    ("Me avisa às seis e meia de ligar pro João",
     [("criar_lembrete", {"texto": "ligar pro João", "horario": "18:30"}, "Lembrete criado para hoje às 18:30.")],
     "Combinado. Às dezoito e trinta eu te lembro de ligar pro João."),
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
