"""O cérebro: atalhos que não dependem da IA, confirmação e correção de chamadas em texto."""

import json

import pytest

import cerebro
from tests.conftest import Mensagem


# ---------------------------------------------------------------- "abre o X"

@pytest.mark.parametrize("frase, alvo", [
    ("Jarvis, abre o Valorant", "valorant"),
    ("abre o valorant pra mim", "valorant"),
    ("Abra o LoL", "lol"),
    ("inicia a steam por favor", "steam"),
    ("abre o vs code", "vs code"),
])
def test_entende_pedido_de_abrir(frase, alvo):
    assert cerebro.alvo_de_abrir(frase) == alvo


@pytest.mark.parametrize("frase", [
    "abre o discord e o spotify",  # dois pedidos: fica com a IA
    "abre a vaga 2",               # não é programa
    "abre o orçamento",
    "abre o projeto jarvis",
    "que horas são",
])
def test_deixa_com_a_ia_o_que_nao_e_abrir_um_programa(frase):
    assert cerebro.alvo_de_abrir(frase) is None


def test_abre_programa_sem_chamar_a_ia(ia, troca_ferramenta, monkeypatch):
    from ferramentas import programas

    monkeypatch.setattr(programas, "encontrar_certeiro", lambda alvo: ("VALORANT", "x.lnk"))
    chamadas = troca_ferramenta("abrir_programa", "Abrindo VALORANT.")
    resposta = cerebro.Cerebro().perguntar("Jarvis, abre o Valorant")
    assert resposta == "Abrindo VALORANT."
    assert chamadas == [("abrir_programa", {"nome": "valorant"})]
    assert ia.pedidos == []  # a IA nem foi chamada


# ---------------------------------------------------------------- desligar o PC

@pytest.mark.parametrize("frase, esperado", [
    ("Desligar o computador.", {"acao": "desligar", "minutos": 1}),
    ("desliga o PC", {"acao": "desligar", "minutos": 1}),
    ("reinicia o pc em 10 minutos", {"acao": "reiniciar", "minutos": 10}),
    ("desliga o computador em uma hora", {"acao": "desligar", "minutos": 60}),
    ("desliga o pc em meia hora", {"acao": "desligar", "minutos": 30}),
])
def test_entende_pedido_de_desligar(frase, esperado):
    assert cerebro.pedido_de_energia(frase) == esperado


@pytest.mark.parametrize("frase", [
    "desliga a luz do quarto",            # é da casa, não do PC
    "cancela o desligamento do computador",
    "não desliga o computador",
    "desliga o pc às 23h",                # horário que ele não entende: fica com a IA
    "o computador tá lento",
])
def test_nao_confunde_outras_frases_com_desligar(frase):
    assert cerebro.pedido_de_energia(frase) is None


def test_desligar_so_acontece_depois_do_sim(ia, troca_ferramenta):
    chamadas = troca_ferramenta("desligar_pc", "PC vai desligar em 1 minuto(s).")
    jarvis = cerebro.Cerebro()

    pergunta = jarvis.perguntar("Desligar o computador.")
    assert pergunta.endswith("Confirma?")
    assert chamadas == []  # ainda não desligou

    assert jarvis.perguntar("sim").startswith("Feito.")
    assert chamadas == [("desligar_pc", {"acao": "desligar", "minutos": 1})]


def test_nao_cancela_o_desligamento(ia, troca_ferramenta):
    chamadas = troca_ferramenta("desligar_pc")
    jarvis = cerebro.Cerebro()
    jarvis.perguntar("desliga o pc")
    assert "Cancelado" in jarvis.perguntar("não")
    assert chamadas == []


def test_ia_nao_consegue_confirmar_sozinha(ia, troca_ferramenta):
    """Mesmo se a IA pedir uma ação perigosa, ela só roda depois do 'sim' do usuário."""
    chamadas = troca_ferramenta("desligar_pc")
    chamada = type("C", (), {"function": type("F", (), {"name": "desligar_pc",
                                                         "arguments": {"acao": "desligar"}})})
    ia.respostas = [Mensagem(tool_calls=[chamada])]
    resposta = cerebro.Cerebro().perguntar("faz aquilo lá")
    assert resposta.endswith("Confirma?")
    assert chamadas == []


# ---------------------------------------------------------------- chamada escrita como texto

@pytest.mark.parametrize("texto, esperado", [
    ('{"name": "resumo_do_dia", "arguments": {}}', [("resumo_do_dia", {})]),
    ('<tool_call>\n{"name": "clima", "arguments": {}}\n</tool_call>', [("clima", {})]),
    ('```json\n{"name": "clima", "arguments": "{\\"cidade\\": \\"Uberlândia\\"}"}\n```',
     [("clima", {"cidade": "Uberlândia"})]),
])
def test_reconhece_chamada_escrita_como_texto(texto, esperado):
    assert cerebro.chamadas_no_texto(texto) == esperado


@pytest.mark.parametrize("texto", [
    '{"name": "ferramenta_inventada", "arguments": {}}',
    'O resultado foi {"x": 1}',
    "Vai chover sim, leve guarda-chuva.",
])
def test_nao_trata_texto_normal_como_chamada(texto):
    assert cerebro.chamadas_no_texto(texto) == []


def test_executa_chamada_que_veio_como_texto(ia, troca_ferramenta):
    chamadas = troca_ferramenta("clima", "Uberlândia: 23°C, 84% de chance de chuva.")
    ia.respostas = [Mensagem(json.dumps({"name": "clima", "arguments": {}})),
                    Mensagem("Sim, 84% de chance de chuva hoje.")]
    resposta = cerebro.Cerebro().perguntar("Vai chover hoje?")
    assert resposta == "Sim, 84% de chance de chuva hoje."
    assert chamadas == [("clima", {})]


def test_confirmacao_entende_variacoes():
    assert cerebro.resposta_de_confirmacao("sim") is True
    assert cerebro.resposta_de_confirmacao("pode") is True
    assert cerebro.resposta_de_confirmacao("não") is False
    assert cerebro.resposta_de_confirmacao("que horas são?") is None
