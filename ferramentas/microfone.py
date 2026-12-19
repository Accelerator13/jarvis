"""
Escolher o microfone: por voz ("Jarvis, quais microfones eu tenho?", "usa o microfone 2"),
digitando no HUD ou pelo botão de engrenagem ao lado do microfone no HUD.

A escolha fica salva no .env (JARVIS_MICROFONE=<nome>) e, com o modo voz aberto, o Jarvis
troca na hora, sem reiniciar.
"""

import unicodedata

from .registro import ferramenta

ao_trocar = []  # o modo voz registra aqui a função que troca o microfone na hora


def _sd():
    import sounddevice as sd

    return sd


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def microfones():
    """[{numero, indice, nome, padrao}] só da API de áudio padrão (o Windows lista cada mic 3-4 vezes)."""
    sd = _sd()
    dispositivos = sd.query_devices()
    try:
        padrao = sd.default.device[0]
        api = dispositivos[padrao]["hostapi"] if padrao is not None and padrao >= 0 else None
    except Exception:
        padrao, api = None, None
    lista, vistos = [], set()
    for i, d in enumerate(dispositivos):
        if d["max_input_channels"] <= 0 or (api is not None and d["hostapi"] != api):
            continue
        nome = d["name"].strip()
        n = _normalizar(nome)
        if n in vistos or "mapeador de som" in n or "sound mapper" in n or "mixagem estereo" in n \
                or "stereo mix" in n:
            continue
        vistos.add(n)
        lista.append({"numero": len(lista) + 1, "indice": i, "nome": nome, "padrao": i == padrao})
    return lista


def atual():
    import os

    return os.getenv("JARVIS_MICROFONE", "").strip()


def _e_o_atual(mic, escolhido):
    if not escolhido:
        return mic["padrao"]
    if escolhido.isdigit():
        return int(escolhido) == mic["indice"]
    return _normalizar(escolhido) in _normalizar(mic["nome"])


def resolver(valor):
    """Valor do .env (número antigo ou nome) -> índice para o sounddevice (None = padrão do Windows).
    Pelo nome evita o erro de 'vários dispositivos' (o mesmo mic aparece em várias APIs de áudio)."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, int) or str(valor).isdigit():
        return int(valor)
    try:
        lista = microfones()
    except Exception:
        return None
    alvo = _normalizar(valor)
    for m in lista:
        if _normalizar(m["nome"]) == alvo:
            return m["indice"]
    for m in lista:
        if alvo in _normalizar(m["nome"]) or _normalizar(m["nome"]) in alvo:
            return m["indice"]
    return None  # sumiu (desconectado): usa o padrão


def achar(pedido, lista=None):
    """Número da lista (1, 2...) ou parte do nome ('headset', 'webcam') -> o microfone, ou None."""
    lista = microfones() if lista is None else lista
    p = _normalizar(pedido).replace("microfone", "").replace("numero", "").strip(" .")
    if p in ("padrao", "do windows", "o padrao", "o do windows"):
        return {"numero": 0, "indice": None, "nome": "padrão do Windows", "padrao": True}
    if p.isdigit():
        n = int(p)
        return next((m for m in lista if m["numero"] == n), None)
    palavras = [w for w in p.split() if w not in ("o", "a", "do", "da", "de", "meu", "minha")]
    if not palavras:
        return None
    for m in lista:
        if all(w in _normalizar(m["nome"]) for w in palavras):
            return m
    return None


@ferramenta(
    "Lista os microfones do PC, numerados, e diz qual o Jarvis está usando. "
    "Use para 'quais microfones eu tenho?', 'qual microfone você está usando?'.",
)
def listar_microfones():
    try:
        lista = microfones()
    except Exception as erro:
        return f"Não consegui listar os microfones: {erro}"
    if not lista:
        return "Não achei nenhum microfone ligado no PC."
    escolhido = atual()
    linhas = []
    for m in lista:
        marca = " (em uso)" if _e_o_atual(m, escolhido) else ""
        linhas.append(f"{m['numero']}: {m['nome']}{marca}")
    return ("Microfones: " + "; ".join(linhas) +
            ". Para trocar, diga 'usa o microfone 2' (ou parte do nome, como 'usa o microfone do headset').")


@ferramenta(
    "Troca o microfone que o Jarvis usa e salva a escolha. Aceita o número da lista de "
    "listar_microfones, parte do nome ('headset', 'webcam', 'fifine') ou 'padrão' para o do Windows. "
    "Use para 'usa o microfone 2', 'troca para o microfone do headset'.",
    {"microfone": {"type": "string", "description": "Número da lista, parte do nome ou 'padrão'"}},
    ["microfone"],
)
def escolher_microfone(microfone):
    try:
        lista = microfones()
    except Exception as erro:
        return f"Não consegui listar os microfones: {erro}"
    mic = achar(microfone, lista)
    if not mic:
        opcoes = "; ".join(f"{m['numero']}: {m['nome']}" for m in lista) or "nenhum"
        return f"Não achei o microfone '{microfone}'. Os que eu vejo são: {opcoes}."
    from .info import gravar_no_env

    valor = "" if mic["indice"] is None else mic["nome"]
    gravar_no_env("JARVIS_MICROFONE", valor)
    trocou = False
    for funcao in list(ao_trocar):
        try:
            funcao(mic["indice"])
            trocou = True
        except Exception as erro:
            return (f"Salvei o {mic['nome']}, mas não consegui trocar agora ({erro}). "
                    "Ele vale quando o Jarvis abrir de novo.")
    if trocou:
        return f"Pronto, agora estou ouvindo pelo {mic['nome']}. Medi o barulho do ambiente de novo."
    return f"Salvei o {mic['nome']}. Ele vale quando o modo voz abrir."
