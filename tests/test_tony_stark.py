"""Pacote Tony Stark: diagnóstico, relatório, modo combate, fala interrompível e atalhos."""

import importlib.util  # noqa: F401  (usado na fixture fala)
import types

import pytest

import cerebro
from ferramentas import diagnostico, eventos, lol, relatorio


@pytest.fixture
def emitidos(monkeypatch):
    lista = []
    monkeypatch.setattr(eventos, "ao_evento", [lambda tipo, **dados: lista.append((tipo, dados))])
    return lista


def test_diagnostico_anima_e_resume(monkeypatch, emitidos):
    monkeypatch.setattr(diagnostico, "VERIFICACOES", [
        lambda: diagnostico._item("Processador", "ok", "12% de uso", 12),
        lambda: diagnostico._item("Disco", "atencao", "8 GB livres (6%)", 94),
        lambda: 1 / 0,  # uma verificação quebrada não derruba o diagnóstico
    ])
    texto = diagnostico.diagnostico_completo()
    fases = [d["fase"] for t, d in emitidos if t == "diagnostico"]
    assert fases == ["inicio", "item", "item", "item", "fim"]
    assert "Disco: 8 GB livres" in texto and "3 sistemas" in texto


def test_diagnostico_tudo_ok():
    itens = [diagnostico._item("Processador", "ok", "10%")]
    assert diagnostico.resumo(itens) == "Diagnóstico completo: todos os sistemas nominais, senhor."


def test_relatorio_mostra_cartoes_e_fala_curto(monkeypatch, emitidos):
    cartoes = [
        {"titulo": "Clima", "linhas": ["Uberlândia: 27°C, parcialmente nublado. Chance de chuva 40%."]},
        {"titulo": "Vagas salvas", "linhas": ["Dev Front-end Jr (85%)", "Estágio React (70%)"]},
        {"titulo": "Tecnologia", "linhas": ["Nova placa de vídeo é anunciada"]},
    ]
    monkeypatch.setattr(relatorio, "montar_cartoes", lambda: cartoes)
    texto = relatorio.relatorio_stark()
    assert texto.startswith("Relatório, senhor.") and "2 vagas salvas" in texto
    assert ("relatorio", {"cartoes": cartoes}) in emitidos


def test_dados_do_modo_combate(monkeypatch):
    partida = {
        "activePlayer": {"riotId": "Eu#BR1", "currentGold": 1234.7, "level": 9},
        "allPlayers": [
            {"riotId": "Eu#BR1", "championName": "Ahri", "team": "ORDER", "isDead": False,
             "scores": {"kills": 4, "deaths": 1, "assists": 6, "creepScore": 120}},
            {"riotId": "Outro#BR1", "team": "CHAOS", "scores": {"kills": 2}},
        ],
        "gameData": {"gameTime": 600},
        "events": {"Events": [{"EventName": "DragonKill", "EventTime": 400}]},
    }
    monkeypatch.setattr(lol, "_dados", lambda: partida)
    d = lol.dados_combate()
    assert d["em_jogo"] and d["ouro"] == 1234 and d["kda"] == [4, 1, 6]
    assert d["cs_min"] == 12.0 and d["placar"] == [4, 2] and d["dragao"] == 700
    monkeypatch.setattr(lol, "_dados", lambda: None)
    assert lol.dados_combate() == {"em_jogo": False}


def test_modo_combate_precisa_do_hud(monkeypatch):
    monkeypatch.setattr(lol, "ao_combate", [])
    assert "HUD" in lol.modo_combate(True)
    chamadas = []
    monkeypatch.setattr(lol, "ao_combate", [chamadas.append])
    assert "Modo combate ativado" in lol.modo_combate("true")
    assert "desativado" in lol.modo_combate(False)
    assert chamadas == [True, False]


@pytest.mark.parametrize("frase, esperado", [
    ("Jarvis, faz um diagnóstico completo", ("diagnostico_completo", {})),
    ("diagnóstico", ("diagnostico_completo", {})),
    ("Jarvis, relatório", ("relatorio_stark", {})),
    ("me dá um briefing", ("relatorio_stark", {})),
    ("modo combate", ("modo_combate", {"ligar": True})),
    ("desliga o modo combate", ("modo_combate", {"ligar": False})),
    ("liga o modo vigilância", ("modo_vigilancia", {"ligar": True})),
    ("vigia o PC", ("modo_vigilancia", {"ligar": True})),
    ("desliga a vigilância", ("modo_vigilancia", {"ligar": False})),
    ("controla o holograma com a mão", ("holograma_com_a_mao", {"ligar": True})),
    ("solta o holograma", ("holograma_com_a_mao", {"ligar": False})),
    ("que horas são", None),
    ("o diagnóstico do médico saiu", None),
])
def test_atalhos_de_filme(frase, esperado):
    assert cerebro.atalho_direto(frase) == esperado


@pytest.fixture
def fala(monkeypatch):
    import importlib
    import sys

    if importlib.util.find_spec("scipy") is None:  # o efeito de voz usa SciPy (não precisa nos testes)
        monkeypatch.setitem(sys.modules, "voz.efeito", types.ModuleType("voz.efeito"))
    return importlib.import_module("voz.fala")


def test_divide_a_fala_em_partes(fala):
    partes = fala.dividir_em_partes("Relatório, senhor. Clima: 27 graus e parcialmente nublado em Uberlândia. "
                                    "Você tem duas vagas salvas. Os detalhes estão na tela.")
    assert partes[0] == "Relatório, senhor."
    assert len(partes) >= 2 and " ".join(partes).endswith("na tela.")
    assert fala.dividir_em_partes("Feito.") == ["Feito."]


def test_fala_pode_ser_interrompida(monkeypatch, fala):
    modulo = fala
    tocados = []
    f = modulo.Fala()
    monkeypatch.setattr(f, "_audio_da_parte", lambda parte, n: parte)

    def tocar(audio):
        tocados.append(audio)
        f.parar()  # interrompe logo na primeira parte

    monkeypatch.setattr(f, "_tocar", tocar)
    f.falar("Primeira frase. Segunda frase bem mais comprida para virar outra parte da fala do Jarvis.")
    assert tocados == ["Primeira frase."] and not f.falando
