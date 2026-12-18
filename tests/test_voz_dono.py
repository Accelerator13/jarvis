"""'Só obedece a sua voz' (o modelo de voz é simulado: cada 'pessoa' tem um vetor próprio)."""

import numpy as np
import pytest

from ferramentas import voz_dono
from voz import identidade

RNG = np.random.default_rng(7)
PESSOAS = {nome: RNG.normal(size=512) for nome in ("alexandre", "visita", "tv")}


def fala(pessoa, ruido=0.6, segundos=2.0):
    """Áudio de mentira: o 'tom' da pessoa fica escondido no começo do sinal."""
    audio = np.zeros(int(identidade.TAXA * segundos), dtype=np.float32)
    audio[:512] = PESSOAS[pessoa] + RNG.normal(scale=ruido, size=512)
    return audio


@pytest.fixture(autouse=True)
def modelo_falso(tmp_path, monkeypatch):
    monkeypatch.setattr(identidade, "ARQ_DONO", tmp_path / "voz_dono.json")
    monkeypatch.delenv("JARVIS_LIMITE_VOZ", raising=False)

    def extrair(audio):
        v = np.asarray(audio[:512], dtype=np.float32)
        return v / np.linalg.norm(v)
    monkeypatch.setattr(identidade, "_extrair", extrair)


def test_sem_cadastro_aceita_qualquer_voz():
    assert identidade.verificar(fala("tv")) == (True, None)


def test_depois_de_cadastrar_so_aceita_o_dono():
    limite = identidade.cadastrar([fala("alexandre") for _ in range(3)])
    assert 0.30 <= limite <= 0.50
    aceito, nota = identidade.verificar(fala("alexandre"))
    assert aceito and nota > limite
    assert identidade.verificar(fala("visita"))[0] is False
    assert identidade.verificar(fala("tv"))[0] is False


def test_desligar_volta_a_aceitar_todos():
    identidade.cadastrar([fala("alexandre") for _ in range(3)])
    identidade.definir_ligado(False)
    assert identidade.verificar(fala("tv"))[0] is True


def test_falas_curtas_demais_no_cadastro():
    with pytest.raises(ValueError):
        identidade.cadastrar([fala("alexandre", segundos=0.3)] * 3)


def test_se_o_modelo_falhar_nao_tranca_o_dono_para_fora(monkeypatch):
    identidade.cadastrar([fala("alexandre") for _ in range(3)])

    def quebra(audio):
        raise RuntimeError("modelo sumiu")
    monkeypatch.setattr(identidade, "_extrair", quebra)
    assert identidade.verificar(fala("tv")) == (True, None)


def test_limite_manual_pelo_env(monkeypatch):
    monkeypatch.setenv("JARVIS_LIMITE_VOZ", "0.7")
    assert identidade.cadastrar([fala("alexandre") for _ in range(3)]) == 0.7


def test_cadastro_por_voz(monkeypatch):
    falado, falas = [], iter([fala("alexandre") for _ in range(3)])
    monkeypatch.setattr(voz_dono, "falar", falado.append)
    monkeypatch.setattr(voz_dono, "gravar", lambda: next(falas))
    texto = voz_dono.aprender_minha_voz()
    assert texto.startswith("Pronto, aprendi a sua voz")
    assert sum("Frase" in f for f in falado) == 3
    assert "qualquer voz" in voz_dono.reconhecer_so_minha_voz(False)
    assert identidade.ligado() is False
    voz_dono.reconhecer_so_minha_voz("true")
    assert identidade.ligado() is True


def test_cadastro_sem_modo_voz(monkeypatch):
    monkeypatch.setattr(voz_dono, "gravar", None)
    assert "modo voz" in voz_dono.aprender_minha_voz()


def test_ligar_sem_cadastro():
    assert "aprende a minha voz" in voz_dono.reconhecer_so_minha_voz(True)


def test_ajustar_rigor():
    assert "aprende a minha voz" in voz_dono.ajustar_reconhecimento_de_voz("mais")
    limite = identidade.cadastrar([fala("alexandre") for _ in range(3)])
    voz_dono.ajustar_reconhecimento_de_voz("menos")
    assert identidade._ler()["limite"] == round(limite - 0.05, 2)
