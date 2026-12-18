"""
Ferramentas de voz para o "só obedece a sua voz" (a lógica fica em voz/identidade.py).
"""

from .registro import ferramenta

gravar = None   # o modo voz conecta aqui a função que grava uma fala do microfone
falar = None    # e a que fala em voz alta


@ferramenta(
    "Cadastra a voz do usuário: ele fala 3 frases e o Jarvis passa a reconhecer a voz dele e a ignorar "
    "outras vozes. Use para 'aprende a minha voz', 'cadastra minha voz'.",
)
def aprender_minha_voz():
    from voz import identidade

    if not gravar or not falar:
        return "Para cadastrar a voz, abra o Jarvis pelo modo voz (Jarvis HUD) e peça de novo."
    falar("Vou aprender a sua voz. Depois de cada frase que eu disser, repita com a sua voz normal.")
    audios = []
    for i, frase in enumerate(identidade.FRASES, 1):
        falar(f"Frase {i}: {frase}")
        audios.append(gravar())
    try:
        limite = identidade.cadastrar(audios)
    except ValueError:
        return "Não ouvi direito. Vamos tentar de novo num lugar mais silencioso: diga 'aprende a minha voz'."
    except Exception as erro:
        return f"Não consegui cadastrar a voz: {erro}"
    return (f"Pronto, aprendi a sua voz e a partir de agora só obedeço a você (limite {limite:.2f}). "
            "Digitar no HUD, o celular e o atalho Ctrl+Alt+J continuam funcionando. "
            "Para desligar: 'obedece qualquer voz'.")


@ferramenta(
    "Liga ou desliga o modo 'só obedece a voz do dono'. Use para 'só obedece a minha voz' (true) ou "
    "'obedece qualquer voz' / 'desliga o reconhecimento de voz' (false).",
    {"ligar": {"type": "boolean", "description": "true só a voz cadastrada, false qualquer voz"}},
    ["ligar"],
)
def reconhecer_so_minha_voz(ligar):
    from voz import identidade

    valor = ligar.lower() in ("true", "sim", "1") if isinstance(ligar, str) else bool(ligar)
    if not identidade.cadastrado():
        return "Ainda não conheço a sua voz. Diga 'aprende a minha voz' primeiro."
    identidade.definir_ligado(valor)
    return ("Certo: só obedeço à sua voz." if valor
            else "Certo: volto a obedecer qualquer voz que diga 'Jarvis'.")


@ferramenta(
    "Ajusta o quanto o Jarvis é exigente para reconhecer a voz do dono. Use 'mais' quando outras pessoas "
    "conseguem chamar ('fica mais rígido') e 'menos' quando ele ignora o próprio dono ('você não me "
    "reconheceu', 'fica menos rígido').",
    {"rigor": {"type": "string", "enum": ["mais", "menos"], "description": "mais ou menos rígido"}},
    ["rigor"],
)
def ajustar_reconhecimento_de_voz(rigor):
    from voz import identidade

    novo = identidade.ajustar_limite(0.05 if str(rigor).lower().startswith("mais") else -0.05)
    if novo is None:
        return "Ainda não conheço a sua voz. Diga 'aprende a minha voz' primeiro."
    return f"Ajustei: agora o limite é {novo:.2f} (de 0 a 1; maior é mais rígido)."
