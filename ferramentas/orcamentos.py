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
