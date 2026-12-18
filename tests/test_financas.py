"""Finanças (lê o CSV exportado pela Planilha Financeira)."""

from datetime import date

import pytest

from ferramentas import financas

CSV = "\ufeffData;Descrição;Categoria;Tipo;Valor\r\n" + "\r\n".join([
    "2026-12-02;\"Salário\";Salário;Receita;3.200,00",
    "2026-12-05;\"Mercado; compra do mês\";Alimentação;Despesa;850,40",
    "2026-12-10;\"Aluguel\";Moradia;Despesa;1.100,00",
    "2026-12-12;\"Cinema\";Lazer;Despesa;60,00",
    "2026-11-05;\"Mercado\";Alimentação;Despesa;700,00",
    "2026-11-10;\"Aluguel\";Moradia;Despesa;1.100,00",
])


class Hoje(date):
    @classmethod
    def today(cls):
        return date(2026, 12, 18)


@pytest.fixture
def planilha(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_FINANCAS_PASTA", str(tmp_path))
    monkeypatch.setattr(financas, "date", Hoje)
    (tmp_path / "lancamentos (1).csv").write_text(CSV, encoding="utf-8")
    return tmp_path


def test_sem_planilha_explica_como_exportar(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_FINANCAS_PASTA", str(tmp_path))
    assert "Exportar CSV" in financas.financas_do_mes()


def test_le_o_csv_com_ponto_e_virgula_e_valores_em_reais(planilha):
    lista, _ = financas.lancamentos()
    assert len(lista) == 6
    assert lista[1]["desc"] == "Mercado; compra do mês" and lista[1]["valor"] == 850.40
    assert lista[0]["tipo"] == "R" and lista[0]["valor"] == 3200.0


def test_resumo_do_mes(planilha):
    texto = financas.financas_do_mes("este")
    assert "Em dezembro de 2026: gastou R$ 2.010,40, recebeu R$ 3.200,00, saldo de R$ 1.189,60." in texto
    assert texto.index("Moradia") < texto.index("Alimentação")  # mais gasto primeiro
    assert "Maior gasto: Aluguel" in texto
    assert "R$ 210,40 a mais em gastos" in texto


@pytest.mark.parametrize("pedido, chave", [("este", "2026-12"), ("mês passado", "2026-11"),
                                           ("novembro", "2026-11"), ("março", "2026-03"), ("2025-07", "2025-07")])
def test_entende_o_mes(planilha, pedido, chave):
    assert financas._mes_pedido(pedido) == chave


def test_mes_sem_lancamentos(planilha):
    assert "Não há lançamentos em março" in financas.financas_do_mes("março")
