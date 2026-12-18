"""
Gestos com a mão: catálogo, reconhecimento, ações e o guia ilustrado.

São 14 gestos: 7 que o MediaPipe já reconhece, 5 que o Jarvis reconhece pela posição dos
dedos (👌 🤘 🤙 3️⃣ 4️⃣) e 2 movimentos (passar a mão para a direita ou para a esquerda).

Cada gesto faz uma ação, e você pode trocar qualquer uma por voz:
    "Jarvis, quando eu fizer rock, abre o Spotify"
    "Jarvis, o gesto de 3 dedos agora tira print"
    "Jarvis, volta os gestos pro padrão"
As escolhas ficam em gestos.json, na pasta do Jarvis. Ações perigosas (desligar o PC,
organizar pastas...) nunca podem ir num gesto: um gesto sem querer não pode causar estrago.

"Jarvis, me mostra os gestos" abre um guia ilustrado no navegador.
"""

import html
import json
import math
import os
import unicodedata
import webbrowser
from collections import deque
from datetime import datetime
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_CONFIG = PASTA / "gestos.json"

# id: (emoji, nome, como fazer, segundos segurando, ação padrão)
CATALOGO = {
    "mao_aberta": ("✋", "Mão aberta", "Mão aberta e parada, palma para a câmera.", 0,
                   {"especial": "tocar_pausar"}),
    "vitoria": ("✌️", "Paz e amor (V)", "Indicador e médio esticados, os outros dobrados.", 0,
                {"especial": "proxima"}),
    "eu_te_amo": ("🤟", "Eu te amo", "Polegar, indicador e mindinho esticados.", 0,
                  {"especial": "anterior"}),
    "joinha": ("👍", "Joinha", "Polegar para cima. Segurando, continua aumentando.", 0,
               {"especial": "volume_mais"}),
    "joinha_baixo": ("👎", "Joinha para baixo", "Polegar para baixo. Segurando, continua diminuindo.", 0,
                     {"especial": "volume_menos"}),
    "indicador": ("☝️", "Indicador para cima", "Só o indicador esticado, apontando para cima.", 0,
                  {"especial": "ouvir"}),
    "punho": ("✊", "Mão fechada", "Mão fechada, parada por 1 segundo.", 1.0,
              {"especial": "mudo"}),
    "ok": ("👌", "OK", "Ponta do polegar encostada na do indicador; os outros três esticados.", 0,
           {"ferramenta": "hora_e_data", "falar": True}),
    "rock": ("🤘", "Rock", "Indicador e mindinho esticados, polegar dobrado.", 0,
             {"ferramenta": "tocar_musica", "argumentos": {"busca": "rock clássico", "tipo": "playlist"}}),
    "hang_loose": ("🤙", "Hang loose", "Só o polegar e o mindinho esticados.", 0,
                   {"ferramenta": "mostrar_area_de_trabalho"}),
    "tres": ("3️⃣", "Três dedos", "Indicador, médio e anelar esticados.", 0.5,
             {"ferramenta": "tirar_print", "falar": True}),
    "quatro": ("4️⃣", "Quatro dedos", "Quatro dedos esticados e o polegar dobrado.", 0.5,
               {"ferramenta": "status_pc", "falar": True}),
    "deslizar_direita": ("👉", "Passar para a direita", "Mão aberta passando rápido para a SUA direita.", 0,
                         {"especial": "proxima"}),
    "deslizar_esquerda": ("👈", "Passar para a esquerda", "Mão aberta passando rápido para a SUA esquerda.", 0,
                          {"especial": "anterior"}),
}

ESPECIAIS = {
    "tocar_pausar": "pausa / continua a música",
    "proxima": "próxima música",
    "anterior": "música anterior",
    "volume_mais": "aumenta o volume (+10)",
    "volume_menos": "diminui o volume (−10)",
    "mudo": "liga / desliga o som",
    "ouvir": "o Jarvis começa a ouvir",
}
REPETEM_SEGURANDO = {"volume_mais", "volume_menos"}

DO_MEDIAPIPE = {"Open_Palm": "mao_aberta", "Victory": "vitoria", "ILoveYou": "eu_te_amo",
                "Thumb_Up": "joinha", "Thumb_Down": "joinha_baixo", "Pointing_Up": "indicador",
                "Closed_Fist": "punho"}

# Nomes falados -> id (para "quando eu fizer rock...")
APELIDOS = {
    "mao aberta": "mao_aberta", "palma": "mao_aberta", "v": "vitoria", "paz e amor": "vitoria",
    "vitoria": "vitoria", "dois dedos": "vitoria", "eu te amo": "eu_te_amo", "joinha": "joinha",
    "joia": "joinha", "positivo": "joinha", "joinha para baixo": "joinha_baixo", "negativo": "joinha_baixo",
    "joinha pra baixo": "joinha_baixo", "indicador": "indicador", "dedo para cima": "indicador",
    "punho": "punho", "mao fechada": "punho", "soco": "punho", "ok": "ok", "rock": "rock",
    "chifrinho": "rock", "hang loose": "hang_loose", "hang": "hang_loose", "aloha": "hang_loose",
    "tres dedos": "tres", "3 dedos": "tres", "tres": "tres", "quatro dedos": "quatro", "4 dedos": "quatro",
    "quatro": "quatro", "passar para a direita": "deslizar_direita", "deslizar para a direita": "deslizar_direita",
    "direita": "deslizar_direita", "passar para a esquerda": "deslizar_esquerda",
    "deslizar para a esquerda": "deslizar_esquerda", "esquerda": "deslizar_esquerda",
}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower().replace("_", " "))
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def id_do_gesto(nome):
    n = _normalizar(nome)
    if n.replace(" ", "_") in CATALOGO:
        return n.replace(" ", "_")
    for chave in sorted(APELIDOS, key=len, reverse=True):
        if n == chave or n.endswith(" " + chave) or n.startswith(chave + " "):
            return APELIDOS[chave]
    return None


# ---------------------------------------------------------------- configuração

def _ler_config():
    try:
        dados = json.loads(ARQ_CONFIG.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def acoes():
    """Ação atual de cada gesto (padrão + o que você mudou em gestos.json)."""
    mudancas = _ler_config()
    return {g: (mudancas[g] if isinstance(mudancas.get(g), dict) else info[4]) for g, info in CATALOGO.items()}


def descrever(acao):
    if not acao or acao.get("desligado"):
        return "nada (desligado)"
    if "especial" in acao:
        return ESPECIAIS.get(acao["especial"], acao["especial"])
    nome = acao.get("ferramenta", "")
    args = acao.get("argumentos") or {}
    amigaveis = {
        "abrir_programa": lambda a: f"abre {a.get('nome', 'um programa')}",
        "tocar_musica": lambda a: f"toca {a.get('busca', 'música')} no YouTube Music",
        "executar_rotina": lambda a: f"roda a rotina \"{a.get('nome', '')}\"",
        "hora_e_data": lambda a: "fala a hora",
        "status_pc": lambda a: "fala como está o PC",
        "tirar_print": lambda a: "tira um print da tela",
        "mostrar_area_de_trabalho": lambda a: "mostra a área de trabalho",
        "clima": lambda a: "fala o clima",
        "bloquear_pc": lambda a: "bloqueia o PC",
        "controlar_casa": lambda a: f"{a.get('acao', 'controla')} {a.get('dispositivo', 'a casa')}",
        "resumo_do_dia": lambda a: "dá o resumo do dia",
        "ler_emails": lambda a: "lê os e-mails novos",
    }
    if nome in amigaveis:
        return amigaveis[nome](args)
    extra = ", ".join(f"{k}={v}" for k, v in args.items())
    return f"{nome}({extra})" if extra else nome


# ---------------------------------------------------------------- reconhecimento pela posição dos dedos

def _dist(a, b):
    return math.dist((a[0], a[1]), (b[0], b[1]))


def dedos_esticados(p):
    """p: 21 pontos (x, y) da mão (padrão do MediaPipe). Devolve quais dedos estão esticados."""
    punho = p[0]
    dedos = {}
    for nome, (pip, ponta) in {"indicador": (6, 8), "medio": (10, 12), "anelar": (14, 16),
                               "mindinho": (18, 20)}.items():
        dedos[nome] = _dist(p[ponta], punho) > _dist(p[pip], punho) * 1.12
    palma = _dist(p[0], p[9]) or 1e-6
    # polegar esticado: ponta longe da base do mindinho e afastada da palma
    dedos["polegar"] = (_dist(p[4], p[17]) > _dist(p[3], p[17]) * 1.05
                        and _dist(p[4], p[9]) > palma * 0.75)
    return dedos


def pose_pelos_dedos(p):
    """Os gestos que o MediaPipe não conhece: ok, rock, hang_loose, tres, quatro (ou None)."""
    d = dedos_esticados(p)
    palma = _dist(p[0], p[9]) or 1e-6
    if _dist(p[4], p[8]) < palma * 0.35 and d["medio"] and d["anelar"] and d["mindinho"]:
        return "ok"
    pol, ind, med, ane, mind = d["polegar"], d["indicador"], d["medio"], d["anelar"], d["mindinho"]
    if ind and mind and not med and not ane and not pol:
        return "rock"
    if pol and mind and not ind and not med and not ane:
        return "hang_loose"
    if ind and med and ane and not mind:
        return "tres"
    if ind and med and ane and mind and not pol:
        return "quatro"
    return None


def classificar(categoria_mp, pontos=None):
    """Junta o que o MediaPipe disse com a posição dos dedos e devolve o id do gesto (ou None)."""
    if pontos:
        pose = pose_pelos_dedos(pontos)
        # o MediaPipe chama 🤘 de "eu te amo" e 👌/3/4 de "nada" ou "mão aberta": os dedos decidem
        if pose == "ok" and categoria_mp not in ("Thumb_Up", "Thumb_Down", "Victory"):
            return "ok"
        if pose and categoria_mp in (None, "", "None", "ILoveYou", "Open_Palm"):
            if not (pose == "quatro" and categoria_mp == "Open_Palm"):
                return pose
    return DO_MEDIAPIPE.get(categoria_mp)


class Deslize:
    """Percebe a mão aberta passando rápido para um lado."""

    def __init__(self, distancia=0.22, janela=0.6, espera=1.0):
        self.distancia, self.janela, self.espera = distancia, janela, espera
        self.pontos = deque()
        self.ultimo = -1e9

    def movendo(self, agora, limite=0.05):
        recentes = [x for t, x in self.pontos if agora - t <= 0.3]
        return len(recentes) >= 2 and max(recentes) - min(recentes) > limite

    def atualizar(self, x, mao_aberta, agora):
        """x: centro da mão na imagem (0 a 1). Devolve 'deslizar_direita', 'deslizar_esquerda' ou None."""
        if x is None or not mao_aberta:
            self.pontos.clear()
            return None
        self.pontos.append((agora, x))
        while self.pontos and agora - self.pontos[0][0] > self.janela:
            self.pontos.popleft()
        if agora - self.ultimo < self.espera or len(self.pontos) < 3:
            return None
        deslocamento = self.pontos[-1][1] - self.pontos[0][1]
        if abs(deslocamento) >= self.distancia:
            self.ultimo = agora
            self.pontos.clear()
            # a webcam não espelha: mão indo para a SUA direita anda para a esquerda na imagem
            return "deslizar_direita" if deslocamento < 0 else "deslizar_esquerda"
        return None


class Gestos:
    """Transforma o gesto de cada quadro em disparos, sem disparar sem querer."""

    def __init__(self, estavel=3, espera=1.2, repetir=0.8):
        self.estavel, self.espera, self.repetir = estavel, espera, repetir
        self.atual, self.contagem, self.desde = None, 0, 0.0
        self.ultimo_disparo, self.ultimo_gesto = -1e9, None

    def atualizar(self, gesto, agora, repete=False):
        """gesto: id do catálogo (ou None). Devolve o id quando é hora de agir."""
        if gesto not in CATALOGO:
            gesto = None
        if gesto != self.atual:
            self.atual, self.contagem, self.desde = gesto, 0, agora
            if gesto is None:
                self.ultimo_gesto = None  # baixou a mão: o mesmo gesto pode valer de novo
            return None
        if gesto is None:
            return None
        self.contagem += 1
        if self.contagem < self.estavel or agora - self.desde < CATALOGO[gesto][3]:
            return None
        if gesto == self.ultimo_gesto:  # continua segurando
            if repete and agora - self.ultimo_disparo >= self.repetir:
                self.ultimo_disparo = agora
                return gesto
            return None
        if agora - self.ultimo_disparo < self.espera:
            return None
        self.ultimo_disparo, self.ultimo_gesto = agora, gesto
        return gesto

    def disparar_movimento(self, gesto, agora):
        """Os movimentos já chegam prontos; só respeita a espera entre gestos."""
        if agora - self.ultimo_disparo < self.espera:
            return None
        self.ultimo_disparo, self.ultimo_gesto = agora, gesto
        return gesto


def repete(gesto):
    return acoes().get(gesto, {}).get("especial") in REPETEM_SEGURANDO


# ---------------------------------------------------------------- executar

ao_falar = []         # funções chamadas com o texto a falar (resultado de "falar": true)
ao_pedir_escuta = []  # funções chamadas quando o gesto é "ouvir"


def executar(gesto):
    """Faz a ação do gesto. Devolve a descrição curta (para o HUD)."""
    import ferramentas

    from . import midia

    acao = acoes().get(gesto) or {}
    if acao.get("desligado"):
        return None
    especial = acao.get("especial")
    if especial in ("tocar_pausar", "proxima", "anterior"):
        midia.controlar_midia(especial)
    elif especial in ("volume_mais", "volume_menos"):
        vol = midia._volume()
        atual = round(vol.GetMasterVolumeLevelScalar() * 100)
        novo = max(0, min(100, atual + (10 if especial == "volume_mais" else -10)))
        vol.SetMasterVolumeLevelScalar(novo / 100, None)
    elif especial == "mudo":
        vol = midia._volume()
        vol.SetMute(0 if vol.GetMute() else 1, None)
    elif especial == "ouvir":
        for funcao in list(ao_pedir_escuta):
            funcao()
    elif acao.get("ferramenta"):
        nome = acao["ferramenta"]
        if nome not in ferramentas.registro.FERRAMENTAS or ferramentas.e_perigosa(nome):
            return None  # segurança: gesto nunca dispara ação perigosa
        resultado = ferramentas.executar(nome, acao.get("argumentos") or {})
        if acao.get("falar"):
            for funcao in list(ao_falar):
                funcao(resultado)
    texto = descrever(acao)
    return f"{CATALOGO[gesto][0]} {texto[:1].upper()}{texto[1:]}"


# ---------------------------------------------------------------- ferramentas de voz

PROIBIDAS_EM_GESTO = {"controle_por_gestos", "modo_presenca", "configurar_gesto", "guia_de_gestos"}


@ferramenta(
    "Troca o que um gesto com a mão faz. Gestos: mão aberta, V (paz e amor), eu te amo, joinha, joinha "
    "para baixo, indicador, mão fechada, OK, rock, hang loose, três dedos, quatro dedos, passar para a "
    "direita, passar para a esquerda. A ação é qualquer ferramenta não perigosa com seus argumentos "
    "(ex.: abrir_programa com nome=spotify; executar_rotina com nome=modo jogo). Use 'padrao' em "
    "ferramenta para voltar ao original e 'nada' para desligar o gesto. "
    "Use para 'quando eu fizer rock abre o Spotify'.",
    {
        "gesto": {"type": "string", "description": "Nome do gesto, ex.: rock, OK, três dedos"},
        "ferramenta": {"type": "string",
                       "description": "Nome da ferramenta, ou 'padrao' (volta ao original) ou 'nada' (desliga)"},
        "argumentos": {"type": "object", "description": "Argumentos da ferramenta (ex.: {\"nome\": \"spotify\"})"},
        "falar": {"type": "boolean", "description": "true para o Jarvis falar o resultado em voz alta"},
    },
    ["gesto", "ferramenta"],
)
def configurar_gesto(gesto, ferramenta, argumentos=None, falar=False):
    import ferramentas as todas

    alvo = id_do_gesto(gesto)
    if not alvo:
        return f"Não conheço o gesto '{gesto}'. Diga 'me mostra os gestos' para ver a lista."
    emoji, nome = CATALOGO[alvo][:2]
    config = _ler_config()
    escolha = _normalizar(ferramenta)
    if escolha in ("padrao", "original", "voltar"):
        config.pop(alvo, None)
        resposta = f"{emoji} {nome} voltou a: {descrever(CATALOGO[alvo][4])}."
    elif escolha in ("nada", "desligar", "nenhuma"):
        config[alvo] = {"desligado": True}
        resposta = f"{emoji} {nome} desligado."
    else:
        nome_ferramenta = ferramenta.strip()
        if nome_ferramenta not in todas.registro.FERRAMENTAS:
            return f"Não existe a ferramenta '{ferramenta}'."
        if todas.e_perigosa(nome_ferramenta) or nome_ferramenta in PROIBIDAS_EM_GESTO:
            return ("Por segurança, ações que pedem confirmação (ou que mexem nos próprios gestos) "
                    "não podem ir num gesto.")
        if isinstance(argumentos, str):
            try:
                argumentos = json.loads(argumentos)
            except ValueError:
                argumentos = {}
        acao = {"ferramenta": nome_ferramenta, "argumentos": argumentos if isinstance(argumentos, dict) else {}}
        if falar in (True, "true", "sim"):
            acao["falar"] = True
        config[alvo] = acao
        resposta = f"Feito: {emoji} {nome} agora {descrever(acao)}."
    ARQ_CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    return resposta


@ferramenta("Volta todos os gestos com a mão para as ações originais.")
def gestos_padrao():
    ARQ_CONFIG.write_text("{}", encoding="utf-8")
    return "Todos os gestos voltaram ao padrão."


def gerar_guia(destino):
    """Cria a página HTML do guia de gestos (com as ações atuais) e devolve o caminho."""
    atuais = acoes()
    padrao = {g: CATALOGO[g][4] for g in CATALOGO}
    cartoes = []
    for g, (emoji, nome, como, segurar, _) in CATALOGO.items():
        mudou = atuais[g] != padrao[g]
        tipo = "movimento" if g.startswith("deslizar") else ("mediapipe" if g in DO_MEDIAPIPE.values() else "dedos")
        cartoes.append(f"""
      <article class="cartao{' mudou' if mudou else ''}">
        <div class="emoji" aria-hidden="true">{emoji}</div>
        <h2>{html.escape(nome)}</h2>
        <p class="como">{html.escape(como)}</p>
        <p class="acao"><span>faz</span> {html.escape(descrever(atuais[g]))}</p>
        <p class="rodape">{'personalizado · ' if mudou else ''}{tipo}{(' · segure ' + f'{segurar:g}'.replace('.', ',') + ' s') if segurar else ''}</p>
      </article>""")
    pagina = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Guia de gestos do Jarvis</title>
<style>
  :root {{ --fundo:#02060b; --painel:#071421; --borda:#123047; --ciano:#4fd8ff; --texto:#d7f4ff; --suave:#7fa3b8; --ouro:#ffb547; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--fundo); color:var(--texto); font:16px/1.5 system-ui, "Segoe UI", sans-serif; }}
  main {{ max-width:1120px; margin:0 auto; padding:40px 16px 56px; }}
  h1 {{ margin:0; letter-spacing:.35em; font-weight:600; color:var(--ciano); text-shadow:0 0 18px rgba(79,216,255,.45); }}
  .sub {{ color:var(--suave); margin:6px 0 28px; }}
  .grade {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:14px; }}
  .cartao {{ background:var(--painel); border:1px solid var(--borda); border-radius:14px; padding:18px; display:flex; flex-direction:column; gap:6px; }}
  .cartao.mudou {{ border-color:var(--ouro); }}
  .emoji {{ font-size:46px; line-height:1; }}
  h2 {{ margin:6px 0 0; font-size:18px; }}
  .como {{ margin:0; color:var(--suave); font-size:14px; flex:1; }}
  .acao {{ margin:6px 0 0; font-weight:600; color:var(--ciano); }}
  .acao span {{ font-weight:400; color:var(--suave); font-size:12px; text-transform:uppercase; letter-spacing:.12em; margin-right:4px; }}
  .mudou .acao {{ color:var(--ouro); }}
  .rodape {{ margin:0; font-size:11px; color:var(--suave); text-transform:uppercase; letter-spacing:.1em; }}
  section.dicas {{ margin-top:32px; background:var(--painel); border:1px solid var(--borda); border-radius:14px; padding:20px 22px; }}
  section.dicas h2 {{ margin-top:0; color:var(--ciano); font-size:18px; }}
  code {{ background:#0c2233; padding:1px 6px; border-radius:6px; }}
  li {{ margin:4px 0; }}
</style>
</head>
<body>
<main>
  <h1>J.A.R.V.I.S.</h1>
  <p class="sub">Guia de gestos · gerado em {datetime.now():%d/%m/%Y às %H:%M} · os cartões em dourado você personalizou</p>
  <div class="grade">{''.join(cartoes)}
  </div>
  <section class="dicas">
    <h2>Personalizar pela voz</h2>
    <ul>
      <li>"Jarvis, quando eu fizer <b>rock</b>, abre o <b>Spotify</b>"</li>
      <li>"Jarvis, o gesto de <b>três dedos</b> agora roda o <b>modo jogo</b>"</li>
      <li>"Jarvis, <b>OK</b> agora fala o <b>clima</b>"</li>
      <li>"Jarvis, desliga o gesto de <b>mão fechada</b>" · "Jarvis, volta os gestos pro padrão"</li>
    </ul>
    <h2>Dicas</h2>
    <ul>
      <li>Fique a uns 50 cm a 1 m da webcam, com a mão bem iluminada.</li>
      <li>Segure o gesto parado um instante. Para repetir o mesmo gesto, baixe a mão e faça de novo.</li>
      <li>Por segurança, ações que pedem confirmação (desligar o PC, organizar pastas) nunca vão num gesto.</li>
      <li>As escolhas ficam em <code>gestos.json</code>, na pasta do Jarvis. A imagem da câmera não é gravada.</li>
    </ul>
  </section>
</main>
</body>
</html>
"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina, encoding="utf-8")
    return destino


def _pasta_documentos():
    pasta = os.getenv("JARVIS_DOCUMENTOS")
    return Path(os.path.expandvars(pasta)) if pasta else Path.home() / "Documents" / "Jarvis"


@ferramenta(
    "Abre no navegador um guia ilustrado com TODOS os gestos com a mão (14), como fazer cada um e o que "
    "cada um faz agora. Use para 'me mostra os gestos', 'quais gestos existem', 'mais opções de gestos'.",
)
def guia_de_gestos():
    caminho = gerar_guia(_pasta_documentos() / "Guia de gestos do Jarvis.html")
    webbrowser.open(caminho.as_uri())
    return (f"Abri o guia com os 14 gestos no navegador (salvo em {caminho}). "
            "Para mudar um, é só dizer, por exemplo: 'quando eu fizer rock, abre o Spotify'.")
