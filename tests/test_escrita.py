"""Escrever por você (as partes do Windows são simuladas)."""

import sys
import types

import pytest

from ferramentas import escrita


@pytest.fixture
def windows(monkeypatch):
    area = {"texto": "o que eu tinha copiado"}
    clip = types.SimpleNamespace(copy=lambda t: area.update(texto=t), paste=lambda: area["texto"])
    monkeypatch.setitem(sys.modules, "pyperclip", clip)
    monkeypatch.setattr(escrita.os, "name", "nt")
    colados = []
    monkeypatch.setattr(escrita, "_colar", lambda: colados.append(area["texto"]))
    monkeypatch.setattr(escrita, "_focar", lambda hwnd: True)
    monkeypatch.setattr(escrita.time, "sleep", lambda s: None)
    monkeypatch.setattr(escrita, "_ultima", {"janela": 1234, "titulo": "WhatsApp - Google Chrome"})
    return area, colados


def test_cola_na_ultima_janela_e_devolve_a_area_de_transferencia(windows):
    area, colados = windows
    texto = escrita.digitar_texto("Oi! Chego às 8, combinado?")
    assert colados == ["Oi! Chego às 8, combinado?"]
    assert area["texto"] == "o que eu tinha copiado"
    assert "WhatsApp" in texto and "não enviei" in texto


def test_tira_aspas_que_a_ia_coloca(windows):
    _, colados = windows
    escrita.digitar_texto('"Bom dia, equipe!"')
    assert colados == ["Bom dia, equipe!"]


def test_sem_janela_conhecida(windows, monkeypatch):
    monkeypatch.setattr(escrita, "_ultima", {"janela": None, "titulo": ""})
    assert "Clique no lugar" in escrita.digitar_texto("oi")


def test_se_nao_conseguir_focar_deixa_copiado(windows, monkeypatch):
    area, colados = windows
    monkeypatch.setattr(escrita, "_focar", lambda hwnd: False)
    assert "Ctrl+V" in escrita.digitar_texto("texto importante")
    assert colados == [] and area["texto"] == "texto importante"


def test_nunca_aperta_enter():
    import inspect

    codigo = inspect.getsource(escrita)
    assert "0x0D" not in codigo and "enter" not in codigo.lower().replace("aperte enter", "").replace("aperta enter", "")
