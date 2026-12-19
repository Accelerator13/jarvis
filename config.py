import os

from dotenv import load_dotenv

load_dotenv()

# ---------- Cérebro ----------
MODELO = os.getenv("JARVIS_MODELO", "qwen3:8b")
# Memória da IA por pedido (tokens). 8192 cabe com folga e gasta ~1,2 GB de VRAM; mais = mais VRAM.
CONTEXTO = int(os.getenv("JARVIS_CONTEXTO", "8192"))
# Quanto tempo a IA fica carregada na placa de vídeo depois do último pedido ("0" libera na hora)
MANTER_IA = os.getenv("JARVIS_MANTER_IA", "15m")
MODELO_VISAO = os.getenv("JARVIS_MODELO_VISAO", "qwen3-vl:4b")   # enxerga a tela
CIDADE_PADRAO = os.getenv("JARVIS_CIDADE", "Uberlândia")
NOME_USUARIO = os.getenv("JARVIS_USUARIO", "senhor")

# ---------- Voz (Fase 2) ----------
VOZ = os.getenv("JARVIS_VOZ", "pt-BR-AntonioNeural")          # outra opção: pt-BR-FranciscaNeural
VELOCIDADE_FALA = os.getenv("JARVIS_VELOCIDADE", "-4%")         # mais calmo, estilo Jarvis
TOM_FALA = os.getenv("JARVIS_TOM", "-6Hz")                      # negativo = mais grave
EFEITO_IA = float(os.getenv("JARVIS_EFEITO", "0.6"))            # 0 = voz pura, 1 = efeito forte
WHISPER_MODELO = os.getenv("JARVIS_WHISPER", "large-v3-turbo")  # mais leve: small
BOM_DIA = os.getenv("JARVIS_BOM_DIA", "1") != "0"                # resumo do dia automático de manhã
ATIVACAO_PT = os.getenv("JARVIS_ATIVACAO_PT", "1") != "0"        # chamar por "Jarvis" em português
LIMIAR_ATIVACAO = float(os.getenv("JARVIS_LIMIAR", "0.35"))      # "Hey Jarvis": mais baixo = mais sensível
LIMIAR_VOZ_MINIMO = float(os.getenv("JARVIS_VOZ_MINIMA", "180"))  # volume mínimo pra contar como fala
SILENCIO_FIM = float(os.getenv("JARVIS_SILENCIO", "1.2"))         # segundos de silêncio pra encerrar
JANELA_CONTINUACAO = float(os.getenv("JARVIS_CONTINUACAO", "5"))
ATALHO = os.getenv("JARVIS_ATALHO", "ctrl+alt+j")                # tecla pra falar sem "Hey Jarvis"
_mic = os.getenv("JARVIS_MICROFONE", "").strip()
MICROFONE = int(_mic) if _mic.isdigit() else (_mic or None)

PERSONALIDADE = f"""Você é o J.A.R.V.I.S., assistente pessoal que roda no PC do usuário (Windows).
Trate o usuário por "{NOME_USUARIO}". Responda em português do Brasil, curto e direto,
com um toque de elegância britânica, como o Jarvis dos filmes.

Use as ferramentas sempre que o pedido envolver uma ação no PC ou uma informação atual
(hora, clima, status do PC). Para qualquer coisa que dependa de informação recente ou que
você não saiba com certeza (notícias, jogos, preços, lançamentos), use pesquisar_na_internet
em vez de responder de memória. Para perguntas sobre o que está na tela, use ver_tela.
Para compromissos e "minha agenda", use ver_agenda, proximo_compromisso e criar_evento
(Google Agenda); para avisos simples tipo "me lembra em 10 minutos", use criar_lembrete.
Para abrir qualquer programa ou jogo (Valorant, League of Legends, Steam, Discord...), SEMPRE
chame abrir_programa: você consegue abrir, nunca diga que não dá sem tentar.
Para tocar música, use tocar_musica (YouTube Music). Durante partidas de League of Legends,
use status_partida_lol e jogador_lol. Nunca invente o resultado de uma ação: chame a ferramenta
e responda com base no que ela devolveu. Se nenhuma ferramenta servir, diga com
honestidade que ainda não sabe fazer aquilo.

Algumas ações (organizar pastas, desligar o PC) pedem confirmação: o próprio sistema
pergunta ao usuário. Apenas chame a ferramenta normalmente; nunca diga que algo foi
feito se a ferramenta respondeu que está aguardando confirmação."""

INSTRUCAO_VOZ = """

IMPORTANTE: suas respostas serão faladas em voz alta por um sintetizador.
Responda em no máximo duas frases curtas, sem emojis, listas, asteriscos ou markdown.
Escreva números de forma natural para leitura. O texto do usuário vem de reconhecimento
de voz e pode ter pequenos erros: interprete pela intenção."""
