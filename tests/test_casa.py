"""Casa inteligente (Tuya / Smart Life)."""

import json

import pytest

from ferramentas import casa


@pytest.fixture
def aparelhos(tmp_path, monkeypatch):
    monkeypatch.setattr(casa, "ARQ_DISPOSITIVOS", tmp_path / "devices.json")
    monkeypatch.setattr(casa, "ARQ_SNAPSHOT", tmp_path / "snapshot.json")
    monkeypatch.setattr(casa, "ARQ_NUVEM", tmp_path / "tinytuya.json")
    casa.ARQ_DISPOSITIVOS.write_text(json.dumps([
        {"name": "Luz do Quarto", "id": "abc", "key": "k1", "category": "dj", "version": "3.3"},
        {"name": "Luz da Sala", "id": "def", "key": "k2", "category": "dj"},
        {"name": "Tomada Ventilador", "id": "ghi", "key": "k3", "category": "cz"},
    ]))
    casa.ARQ_SNAPSHOT.write_text(json.dumps({"devices": [{"id": "abc", "ip": "192.168.0.50", "ver": "3.4"}]}))
    enviados = []
    monkeypatch.setattr(casa, "_local", lambda d, ligar, brilho, cor: enviados.append(
        (d["nome"], ligar, brilho, cor)))
    return enviados


def test_sem_configurar_explica_o_que_fazer(tmp_path, monkeypatch):
    monkeypatch.setattr(casa, "ARQ_DISPOSITIVOS", tmp_path / "nao_existe.json")
    assert "Conectar Casa.bat" in casa.controlar_casa("luz", "ligar")


def test_apaga_uma_luz(aparelhos):
    assert "Luz do Quarto: desligado" in casa.controlar_casa("luz do quarto", "apagar")
    assert aparelhos == [("Luz do Quarto", False, None, "")]


def test_todas_as_luzes_nao_inclui_tomada(aparelhos):
    casa.controlar_casa("luzes", "desligar")
    assert [a[0] for a in aparelhos] == ["Luz do Quarto", "Luz da Sala"]


def test_cor_e_brilho(aparelhos):
    casa.controlar_casa("sala", cor="Azul", brilho=30)
    assert aparelhos == [("Luz da Sala", None, 30, "azul")]


def test_cor_desconhecida(aparelhos):
    assert "Não conheço a cor" in casa.controlar_casa("quarto", cor="pink")
    assert aparelhos == []


def test_computador_nao_e_aparelho_da_casa(aparelhos):
    assert "desligar_pc" in casa.controlar_casa("computador", "desligar")
    assert aparelhos == []


def test_aparelho_que_nao_responde(aparelhos, monkeypatch):
    def falha(*args):
        raise RuntimeError("timeout")
    monkeypatch.setattr(casa, "_local", falha)
    texto = casa.controlar_casa("quarto", "ligar")
    assert "Não respondeu" in texto and "Wi-Fi" in texto


def test_le_ip_do_snapshot(aparelhos):
    quarto = next(d for d in casa._dispositivos() if d["nome"] == "Luz do Quarto")
    assert quarto["ip"] == "192.168.0.50" and quarto["versao"] == 3.4
