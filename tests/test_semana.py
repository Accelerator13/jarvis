"""Resumo da semana."""

from datetime import date, datetime, timedelta

import pytest

from ferramentas import semana


def test_reconhece_jogos_pelo_processo():
    assert semana.jogos_abertos(["VALORANT-Win64-Shipping.exe", "chrome.exe", "League of Legends.exe"]) == {
        "Valorant", "League of Legends"}
    assert semana.jogos_abertos(["Code.exe", "explorer.exe"]) == set()


def test_jogo_extra_pelo_env(monkeypatch):
    monkeypatch.setenv("JARVIS_JOGOS", "hollow_knight")
    assert semana.jogos_abertos(["hollow_knight.exe"]) == {"Hollow_Knight"}


def test_soma_os_ultimos_7_dias():
    hoje = date.today()
    semana.registrar("jogo", 90, "Valorant", dia=hoje)
    semana.registrar("jogo", 30, "Valorant", dia=hoje - timedelta(days=3))
    semana.registrar("jogo", 45, "League of Legends", dia=hoje - timedelta(days=1))
    semana.registrar("jogo", 500, "Valorant", dia=hoje - timedelta(days=9))  # fora da semana
    semana.registrar("foco", 50)
    semana.registrar("comandos")
    semana.registrar("comandos")
    jogos, foco, comandos = semana.numeros_da_semana()
    assert jogos == {"Valorant": 120, "League of Legends": 45}
    assert (foco, comandos) == (50, 2)


def test_resumo_falado(monkeypatch):
    from ferramentas import agenda, financas, orcamentos

    monkeypatch.setattr(orcamentos, "resumo_vendas", lambda periodo: "Orçamentos nesta semana: 4. (Dados...)")
    monkeypatch.setattr(agenda, "ver_agenda", lambda dia: "Segunda: dentista às 14h.")
    monkeypatch.setattr(financas, "lancamentos", lambda: ([], None))
    semana.registrar("jogo", 125, "Valorant")
    texto = semana.resumo_da_semana()
    assert "Jogos: 2h05 no total (Valorant 2h05)." in texto
    assert "Vendas: Orçamentos nesta semana: 4." in texto and "(Dados" not in texto
    assert "Agenda: Segunda: dentista às 14h." in texto


@pytest.mark.parametrize("quando, esperado", [
    (datetime(2026, 12, 20, 21, 0), True),    # domingo 21h
    (datetime(2026, 12, 20, 15, 0), False),   # domingo à tarde
    (datetime(2026, 12, 21, 2, 0), True),     # madrugada de segunda
    (datetime(2026, 12, 21, 10, 0), False),   # segunda de manhã
    (datetime(2026, 12, 18, 21, 0), False),   # sexta
])
def test_hora_do_resumo(tmp_path, monkeypatch, quando, esperado):
    monkeypatch.setattr(semana, "ARQ_ESTADO", tmp_path / "estado.json")
    assert semana.hora_do_resumo(quando) is esperado


def test_resumo_so_uma_vez_por_semana(tmp_path, monkeypatch):
    monkeypatch.setattr(semana, "ARQ_ESTADO", tmp_path / "estado.json")
    domingo = datetime(2026, 12, 20, 21, 0)
    semana.marcar_resumo(domingo)
    assert not semana.hora_do_resumo(domingo + timedelta(hours=1))
    assert not semana.hora_do_resumo(datetime(2026, 12, 21, 1, 0))  # mesma noite, depois da meia-noite
    assert semana.hora_do_resumo(datetime(2026, 12, 27, 20, 30))      # domingo seguinte
