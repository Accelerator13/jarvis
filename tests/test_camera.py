"""Câmera: lógica de presença e de gestos (testada sem webcam)."""

import pytest

from ferramentas import camera


# ---------------------------------------------------------------- presença

def rodar(presenca, leituras, inicio=0, passo=1.5):
    """Passa uma sequência de True/False (rosto visto) e devolve os eventos de chegada."""
    eventos, t = [], inicio
    for rosto in leituras:
        minutos = presenca.atualizar(rosto, t)
        if minutos is not None:
            eventos.append((round(t), round(minutos)))
        t += passo
    return eventos, t


def test_ao_ligar_nao_cumprimenta_quem_ja_esta_no_pc():
    p = camera.Presenca(ausencia_min=5)
    eventos, _ = rodar(p, [True] * 20)
    assert eventos == []


def test_cumprimenta_quando_volta_depois_de_um_tempo_fora():
    p = camera.Presenca(ausencia_min=5)
    _, t = rodar(p, [True] * 5)
    _, t = rodar(p, [False] * 400, inicio=t)     # 10 minutos sem ninguém
    eventos, _ = rodar(p, [True] * 3, inicio=t)
    assert len(eventos) == 1 and eventos[0][1] >= 9


def test_sair_por_pouco_tempo_nao_conta():
    p = camera.Presenca(ausencia_min=5)
    _, t = rodar(p, [True] * 5)
    _, t = rodar(p, [False] * 40, inicio=t)      # 1 minuto
    eventos, _ = rodar(p, [True] * 5, inicio=t)
    assert eventos == []


def test_um_quadro_falso_nao_engana():
    p = camera.Presenca(ausencia_min=5)
    _, t = rodar(p, [False] * 5)
    _, t = rodar(p, [False] * 400, inicio=t)
    eventos, _ = rodar(p, [True, False, False, True, False], inicio=t)  # nunca 2 de 3 seguidos
    assert eventos == []


@pytest.mark.parametrize("minutos, hora, trecho", [
    (6, 10, "Bem-vindo de volta, senhor."),
    (42, 15, "ficou 42 minutos fora"),
    (180, 20, "Boa noite, senhor. Bem-vindo de volta: foram 3 horas fora."),
])
def test_saudacao(minutos, hora, trecho):
    assert trecho in camera.saudacao(minutos, "senhor", hora)


def test_ligar_e_desligar_salva_a_escolha(tmp_path, monkeypatch):
    monkeypatch.setattr(camera, "ARQ_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(camera, "iniciar", lambda: None)
    assert camera.configuracao() == {"presenca": False, "gestos": False}  # vem desligado
    camera.modo_presenca(True)
    camera.controle_por_gestos("true")
    assert camera.configuracao() == {"presenca": True, "gestos": True}
    assert "liberada" not in camera.modo_presenca(False)  # gestos ainda usam a câmera
    assert "liberada" in camera.controle_por_gestos(False)  # as duas desligadas: solta a webcam
    assert camera.configuracao() == {"presenca": False, "gestos": False}
