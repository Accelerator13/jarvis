"""
Finanças: o Jarvis lê a sua Planilha Financeira (github.com/Accelerator13/planilha-financeira).

A planilha guarda tudo no navegador, então o Jarvis lê o CSV que ela exporta:
no site da planilha, deixe o filtro em "Todos" os meses e clique em "Exportar CSV".
O arquivo (lancamentos.csv) vai para Downloads e o Jarvis pega sempre o mais recente.

"quanto gastei esse mês?", "com o que eu mais gastei?", "gastei mais que no mês passado?"
SÓ LEITURA. No .env: JARVIS_FINANCAS_PASTA=C:\\outra\\pasta
"""

import csv
import io
import os
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from .registro import ferramenta

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]


def _pastas():
    pasta = os.getenv("JARVIS_FINANCAS_PASTA", "").strip()
    if pasta:
        return [Path(os.path.expandvars(os.path.expanduser(pasta)))]
    casa = Path.home()
    return [casa / "Downloads", casa / "OneDrive" / "Downloads", casa / "Documents"]


def _ultimo_csv():
    arquivos = []
    for pasta in _pastas():
        if pasta.is_dir():
            arquivos += list(pasta.glob("lancamentos*.csv"))
    return max(arquivos, key=lambda a: a.stat().st_mtime) if arquivos else None


def _valor(texto):
    return float(str(texto).strip().replace(".", "").replace(",", ".") or 0)


def lancamentos():
    """Lista de dicts {data, desc, cat, tipo ('R'/'D'), valor} e o arquivo lido (ou ([], None))."""
    arquivo = _ultimo_csv()
    if not arquivo:
        return [], None
    texto = arquivo.read_text(encoding="utf-8-sig")
    lista = []
    for linha in csv.DictReader(io.StringIO(texto), delimiter=";"):
        try:
            lista.append({"data": linha["Data"].strip(), "desc": linha.get("Descrição", "").strip(),
                          "cat": linha.get("Categoria", "Outros").strip() or "Outros",
                          "tipo": "R" if linha.get("Tipo", "").strip().lower().startswith("r") else "D",
                          "valor": _valor(linha.get("Valor", "0"))})
        except (KeyError, ValueError):
            continue
    return lista, arquivo


def _moeda(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mes_pedido(mes):
    hoje = date.today()
    m = str(mes or "").strip().lower()
    if m in ("", "este", "esse", "atual", "este mês", "esse mês"):
        return hoje.strftime("%Y-%m")
    if "passado" in m or "anterior" in m:
        ano, n = (hoje.year, hoje.month - 1) if hoje.month > 1 else (hoje.year - 1, 12)
        return f"{ano}-{n:02d}"
    for i, nome in enumerate(MESES, 1):
        if nome in m or nome.replace("ç", "c") in m:
            ano = hoje.year if i <= hoje.month else hoje.year - 1
            return f"{ano}-{i:02d}"
    if len(m) == 7 and m[4] == "-":
        return m
    return hoje.strftime("%Y-%m")


def _nome_mes(chave):
    ano, n = chave.split("-")
    return f"{MESES[int(n) - 1]} de {ano}"


def resumo_mes(lista, chave):
    do_mes = [l for l in lista if l["data"].startswith(chave)]
    receitas = sum(l["valor"] for l in do_mes if l["tipo"] == "R")
    despesas = sum(l["valor"] for l in do_mes if l["tipo"] == "D")
    por_cat = defaultdict(float)
    for l in do_mes:
        if l["tipo"] == "D":
            por_cat[l["cat"]] += l["valor"]
    maior = max((l for l in do_mes if l["tipo"] == "D"), key=lambda l: l["valor"], default=None)
    return {"qtd": len(do_mes), "receitas": receitas, "despesas": despesas, "saldo": receitas - despesas,
            "categorias": sorted(por_cat.items(), key=lambda x: -x[1]), "maior": maior}


def _aviso_arquivo(arquivo):
    quando = datetime.fromtimestamp(arquivo.stat().st_mtime)
    dias = (datetime.now() - quando).days
    texto = f"(Planilha exportada em {quando:%d/%m}"
    if dias >= 3:
        texto += f", há {dias} dias: exporte de novo para ver os lançamentos mais novos"
    return texto + ".)"


SEM_CSV = ("Não achei a exportação da planilha financeira (lancamentos.csv) nos Downloads. No site da planilha, "
           "deixe o filtro em 'Todos' os meses e clique em 'Exportar CSV'.")


@ferramenta(
    "Resumo das finanças pessoais de um mês (da Planilha Financeira do usuário): quanto gastou, quanto "
    "recebeu, saldo, categorias em que mais gastou e o maior gasto, comparando com o mês anterior. "
    "Use para 'quanto gastei esse mês?', 'com o que eu mais gasto?', 'como foi novembro?'.",
    {"mes": {"type": "string", "description": "este, passado, nome do mês (ex.: novembro) ou AAAA-MM"}},
)
def financas_do_mes(mes="este"):
    lista, arquivo = lancamentos()
    if not arquivo:
        return SEM_CSV
    chave = _mes_pedido(mes)
    r = resumo_mes(lista, chave)
    if not r["qtd"]:
        return f"Não há lançamentos em {_nome_mes(chave)} na planilha. {_aviso_arquivo(arquivo)}"
    partes = [f"Em {_nome_mes(chave)}: gastou {_moeda(r['despesas'])}, recebeu {_moeda(r['receitas'])}, "
              f"saldo de {_moeda(r['saldo'])}."]
    if r["categorias"]:
        top = ", ".join(f"{c} {_moeda(v)}" for c, v in r["categorias"][:3])
        partes.append(f"Onde mais gastou: {top}.")
    if r["maior"]:
        partes.append(f"Maior gasto: {r['maior']['desc'] or r['maior']['cat']}, {_moeda(r['maior']['valor'])}.")
    ano, n = map(int, chave.split("-"))
    anterior = f"{ano - 1}-12" if n == 1 else f"{ano}-{n - 1:02d}"
    ra = resumo_mes(lista, anterior)
    if ra["despesas"]:
        dif = r["despesas"] - ra["despesas"]
        sentido = "a mais" if dif > 0 else "a menos"
        partes.append(f"Comparado a {MESES[int(anterior[5:]) - 1]}: {_moeda(abs(dif))} {sentido} em gastos.")
    return " ".join(partes) + f" {_aviso_arquivo(arquivo)}"
