"""Escolher o microfone."""

import types

import pytest

import cerebro
from ferramentas import microfone

DISPOSITIVOS = [
    {"name": "Mapeador de som da Microsoft - Input", "max_input_channels": 2, "hostapi": 0},
    {"name": "Microfone (HyperX Cloud II)", "max_input_channels": 1, "hostapi": 0},
    {"name": "Microfone (C922 Pro Stream Webcam)", "max_input_channels": 2, "hostapi": 0},
    {"name": "Alto-falantes (Realtek)", "max_input_channels": 0, "hostapi": 0},
    {"name": "Microfone (HyperX Cloud II)", "max_input_channels": 1, "hostapi": 1},  # outra API: repetido
]


@pytest.fixture
def placa(monkeypatch, tmp_path):
    from ferramentas import info

    falso = types.SimpleNamespace(query_devices=lambda: DISPOSITIVOS,
                                  default=types.SimpleNamespace(device=(1, 3)))
    monkeypatch.setattr(microfone, "_sd", lambda: falso)
    monkeypatch.setattr(info, "ARQ_ENV", tmp_path / ".env")
    monkeypatch.delenv("JARVIS_MICROFONE", raising=False)
    monkeypatch.setattr(microfone, "ao_trocar", [])
    yield tmp_path
    monkeypatch.delenv("JARVIS_MICROFONE", raising=False)


def test_lista_sem_repetidos_nem_mapeador(placa):
    lista = microfone.microfones()
    assert [m["nome"] for m in lista] == ["Microfone (HyperX Cloud II)", "Microfone (C922 Pro Stream Webcam)"]
    assert lista[0]["padrao"] and lista[0]["numero"] == 1
    texto = microfone.listar_microfones()
    assert "1: Microfone (HyperX Cloud II) (em uso)" in texto and "2: Microfone (C922" in texto


@pytest.mark.parametrize("pedido, nome", [
    ("2", "Microfone (C922 Pro Stream Webcam)"), ("webcam", "Microfone (C922 Pro Stream Webcam)"),
    ("o do headset hyperx", None), ("hyperx", "Microfone (HyperX Cloud II)"), ("9", None),
])
def test_acha_pelo_numero_ou_nome(placa, pedido, nome):
    achado = microfone.achar(pedido)
    assert (achado and achado["nome"]) == nome


def test_escolher_salva_e_troca_na_hora(placa):
    trocas = []
    microfone.ao_trocar.append(trocas.append)
    texto = microfone.escolher_microfone("2")
    assert "C922" in texto and trocas == [2]
    assert "JARVIS_MICROFONE=Microfone (C922 Pro Stream Webcam)" in (placa / ".env").read_text(encoding="utf-8")
    assert "(em uso)" in microfone.listar_microfones().split("2:")[1]
    assert microfone.resolver("Microfone (C922 Pro Stream Webcam)") == 2
    assert microfone.resolver("microfone que sumiu") is None
    assert microfone.resolver("") is None and microfone.resolver("1") == 1


def test_microfone_que_nao_existe(placa):
    texto = microfone.escolher_microfone("bluetooth")
    assert "Não achei" in texto and "HyperX" in texto
    assert not (placa / ".env").exists()


@pytest.mark.parametrize("frase, esperado", [
    ("Jarvis, quais microfones eu tenho?", ("listar", None)),
    ("qual microfone você está usando", ("listar", None)),
    ("usa o microfone 2", ("escolher", "2")),
    ("troca o microfone para o da webcam", ("escolher", "webcam")),
    ("muda o microfone pro headset", ("escolher", "headset")),
    ("troca o microfone", ("listar", None)),
    ("que horas são", None),
])
def test_entende_pedido_de_microfone(frase, esperado):
    assert cerebro.pedido_de_microfone(frase) == esperado
