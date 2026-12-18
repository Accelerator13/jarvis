"""F.R.I.D.A.Y. e os treinos (entrevista e inglês)."""

import random

import pytest

import cerebro
from ferramentas import personalidade, treinos


@pytest.fixture(autouse=True)
def isolado(tmp_path, monkeypatch):
    monkeypatch.setattr(personalidade, "ARQ_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(treinos, "ARQ_HISTORICO", tmp_path / "treinos.json")
    monkeypatch.setattr(treinos, "_modo", {"tipo": None})
    monkeypatch.setattr(treinos, "ao_mudar_idioma", [])
    monkeypatch.setattr(personalidade, "ao_trocar", [])


# ---------------------------------------------------------------- F.R.I.D.A.Y.

def test_padrao_e_o_jarvis():
    assert personalidade.atual() == "jarvis" and personalidade.instrucao() == ""


def test_troca_para_friday_e_volta():
    trocas = []
    personalidade.ao_trocar.append(trocas.append)
    assert "F.R.I.D.A.Y. online" in personalidade.trocar_assistente("friday")
    assert personalidade.atual() == "friday" and trocas == ["friday"]
    assert "F.R.I.D.A.Y." in personalidade.instrucao() and "chefe" in personalidade.instrucao()
    assert personalidade.dados()["voz"] == "pt-BR-FranciscaNeural"
    assert "Já estou" in personalidade.trocar_assistente("Friday")
    assert "J.A.R.V.I.S. de volta" in personalidade.trocar_assistente("jarvis")
    assert trocas == ["friday", "jarvis"]


def test_a_ia_recebe_a_personalidade(ia):
    personalidade.trocar_assistente("friday")
    assert "F.R.I.D.A.Y." in cerebro.Cerebro()._sistema_agora()


# ---------------------------------------------------------------- entrevista

def test_perguntas_misturam_tecnicas_e_comportamentais():
    perguntas = treinos.escolher_perguntas("front-end júnior", sorteio=random.Random(1))
    temas = [t for t, _ in perguntas]
    assert len(perguntas) == 5 and temas[0] == "comportamental" and temas[-1] == "comportamental"
    assert all(t in treinos.PERGUNTAS for t in temas)
    focadas = treinos.escolher_perguntas("vaga de React", sorteio=random.Random(2))
    assert {t for t, _ in focadas[1:-1]} == {"react"}


def test_entrevista_completa_com_historico():
    texto = treinos.iniciar_entrevista("front-end júnior")
    assert "Primeira pergunta:" in texto and treinos.ativo() == "entrevista"
    assert "MODO ENTREVISTA" in treinos.instrucao()
    for nota, tema in [(8, "comportamental"), (5, "css"), (7, "javascript"), (4, "react"), (9, "comportamental")]:
        retorno = treinos.registrar_nota_entrevista(nota, tema)
    assert "última pergunta" in retorno
    resumo = treinos.encerrar_treino()
    assert "Média 6.6 em 5 respostas" in resumo and "css, react" in resumo
    assert treinos.ativo() is None and treinos.instrucao() == ""
    treinos.iniciar_entrevista()
    for _ in range(5):
        treinos.registrar_nota_entrevista(9, "html")
    assert "melhorou" in treinos.encerrar_treino()
    assert "2 entrevista(s)" in treinos.evolucao_entrevistas()


def test_nota_fora_da_entrevista():
    assert "Nenhuma entrevista" in treinos.registrar_nota_entrevista(7)


# ---------------------------------------------------------------- inglês

def test_ingles_troca_idioma_e_volta():
    idiomas = []
    treinos.ao_mudar_idioma.append(idiomas.append)
    assert treinos.iniciar_ingles("básico").startswith("Let's practice English")
    assert "ENGLISH PRACTICE MODE" in treinos.instrucao() and "basic" in treinos.instrucao()
    assert "Voltei para o português" in treinos.encerrar_treino()
    assert idiomas == ["en", "pt"]


def test_encerrar_sem_treino():
    assert treinos.encerrar_treino() == "Nenhum treino em andamento."
