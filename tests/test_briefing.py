"""Resumo do dia ("Bom dia, Jarvis")."""

from datetime import datetime

import pytest

from ferramentas import briefing


class Relogio(datetime):
    hora = 9

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 17, cls.hora, 0)


@pytest.fixture
def dia(monkeypatch):
    from ferramentas import agenda, gmail, info, orcamentos

    monkeypatch.setattr(briefing, "datetime", Relogio)
    monkeypatch.setattr(briefing, "_noticias", lambda quantidade=4: ["Chuva forte em Goiás"])
    monkeypatch.setattr(info, "clima", lambda *a, **k: "Uberlândia: 23°C")
    monkeypatch.setattr(info, "hora_e_data", lambda *a, **k: "quinta-feira")
    monkeypatch.setattr(agenda, "_agenda", lambda: None, raising=False)
    monkeypatch.setattr(gmail, "resumo_para_briefing", lambda: "2 e-mail(s) não lido(s), de: Gupy")
    monkeypatch.setattr(orcamentos, "resumo_para_briefing", lambda: None)
    return Relogio


@pytest.mark.parametrize("hora, saudacao", [(8, "Bom dia"), (14, "Boa tarde"), (21, "Boa noite")])
def test_saudacao_segue_a_hora(dia, hora, saudacao):
    dia.hora = hora
    assert f"'{saudacao}'" in briefing.resumo_do_dia()


def test_ignora_manchete_de_loteria():
    assert briefing._irrelevante("Resultados das Loterias Caixa")
    assert briefing._irrelevante("Mega-Sena acumula")
    assert not briefing._irrelevante("Chuva forte provoca estragos em Goiás")


@pytest.mark.parametrize("hora, esperado", [(4, False), (7, True), (11, True), (13, False), (21, False)])
def test_bom_dia_automatico_so_de_manha(dia, tmp_path, monkeypatch, hora, esperado):
    monkeypatch.setattr(briefing, "ARQUIVO_ESTADO", tmp_path / "estado.json")
    dia.hora = hora
    assert briefing.deve_dar_bom_dia() is esperado


def test_bom_dia_so_uma_vez_por_dia(dia, tmp_path, monkeypatch):
    monkeypatch.setattr(briefing, "ARQUIVO_ESTADO", tmp_path / "estado.json")
    dia.hora = 8
    assert briefing.deve_dar_bom_dia()
    briefing.marcar_bom_dia()
    assert not briefing.deve_dar_bom_dia()


def test_resumo_inclui_emails(dia):
    assert "E-mail: 2 e-mail(s) não lido(s), de: Gupy" in briefing.resumo_do_dia()
