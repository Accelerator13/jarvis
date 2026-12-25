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

import logging
import os
import re
import sys
import time
import unicodedata

import ferramentas
from config import (ATIVACAO_PT, ATALHO, BOM_DIA, EFEITO_IA, JANELA_CONTINUACAO, LIMIAR_ATIVACAO, MICROFONE, NOME_USUARIO,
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


NOME = re.compile(r"\b(jarvis|jarves|jarvez|jarviz|djarvis|jarbas|javis|jervis|jarvi|friday|fraide|fraidei)\b", re.IGNORECASE)
CHAMADAS = {"ei", "hey", "oi", "ô", "fala", "alô", "alo", "opa", "eai", "eaí"}


def separar_nome(texto):
    """
    "Jarvis, que horas são?"  -> (True, "que horas são")
    "Ei Jarvis"               -> (True, "")
    "abre o Discord, Jarvis"  -> (True, "abre o Discord")
    "o Jarvis é muito legal"  -> (False, "")   (só falou do Jarvis, não chamou)
    """
    m = NOME.search(texto or "")
    if not m:
        return False, ""
    antes = texto[:m.start()].strip(" ,.!?:;-")
    depois = texto[m.end():].strip(" ,.!?:;-")
    palavras = antes.split()
    if not palavras or (len(palavras) == 1 and palavras[0].lower() in CHAMADAS):
        return True, depois
    if not depois.split() and 2 <= len(palavras) <= 15:
        return True, antes
    return False, ""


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
                   "Diga 'Jarvis' (ou 'Hey Jarvis') para chamar e 'pode desligar' para fechar."))

    from cerebro import Cerebro
    from ferramentas import lembretes
    from voz.fala import Fala
    from voz.ouvido import Ouvido
    from voz.transcricao import Transcritor

    hud.estado("iniciando", "Carregando a voz")
    fala = Fala(voz=VOZ, velocidade=VELOCIDADE_FALA, tom=TOM_FALA, efeito_ia=EFEITO_IA)
    from ferramentas import personalidade

    def aplicar_persona(nome):
        """J.A.R.V.I.S. ou F.R.I.D.A.Y.: troca a voz e o nome no HUD."""
        p = personalidade.dados(nome)
        fala.voz = p["voz"] or VOZ
        fala.velocidade = p["velocidade"] or VELOCIDADE_FALA
        fala.tom = p["tom"] or TOM_FALA
        fala.efeito_ia = EFEITO_IA if p["efeito"] is None else p["efeito"]
        hud.persona(p["titulo"])

    personalidade.ao_trocar.append(aplicar_persona)
    aplicar_persona(personalidade.atual())

    # Treino de inglês: voz e reconhecimento em inglês enquanto durar
    from ferramentas import treinos

    def trocar_idioma(idioma):
        transcritor.idioma = idioma
        if idioma == "en":
            fala.voz, fala.velocidade, fala.tom = os.getenv("JARVIS_VOZ_INGLES", "en-US-AndrewMultilingualNeural"), "-6%", "+0Hz"
        else:
            aplicar_persona(personalidade.atual())

    treinos.ao_mudar_idioma.append(trocar_idioma)
    fala.ao_falar = hud.envelope_fala
    hud.estado("iniciando", "Carregando o reconhecimento de voz")
    logging.info("INICIO: carregando o Whisper")
    transcritor = Transcritor(WHISPER_MODELO)
    logging.info("INICIO: Whisper pronto na %s", transcritor.dispositivo)
    hud.estado("iniciando", "Calibrando o microfone")
    from ferramentas import microfone

    try:
        ouvido = Ouvido(microfone=microfone.resolver(MICROFONE), limiar_ativacao=LIMIAR_ATIVACAO)
    except Exception as erro:  # microfone salvo desconectado ou mudo: volta para o padrão do Windows
        logging.warning("INICIO: microfone escolhido falhou (%s), usando o padrão", erro)
        print(f"Não consegui usar o microfone escolhido ({erro}). Usando o padrão do Windows.")
        hud.aviso("O microfone escolhido não funcionou: usando o padrão do Windows.")
        ouvido = Ouvido(microfone=None, limiar_ativacao=LIMIAR_ATIVACAO)
    logging.info("INICIO: microfone pronto")
    microfone.ao_trocar.append(ouvido.trocar_microfone)
    ouvido.ao_nivel = hud.nivel
    def ativar_ou_interromper():
        if fala.falando:
            interromper()
        else:
            ouvido.forcar_ativacao()

    hud.ao_ativar = ativar_ou_interromper  # botão de microfone do HUD e menu da bandeja
    from hud.bandeja import registrar_atalho

    if registrar_atalho(ATALHO, ativar_ou_interromper):
        print(f"Atalho pra falar: {ATALHO.upper()}")
    jarvis = Cerebro(modo_voz=True)
    jarvis.ao_usar_ferramenta = hud.ferramenta

    interrompido = {"sim": False}

    def interromper():
        """'Hey Jarvis', mão aberta, botão ou atalho enquanto ele fala: cala na hora e escuta."""
        if fala.falando:
            interrompido["sim"] = True
            logging.info("FALA interrompida")
            fala.parar()
            ouvido.forcar_ativacao()

    def dizer(texto):
        print(f"Jarvis: {texto}\n")
        hud.resposta(texto)
        hud.estado("falando")
        ouvido.pausar()
        ouvido.vigiar_interrupcao(interromper)
        try:
            fala.falar(texto)
        finally:
            ouvido.parar_vigia_interrupcao()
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

    # Avisos no celular (app instalado pelo Tailscale): lembretes e alertas do PC
    from hud import push

    lembretes.ao_disparar.append(lambda texto: push.enviar_em_segundo_plano("Lembrete", texto))
    lembretes.iniciar_vigia()  # também avisa lembretes que venceram com o Jarvis fechado

    # Avisos de dragão e Barão durante partidas de LoL
    from ferramentas import lol

    lol.ao_alertar.append(lambda texto: dizer(texto))
    lol.iniciar_vigia()

    # Vigia do PC: avisa se a placa de vídeo esquentar, a memória encher etc.
    from ferramentas import vigia_pc

    vigia_pc.ao_alertar.append(lambda texto: dizer(texto))
    vigia_pc.ao_alertar.append(lambda texto: push.enviar_em_segundo_plano("Aviso do PC", texto))

    # Escrever por você: lembra a última janela que você usou (para colar o texto nela)
    from ferramentas import escrita

    escrita.iniciar_rastreio()

    # Resumo da semana: conta o tempo de jogo e, domingo à noite, resume a semana
    from ferramentas import semana

    semana.ao_resumo.append(lambda texto: dizer(texto))
    semana.ao_resumo.append(lambda texto: push.enviar_em_segundo_plano("Sua semana", texto))
    semana.iniciar(jarvis.perguntar)

    # Modo foco: avisos de "faltam 5 minutos" e "acabou"
    from ferramentas import foco

    foco.ao_avisar.append(lambda texto: dizer(texto))
    foco.ao_avisar.append(lambda texto: push.enviar_em_segundo_plano("Modo foco", texto))

    # Falar pelo app do celular: o áudio chega aqui, o Whisper transcreve e entra na fila
    def ouvir_do_celular(dados):
        try:
            import io

            from faster_whisper import decode_audio

            texto = transcritor.transcrever(decode_audio(io.BytesIO(dados), sampling_rate=16000))
        except Exception as erro:
            print(f"(áudio do celular: {erro})")
            texto = ""
        if texto:
            hud.enfileirar_comando(texto)
        else:
            hud.aviso("Não entendi o áudio do celular. Tenta de novo, mais perto do microfone.")

    hud.ao_audio = ouvir_do_celular

    # "Jarvis, estou em casa": animação de inicialização no HUD
    from ferramentas import protocolos

    protocolos.ao_chegar.append(hud.chegada)

    # Animações e cartões que as ferramentas mandam para o HUD (diagnóstico, relatório...)
    from ferramentas import diagnostico, eventos

    eventos.ao_evento.append(lambda tipo, **dados: hud.emitir(tipo, **dados))

    def microfone_ok():
        ativo = bool(getattr(ouvido.stream, "active", True))
        nome = microfone.atual() or "padrão do Windows"
        return ativo, (f"{nome}, ouvindo" if ativo else f"{nome} parado")

    diagnostico.verificar_microfone = microfone_ok

    # Modo apresentação: executa cada passo e narra; "Hey Jarvis" ou mão aberta interrompem
    from ferramentas import apresentacao, timers

    def apresentar(passos):
        interrompido["sim"] = False
        for passo in passos:
            apresentacao.executar_passo(passo)
            dizer(passo[2])
            if interrompido["sim"]:
                break

    apresentacao.ao_apresentar.append(apresentar)
    timers.ao_terminar.append(lambda texto: dizer(texto))
    timers.ao_terminar.append(lambda texto: push.enviar_em_segundo_plano("Timer", texto))

    # Orçamentos parados: avisa uma vez por dia (de manhã) quem precisa ser cobrado
    from ferramentas import orcamentos

    orcamentos.ao_cobrar.append(lambda texto: dizer(texto))
    orcamentos.ao_cobrar.append(lambda texto: push.enviar_em_segundo_plano("Cobrar clientes", texto))
    orcamentos.iniciar_vigia_cobranca()
    vigia_pc.iniciar_vigia()

    # Jarvis proativo: horas de jogo, madrugada, CI do GitHub e agenda chegando
    from ferramentas import proativo

    proativo.ao_avisar.append(lambda texto, importante: dizer(texto))
    proativo.ao_avisar.append(lambda texto, importante: importante and push.enviar_em_segundo_plano("Jarvis", texto))
    proativo.iniciar_vigia()

    from ferramentas import lol_cliente

    lol_cliente.ao_aceitar.append(dizer)  # "partida encontrada e aceita"
    from ferramentas import olho_erros

    olho_erros.ao_avisar.append(dizer)  # "apareceu um erro no código: ..."

    # Câmera (opcional, vem desligada): "bem-vindo de volta" e gestos com a mão
    from ferramentas import camera

    camera.ao_chegar.append(lambda texto: dizer(texto))
    # "Só obedece a sua voz": o cadastro grava pelo microfone e fala em voz alta
    from ferramentas import voz_dono

    voz_dono.gravar = lambda: ouvido.gravar_comando(espera_inicio=8)
    voz_dono.falar = lambda texto: dizer(texto)

    from ferramentas import gestos

    gestos.ao_pedir_escuta.append(ouvido.forcar_ativacao)
    gestos.ao_falar.append(lambda texto: dizer(texto))
    camera.ao_gesto.append(lambda gesto, descricao: getattr(hud, "aviso", lambda t: None)(descricao))
    camera.ao_gesto.append(lambda gesto, descricao: interromper() if gesto == "mao_aberta" else None)
    camera.ao_mao.append(lambda dados: hud.emitir("mao", **(dados or {"pose": "fora"})))

    def alguem_no_pc(texto, foto):
        logging.info("VIGILANCIA: %s (%s)", texto, foto)
        hud.aviso(texto)
        push.enviar_em_segundo_plano("Alerta de segurança", texto)
        dizer("Acesso não autorizado detectado. Este computador está sob proteção do Jarvis.")

    camera.ao_intruso.append(alguem_no_pc)
    camera.iniciar()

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

    def voz_do_dono(audio):
        """Com o 'só obedece a sua voz' ligado, confere se quem chamou foi você."""
        from voz import identidade

        aceito, nota = identidade.verificar(audio)
        if not aceito:
            logging.info("Voz não reconhecida (nota %.2f)", nota)
            hud.aviso(f"Voz não reconhecida ({nota:.2f}): só obedeço à voz cadastrada.")
        return aceito

    def ouvir_nome(audio):
        texto = transcritor.transcrever_rapido(audio)
        achou, resto = separar_nome(texto) if texto else (False, "")
        if achou and len(resto.split()) >= 2:
            # O pedido veio junto ("Jarvis, abre o CS2"): a passada rápida só serve para achar o nome.
            # Transcreve de novo com a versão caprichada, que erra bem menos nomes de jogos e programas.
            completo = transcritor.transcrever(audio)
            achou_de_novo, resto_bom = separar_nome(completo) if completo else (False, "")
            if achou_de_novo and resto_bom:
                resto = resto_bom
        if achou and not voz_do_dono(audio):
            return False, ""
        return achou, resto

    def depois_da_resposta():
        """Escuta a resposta a um 'Confirma?' ou a continuação da conversa."""
        if jarvis.pendente:
            print("(responda 'sim' ou 'não'...)")
            hud.estado("ouvindo", "Aguardando sua confirmação: sim ou não")
            audio = ouvido.gravar_comando(espera_inicio=10)
            if audio is None:
                jarvis.pendente = None
                hud.aviso("Sem resposta: ação cancelada.")
            return audio
        print(f"(pode continuar falando por {JANELA_CONTINUACAO:.0f} segundos...)")
        hud.estado("ouvindo", "Pode continuar falando")
        return ouvido.gravar_comando(espera_inicio=JANELA_CONTINUACAO)

    print("Aquecendo a IA...")
    hud.estado("iniciando", "Aquecendo a IA")
    inicio_ia = time.monotonic()
    try:
        jarvis.aquecer()
        logging.info("INICIO: IA carregada em %.1fs", time.monotonic() - inicio_ia)
    except Exception as erro:
        logging.warning("INICIO: não consegui aquecer a IA (%s)", erro)

    from ferramentas import nuvem

    nuvem.iniciar_vigia(aviso=hud.aviso)  # jogo aberto: pensa na nuvem e libera a placa de vídeo

    from ferramentas import briefing

    if BOM_DIA and briefing.deve_dar_bom_dia():  # primeira vez no dia, de manhã
        briefing.marcar_bom_dia()
        hud.estado("pensando", "Preparando o resumo do dia")
        try:
            dizer(jarvis.perguntar("Bom dia, Jarvis! Me dá o resumo do dia.") or "Bom dia!")
        except Exception:
            dizer(f"Bom dia, {NOME_USUARIO}. Sistemas online.")
    else:
        dizer(f"Sistemas online. Às suas ordens, {NOME_USUARIO}.")

    # Atualização: logo depois de instalar, conta o que mudou; e vigia o GitHub (ao abrir e a cada 30 min)
    from ferramentas import atualizacao

    concluida = atualizacao.recem_atualizado()
    if concluida:
        dizer(concluida)

    def avisar_atualizacao(nova):
        """Versão nova publicada: pergunta (voz, HUD com botões e celular) e já fica ouvindo o 'sim'."""
        if jarvis.pendente or fala.falando:
            return
        precisa, descricao = ferramentas.prever("atualizar_jarvis", {})
        if not precisa:
            return
        jarvis.pendente = ("atualizar_jarvis", {}, descricao)
        frase = atualizacao.frase_de_aviso(nova, NOME_USUARIO)
        hud.emitir("atualizacao", versao=nova["versao"], novidades=(nova.get("novidades") or [])[:6])
        push.enviar_em_segundo_plano(f"Jarvis {nova['versao']} disponível",
                                     atualizacao.resumo_das_novidades(nova.get("novidades") or [])
                                     or "Abra o Jarvis e diga 'pode atualizar'.")
        dizer(frase)
        ouvido.forcar_ativacao()  # já escuta: basta dizer "sim" ou "agora não"

    atualizacao.ao_ter_versao_nova.append(avisar_atualizacao)
    atualizacao.iniciar_vigia()

    def escutar_uma_vez():
        """Espera um chamado e atende. Devolve False quando o usuário pediu para desligar."""
        print('🎙  Diga "Jarvis" ou "Hey Jarvis"...')
        hud.estado("aguardando")
        chamada = ouvido.esperar_ativacao(verificar=hud.comando_digitado,
                                          ouvir_nome=ouvir_nome if ATIVACAO_PT else None)

        if isinstance(chamada, str):  # comando digitado no HUD
            return processar(chamada)

        if isinstance(chamada, float) and not ouvido.ultima_forcada and not voz_do_dono(ouvido.ultimo_audio):
            return True  # "Hey Jarvis" de outra voz (TV, visita): ignora

        bipe()
        pedido = chamada[1] if isinstance(chamada, tuple) else ""
        if len(pedido.split()) >= 2:  # "Jarvis, que horas são?": o pedido veio junto
            if not processar(pedido):
                return False
            audio = depois_da_resposta()
        else:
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
                return False
            audio = depois_da_resposta()
        return True

    logging.info("INICIO: pronto, esperando o 'Jarvis'")
    try:
        while True:
            try:
                if not escutar_uma_vez():
                    return True
            except KeyboardInterrupt:
                raise
            except Exception as erro:  # um erro num pedido não pode derrubar o Jarvis inteiro
                logging.exception("ERRO no laço principal: %s", erro)
                hud.aviso(f"Tive um problema ({erro}), mas continuo ouvindo.")
                time.sleep(1)
    except KeyboardInterrupt:
        print("\nAté logo.")
        return True
    finally:
        coach.parar()
        ouvido.fechar()


if __name__ == "__main__":
    main()
