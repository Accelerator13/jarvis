"""
Modo inglês: "Jarvis, english mode" / "fala em inglês comigo"

O Jarvis passa a ouvir e responder em inglês, mas continua fazendo tudo (abrir programas, música,
clima, lembretes...). Diferente do treino de inglês, ele não corrige você: só trabalha em inglês.
Serve para treinar o ouvido e a fala para entrevistas. "Jarvis, Portuguese mode" volta ao português.

A voz usada é uma voz multilíngue (en-US-AndrewMultilingualNeural), que fala bem os dois idiomas.
No .env: JARVIS_VOZ_INGLES=<outra voz> troca.
"""

from .registro import ferramenta

_estado = {"ingles": False}


def ingles():
    return _estado["ingles"]


def instrucao():
    """Texto extra para a IA enquanto o modo inglês estiver ligado."""
    if not _estado["ingles"]:
        return ""
    return ("\n\nENGLISH MODE IS ON. The user is speaking English. Reply ONLY in natural, fluent English, "
            "as J.A.R.V.I.S. would (short, polite, a little witty, call him 'sir'). Keep using the tools "
            "normally. Tool results may come in Portuguese: translate them when you answer. Do not correct "
            "the user's English unless he asks. If he asks to go back to Portuguese, call modo_ingles "
            "with ligar=false.")


def _bool(valor):
    if isinstance(valor, str):
        return valor.strip().lower() in ("true", "sim", "1", "liga", "ligar", "on", "yes")
    return bool(valor)


@ferramenta(
    "Liga ou desliga o MODO INGLÊS: o Jarvis passa a ouvir e responder em inglês (e continua fazendo "
    "tudo normalmente). Use para 'modo inglês', 'fala em inglês comigo', 'english mode', 'speak English'. "
    "Para voltar: 'volta pro português', 'Portuguese mode', 'speak Portuguese'.",
    parametros={"ligar": {"type": "boolean", "description": "true liga (inglês), false volta ao português"}},
    obrigatorios=["ligar"],
)
def modo_ingles(ligar):
    from . import treinos

    ligar = _bool(ligar)
    _estado["ingles"] = ligar
    treinos._avisar_idioma("en" if ligar else "pt")
    if ligar:
        return ("English mode on, sir. I'll listen and answer in English from now on. "
                "Say 'Portuguese mode' whenever you want to switch back.")
    return "Modo inglês desligado. Voltei para o português, senhor."
