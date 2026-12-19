"""Canal das ferramentas para o HUD: o modo voz liga `ao_evento` ao hud.emitir (animações, cartões)."""

ao_evento = []


def emitir(tipo, **dados):
    for funcao in list(ao_evento):
        try:
            funcao(tipo, **dados)
        except Exception:
            pass
