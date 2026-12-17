"""
Casa inteligente: lâmpadas, tomadas e interruptores do Tuya / Smart Life, e a Alexa.

Tuya / Smart Life
-----------------
O Jarvis fala DIRETO com os aparelhos pela rede da sua casa (biblioteca tinytuya), sem
passar pela Alexa e sem pagar nada. Precisa de uma configuração única: rode
"Conectar Casa.bat" e siga o passo a passo do docs/GUIA.md. Isso cria, na pasta do Jarvis:
    devices.json   -> lista dos aparelhos e as chaves locais deles
    snapshot.json  -> IP de cada aparelho na rede
    tinytuya.json  -> chave da nuvem Tuya (usada só se o controle local falhar)
Esses arquivos são pessoais e estão no .gitignore.

Alexa
-----
A Alexa não tem uma API gratuita para controlar a casa por fora. Então o Jarvis faz do
jeito mais Tony Stark possível: ele FALA com ela pelo alto-falante do PC
("Alexa, liga o ventilador"). Serve para tudo o que só a Alexa controla.
"""

import json
import os
import unicodedata
from pathlib import Path

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_DISPOSITIVOS = PASTA / "devices.json"
ARQ_SNAPSHOT = PASTA / "snapshot.json"
ARQ_NUVEM = PASTA / "tinytuya.json"

# Categorias Tuya: dj = lâmpada, dd = fita LED, xdd = luz de teto, fwd = luz ambiente,
# dc = cordão de luz, cz/pc = tomada/régua, kg/tdq = interruptor
CATEGORIAS_LUZ = {"dj", "dd", "xdd", "fwd", "dc", "tgq", "tgkg"}

CORES = {
    "vermelho": (255, 0, 0), "vermelha": (255, 0, 0),
    "verde": (0, 255, 0),
    "azul": (0, 60, 255),
    "amarelo": (255, 200, 0), "amarela": (255, 200, 0),
    "laranja": (255, 100, 0),
    "roxo": (140, 0, 255), "roxa": (140, 0, 255), "lilas": (190, 120, 255),
    "rosa": (255, 60, 150),
    "ciano": (0, 255, 255), "turquesa": (0, 220, 200),
    "dourado": (255, 170, 30),
}
BRANCOS = {"branco": 50, "branca": 50, "quente": 0, "amarelada": 0, "frio": 100, "fria": 100}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def _ler_json(arquivo, padrao):
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _dispositivos():
    lista = _ler_json(ARQ_DISPOSITIVOS, [])
    ips = {}
    snapshot = _ler_json(ARQ_SNAPSHOT, {})
    for d in snapshot.get("devices", []) if isinstance(snapshot, dict) else []:
        if d.get("id") and d.get("ip"):
            ips[d["id"]] = (d["ip"], d.get("ver") or d.get("version"))
    saida = []
    for d in lista if isinstance(lista, list) else []:
        if not d.get("id") or not d.get("name"):
            continue
        ip, versao = ips.get(d["id"], (d.get("ip") or None, None))
        saida.append({
            "nome": d["name"],
            "id": d["id"],
            "chave": d.get("key", ""),
            "ip": ip,
            "versao": float(versao or d.get("version") or 3.3),
            "categoria": d.get("category", ""),
            "luz": d.get("category", "") in CATEGORIAS_LUZ,
        })
    return saida


def _nao_configurado():
    return ("A casa ainda não está conectada. Rode 'Conectar Casa.bat' na pasta do Jarvis "
            "(o passo a passo está no docs/GUIA.md, seção Casa inteligente).")


def _achar(nome):
    """Acha um aparelho pelo nome falado. 'luzes'/'todas as luzes' -> todas as lâmpadas."""
    todos = _dispositivos()
    alvo = _normalizar(nome)
    if not alvo:
        return []
    if alvo in {"tudo", "todos", "todas", "casa toda", "a casa toda"}:
        return todos
    if alvo in {"luz", "luzes", "as luzes", "todas as luzes", "lampadas", "todas as lampadas"}:
        return [d for d in todos if d["luz"]]
    exato = [d for d in todos if _normalizar(d["nome"]) == alvo]
    if exato:
        return exato
    palavras = [p for p in alvo.split() if p not in {"a", "o", "da", "do", "de", "luz", "lampada"}]
    if not palavras:
        palavras = alvo.split()
    return [d for d in todos if all(p in _normalizar(d["nome"]) for p in palavras)]


# ---------- controle local (rede da casa) ----------

def _local(d, ligar, brilho, cor):
    import tinytuya

    endereco = d["ip"] or "Auto"
    if d["luz"]:
        dev = tinytuya.BulbDevice(d["id"], endereco, d["chave"], version=d["versao"],
                                  connection_timeout=3)
    else:
        dev = tinytuya.OutletDevice(d["id"], endereco, d["chave"], version=d["versao"],
                                    connection_timeout=3)
    dev.set_socketRetryLimit(1)
    resultados = []
    if ligar is False:
        resultados.append(dev.turn_off())
    else:
        if ligar or brilho or cor:
            resultados.append(dev.turn_on())
        if d["luz"] and cor in BRANCOS:
            resultados.append(dev.set_white_percentage(brilho or 100, BRANCOS[cor]))
        elif d["luz"] and cor in CORES:
            resultados.append(dev.set_colour(*CORES[cor]))
            if brilho:
                resultados.append(dev.set_brightness_percentage(brilho))
        elif d["luz"] and brilho:
            resultados.append(dev.set_brightness_percentage(brilho))
    for r in resultados:
        if isinstance(r, dict) and r.get("Error"):
            raise RuntimeError(r["Error"])


# ---------- reserva: nuvem Tuya ----------

def _nuvem(d, ligar, brilho, cor):
    import tinytuya

    if not ARQ_NUVEM.exists():
        raise RuntimeError("sem tinytuya.json para usar a nuvem")
    cfg = _ler_json(ARQ_NUVEM, {})
    nuvem = tinytuya.Cloud(apiRegion=cfg.get("apiRegion"), apiKey=cfg.get("apiKey"),
                           apiSecret=cfg.get("apiSecret"))
    funcoes = nuvem.getfunctions(d["id"])
    codigos = {f.get("code") for f in (funcoes.get("result", {}) or {}).get("functions", [])} \
        if isinstance(funcoes, dict) else set()
    chave_liga = next((c for c in ("switch_led", "switch_1", "switch") if c in codigos), "switch_1")
    comandos = []
    if ligar is not None or brilho or cor:
        comandos.append({"code": chave_liga, "value": ligar is not False})
    if ligar is not False and d["luz"]:
        brilho_cod = "bright_value_v2" if "bright_value_v2" in codigos else "bright_value"
        escala = 1000 if brilho_cod.endswith("v2") else 255
        if cor in CORES:
            r, g, b = CORES[cor]
            import colorsys
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            comandos.append({"code": "work_mode", "value": "colour"})
            comandos.append({"code": "colour_data_v2", "value": {
                "h": int(h * 360), "s": int(s * 1000), "v": int((brilho or 100) * 10)}})
        elif cor in BRANCOS or brilho:
            comandos.append({"code": "work_mode", "value": "white"})
            if brilho:
                comandos.append({"code": brilho_cod, "value": max(10, int(brilho * escala / 100))})
    resposta = nuvem.sendcommand(d["id"], {"commands": comandos})
    if not (isinstance(resposta, dict) and resposta.get("success")):
        raise RuntimeError(str(resposta)[:200])


def _interpretar_acao(acao):
    a = _normalizar(acao)
    if any(p in a for p in ("deslig", "apag", "off")):
        return False
    if any(p in a for p in ("lig", "acend", "on")):
        return True
    return None


@ferramenta(
    "Controla a casa inteligente (lâmpadas, tomadas e interruptores do Smart Life/Tuya): "
    "ligar, desligar, mudar brilho e cor. Use para 'apaga a luz do quarto', 'liga a tomada', "
    "'deixa a luz azul', 'luz em 30 por cento', 'apaga todas as luzes'. "
    "NÃO use para o computador/PC: para isso existe desligar_pc.",
    parametros={
        "dispositivo": {"type": "string",
                        "description": "Nome do aparelho como está no Smart Life (ex.: luz do quarto). "
                                       "Use 'luzes' para todas as lâmpadas ou 'tudo' para todos."},
        "acao": {"type": "string", "description": "ligar ou desligar (opcional se só mudar cor/brilho)"},
        "brilho": {"type": "integer", "description": "Brilho de 1 a 100 (opcional)"},
        "cor": {"type": "string",
                "description": "Cor (vermelho, verde, azul, amarelo, laranja, roxo, rosa, ciano, dourado) "
                               "ou branco, quente, frio (opcional)"},
    },
    obrigatorios=["dispositivo"],
)
def controlar_casa(dispositivo, acao="", brilho=None, cor=""):
    if _normalizar(dispositivo).split()[-1:] in (["computador"], ["pc"], ["notebook"], ["maquina"]):
        return "Isso é o próprio PC, não um aparelho da casa. Chame a ferramenta desligar_pc."
    if not ARQ_DISPOSITIVOS.exists():
        return _nao_configurado()
    alvos = _achar(dispositivo)
    if not alvos:
        nomes = ", ".join(d["nome"] for d in _dispositivos()) or "nenhum"
        return f"Não achei '{dispositivo}'. Aparelhos conectados: {nomes}."
    ligar = _interpretar_acao(acao)
    cor = _normalizar(cor)
    if cor and cor not in CORES and cor not in BRANCOS:
        return f"Não conheço a cor '{cor}'. Opções: {', '.join(sorted(set(CORES) | set(BRANCOS)))}."
    if brilho is not None:
        try:
            brilho = max(1, min(100, int(brilho)))
        except (TypeError, ValueError):
            brilho = None
    if ligar is None and not brilho and not cor:
        ligar = True

    ok, falhas = [], []
    for d in alvos:
        try:
            _local(d, ligar, brilho, cor)
            ok.append(d["nome"])
        except Exception as erro_local:
            try:
                _nuvem(d, ligar, brilho, cor)
                ok.append(d["nome"])
            except Exception:
                falhas.append(f"{d['nome']} ({erro_local})")

    partes = []
    if ok:
        detalhe = "desligado" if ligar is False else "ligado"
        if cor:
            detalhe += f", {cor}"
        if brilho:
            detalhe += f", {brilho}%"
        partes.append(f"{', '.join(ok)}: {detalhe}.")
    if falhas:
        partes.append("Não respondeu: " + "; ".join(falhas) +
                      ". Confira se o aparelho está ligado na tomada e no mesmo Wi-Fi.")
    return " ".join(partes)


@ferramenta("Lista os aparelhos da casa inteligente conectados ao Jarvis (Smart Life/Tuya).")
def listar_casa():
    if not ARQ_DISPOSITIVOS.exists():
        return _nao_configurado()
    aparelhos = _dispositivos()
    if not aparelhos:
        return "O devices.json está vazio. Rode 'Conectar Casa.bat' de novo."
    luzes = [d["nome"] for d in aparelhos if d["luz"]]
    outros = [d["nome"] for d in aparelhos if not d["luz"]]
    texto = []
    if luzes:
        texto.append("Luzes: " + ", ".join(luzes))
    if outros:
        texto.append("Tomadas e outros: " + ", ".join(outros))
    return ". ".join(texto) + "."


@ferramenta(
    "Pede algo para a Alexa falando em voz alta pelo alto-falante do PC ('Alexa, ...'). "
    "Use para aparelhos que só a Alexa controla, rotinas da Alexa, ou quando o usuário disser "
    "'pede pra Alexa...', 'manda a Alexa...'.",
    parametros={"comando": {"type": "string",
                            "description": "O que dizer para a Alexa, sem a palavra Alexa "
                                           "(ex.: 'liga o ventilador')"}},
    obrigatorios=["comando"],
)
def pedir_para_alexa(comando):
    comando = " ".join(str(comando or "").split()).strip(" .,!")
    if comando.lower().startswith("alexa"):
        comando = comando[5:].strip(" ,")
    if not comando:
        return "Diga o que pedir para a Alexa."
    from voz.fala import Fala

    # Voz limpa (sem efeito) e um pouco mais lenta, para a Alexa entender bem
    voz = Fala(voz=os.getenv("JARVIS_VOZ_ALEXA", "pt-BR-AntonioNeural"), velocidade="-8%",
               tom="+0Hz", efeito_ia=0)
    voz.falar(f"Alexa... {comando}.")
    return f"Pedi para a Alexa: '{comando}'. (Ela precisa estar perto o bastante para ouvir o PC.)"
