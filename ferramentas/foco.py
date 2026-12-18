"""
Modo foco: "Jarvis, modo foco por 50 minutos".

- fecha os programas que distraem (padrão: Discord, WhatsApp, Telegram, Steam)
- deixa a luz branca e forte, se a casa inteligente estiver conectada
- se você pedir, põe uma playlist lofi para estudar
- enquanto durar, "abre o Discord" é barrado (a não ser que você diga "mesmo assim")
- avisa quando faltam 5 minutos e quando acaba (por voz e no celular)

"quanto falta pro foco acabar?" / "cancela o foco"
No .env: JARVIS_FOCO_FECHAR=discord,whatsapp,telegram,steam  (separado por vírgula)
"""

import os
import threading
import time
import unicodedata

from .registro import ferramenta

ao_avisar = []  # funções chamadas com o texto a falar (o modo voz conecta)

_estado = {"fim": None, "inicio": None, "minutos": 0, "geracao": 0}
_trava = threading.Lock()


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def distracoes():
    lista = os.getenv("JARVIS_FOCO_FECHAR", "discord,whatsapp,telegram,steam")
    return [_normalizar(x) for x in lista.split(",") if x.strip()]


def ativo(agora=None):
    fim = _estado["fim"]
    return fim is not None and (agora or time.time()) < fim


def minutos_restantes(agora=None):
    if not ativo(agora):
        return 0
    return max(1, round((_estado["fim"] - (agora or time.time())) / 60))


def bloqueia(nome_programa):
    """True se o programa está na lista de distrações e o foco está ligado."""
    if not ativo():
        return False
    nome = _normalizar(nome_programa)
    return any(d and (d in nome or nome in d) for d in distracoes())


def _avisar(texto):
    for funcao in list(ao_avisar):
        try:
            funcao(texto)
        except Exception:
            pass


def _registrar_foco(minutos):
    try:
        from . import semana

        if minutos > 0:
            semana.registrar("foco", minutos)
    except Exception:
        pass


def _cronometro(geracao, minutos):
    avisou_5 = minutos <= 10  # foco curto: não precisa do aviso de 5 minutos
    while _estado["geracao"] == geracao:
        agora = time.time()
        fim = _estado["fim"] or agora
        if not avisou_5 and agora >= fim - 5 * 60:
            avisou_5 = True
            _avisar("Faltam 5 minutos de foco. Vai fechando o raciocínio.")
        if agora >= fim:
            with _trava:
                if _estado["geracao"] != geracao:
                    return
                _estado["fim"] = None
            _registrar_foco(minutos)
            _avisar(f"Foco concluído: {minutos} minutos. Bom trabalho! Que tal uma pausa de 10 minutos?")
            return
        time.sleep(1)


@ferramenta(
    "Liga o modo foco por um tempo: fecha programas que distraem (Discord, WhatsApp...), deixa a luz "
    "branca e forte, opcionalmente toca lofi, barra abrir distrações e avisa quando acabar. "
    "Use para 'modo foco', 'preciso estudar 50 minutos', 'modo foco por 1 hora com música'.",
    {
        "minutos": {"type": "integer", "description": "Duração em minutos (padrão 50)"},
        "musica": {"type": "boolean", "description": "true para tocar uma playlist lofi"},
    },
)
def modo_foco(minutos=50, musica=False):
    from . import casa, musica as yt, programas

    try:
        minutos = max(1, min(240, int(minutos or 50)))
    except (TypeError, ValueError):
        minutos = 50
    with _trava:
        _estado["geracao"] += 1
        geracao = _estado["geracao"]
        _estado.update(inicio=time.time(), fim=time.time() + minutos * 60, minutos=minutos)
    threading.Thread(target=_cronometro, args=(geracao, minutos), daemon=True).start()

    fechados = []
    for nome in distracoes():
        try:
            resultado = programas.fechar_programa(nome)
            if " fechado (" in resultado:
                fechados.append(nome.capitalize())
        except Exception:
            pass
    partes = [f"Modo foco por {minutos} minutos."]
    partes.append(f"Fechei: {', '.join(fechados)}." if fechados else "Nenhuma distração estava aberta.")
    if casa.ARQ_DISPOSITIVOS.exists():
        try:
            casa.controlar_casa("luzes", "ligar", brilho=100, cor="frio")
            partes.append("Luz branca e forte.")
        except Exception:
            pass
    if musica in (True, "true", "sim"):
        try:
            yt.tocar_musica("lofi para estudar", "playlist")
            partes.append("Lofi tocando.")
        except Exception:
            pass
    partes.append("Te aviso quando faltar 5 minutos e quando acabar.")
    return " ".join(partes)


@ferramenta("Diz quanto falta para o modo foco acabar. Use para 'quanto falta?', 'quanto tempo de foco ainda?'.")
def tempo_de_foco():
    if not ativo():
        return "O modo foco não está ligado."
    passou = round((time.time() - _estado["inicio"]) / 60)
    return f"Faltam {minutos_restantes()} minutos de foco (já foram {passou} de {_estado['minutos']})."


@ferramenta("Cancela o modo foco antes da hora. Use para 'cancela o foco', 'para o modo foco'.")
def cancelar_foco():
    if not ativo():
        return "O modo foco não estava ligado."
    with _trava:
        passou = round((time.time() - _estado["inicio"]) / 60)
        _estado["geracao"] += 1
        _estado["fim"] = None
    _registrar_foco(passou)
    return f"Modo foco cancelado depois de {passou} minutos. As distrações estão liberadas."
