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


# ---------------------------------------------------------------- gestos

def quadros(g, sequencia, inicio=0.0, passo=0.08):
    acoes, t = [], inicio
    for gesto in sequencia:
        acao = g.atualizar(gesto, 0.9, t)
        if acao:
            acoes.append(acao)
        t += passo
    return acoes, t


def test_gesto_precisa_ficar_parado_um_instante():
    g = camera.Gestos()
    assert quadros(g, ["Open_Palm", "Open_Palm"])[0] == []          # rápido demais
    assert quadros(g, ["Open_Palm"] * 5)[0] == ["tocar_pausar"]


def test_segurar_a_mao_aberta_nao_pausa_e_despausa():
    g = camera.Gestos()
    acoes, _ = quadros(g, ["Open_Palm"] * 60)  # quase 5 segundos com a mão aberta
    assert acoes == ["tocar_pausar"]


def test_segurar_joinha_vai_aumentando_o_volume():
    g = camera.Gestos()
    acoes, _ = quadros(g, ["Thumb_Up"] * 30)  # 2,4 segundos
    assert acoes.count("volume_mais") >= 3


def test_baixar_a_mao_permite_repetir_o_gesto():
    g = camera.Gestos()
    acoes, t = quadros(g, ["Victory"] * 6)
    acoes2, t = quadros(g, [None] * 20, inicio=t)
    acoes3, _ = quadros(g, ["Victory"] * 6, inicio=t)
    assert acoes + acoes2 + acoes3 == ["proxima", "proxima"]


def test_confianca_baixa_e_gestos_desconhecidos_sao_ignorados():
    g = camera.Gestos()
    assert all(g.atualizar("Open_Palm", 0.3, i * 0.1) is None for i in range(10))
    assert all(g.atualizar("Closed_Fist", 0.95, i * 0.1) is None for i in range(10))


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
