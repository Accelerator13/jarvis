"""
Integração com o Sistema de Orçamentos (github.com/Accelerator13/Orcamento).

O sistema de orçamentos guarda tudo no navegador (localStorage), então o Jarvis lê o
arquivo de BACKUP que o próprio sistema exporta ("Backup completo" na Gestão):
    backup_sistema_vendas_AAAA-MM-DD.json

Por padrão ele procura o backup mais recente na pasta Downloads. Para usar outra pasta,
coloque no .env:  JARVIS_ORCAMENTO_PASTA=C:\\caminho\\da\\pasta

Tudo aqui é SÓ LEITURA: o Jarvis nunca altera os seus orçamentos.
Os números valem até a data do último backup (o Jarvis avisa quando está velho).
"""

import json
import os
import unicodedata
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path

from .registro import ferramenta

URL_SISTEMA = os.getenv("JARVIS_ORCAMENTO_URL", "https://orcamentoonlineshopping.netlify.app/")
PENDENTE, APROVADO, CANCELADO = "Pendente", "Aprovado", "Cancelado"
DIAS_BACKUP_VELHO = 3


def _pastas():
    pasta = os.getenv("JARVIS_ORCAMENTO_PASTA", "").strip()
    if pasta:
        return [Path(os.path.expandvars(os.path.expanduser(pasta)))]
    casa = Path.home()
    return [casa / "Downloads", casa / "OneDrive" / "Downloads", casa / "Documents"]


def _ultimo_backup():
    arquivos = []
    for pasta in _pastas():
        if pasta.is_dir():
            arquivos += list(pasta.glob("backup_sistema_vendas_*.json"))
    return max(arquivos, key=lambda a: a.stat().st_mtime) if arquivos else None


def _carregar():
    arquivo = _ultimo_backup()
    if not arquivo:
        return None, None
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    if not isinstance(dados, dict):
        return None, None
    return dados, arquivo


def _sem_backup():
    pastas = ", ".join(str(p) for p in _pastas())
    return ("Não achei nenhum backup do sistema de orçamentos (arquivo backup_sistema_vendas_*.json) "
            f"em: {pastas}. No sistema, abra a Gestão e clique em 'Backup completo' para eu conseguir ler.")


def _aviso_idade(dados, arquivo):
    try:
        quando = datetime.fromisoformat(str(dados.get("exportadoEm", "")).replace("Z", "+00:00"))
        quando = quando.astimezone().replace(tzinfo=None)
    except ValueError:
        quando = datetime.fromtimestamp(arquivo.stat().st_mtime)
    dias = (datetime.now() - quando).days
    texto = f"(Dados do backup de {quando:%d/%m às %H:%M}"
    if dias >= DIAS_BACKUP_VELHO:
        texto += f", há {dias} dias: pode estar desatualizado, vale exportar um backup novo"
    return texto + ".)"


def _status(orc):
    s = str(orc.get("status") or PENDENTE)
    for nome in (APROVADO, CANCELADO, PENDENTE):
        if nome.lower() in s.lower():
            return nome
    return PENDENTE


def _valor(texto):
    """'R$ 1.234,56' -> 1234.56 (igual ao lerMoedaBR do sistema)."""
    limpo = "".join(c for c in str(texto or "") if c.isdigit() or c == ",").replace(",", ".", 1)
    try:
        return float(limpo)
    except ValueError:
        return 0.0


def _preco(valor):
    """Preço do catálogo vem como "749.00" (ponto decimal)."""
    try:
        return float(valor)
    except (TypeError, ValueError):
        return _valor(valor)


def _moeda(valor):
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _criado_em(orc):
    ts = orc.get("timestampCriacao")
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.fromtimestamp(ts / 1000)
    try:
        return datetime.fromisoformat(str(orc.get("data", ""))[:10])
    except ValueError:
        return None


def _precisa_cobrar(orc, agora=None):
    """Mesma regra do sistema: pendente há 72h ou mais, ou com a validade vencida."""
    if _status(orc) != PENDENTE:
        return False
    agora = agora or datetime.now()
    criado = _criado_em(orc)
    parado = criado is not None and (agora - criado) >= timedelta(hours=72)
    validade = str(orc.get("validade") or "")
    vencido = bool(validade) and validade < agora.date().isoformat()
    return parado or vencido


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _inicio_periodo(periodo):
    hoje = date.today()
    p = _normalizar(periodo)
    if "hoje" in p:
        return datetime.combine(hoje, datetime.min.time()), "hoje"
    if "semana" in p:
        return datetime.combine(hoje - timedelta(days=hoje.weekday()), datetime.min.time()), "nesta semana"
    if "ano" in p:
        return datetime(hoje.year, 1, 1), f"em {hoje.year}"
    if "tudo" in p or "total" in p or "sempre" in p:
        return None, "no total"
    return datetime(hoje.year, hoje.month, 1), "neste mês"


@ferramenta(
    "Resumo das vendas do sistema de orçamentos: faturamento, orçamentos aprovados, pendentes, "
    "cancelados, ticket médio e conversão. Use para 'como estão minhas vendas', 'quanto vendi este mês'.",
    parametros={"periodo": {"type": "string",
                            "description": "hoje, semana, mes, ano ou tudo. Padrão: mes"}},
)
def resumo_vendas(periodo="mes"):
    dados, arquivo = _carregar()
    if not dados:
        return _sem_backup()
    inicio, rotulo = _inicio_periodo(periodo)
    historico = [o for o in dados.get("historico") or [] if isinstance(o, dict)]
    if inicio:
        historico = [o for o in historico if (_criado_em(o) or datetime.min) >= inicio]

    contagem = {PENDENTE: 0, APROVADO: 0, CANCELADO: 0}
    faturamento = 0.0
    em_aberto = 0.0
    for o in historico:
        s = _status(o)
        contagem[s] += 1
        if s == APROVADO:
            faturamento += _valor(o.get("total"))
        elif s == PENDENTE:
            em_aberto += _valor(o.get("total"))

    total = len(historico)
    if not total:
        return f"Nenhum orçamento {rotulo}. {_aviso_idade(dados, arquivo)}"
    ticket = faturamento / contagem[APROVADO] if contagem[APROVADO] else 0
    fechados = contagem[APROVADO] + contagem[CANCELADO]
    conversao = f"{round(100 * contagem[APROVADO] / fechados)}%" if fechados else "sem dados"
    cobrar = sum(1 for o in dados.get("historico") or [] if isinstance(o, dict) and _precisa_cobrar(o))
    return (f"Orçamentos {rotulo}: {total}. Aprovados: {contagem[APROVADO]} "
            f"({_moeda(faturamento)} de faturamento, ticket médio {_moeda(ticket)}). "
            f"Pendentes: {contagem[PENDENTE]} ({_moeda(em_aberto)} em aberto). "
            f"Cancelados: {contagem[CANCELADO]}. Conversão: {conversao}. "
            f"Clientes para cobrar hoje: {cobrar}. {_aviso_idade(dados, arquivo)}")


@ferramenta(
    "Lista os clientes que precisam ser cobrados: orçamentos pendentes há mais de 3 dias ou "
    "com a validade vencida. Use para 'quem eu preciso cobrar', 'tem orçamento parado'.",
)
def clientes_para_cobrar():
    dados, arquivo = _carregar()
    if not dados:
        return _sem_backup()
    agora = datetime.now()
    lista = [o for o in dados.get("historico") or [] if isinstance(o, dict) and _precisa_cobrar(o, agora)]
    if not lista:
        return f"Ninguém para cobrar agora. {_aviso_idade(dados, arquivo)}"
    lista.sort(key=lambda o: _criado_em(o) or datetime.min)
    linhas = []
    for o in lista[:10]:
        criado = _criado_em(o)
        dias = f"há {(agora - criado).days} dias" if criado else "data desconhecida"
        if str(o.get("validade") or "") and str(o.get("validade")) < agora.date().isoformat():
            dias += ", validade vencida"
        linhas.append(f"{o.get('numero', '?')} - {o.get('cliente', 'sem nome')}, {o.get('total', '')}, {dias}")
    extra = f" (e mais {len(lista) - 10})" if len(lista) > 10 else ""
    return (f"{len(lista)} para cobrar{extra}: " + "; ".join(linhas) +
            f". {_aviso_idade(dados, arquivo)}")


@ferramenta(
    "Procura um produto no catálogo do sistema de orçamentos e diz preço e estoque. "
    "Use para 'quanto está o SSD de 1 tera', 'tem RTX 4060 em estoque'.",
    parametros={"termo": {"type": "string", "description": "Nome ou parte do nome do produto"}},
    obrigatorios=["termo"],
)
def buscar_produto(termo):
    dados, arquivo = _carregar()
    if not dados:
        return _sem_backup()
    palavras = _normalizar(termo).split()
    if not palavras:
        return "Diga o nome do produto."
    achados = [p for p in dados.get("catalogo") or []
               if isinstance(p, dict) and all(w in _normalizar(p.get("nome")) for w in palavras)]
    if not achados:
        return f"Não achei '{termo}' no catálogo. {_aviso_idade(dados, arquivo)}"
    linhas = []
    for p in achados[:6]:
        estoque = p.get("estoque")
        if estoque in (None, ""):
            texto_estoque = "estoque não controlado"
        else:
            try:
                n = int(estoque)
                texto_estoque = f"{n} em estoque" if n > 0 else "sem estoque (sob encomenda)"
            except (TypeError, ValueError):
                texto_estoque = "estoque não controlado"
        linhas.append(f"{p.get('nome')}: {_moeda(_preco(p.get('preco')))}, {texto_estoque}")
    extra = f" Mais {len(achados) - 6} resultado(s)." if len(achados) > 6 else ""
    return "; ".join(linhas) + "." + extra + f" {_aviso_idade(dados, arquivo)}"


@ferramenta("Abre o sistema de orçamentos no navegador. Use para 'abre o orçamento', 'vou fazer um orçamento'.")
def abrir_orcamentos():
    webbrowser.open(URL_SISTEMA)
    return f"Sistema de orçamentos aberto ({URL_SISTEMA})."


def resumo_para_briefing():
    """Uma linha curta para o 'bom dia' (ou None se não houver backup)."""
    try:
        dados, _ = _carregar()
    except Exception:
        return None
    if not dados:
        return None
    lista = [o for o in dados.get("historico") or [] if isinstance(o, dict) and _precisa_cobrar(o)]
    if not lista:
        return None
    return f"{len(lista)} cliente(s) para cobrar no sistema de orçamentos"


# ---------- aviso automático de cobrança ----------

ao_cobrar = []  # funções chamadas com o texto do aviso (fala e celular)
HORA_COBRANCA = int(os.getenv("JARVIS_HORA_COBRANCA", "10"))
ARQ_ESTADO = Path(__file__).resolve().parent.parent / "estado.json"


def _ler_estado():
    try:
        dados = json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def aviso_de_cobranca(agora=None):
    """Texto do aviso do dia, ou None (domingo, antes da hora, já avisado hoje ou ninguém para cobrar)."""
    agora = agora or datetime.now()
    if agora.weekday() == 6 or agora.hour < HORA_COBRANCA:
        return None
    if _ler_estado().get("cobranca_dia") == agora.date().isoformat():
        return None
    try:
        dados, _ = _carregar()
    except Exception:
        return None
    if not dados:
        return None
    lista = [o for o in dados.get("historico") or [] if isinstance(o, dict) and _precisa_cobrar(o, agora)]
    if not lista:
        return None
    lista.sort(key=lambda o: _valor(o.get("total")), reverse=True)
    total = sum(_valor(o.get("total")) for o in lista)
    nomes = ", ".join(str(o.get("cliente") or "sem nome") for o in lista[:3])
    extra = f" e mais {len(lista) - 3}" if len(lista) > 3 else ""
    return (f"Senhor, {len(lista)} orçamento(s) parado(s) esperando retorno, somando {_moeda(total)}: "
            f"{nomes}{extra}. Vale mandar uma mensagem hoje.")


def marcar_cobranca(agora=None):
    agora = agora or datetime.now()
    estado = _ler_estado()
    estado["cobranca_dia"] = agora.date().isoformat()
    try:
        ARQ_ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    except OSError:
        pass


def iniciar_vigia_cobranca():
    """Confere a cada 10 minutos; avisa no máximo uma vez por dia. JARVIS_AVISO_COBRANCA=0 desliga."""
    if os.getenv("JARVIS_AVISO_COBRANCA", "1") == "0":
        return
    import threading
    import time

    def laco():
        time.sleep(90)  # deixa o bom dia falar primeiro
        while True:
            texto = aviso_de_cobranca()
            if texto:
                marcar_cobranca()
                for funcao in list(ao_cobrar):
                    try:
                        funcao(texto)
                    except Exception as erro:
                        print(f"(aviso de cobrança: {erro})")
            time.sleep(600)

    threading.Thread(target=laco, daemon=True, name="vigia-cobranca").start()


# ---------- montar um PC com o que tem no catálogo ----------

# Palavras que identificam cada peça no nome do produto (nomes já sem acento e em minúsculas)
PECAS = {
    "processador": ("processador", "ryzen", "core i3", "core i5", "core i7", "core i9", "core ultra"),
    "placa de vídeo": ("placa de video", "rtx", "gtx", "radeon rx", " rx "),
    "placa-mãe": ("placa mae", "placa-mae", "motherboard"),
    "memória": ("memoria", "ddr4", "ddr5"),
    "armazenamento": ("ssd", "nvme", "m.2"),
    "fonte": ("fonte",),
    "gabinete": ("gabinete",),
}
# Quanto do orçamento vai em cada peça (jogos / trabalho e estudo)
DIVISAO = {
    "jogos": {"placa de vídeo": 0.36, "processador": 0.19, "placa-mãe": 0.12, "memória": 0.08,
              "armazenamento": 0.08, "fonte": 0.09, "gabinete": 0.08},
    "trabalho": {"processador": 0.32, "placa-mãe": 0.17, "memória": 0.14, "armazenamento": 0.14,
                 "fonte": 0.11, "gabinete": 0.12},
}
CHIPSETS = {
    "AM4": ("a320", "b450", "a520", "b550", "x570"),
    "AM5": ("a620", "b650", "x670", "b850", "x870"),
    "LGA1700": ("h610", "b660", "h670", "z690", "b760", "z790"),
    "LGA1851": ("b860", "z890"),
}


def _peca(nome):
    n = f" {_normalizar(nome)} "
    for peca, palavras in PECAS.items():
        if any(p in n for p in palavras):
            # "placa mae" contém "placa", e cooler/fan de processador não é processador
            if peca == "processador" and any(x in n for x in ("cooler", "water", "placa mae", "pasta")):
                continue
            if peca == "memória" and "placa mae" in n:
                continue
            return peca
    return None


def _soquete(nome):
    n = _normalizar(nome)
    for soquete, chips in CHIPSETS.items():
        if soquete.lower() in n or any(c in n for c in chips):
            return soquete
    if "ryzen" in n:
        import re

        m = re.search(r"ryzen\s*\d\s*(\d)\d{3}", n)
        if m:
            return "AM5" if m.group(1) in "789" else "AM4"
    if "core ultra" in n:
        return "LGA1851"
    if "core i" in n:
        import re

        m = re.search(r"i\d[- ]?(1[2-4])\d{3}", n)
        if m:
            return "LGA1700"
    return None


def _ddr(nome):
    n = _normalizar(nome)
    return "DDR5" if "ddr5" in n else "DDR4" if "ddr4" in n else None


def _video_integrado(nome):
    """O processador tem vídeo integrado? (Ryzen G e 7000/9000; Intel sem o F no fim)."""
    import re

    n = _normalizar(nome)
    m = re.search(r"ryzen\s*\d\s*(\d)\d{3}(\w*)", n)
    if m:
        sufixo = m.group(2)
        return "f" not in sufixo and ("g" in sufixo or m.group(1) in "79")
    m = re.search(r"(?:i\d[- ]?\d{4,5}|ultra\s*\d\s*\d{3})(\w*)", n)
    if m:
        return "f" not in m.group(1)
    return False


def _disponivel(produto):
    estoque = produto.get("estoque")
    if estoque in (None, ""):
        return True
    try:
        return int(estoque) > 0
    except (TypeError, ValueError):
        return True


def _compativel(peca, produto, escolhidos, uso):
    nome = produto.get("nome")
    if peca == "processador" and uso == "trabalho" and not _video_integrado(nome):
        return False
    par = {"processador": "placa-mãe", "placa-mãe": "processador"}.get(peca)
    if par and par in escolhidos:
        a, b = _soquete(nome), _soquete(escolhidos[par].get("nome"))
        if a and b and a != b:
            return False
    if peca in ("memória", "placa-mãe"):
        outro = escolhidos.get("placa-mãe" if peca == "memória" else "memória")
        ddr_outro = _ddr(outro.get("nome")) if outro else None
        if peca == "memória" and not ddr_outro and "processador" in escolhidos:
            ddr_outro = "DDR5" if _soquete(escolhidos["processador"].get("nome")) in ("AM5", "LGA1851") else None
        ddr = _ddr(nome)
        if ddr and ddr_outro and ddr != ddr_outro:
            return False
    return True


def montar(catalogo, orcamento, uso="jogos"):
    """Escolhe as peças. Devolve (lista de (peça, produto), total, peças que faltaram)."""
    uso = "trabalho" if any(p in _normalizar(uso) for p in ("trabalho", "estudo", "escritorio", "basico")) else "jogos"
    divisao = DIVISAO[uso]
    por_peca = {}
    for p in catalogo:
        if isinstance(p, dict) and _disponivel(p) and _preco(p.get("preco")) > 0:
            peca = _peca(p.get("nome"))
            if peca in divisao:
                por_peca.setdefault(peca, []).append(p)
    preco = lambda p: _preco(p.get("preco"))  # noqa: E731

    def opcoes(peca, escolhidos):
        outros = {k: v for k, v in escolhidos.items() if k != peca}
        return [p for p in por_peca.get(peca, []) if _compativel(peca, p, outros, uso)]

    def plano(processador):
        """Monta o resto em volta de um processador fixo."""
        return _plano(processador, divisao, por_peca, opcoes, preco, orcamento, uso)

    cpus = por_peca.get("processador", [])
    candidatos = [c for c in cpus if _compativel("processador", c, {}, uso)] or cpus or [None]
    planos = [plano(c) for c in candidatos]
    principal = "placa de vídeo" if uso == "jogos" else "processador"

    def nota(p):
        escolhidos, faltando = p
        total = sum(preco(x) for x in escolhidos.values())
        destaque = preco(escolhidos[principal]) if principal in escolhidos else 0
        return (-len(faltando), total <= orcamento, destaque if total <= orcamento else -total, total)

    escolhidos, faltando = max(planos, key=nota)
    pecas = [(peca, escolhidos[peca]) for peca in divisao if peca in escolhidos]
    return pecas, sum(preco(p) for p in escolhidos.values()), faltando


def _plano(processador, divisao, por_peca, opcoes, preco, orcamento, uso):
    # 1) Cada peça pega a melhor opção dentro da sua fatia (o que sobra passa para a próxima).
    #    Processador fixo primeiro: a placa-mãe e a memória precisam combinar com ele.
    ordem = ["placa-mãe", "memória"] + [k for k in divisao if k not in ("processador", "placa-mãe", "memória")]
    escolhidos, faltando = {}, []
    if processador is not None:
        escolhidos["processador"] = processador
        sobra = max(0.0, orcamento * divisao["processador"] - preco(processador))
    else:
        faltando.append("processador")
        sobra = 0.0
    for peca in [k for k in ordem if k in divisao]:
        lista = opcoes(peca, escolhidos)
        if not lista:
            faltando.append(peca)
            continue
        limite = orcamento * divisao[peca] + sobra
        cabem = [p for p in lista if preco(p) <= limite]
        escolhidos[peca] = max(cabem, key=preco) if cabem else min(lista, key=preco)
        sobra = max(0.0, limite - preco(escolhidos[peca]))

    total = lambda: sum(preco(p) for p in escolhidos.values())  # noqa: E731

    # 2) Passou do limite: troca por uma opção mais barata a peça que mais estourou a fatia
    for _ in range(50):
        if total() <= orcamento:
            break
        trocas = []
        for peca, atual in escolhidos.items():
            if peca == "processador":
                continue  # o processador é fixo neste plano
            mais_baratas = [p for p in opcoes(peca, escolhidos) if preco(p) < preco(atual)]
            if mais_baratas:
                trocas.append((preco(atual) / (orcamento * divisao[peca]), peca, max(mais_baratas, key=preco)))
        if not trocas:
            break
        _, peca, nova = max(trocas, key=lambda t: t[0])
        escolhidos[peca] = nova

    # 3) Sobrou dinheiro: melhora a peça que mais importa (vídeo nos jogos, processador no trabalho)
    for peca in (["placa de vídeo", "memória"] if uso == "jogos" else ["memória", "armazenamento"]):
        if peca in escolhidos and total() < orcamento:
            folga = orcamento - total() + preco(escolhidos[peca])
            melhores = [p for p in opcoes(peca, escolhidos) if preco(escolhidos[peca]) < preco(p) <= folga]
            if melhores:
                escolhidos[peca] = max(melhores, key=preco)

    return escolhidos, faltando


@ferramenta(
    "Monta uma configuração de PC dentro de um valor usando as peças do catálogo do sistema de "
    "orçamentos (só o que tem em estoque), conferindo soquete e tipo de memória. "
    "Use para 'monta um PC gamer até 5 mil', 'PC para estudar de 3 mil reais'. Só sugere: não cria orçamento.",
    parametros={
        "valor": {"type": "number", "description": "Valor máximo em reais, ex.: 5000"},
        "uso": {"type": "string", "description": "jogos ou trabalho (estudo/escritório). Padrão: jogos"},
    },
    obrigatorios=["valor"],
)
def montar_pc(valor, uso="jogos"):
    dados, arquivo = _carregar()
    if not dados:
        return _sem_backup()
    try:
        orcamento = float(str(valor).replace("R$", "").replace(".", "").replace(",", ".")) if isinstance(valor, str) else float(valor)
    except ValueError:
        return "Diga o valor máximo, por exemplo: monta um PC até 5 mil."
    if orcamento < 500:
        orcamento *= 1000 if orcamento < 50 else 1  # "5" mil
    pecas, total, faltando = montar(dados.get("catalogo") or [], orcamento, uso)
    if not pecas:
        return f"Não achei peças de PC em estoque no catálogo. {_aviso_idade(dados, arquivo)}"
    try:  # o HUD desenha o "blueprint" do PC montado
        from . import eventos

        eventos.emitir("blueprint", limite=orcamento, total=total, uso=uso, pecas=[
            {"peca": peca, "nome": p.get("nome"), "preco": _preco(p.get("preco"))} for peca, p in pecas])
    except Exception:
        pass
    linhas = [f"{peca}: {p.get('nome')} ({_moeda(_preco(p.get('preco')))})" for peca, p in pecas]
    texto = f"Montei com o que tem em estoque, total {_moeda(total)} (limite {_moeda(orcamento)}). " + "; ".join(linhas) + "."
    if total > orcamento:
        texto += f" Passou {_moeda(total - orcamento)} do limite: nem tudo coube, é o mais barato de cada peça."
    if faltando:
        texto += " Não achei em estoque: " + ", ".join(faltando) + "."
    texto += " Confira a compatibilidade antes de fechar com o cliente. " + _aviso_idade(dados, arquivo)
    return texto
