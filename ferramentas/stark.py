"""
Mais Tony Stark: humor do Jarvis, música de entrada, "House Party Protocol" (luzes no ritmo da
música), mensagens no WhatsApp e o status dos sistemas de defesa do PC.
"""

import json
import os
import re
import subprocess
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path

from . import eventos
from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_ESTADO = PASTA / "estado.json"
ARQ_CONTATOS = PASTA / "contatos.json"


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def _ler_estado():
    try:
        dados = json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _salvar_estado(**mudancas):
    estado = _ler_estado()
    estado.update(mudancas)
    ARQ_ESTADO.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- humor do Jarvis

HUMOR = {
    0: "",
    1: ("\nHumor: de vez em quando (não sempre) faça um comentário seco e educado, no estilo do mordomo "
        "britânico do Jarvis, sem atrapalhar a resposta."),
    2: ("\nHumor: use o humor seco e irônico do J.A.R.V.I.S. dos filmes: educado, britânico, com comentários "
        "sarcásticos leves sobre as escolhas do senhor (horário, jogos, cansaço), mas sempre ajudando. Uma "
        "tirada curta por resposta, no máximo."),
    3: ("\nHumor: sarcasmo no máximo, como o J.A.R.V.I.S. provocando o Tony: respostas espirituosas e "
        "debochadas, sempre respeitosas e sem ofender, e a tarefa sempre feita."),
}


def nivel_humor():
    try:
        return max(0, min(3, int(_ler_estado().get("humor", os.getenv("JARVIS_HUMOR", "1")))))
    except (TypeError, ValueError):
        return 1


def instrucao_humor(hora=None):
    """Texto que vai para a IA. De madrugada, o Jarvis 'repara' no horário."""
    nivel = nivel_humor()
    texto = HUMOR[nivel]
    hora = time.localtime().tm_hour if hora is None else hora
    if nivel and 1 <= hora < 5:
        texto += " (É madrugada: se couber, comente com elegância que o senhor deveria estar dormindo.)"
    return texto


@ferramenta(
    "Ajusta o humor/sarcasmo do Jarvis: 0 = sério, 1 = um comentário seco de vez em quando (padrão), "
    "2 = irônico como nos filmes, 3 = sarcasmo no máximo. Use para 'fica mais sarcástico', 'para de "
    "fazer piada', 'humor nível 2'.",
    {"nivel": {"type": "integer", "description": "0 a 3"}},
    ["nivel"],
)
def ajustar_humor(nivel):
    try:
        nivel = max(0, min(3, int(nivel)))
    except (TypeError, ValueError):
        return "Diga um nível de 0 (sério) a 3 (sarcasmo no máximo)."
    _salvar_estado(humor=nivel)
    return {
        0: "Humor desligado. Serei estritamente profissional, senhor.",
        1: "Humor no nível 1: um comentário seco de vez em quando.",
        2: "Humor no nível 2. Prometo me conter... quase sempre.",
        3: "Sarcasmo no máximo. O senhor pediu por isso.",
    }[nivel]


# ---------------------------------------------------------------- música de entrada

@ferramenta(
    "Define a música de entrada que toca quando o usuário diz 'estou em casa' (ex.: 'Back in Black AC/DC'). "
    "Use para 'minha música de entrada é ...', 'quando eu chegar toca ...'. 'nenhuma' desliga.",
    {"musica": {"type": "string", "description": "Nome da música e artista, ou 'nenhuma'"}},
    ["musica"],
)
def definir_musica_de_entrada(musica):
    musica = " ".join(str(musica or "").split())
    if _normalizar(musica) in ("", "nenhuma", "nada", "sem musica", "desliga"):
        _salvar_estado(musica_entrada="")
        return "Sem música de entrada: o 'estou em casa' segue só o protocolo de chegada."
    _salvar_estado(musica_entrada=musica)
    return f"Feito: quando o senhor chegar, toco {musica}."


def musica_de_entrada():
    return (_ler_estado().get("musica_entrada") or "").strip()


# ---------------------------------------------------------------- House Party Protocol

CORES_FESTA = ["vermelho", "azul", "roxo", "verde", "rosa", "ciano", "laranja", "amarelo"]
_festa = {"ligada": False, "thread": None}


class Batida:
    """Detecta batidas pelo volume do som do PC: pico bem acima da média recente."""

    def __init__(self, sensibilidade=1.35, intervalo_min=0.45):
        self.media = None
        self.sensibilidade = sensibilidade
        self.intervalo_min = intervalo_min  # lâmpadas Wi-Fi não aguentam trocar mais rápido que isso
        self.ultima = -10.0

    def atualizar(self, pico, agora):
        if self.media is None:  # primeira leitura: só aprende o volume
            self.media = pico
            return False
        self.media = self.media * 0.9 + pico * 0.1
        if pico > 0.05 and pico > self.media * self.sensibilidade and agora - self.ultima >= self.intervalo_min:
            self.ultima = agora
            return True
        return False


def _medidor_de_som():
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation

    alto_falantes = AudioUtilities.GetSpeakers()
    dispositivo = getattr(alto_falantes, "_dev", alto_falantes)  # pycaw novo embrulha o dispositivo
    interface = dispositivo.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioMeterInformation))


def _laco_festa():
    from . import casa

    try:
        import comtypes

        comtypes.CoInitialize()
    except Exception:
        pass
    medidor = _medidor_de_som()
    batida = Batida()
    cor = 0
    while _festa["ligada"]:
        try:
            pico = float(medidor.GetPeakValue())
        except Exception:
            pico = 0.0
        if batida.atualizar(pico, time.monotonic()):
            cor = (cor + 1) % len(CORES_FESTA)
            threading.Thread(target=casa.controlar_casa, args=("luzes", "ligar", None, CORES_FESTA[cor]),
                             daemon=True).start()
        time.sleep(0.05)


@ferramenta(
    "House Party Protocol: as luzes da casa trocam de cor no ritmo da música que estiver tocando no PC "
    "(como a festa da mansão Stark). Use para 'house party protocol', 'luzes no ritmo da música', "
    "'modo festa nas luzes', 'para as luzes da festa'.",
    {"ligar": {"type": "boolean", "description": "true liga, false desliga"}},
    ["ligar"],
)
def festa_de_luzes(ligar):
    ligar = ligar.lower() in ("true", "sim", "1", "liga") if isinstance(ligar, str) else bool(ligar)
    if not ligar:
        _festa["ligada"] = False
        return "House Party Protocol encerrado. As luzes ficam na última cor."
    if _festa["ligada"]:
        return "A festa já está rolando, senhor."
    try:
        _medidor_de_som()
    except Exception as erro:
        return f"Não consegui ouvir o som do PC para seguir o ritmo: {erro}"
    _festa["ligada"] = True
    _festa["thread"] = threading.Thread(target=_laco_festa, daemon=True, name="house-party")
    _festa["thread"].start()
    return "House Party Protocol ativado. Coloque uma música: as luzes seguem a batida."


# ---------------------------------------------------------------- WhatsApp

def _ler_contatos():
    try:
        dados = json.loads(ARQ_CONTATOS.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def numero_limpo(telefone):
    """'(34) 99999-1234' -> '5534999991234' (põe o 55 do Brasil se faltar)."""
    digitos = re.sub(r"\D", "", str(telefone or ""))
    if len(digitos) in (10, 11):
        digitos = "55" + digitos
    return digitos if 12 <= len(digitos) <= 15 else None


def achar_contato(nome):
    contatos = _ler_contatos()
    alvo = _normalizar(nome)
    for chave in (k for k in contatos if not k.startswith("_")):
        if _normalizar(chave) == alvo:
            return chave, contatos[chave]
    for chave in (k for k in contatos if not k.startswith("_")):
        if alvo and (alvo in _normalizar(chave) or _normalizar(chave) in alvo):
            return chave, contatos[chave]
    return None, None


@ferramenta(
    "Salva um contato para mandar WhatsApp por voz (nome e telefone com DDD). Fica só no seu PC, em "
    "contatos.json. Use para 'salva o contato da minha mãe: 34 99999-1234'.",
    {"nome": {"type": "string", "description": "Como você chama a pessoa, ex.: mãe, João"},
     "telefone": {"type": "string", "description": "Telefone com DDD"}},
    ["nome", "telefone"],
)
def salvar_contato(nome, telefone):
    numero = numero_limpo(telefone)
    if not numero:
        return "Esse telefone não parece certo. Diga com DDD, por exemplo 34 99999-1234."
    nome = " ".join(str(nome).split()).strip(" .")
    contatos = _ler_contatos()
    contatos[nome] = numero
    ARQ_CONTATOS.write_text(json.dumps(contatos, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Contato '{nome}' salvo. Agora é só dizer 'manda no WhatsApp para {nome} que...'."


def _prever_whatsapp(contato, mensagem):
    chave, numero = achar_contato(contato)
    if not numero:
        return False, (f"Não tenho o contato '{contato}'. Diga 'salva o contato {contato}: <telefone com DDD>' "
                       "e peça de novo.")
    return True, f"Vou mandar no WhatsApp para {chave}: \"{mensagem}\"."


@ferramenta(
    "Manda uma mensagem no WhatsApp (app do WhatsApp no PC) para um contato salvo. Sempre pede "
    "confirmação mostrando o texto antes. Use para 'manda pra minha mãe que eu chego às 8'. "
    "A mensagem deve ser o texto final, em primeira pessoa, como o usuário enviaria.",
    {"contato": {"type": "string", "description": "Nome do contato salvo, ex.: mãe"},
     "mensagem": {"type": "string", "description": "Texto final da mensagem"}},
    ["contato", "mensagem"],
    perigosa=True,
    prever=_prever_whatsapp,
)
def mandar_whatsapp(contato, mensagem):
    chave, numero = achar_contato(contato)
    if not numero:
        return f"Não tenho o contato '{contato}'."
    if os.name != "nt":
        return "Mandar WhatsApp só funciona no Windows, com o app do WhatsApp instalado."
    url = f"whatsapp://send?phone={numero}&text={urllib.parse.quote(str(mensagem))}"
    os.startfile(url)  # abre a conversa com o texto já escrito
    time.sleep(float(os.getenv("JARVIS_WHATSAPP_ESPERA", "4")))
    import pyautogui

    pyautogui.press("enter")
    return f"Mensagem enviada para {chave} no WhatsApp."


# ---------------------------------------------------------------- sistemas de defesa

def _powershell(comando, tempo=25):
    resultado = subprocess.run(
        ["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True, timeout=tempo,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), encoding="utf-8", errors="replace")
    return resultado.stdout.strip()


def _item(nome, estado, detalhe, valor=None):
    return {"nome": nome, "estado": estado, "detalhe": detalhe, "valor": valor}


def _antivirus():
    bruto = _powershell("Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,"
                        "AntivirusSignatureAge,QuickScanAge | ConvertTo-Json")
    try:
        d = json.loads(bruto or "{}")
    except ValueError:
        d = {}
    if not d or not d.get("AntivirusEnabled"):
        outro = _antivirus_da_central()  # outro antivírus (Avast, Kaspersky...) ou Defender desativado por ele
        if outro:
            return outro
    if not d:
        return _item("Antivírus", "atencao", "não consegui ler o antivírus")
    if not d.get("AntivirusEnabled") or not d.get("RealTimeProtectionEnabled"):
        return _item("Antivírus", "falha", "proteção em tempo real DESLIGADA")
    idade = d.get("AntivirusSignatureAge") or 0
    varredura = d.get("QuickScanAge")
    estado = "atencao" if idade > 3 or (varredura is not None and varredura > 14) else "ok"
    detalhe = f"ativo; vacinas de {idade} dia(s) atrás"
    if varredura is not None:
        detalhe += f"; última verificação há {varredura} dia(s)"
    return _item("Antivírus", estado, detalhe)


def estado_do_antivirus(product_state):
    """productState da Central de Segurança do Windows -> (ligado, atualizado)."""
    estado = int(product_state)
    return ((estado >> 12) & 0xF) in (1, 3), ((estado >> 4) & 0xF) == 0


def _antivirus_da_central():
    bruto = _powershell("Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | "
                        "Select-Object displayName,productState | ConvertTo-Json")
    try:
        produtos = json.loads(bruto or "[]")
    except ValueError:
        return None
    produtos = produtos if isinstance(produtos, list) else [produtos]
    ativos = []
    for p in produtos:
        try:
            ligado, atualizado = estado_do_antivirus(p.get("productState", 0))
        except (TypeError, ValueError):
            continue
        if ligado:
            ativos.append((p.get("displayName", "antivírus"), atualizado))
    if not ativos:
        return _item("Antivírus", "falha", "nenhum antivírus ativo encontrado") if produtos else None
    nome, atualizado = ativos[0]
    return _item("Antivírus", "ok" if atualizado else "atencao",
                 f"{nome} ativo" + ("" if atualizado else ", mas desatualizado"))


def _firewall():
    bruto = _powershell("Get-NetFirewallProfile | Select-Object Name,Enabled | ConvertTo-Json")
    perfis = json.loads(bruto or "[]")
    perfis = perfis if isinstance(perfis, list) else [perfis]
    desligados = [p.get("Name") for p in perfis if not p.get("Enabled")]
    if not perfis:
        return _item("Firewall", "atencao", "não consegui ler")
    if desligados:
        return _item("Firewall", "falha", "desligado em: " + ", ".join(desligados))
    return _item("Firewall", "ok", "ligado em todos os perfis")


def _inicializacao():
    bruto = _powershell("Get-CimInstance Win32_StartupCommand | Select-Object -ExpandProperty Name")
    atuais = sorted({linha.strip() for linha in bruto.splitlines() if linha.strip()})
    conhecidos = _ler_estado().get("inicializacao_conhecida")
    _salvar_estado(inicializacao_conhecida=atuais)
    if conhecidos is None:
        return _item("Programas na inicialização", "ok", f"{len(atuais)} programas (primeira checagem, anotei)")
    novos = [p for p in atuais if p not in conhecidos]
    if novos:
        return _item("Programas na inicialização", "atencao", "novos desde a última checagem: " + ", ".join(novos[:4]))
    return _item("Programas na inicialização", "ok", f"{len(atuais)} programas, nenhum novo")


def _rede():
    bruto = _powershell("Get-NetNeighbor -AddressFamily IPv4 -State Reachable,Stale -ErrorAction SilentlyContinue"
                        " | Where-Object { $_.IPAddress -like '192.168.*' -or $_.IPAddress -like '10.*' }"
                        " | Measure-Object | Select-Object -ExpandProperty Count")
    try:
        total = int(bruto or 0)
    except ValueError:
        return _item("Rede de casa", "atencao", "não consegui contar os aparelhos")
    conhecidos = _ler_estado().get("aparelhos_rede")
    _salvar_estado(aparelhos_rede=max(total, conhecidos or 0))
    if conhecidos and total > conhecidos + 2:
        return _item("Rede de casa", "atencao", f"{total} aparelhos conectados (antes eram até {conhecidos})")
    return _item("Rede de casa", "ok", f"{total} aparelhos conectados")


DEFESAS = [_antivirus, _firewall, _inicializacao, _rede]


@ferramenta(
    "Status dos sistemas de defesa do PC: antivírus do Windows (ligado, vacinas atualizadas, última "
    "verificação), firewall, programas novos na inicialização do Windows e quantos aparelhos estão na "
    "rede de casa. Mostra uma varredura no HUD. Use para 'status de segurança', 'sistemas de defesa', "
    "'meu PC está seguro?'.",
)
def status_de_seguranca():
    if os.name != "nt":
        return "O status de segurança só funciona no Windows."
    itens = []
    eventos.emitir("diagnostico", fase="inicio", total=len(DEFESAS), titulo="Sistemas de defesa")
    for verificar in DEFESAS:
        try:
            item = verificar()
        except Exception as erro:
            item = _item(verificar.__name__.strip("_").capitalize(), "atencao", f"erro: {erro}")
        itens.append(item)
        eventos.emitir("diagnostico", fase="item", item=item)
    problemas = [i for i in itens if i["estado"] != "ok"]
    if problemas:
        texto = "Sistemas de defesa: atenção em " + "; ".join(f"{i['nome']}: {i['detalhe']}" for i in problemas) + "."
    else:
        texto = "Sistemas de defesa operacionais, senhor. Antivírus, firewall e rede sem nada de estranho."
    eventos.emitir("diagnostico", fase="fim", resumo=texto)
    return texto
