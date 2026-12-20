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
    monkeypatch.setitem(camera._cache, "valor", None)
    desligado = {"presenca": False, "gestos": False, "vigilancia": False, "chegada_auto": False}
    assert camera.configuracao() == desligado  # vem desligado
    camera.modo_presenca(True)
    camera.controle_por_gestos("true")
    assert camera.configuracao() == {"presenca": True, "gestos": True, "vigilancia": False, "chegada_auto": False}
    assert "liberada" not in camera.modo_presenca(False)  # gestos ainda usam a câmera
    assert "liberada" in camera.controle_por_gestos(False)  # as duas desligadas: solta a webcam
    assert camera.configuracao() == desligado


# ---------------------------------------------------------------- modo vigilância

def test_vigilancia_so_arma_depois_que_voce_sai():
    v = camera.Vigilancia(sem_ninguem_para_armar=20, intervalo=60)
    v.ligar(0)
    assert not any(v.atualizar(True, t) for t in range(0, 10))  # você ainda está na frente
    assert not any(v.atualizar(False, t) for t in range(10, 35))  # saiu: arma depois de 20 s
    assert v.armado
    disparos = [v.atualizar(True, t) for t in range(35, 40)]
    assert disparos.count(True) == 1  # alguém chegou: dispara uma vez
    assert not any(v.atualizar(True, t) for t in range(40, 90))  # não fica disparando sem parar
    assert v.atualizar(True, 100)  # um minuto depois, dispara de novo
    assert v.disparos == 2


def test_vigilancia_liga_desliga_e_conta(tmp_path, monkeypatch):
    monkeypatch.setattr(camera, "ARQ_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(camera, "iniciar", lambda: None)
    monkeypatch.setitem(camera._cache, "valor", None)
    assert "Começo a vigiar" in camera.modo_vigilancia(True)
    assert camera.configuracao()["vigilancia"]
    vigia = camera.Vigilancia()
    vigia.disparos = 2
    camera._vigia["obj"] = vigia
    texto = camera.relatorio_vigilancia_e_desligar()
    assert "2 vez(es)" in texto and not camera.configuracao()["vigilancia"]
    assert camera.relatorio_vigilancia_e_desligar() is None  # já estava desligada


def test_mao_no_holograma():
    # 21 pontos do MediaPipe: punho em (0.5, 0.8), base do médio em (0.5, 0.6)
    pontos = [(0.5, 0.7)] * 21
    pontos[0], pontos[9] = (0.5, 0.8), (0.5, 0.6)
    pontos[4], pontos[8] = (0.40, 0.5), (0.41, 0.5)  # polegar encostado no indicador: pinça
    mao = camera.mao_no_holograma(pontos, "None")
    assert mao["pose"] == "pinca" and 0 <= mao["x"] <= 1
    pontos[4], pontos[8] = (0.30, 0.5), (0.60, 0.4)
    assert camera.mao_no_holograma(pontos, "Open_Palm")["pose"] == "aberta"
    assert camera.mao_no_holograma(pontos, "Closed_Fist")["pose"] == "punho"
    assert camera.mao_no_holograma(None, "Open_Palm") is None


def test_holograma_com_a_mao_liga_e_solta(monkeypatch):
    monkeypatch.setattr(camera, "iniciar", lambda: None)
    avisos = []
    monkeypatch.setattr(camera, "ao_mao", [avisos.append])
    assert "pinça" in camera.holograma_com_a_mao(True) and camera._mao_no_holograma["ligado"]
    assert "solto" in camera.holograma_com_a_mao(False) and not camera._mao_no_holograma["ligado"]
    assert avisos == [None]
