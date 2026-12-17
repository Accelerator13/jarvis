"""
J.A.R.V.I.S. - Fase 2 (modo voz)

Diga "Hey Jarvis", espere o bipe e fale o seu pedido.
Depois que ele responder, você tem alguns segundos pra continuar
a conversa sem precisar chamar "Hey Jarvis" de novo.

Rode com:  python jarvis_voz.py
Ver microfones:  python jarvis_voz.py --microfones
Ver vozes:       python jarvis_voz.py --vozes
Testar a voz:    python jarvis_voz.py --testar-voz [nome-da-voz]
"""

import os
import sys
import time
import unicodedata

from config import (ATALHO, EFEITO_IA, JANELA_CONTINUACAO, LIMIAR_ATIVACAO, MICROFONE, NOME_USUARIO,
                    TOM_FALA, VELOCIDADE_FALA, VOZ, WHISPER_MODELO)

if "--microfones" in sys.argv:
    from voz.ouvido import listar_microfones

    listar_microfones()
    sys.exit(0)

if "--vozes" in sys.argv:
    from voz.fala import listar_vozes

    listar_vozes()
    sys.exit(0)

if "--testar-voz" in sys.argv:
    from voz.fala import Fala

    i = sys.argv.index("--testar-voz")
    voz_teste = sys.argv[i + 1] if len(sys.argv) > i + 1 else VOZ
    frase = (f"Boa noite, {NOME_USUARIO}. Todos os sistemas estão operacionais. "
             "A temperatura da GPU está em quarenta e sete graus. Algo mais em que eu possa ajudar?")
    print(f"Voz: {voz_teste} | velocidade {VELOCIDADE_FALA} | tom {TOM_FALA}")
    print("1) sem efeito...")
    Fala(voz_teste, VELOCIDADE_FALA, TOM_FALA, efeito_ia=0).falar(frase)
    print(f"2) com efeito de IA ({EFEITO_IA})...")
    Fala(voz_teste, VELOCIDADE_FALA, TOM_FALA, efeito_ia=EFEITO_IA).falar(frase)
    sys.exit(0)

from main import BANNER, checar_ollama  # noqa: E402

COMANDOS_DESLIGAR = {"desligar", "pode desligar", "desliga", "encerrar", "encerra",
                     "tchau", "tchau jarvis", "ate mais", "ate logo", "sair"}


def bipe(frequencia=880, duracao=120):
    try:
        import winsound

        winsound.Beep(frequencia, duracao)
    except Exception:
        print("\a", end="", flush=True)


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() or c == " " else " " for c in texto).split())


class HudNulo:
    """Usado quando o Jarvis roda sem o HUD: todos os avisos viram nada."""

    def __getattr__(self, nome):
        return lambda *a, **k: None


def main(hud=None):
    hud = hud or HudNulo()
    hud.estado("iniciando", "Conectando à IA local")
    for tentativa in range(12):  # ao ligar o PC, o Ollama pode demorar um pouco pra abrir
        try:
            checar_ollama()
            break
        except SystemExit:
            if tentativa == 11:
                hud.aviso("Não consegui falar com o Ollama. Ele está aberto e com o modelo baixado?")
                return False
            hud.estado("iniciando", "Esperando o Ollama abrir")
            time.sleep(5)
    print(BANNER.replace("Fase 1 · modo texto", "Fase 2 · modo voz  ")
          .replace("Comandos: 'sair' para fechar, 'limpar' para esquecer a conversa.",
                   "Diga 'Hey Jarvis' para chamar e 'pode desligar' para fechar."))

    from cerebro import Cerebro
    from ferramentas import lembretes
    from voz.fala import Fala
    from voz.ouvido import Ouvido
    from voz.transcricao import Transcritor

    hud.estado("iniciando", "Carregando a voz")
    fala = Fala(voz=VOZ, velocidade=VELOCIDADE_FALA, tom=TOM_FALA, efeito_ia=EFEITO_IA)
    fala.ao_falar = hud.envelope_fala
    hud.estado("iniciando", "Carregando o reconhecimento de voz")
    transcritor = Transcritor(WHISPER_MODELO)
    hud.estado("iniciando", "Calibrando o microfone")
    ouvido = Ouvido(microfone=MICROFONE, limiar_ativacao=LIMIAR_ATIVACAO)
    ouvido.ao_nivel = hud.nivel
    hud.ao_ativar = ouvido.forcar_ativacao  # botão de microfone do HUD e menu da bandeja
    from hud.bandeja import registrar_atalho

    if registrar_atalho(ATALHO, ouvido.forcar_ativacao):
        print(f"Atalho pra falar: {ATALHO.upper()}")
    jarvis = Cerebro(modo_voz=True)
    jarvis.ao_usar_ferramenta = hud.ferramenta

    def dizer(texto):
        print(f"Jarvis: {texto}\n")
        hud.resposta(texto)
        hud.estado("falando")
        ouvido.pausar()
        try:
            fala.falar(texto)
        finally:
            ouvido.retomar()

    def processar(texto):
        """Devolve False quando o usuário pediu pra desligar."""
        print(f"Você: {texto}")
        hud.usuario(texto)
        if not jarvis.pendente and normalizar(texto) in COMANDOS_DESLIGAR:
            dizer("Desligando. Até logo.")
            return False
        hud.estado("pensando")
        try:
            resposta = jarvis.perguntar(texto)
        except Exception as erro:
            resposta = "Tive um problema ao processar isso."
            print(f"(erro: {erro})")
            hud.aviso(f"Erro: {erro}")
        dizer(resposta or "Feito.")
        return True

    # Lembretes agora também são falados
    lembretes.ao_disparar.append(lambda texto: dizer(f"{NOME_USUARIO}, lembrete: {texto}"))
    lembretes.iniciar_vigia()  # também avisa lembretes que venceram com o Jarvis fechado

    # Avisos de dragão e Barão durante partidas de LoL
    from ferramentas import lol

    lol.ao_alertar.append(lambda texto: dizer(texto))
    lol.iniciar_vigia()

    # Coach LoL: só no modo HUD (o coach manda os avisos pro servidor do HUD)
    from ferramentas import coach

    porta = getattr(hud, "porta", None)
    if isinstance(porta, int):
        import queue
        import threading

        fila_coach = queue.Queue()

        def falar_avisos_do_coach():
            while True:
                texto = fila_coach.get()
                print(f"Coach: {texto}")
                hud.coach(texto)
                ouvido.pausar()
                try:
                    fala.falar(texto)
                finally:
                    ouvido.retomar()

        threading.Thread(target=falar_avisos_do_coach, daemon=True).start()
        coach.ao_falar.append(lambda texto, categoria: fila_coach.put(texto))
        hud.ao_coach = coach.receber
        coach.configurar(f"http://127.0.0.1:{porta}/coach")
        if os.getenv("JARVIS_COACH_AUTO", "1") != "0" and coach.pasta_coach():
            print(coach.iniciar())

    print("Aquecendo a IA...")
    hud.estado("iniciando", "Aquecendo a IA")
    try:
        jarvis.aquecer()
    except Exception:
        pass

    dizer(f"Sistemas online. Às suas ordens, {NOME_USUARIO}.")

    try:
        while True:
            print('🎙  Diga "Hey Jarvis"...')
            hud.estado("aguardando")
            chamada = ouvido.esperar_ativacao(verificar=hud.comando_digitado)

            if isinstance(chamada, str):  # comando digitado no HUD
                if not processar(chamada):
                    return True
                continue

            bipe()
            print("👂 Ouvindo...")
            hud.estado("ouvindo")
            audio = ouvido.gravar_comando()

            while audio is not None:  # conversa continua enquanto você seguir falando
                bipe(660, 80)
                hud.estado("transcrevendo")
                texto = transcritor.transcrever(audio)
                if not texto:
                    print("(não entendi nada)\n")
                    break
                if not processar(texto):
                    return True

                if jarvis.pendente:  # perguntou "Confirma?": espera mais tempo pela resposta
                    print("(responda 'sim' ou 'não'...)")
                    hud.estado("ouvindo", "Aguardando sua confirmação: sim ou não")
                    audio = ouvido.gravar_comando(espera_inicio=10)
                    if audio is None:
                        jarvis.pendente = None
                        hud.aviso("Sem resposta: ação cancelada.")
                    continue
                print(f"(pode continuar falando por {JANELA_CONTINUACAO:.0f} segundos...)")
                hud.estado("ouvindo", "Pode continuar falando")
                audio = ouvido.gravar_comando(espera_inicio=JANELA_CONTINUACAO)
    except KeyboardInterrupt:
        print("\nAté logo.")
        return True
    finally:
        coach.parar()
        ouvido.fechar()


if __name__ == "__main__":
    main()
