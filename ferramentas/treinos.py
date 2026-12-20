"""
Treinos por voz para a busca de emprego.

1. Entrevista simulada: "Jarvis, me entrevista pra vaga de front-end júnior"
   Ele faz 5 perguntas (técnicas e comportamentais), uma por vez. Depois de cada resposta dá
   uma nota de 0 a 10, um ponto forte e uma dica. No fim, o resumo e a média.
   "Como estou indo nas entrevistas?" mostra a evolução.

2. Treino de inglês: "Jarvis, vamos treinar inglês"
   Ele passa a conversar SÓ em inglês (voz e reconhecimento em inglês), em nível fácil,
   e corrige seus erros com calma ("Small fix: ..."). "Jarvis, stop the practice" encerra.

O histórico das notas fica em treinos.json (só no seu PC).
"""

import json
import random
from datetime import datetime
from pathlib import Path

from .registro import ferramenta

ARQ_HISTORICO = Path(__file__).resolve().parent.parent / "treinos.json"

PERGUNTAS = {
    "html": ["O que é HTML semântico e por que ele importa para acessibilidade e SEO?",
             "Qual a diferença entre as tags section, article e div?"],
    "css": ["Explique o box model do CSS.",
            "Quando você usaria Flexbox e quando usaria Grid?",
            "Como você deixa um site responsivo? Fale de media queries e unidades relativas."],
    "javascript": ["Qual a diferença entre var, let e const?",
                   "O que é o event loop e como funcionam as Promises e o async/await?",
                   "Qual a diferença entre == e ===?",
                   "Como você manipula o DOM sem framework? Dê um exemplo de evento de clique."],
    "react": ["O que são props e state no React?",
              "Para que serve o useEffect e quando ele roda?",
              "Por que o React pede uma key em listas?"],
    "git": ["Qual a diferença entre git merge e git rebase?",
            "Como você resolveria um conflito de merge?"],
    "comportamental": ["Fale um pouco sobre você e por que quer trabalhar com desenvolvimento.",
                       "Conte de um projeto seu do qual você se orgulha. Qual foi o maior desafio?",
                       "Como você faz quando não sabe resolver um problema no código?",
                       "Conte de uma vez em que recebeu uma crítica. Como reagiu?",
                       "Onde você se vê daqui a dois anos?"],
}

_modo = {"tipo": None}
ao_mudar_idioma = []  # funções chamadas com "en" ou "pt" (o modo voz troca voz e reconhecimento)


def _avisar_idioma(idioma):
    if idioma == "pt":
        from . import idioma as modo

        if modo.ingles():  # o modo inglês continua ligado: não volta pro português no fim do treino
            idioma = "en"
    for funcao in list(ao_mudar_idioma):
        try:
            funcao(idioma)
        except Exception:
            pass


def _ler_historico():
    try:
        dados = json.loads(ARQ_HISTORICO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except (OSError, ValueError):
        return []


def escolher_perguntas(foco="", quantidade=5, sorteio=None):
    sorteio = sorteio or random.Random()
    foco = (foco or "").lower()
    temas = [t for t in PERGUNTAS if t in foco] or ["html", "css", "javascript", "react", "git"]
    tecnicas = [(t, p) for t in temas for p in PERGUNTAS[t]]
    sorteio.shuffle(tecnicas)
    comportamentais = [("comportamental", p) for p in PERGUNTAS["comportamental"]]
    sorteio.shuffle(comportamentais)
    escolhidas = [comportamentais[0]] + tecnicas[: quantidade - 2] + [comportamentais[1]]
    return escolhidas[:quantidade]


def instrucao():
    """Texto extra para a IA enquanto um treino está ativo (vazio se não houver)."""
    tipo = _modo["tipo"]
    if tipo == "entrevista":
        lista = "\n".join(f"{i}. [{t}] {p}" for i, (t, p) in enumerate(_modo["perguntas"], 1))
        return (
            "\n\nMODO ENTREVISTA SIMULADA ATIVO. Você é um entrevistador gentil, mas exigente, de uma empresa "
            f"que contrata para a vaga: {_modo['vaga']}. Faça as perguntas abaixo UMA POR VEZ, na ordem.\n"
            f"{lista}\n"
            "Depois de cada resposta do candidato: dê uma nota de 0 a 10, diga um ponto forte e uma dica "
            "curta de melhoria (em até 3 frases), chame a ferramenta registrar_nota_entrevista com a nota e o "
            "tema, e então faça a PRÓXIMA pergunta. Se ele pedir, explique a resposta ideal. Depois da última, "
            "chame encerrar_treino. Não use outras ferramentas durante a entrevista."
        )
    if tipo == "ingles":
        return (
            "\n\nENGLISH PRACTICE MODE IS ON. From now on, reply ONLY in English, at an easy "
            f"{_modo['nivel']} level, in 1 to 3 short sentences, and always end with a simple question to keep "
            "the conversation going. When the user makes a mistake, start with 'Small fix:' and show the "
            "corrected sentence, then continue naturally. If the user speaks Portuguese, answer in English and "
            "teach how to say it in English. Topics can be daily life, work in tech, games, job interviews. "
            "When the user says stop, end or 'encerra', call the tool encerrar_treino."
        )
    return ""


def ativo():
    return _modo["tipo"]


@ferramenta(
    "Começa uma ENTREVISTA DE EMPREGO SIMULADA por voz (front-end júnior por padrão): o Jarvis faz 5 "
    "perguntas, uma por vez, e dá nota e dica a cada resposta. Use para 'me entrevista', 'simula uma "
    "entrevista', 'treinar entrevista de React'.",
    {"vaga": {"type": "string", "description": "Vaga ou foco (ex.: front-end júnior, React, JavaScript)"}},
)
def iniciar_entrevista(vaga="desenvolvedor front-end júnior"):
    _avisar_idioma("pt")
    perguntas = escolher_perguntas(vaga)
    _modo.update(tipo="entrevista", vaga=vaga or "desenvolvedor front-end júnior", perguntas=perguntas,
                 notas=[], inicio=datetime.now().isoformat(timespec="minutes"))
    return (f"Entrevista simulada para {_modo['vaga']} começando: são {len(perguntas)} perguntas. "
            f"Responda com calma, como numa entrevista de verdade. Primeira pergunta: {perguntas[0][1]}")


@ferramenta(
    "Registra a nota (0 a 10) de uma resposta na entrevista simulada. Use só durante o modo entrevista.",
    {"nota": {"type": "number", "description": "Nota de 0 a 10"},
     "tema": {"type": "string", "description": "Tema da pergunta (html, css, javascript, react, git, comportamental)"}},
    ["nota"],
)
def registrar_nota_entrevista(nota, tema="geral"):
    if _modo["tipo"] != "entrevista":
        return "Nenhuma entrevista em andamento."
    try:
        nota = max(0.0, min(10.0, float(nota)))
    except (TypeError, ValueError):
        return "Nota inválida."
    _modo["notas"].append({"tema": str(tema or "geral").lower(), "nota": nota})
    feitas = len(_modo["notas"])
    total = len(_modo["perguntas"])
    if feitas >= total:
        return f"Nota {nota:g} registrada. Era a última pergunta: agora chame encerrar_treino."
    return f"Nota {nota:g} registrada ({feitas}/{total}). Próxima pergunta: {_modo['perguntas'][feitas][1]}"


@ferramenta(
    "Começa um TREINO DE CONVERSAÇÃO EM INGLÊS: o Jarvis passa a falar e ouvir só em inglês e corrige os "
    "erros com calma. Use para 'vamos treinar inglês', 'conversa comigo em inglês'.",
    {"nivel": {"type": "string", "description": "basic, intermediate ou advanced (padrão: intermediate)"}},
)
def iniciar_ingles(nivel="intermediate"):
    nivel = str(nivel or "intermediate").lower()
    if nivel not in ("basic", "intermediate", "advanced"):
        nivel = {"basico": "basic", "básico": "basic", "avancado": "advanced", "avançado": "advanced"}.get(
            nivel, "intermediate")
    _modo.update(tipo="ingles", nivel=nivel, inicio=datetime.now().isoformat(timespec="minutes"))
    _avisar_idioma("en")
    return ("Let's practice English! I'll speak only English and gently fix your mistakes. "
            "To stop, just say: Jarvis, stop the practice. So, how was your day today?")


@ferramenta(
    "Encerra o treino em andamento (entrevista simulada ou inglês) e dá o resumo. Use para 'encerra o "
    "treino', 'para a entrevista', 'stop the practice'.",
)
def encerrar_treino():
    tipo = _modo["tipo"]
    if not tipo:
        return "Nenhum treino em andamento."
    _modo["tipo"] = None
    _avisar_idioma("pt")
    if tipo == "ingles":
        return "Treino de inglês encerrado. Bom trabalho! Voltei para o português."
    notas = _modo.get("notas") or []
    if not notas:
        return "Entrevista encerrada antes das notas. Quando quiser, é só pedir outra."
    media = sum(n["nota"] for n in notas) / len(notas)
    fracos = sorted({n["tema"] for n in notas if n["nota"] < 6})
    historico = _ler_historico()
    historico.append({"data": _modo.get("inicio"), "vaga": _modo.get("vaga"), "media": round(media, 1),
                      "notas": notas})
    ARQ_HISTORICO.write_text(json.dumps(historico[-50:], ensure_ascii=False, indent=1), encoding="utf-8")
    texto = f"Entrevista encerrada. Média {media:.1f} em {len(notas)} respostas."
    if fracos:
        texto += f" Vale revisar: {', '.join(fracos)}."
    if len(historico) > 1:
        anterior = historico[-2]["media"]
        texto += f" Na anterior você teve {anterior:g}" + (" — melhorou!" if media > anterior else ".")
    return texto


@ferramenta("Mostra a evolução nas entrevistas simuladas (médias e temas fracos). Use para 'como estou indo nas entrevistas?'.")
def evolucao_entrevistas():
    historico = _ler_historico()
    if not historico:
        return "Você ainda não fez nenhuma entrevista simulada. Diga 'me entrevista' para começar."
    ultimas = historico[-5:]
    medias = ", ".join(f"{h['media']:g}" for h in ultimas)
    por_tema = {}
    for h in historico:
        for n in h.get("notas", []):
            por_tema.setdefault(n["tema"], []).append(n["nota"])
    piores = sorted(por_tema.items(), key=lambda x: sum(x[1]) / len(x[1]))[:2]
    temas = ", ".join(f"{t} ({sum(v) / len(v):.1f})" for t, v in piores)
    return (f"{len(historico)} entrevista(s) feitas. Últimas médias: {medias}. "
            f"Temas mais fracos até agora: {temas}.")
