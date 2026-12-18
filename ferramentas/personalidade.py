"""
Personalidades: J.A.R.V.I.S. (padrão) e F.R.I.D.A.Y.

"Jarvis, chama a Friday" / "Friday, volta o Jarvis".
Troca a voz, o jeito de falar e o nome no HUD. A escolha fica salva em estado.json.
O nome "Jarvis" sempre funciona para chamar; "Friday" também.
"""

import json
from pathlib import Path

from .registro import ferramenta

ARQ_ESTADO = Path(__file__).resolve().parent.parent / "estado.json"

PERSONAS = {
    "jarvis": {
        "titulo": "J.A.R.V.I.S.",
        "voz": None,  # usa a do .env (JARVIS_VOZ), padrão Antonio
        "velocidade": None,
        "tom": None,
        "efeito": None,
        "instrucao": "",
        "saudacao": "J.A.R.V.I.S. de volta. Às suas ordens, {nome}.",
    },
    "friday": {
        "titulo": "F.R.I.D.A.Y.",
        "voz": "pt-BR-FranciscaNeural",
        "velocidade": "+4%",
        "tom": "+0Hz",
        "efeito": 0.35,
        "instrucao": (
            "\n\nIMPORTANTE: agora você é a F.R.I.D.A.Y. (não o J.A.R.V.I.S.), a assistente que substituiu o "
            "Jarvis nos filmes. Fale no feminino, com um tom mais descontraído e direto, um humor leve e "
            "confiante, e chame o usuário de \"chefe\". Continue usando as mesmas ferramentas e regras."
        ),
        "saudacao": "F.R.I.D.A.Y. online. No que posso ajudar, chefe?",
    },
}
APELIDOS = {"jarvis": "jarvis", "friday": "friday", "fraide": "friday", "fraidei": "friday",
            "sexta-feira": "friday", "sexta feira": "friday", "sexta": "friday"}

ao_trocar = []  # funções chamadas com a persona nova (o modo voz troca a voz e o HUD troca o nome)


def _ler_estado():
    try:
        dados = json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def atual():
    nome = _ler_estado().get("persona", "jarvis")
    return nome if nome in PERSONAS else "jarvis"


def dados(nome=None):
    return PERSONAS[nome or atual()]


def instrucao():
    """Texto que vai no fim das instruções da IA (vazio para o Jarvis)."""
    return dados()["instrucao"]


@ferramenta(
    "Troca a personalidade e a voz do assistente: 'jarvis' (padrão, voz grave e formal) ou 'friday' "
    "(F.R.I.D.A.Y., voz feminina e jeito descontraído). Use para 'chama a Friday', 'quero a Sexta-feira', "
    "'volta o Jarvis'.",
    {"nome": {"type": "string", "enum": ["jarvis", "friday"], "description": "jarvis ou friday"}},
    ["nome"],
)
def trocar_assistente(nome):
    from config import NOME_USUARIO

    escolha = APELIDOS.get(str(nome).strip().lower().replace("f.r.i.d.a.y.", "friday"), None)
    if escolha is None:
        return "Posso ser o J.A.R.V.I.S. ou a F.R.I.D.A.Y."
    if escolha == atual():
        return f"Já estou no modo {PERSONAS[escolha]['titulo']}."
    estado = _ler_estado()
    estado["persona"] = escolha
    ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    for funcao in list(ao_trocar):
        try:
            funcao(escolha)
        except Exception:
            pass
    return PERSONAS[escolha]["saudacao"].format(nome=NOME_USUARIO)
