"""Protocolos: vários passos, um 'sim' só."""

import json

import pytest

import cerebro
from ferramentas import protocolos


@pytest.fixture
def arquivo(tmp_path, monkeypatch):
    monkeypatch.setattr(protocolos, "ARQUIVO", tmp_path / "protocolos.json")
    protocolos.ARQUIVO.write_text(json.dumps({
        "_como_usar": "...",
        "noite": {"frase": "Protocolo noite ativado.", "passos": [
            {"ferramenta": "controlar_casa", "argumentos": {"dispositivo": "luzes", "acao": "desligar"}},
            {"ferramenta": "desligar_pc", "argumentos": {"minutos": 30}},
            {"ferramenta": "ferramenta_que_nao_existe", "argumentos": {}},
            {"ferramenta": "organizar_pasta", "argumentos": {"pasta": "downloads"}},
        ]},
        "saindo de casa": {"passos": [{"ferramenta": "bloquear_pc", "argumentos": {}}]},
    }), encoding="utf-8")


def test_o_arquivo_padrao_e_valido():
    dados = json.loads((protocolos.ARQUIVO).read_text(encoding="utf-8"))
    for nome, p in dados.items():
        if nome.startswith("_"):
            continue
        validos, ignorados = protocolos._passos_validos(p)
        assert validos and not ignorados, nome


@pytest.mark.parametrize("frase, esperado", [
    ("Jarvis, protocolo noite", "noite"), ("ativa o protocolo noite!", "noite"),
    ("protocolo saindo", "saindo de casa"), ("protocolo inexistente", None),
    ("quais protocolos existem?", None), ("que horas são", None),
])
def test_entende_o_pedido(arquivo, frase, esperado):
    assert cerebro.pedido_de_protocolo(frase) == esperado


def test_um_sim_para_todos_os_passos(arquivo, ia, troca_ferramenta):
    chamadas = troca_ferramenta("controlar_casa", "Luzes desligadas.")
    troca_ferramenta("desligar_pc", "PC vai desligar em 30 minuto(s).")
    troca_ferramenta("organizar_pasta", "organizado")
    jarvis = cerebro.Cerebro()
    pergunta = jarvis.perguntar("Jarvis, protocolo noite")
    assert "1) desligar luzes" in pergunta and "2) desligar o PC em 30 minuto(s)" in pergunta
    assert "vou pular: ferramenta_que_nao_existe, organizar_pasta" in pergunta
    assert pergunta.endswith("Confirma?") and chamadas == []  # nada antes do sim
    assert "Protocolo noite ativado." in jarvis.perguntar("sim")
    # mexer em arquivos (organizar_pasta) nunca entra num protocolo
    assert [c[0] for c in chamadas] == ["controlar_casa", "desligar_pc"]


def test_nao_cancela(arquivo, ia, troca_ferramenta):
    chamadas = troca_ferramenta("bloquear_pc")
    jarvis = cerebro.Cerebro()
    jarvis.perguntar("protocolo saindo de casa")
    assert "Cancelado" in jarvis.perguntar("não")
    assert chamadas == []


def test_listar(arquivo):
    texto = protocolos.listar_protocolos()
    assert "noite: desligar luzes, desligar o PC em 30 minuto(s)" in texto
