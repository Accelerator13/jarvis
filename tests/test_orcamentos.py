"""Leitura do backup do Sistema de Orçamentos."""

import json
import time

import pytest

from ferramentas import orcamentos

DIA = 86_400_000  # em milissegundos, como o sistema grava


@pytest.fixture
def backup(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ORCAMENTO_PASTA", str(tmp_path))
    agora = time.time() * 1000
    dados = {
        "versao": 2,
        "exportadoEm": "2026-12-10T12:00:00Z",
        "historico": [
            {"numero": "ORC-001", "cliente": "Contábil X", "total": "R$ 2.450,00", "status": "🟢 Aprovado",
             "timestampCriacao": agora - 2 * DIA, "validade": "2099-01-01"},
            {"numero": "ORC-002", "cliente": "Clínica Y", "total": "R$ 1.000,50", "status": "🟡 Pendente",
             "timestampCriacao": agora - 5 * DIA, "validade": "2099-01-01"},
            {"numero": "ORC-003", "cliente": "Lan Z", "total": "R$ 300,00", "status": "🔴 Cancelado",
             "timestampCriacao": agora - DIA},
            {"numero": "ORC-004", "cliente": "João", "total": "R$ 99,90", "status": "🟡 Pendente",
             "timestampCriacao": agora - 3_600_000, "validade": "2000-01-01"},
            {"numero": "ORC-005", "cliente": "Novo", "total": "R$ 50,00", "status": "🟡 Pendente",
             "timestampCriacao": agora - 3_600_000},
        ],
        "catalogo": [
            {"nome": "SSD Kingston NV2 1TB", "preco": "429.90", "estoque": 3},
            {"nome": "Memória Kingston Fury Beast 16GB DDR4", "preco": "259.00", "estoque": 0},
            {"nome": "Serviço de montagem", "preco": "120.00"},
        ],
    }
    (tmp_path / "backup_sistema_vendas_2026-12-10.json").write_text(json.dumps(dados), encoding="utf-8")
    return tmp_path


def test_sem_backup_explica_como_exportar(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ORCAMENTO_PASTA", str(tmp_path))
    assert "Backup completo" in orcamentos.resumo_vendas()


def test_resumo_de_vendas(backup):
    texto = orcamentos.resumo_vendas("tudo")
    assert "Orçamentos no total: 5" in texto
    assert "R$ 2.450,00 de faturamento" in texto
    assert "Pendentes: 3" in texto
    assert "Conversão: 50%" in texto  # 1 aprovado, 1 cancelado


def test_cobranca_segue_a_regra_do_sistema(backup):
    """Pendente há 3 dias ou mais, ou com a validade vencida. O recém-criado fica de fora."""
    texto = orcamentos.clientes_para_cobrar()
    assert texto.startswith("2 para cobrar")
    assert "Clínica Y" in texto and "João" in texto
    assert "Novo" not in texto
    assert "validade vencida" in texto


def test_busca_produto_por_palavras_em_qualquer_ordem(backup):
    texto = orcamentos.buscar_produto("fury 16")
    assert "R$ 259,00" in texto and "sem estoque" in texto


def test_produto_com_estoque_e_sem_controle(backup):
    assert "3 em estoque" in orcamentos.buscar_produto("ssd")
    assert "estoque não controlado" in orcamentos.buscar_produto("montagem")


def test_produto_inexistente(backup):
    assert "Não achei 'rtx'" in orcamentos.buscar_produto("rtx")


def test_avisa_que_o_backup_esta_velho(backup):
    assert "pode estar desatualizado" in orcamentos.resumo_vendas("tudo")


@pytest.mark.parametrize("texto, valor", [("R$ 1.234,56", 1234.56), ("R$ 99,90", 99.9), ("", 0.0)])
def test_le_valores_em_reais(texto, valor):
    assert orcamentos._valor(texto) == pytest.approx(valor)
