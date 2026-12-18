"""Modo foco."""

import time

import pytest

import cerebro
from ferramentas import casa, foco, programas


@pytest.fixture
def ambiente(monkeypatch, tmp_path, troca_ferramenta):
    monkeypatch.setattr(foco, "_estado", {"fim": None, "inicio": None, "minutos": 0, "geracao": 0})
    monkeypatch.setenv("JARVIS_FOCO_FECHAR", "discord,whatsapp,steam")
    abertos = {"discord", "steam"}
    fechados = []

    def fechar(nome):
        if nome in abertos:
            fechados.append(nome)
            return f"{nome} fechado ({nome}.exe)."
        return f"{nome} não parece estar aberto."
    monkeypatch.setattr(programas, "fechar_programa", fechar)
    monkeypatch.setattr(casa, "ARQ_DISPOSITIVOS", tmp_path / "sem_casa.json")
    yield fechados
    foco._estado["geracao"] += 1  # para o cronômetro


def test_liga_e_fecha_as_distracoes(ambiente):
    texto = foco.modo_foco(50)
    assert texto.startswith("Modo foco por 50 minutos.")
    assert "Fechei: Discord, Steam." in texto
    assert foco.ativo() and 49 <= foco.minutos_restantes() <= 50


def test_barra_abrir_distracao_e_libera_com_mesmo_assim(ambiente, monkeypatch):
    abertos = []
    monkeypatch.setattr(programas, "_encontrar", lambda nome, indice: ("Discord", "discord.lnk"))
    monkeypatch.setattr(programas, "_obter_indice", lambda recarregar=False: {})
    monkeypatch.setattr(programas, "_abrir", abertos.append)
    foco.modo_foco(30)
    assert "modo foco" in programas.abrir_programa("discord")
    assert abertos == []
    programas.abrir_programa("discord", mesmo_assim=True)
    assert abertos == ["discord.lnk"]


def test_frase_mesmo_assim_pelo_atalho(ambiente, monkeypatch, troca_ferramenta, ia):
    monkeypatch.setattr(programas, "encontrar_certeiro", lambda alvo: ("Discord", "x") if alvo == "discord" else None)
    chamadas = troca_ferramenta("abrir_programa", "Abrindo Discord.")
    cerebro.Cerebro().perguntar("abre o discord mesmo assim")
    assert chamadas == [("abrir_programa", {"nome": "discord", "mesmo_assim": True})]


def test_programa_que_nao_distrai_abre_normal(ambiente):
    foco.modo_foco(30)
    assert not foco.bloqueia("Visual Studio Code")
    assert foco.bloqueia("Discord")


def test_quanto_falta_e_cancelar(ambiente):
    assert "não está ligado" in foco.tempo_de_foco()
    foco.modo_foco(25)
    assert "Faltam 25 minutos" in foco.tempo_de_foco()
    assert "cancelado" in foco.cancelar_foco()
    assert not foco.ativo() and not foco.bloqueia("discord")


def test_avisa_quando_acaba(ambiente, monkeypatch):
    avisos = []
    monkeypatch.setattr(foco, "ao_avisar", [avisos.append])
    foco.modo_foco(1)
    foco._estado["fim"] = time.time() + 0.5  # acelera o relógio
    time.sleep(2.2)
    assert any("Foco concluído" in a for a in avisos)
    assert not foco.ativo()
