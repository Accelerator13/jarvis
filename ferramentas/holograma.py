"""
Holograma 3D do HUD: "Jarvis, modo holograma".
Quem desenha é o próprio HUD (hud/web/holograma.js, com Three.js): esta ferramenta só avisa.
O HUD vê a chamada desta ferramenta e liga ou desliga o 3D. Também dá para usar o botão 3D
no topo do HUD ou a tecla H.
"""

from .registro import ferramenta


@ferramenta(
    "Liga ou desliga o holograma 3D do reator no HUD. Use para 'modo holograma', 'liga o 3D', "
    "'volta pro reator normal'.",
    {"ligar": {"type": "boolean", "description": "true liga o 3D, false volta ao reator 2D"}},
    ["ligar"],
)
def modo_holograma(ligar):
    valor = ligar.lower() in ("true", "sim", "1") if isinstance(ligar, str) else bool(ligar)
    return "Holograma 3D ligado." if valor else "De volta ao reator clássico."
