"""Modo oficina, chegada automática pelo rosto e modo inglês."""

from datetime import datetime

import pytest

import cerebro
from ferramentas import camera, eventos, idioma, oficina, orcamentos, rosto, scanner, selecao, treinos, visao


@pytest.fixture
def emitidos(monkeypatch):
    lista = []
    monkeypatch.setattr(eventos, "ao_evento", [lambda tipo, **d: lista.append((tipo, d))])
    return lista


# ---------------------------------------------------------------- modo oficina

def test_pergunta_da_oficina_inclui_pc_e_duvida():
    texto = oficina.montar_pergunta("essa memória serve no meu PC?", "Ryzen 5 8500G, RTX 3060")
    assert "Ryzen 5 8500G" in texto and "compatível" in texto
    assert "essa memória serve no meu PC?" in texto and "BUSCA:" in texto
    assert "PC do usuário" not in oficina.montar_pergunta("", "")


def test_meu_pc_respeita_o_env(monkeypatch):
    monkeypatch.setenv("JARVIS_MEU_PC", "Ryzen 5 8500G, RTX 3060, 32 GB")
    assert oficina.meu_pc() == "Ryzen 5 8500G, RTX 3060, 32 GB"


def test_modo_oficina_explica_e_busca_no_catalogo(monkeypatch, emitidos):
    monkeypatch.setenv("JARVIS_MEU_PC", "Ryzen 5 8500G")
    monkeypatch.setattr(camera, "foto_da_camera", lambda: object())
    monkeypatch.setattr(scanner, "_jpeg", lambda quadro, largura=640: b"jpg")
    pedidos = []

    def modelo(imagem, pergunta, contexto=None):
        pedidos.append((pergunta, contexto))
        return "É um pente de memória DDR5 de 16 GB. Serve no seu Ryzen 5 8500G.\nBUSCA: memoria ddr5 16gb"

    monkeypatch.setattr(visao, "_perguntar_ao_modelo", modelo)
    monkeypatch.setattr(orcamentos, "buscar_produto", lambda busca: "Memória DDR5 16GB: R$ 399,00, 4 em estoque.")
    texto = oficina.modo_oficina("serve no meu PC?")
    assert texto.startswith("É um pente de memória DDR5") and "R$ 399,00" in texto and "BUSCA" not in texto
    assert "serve no meu PC?" in pedidos[0][0] and "Ryzen 5 8500G" in pedidos[0][0]
    assert pedidos[0][1] == oficina.CONTEXTO_OFICINA
    assert emitidos[0][0] == "scan" and emitidos[0][1]["titulo"] == "Modo oficina"
    assert emitidos[-1][1]["fase"] == "fim" and emitidos[-1][1]["titulo"] == "Análise da peça"


def test_modo_oficina_sem_webcam(monkeypatch):
    monkeypatch.setattr(camera, "foto_da_camera", lambda: None)
    assert "webcam" in oficina.modo_oficina()


def test_modo_oficina_sem_resposta_da_ia(monkeypatch, emitidos):
    monkeypatch.setattr(camera, "foto_da_camera", lambda: object())
    monkeypatch.setattr(scanner, "_jpeg", lambda quadro, largura=640: b"jpg")
    monkeypatch.setattr(visao, "_perguntar_ao_modelo", lambda *a, **k: "BUSCA: nada")
    assert "Não consegui identificar" in oficina.modo_oficina()


def test_contexto_da_tela_continua_o_padrao(monkeypatch):
    import types

    enviados = []
    falso = types.SimpleNamespace(chat=lambda **k: (enviados.append(k), types.SimpleNamespace(
        message=types.SimpleNamespace(content="Um terminal.")))[1])
    monkeypatch.setitem(__import__("sys").modules, "ollama", falso)
    assert visao._perguntar_ao_modelo(b"png", "o que tem?") == "Um terminal."
    assert enviados[0]["messages"][0]["content"].startswith("Isto é um print da tela")
    visao._perguntar_ao_modelo(b"png", "que peça é essa?", contexto=oficina.CONTEXTO_OFICINA)
    assert enviados[1]["messages"][0]["content"].startswith("Isto é uma foto da webcam")


# ---------------------------------------------------------------- chegada automática

NOITE = datetime(2026, 12, 21, 19, 30)


@pytest.mark.parametrize("minutos, quem, agora, ligada, ultimo, esperado", [
    (300, "dono", NOITE, True, None, True),
    (300, "dono", NOITE, False, None, False),                       # desligada
    (300, "visitante", NOITE, True, None, False),                   # não é você
    (300, None, NOITE, True, None, False),                          # rosto não cadastrado
    (30, "dono", NOITE, True, None, False),                         # só saiu um pouco
    (300, "dono", NOITE, True, "2026-12-21", False),                # já rodou hoje
    (300, "dono", NOITE, True, "2026-12-20", True),                 # ontem não conta
    (300, "dono", datetime(2026, 12, 21, 10, 0), True, None, False),  # de manhã, fora do horário
])
def test_quando_roda_a_chegada(minutos, quem, agora, ligada, ultimo, esperado):
    assert camera.deve_rodar_chegada(minutos, quem, agora, ligada, ultimo) is esperado


def test_janela_que_passa_da_meia_noite():
    madrugada = datetime(2026, 12, 22, 0, 40)
    assert camera.deve_rodar_chegada(300, "dono", madrugada, True, None, janela="22:00-02:00")
    assert not camera.deve_rodar_chegada(300, "dono", madrugada, True, None, janela="17:00-23:30")
    assert camera._janela("errado") == (17 * 60, 23 * 60 + 30)


@pytest.fixture
def estado_temporario(monkeypatch, tmp_path):
    monkeypatch.setattr(camera, "ARQ_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(camera, "iniciar", lambda: None)
    camera._cache["valor"] = None
    yield tmp_path
    camera._cache["valor"] = None


def test_chegada_automatica_pede_o_rosto_antes(monkeypatch, estado_temporario):
    monkeypatch.setattr(rosto, "_dono", lambda: None)
    assert "aprende o meu rosto" in camera.chegada_automatica(True)
    assert not camera.configuracao()["chegada_auto"]


def test_chegada_automatica_liga_e_desliga(monkeypatch, estado_temporario):
    monkeypatch.setattr(rosto, "_dono", lambda: [0.1])
    monkeypatch.setenv("JARVIS_CHEGADA_HORARIO", "18:00-23:00")
    texto = camera.chegada_automatica(True)
    assert "entre 18:00 e 23:00" in texto
    cfg = camera.configuracao()
    assert cfg["chegada_auto"] and cfg["presenca"]
    camera.chegada_automatica(False)
    assert not camera.configuracao()["chegada_auto"]


def test_chegada_automatica_roda_o_protocolo_uma_vez(monkeypatch, estado_temporario):
    from ferramentas import protocolos

    rodou = []
    monkeypatch.setattr(protocolos, "cheguei_em_casa", lambda: rodou.append(1) or "Boa noite, senhor.")
    falas = []
    monkeypatch.setattr(camera, "ao_chegar", [falas.append])

    class ThreadNaHora:
        def __init__(self, target, **_):
            self.alvo = target

        def start(self):
            self.alvo()

    monkeypatch.setattr(camera.threading, "Thread", ThreadNaHora)
    cfg = {"chegada_auto": True}
    assert camera._chegada_automatica(300, "dono", cfg, NOITE) is True
    assert falas == ["Boa noite, senhor."] and rodou == [1]
    assert camera._chegada_automatica(300, "dono", cfg, NOITE) is False  # segunda vez no mesmo dia: não
    assert rodou == [1]


# ---------------------------------------------------------------- modo inglês

@pytest.fixture
def idiomas(monkeypatch):
    lista = []
    monkeypatch.setattr(treinos, "ao_mudar_idioma", [lista.append])
    yield lista
    idioma._estado["ingles"] = False


def test_modo_ingles_liga_e_desliga(idiomas):
    assert idioma.modo_ingles(True).startswith("English mode on")
    assert idiomas == ["en"] and "ENGLISH MODE IS ON" in idioma.instrucao()
    assert idioma.modo_ingles("false").startswith("Modo inglês desligado")
    assert idiomas == ["en", "pt"] and idioma.instrucao() == ""


def test_fim_do_treino_nao_tira_o_modo_ingles(idiomas):
    idioma.modo_ingles(True)
    treinos.iniciar_ingles()
    treinos.encerrar_treino()
    assert idiomas[-1] == "en"


def test_contexto_da_ia_leva_o_modo_ingles(idiomas):
    idioma.modo_ingles(True)
    assert "ENGLISH MODE IS ON" in cerebro.Cerebro.__new__(cerebro.Cerebro)._contexto()


def test_selecao_entende_pedido_em_ingles():
    assert "criar_timer" in selecao.escolher("set a timer for ten minutes")
    assert "controlar_casa" in selecao.escolher("turn on the lights")
    assert "modo_oficina" in selecao.escolher("explica essa peça")


@pytest.mark.parametrize("frase, esperado", [
    ("Jarvis, english mode", ("modo_ingles", {"ligar": True})),
    ("Fala em inglês comigo", ("modo_ingles", {"ligar": True})),
    ("Speak English.", ("modo_ingles", {"ligar": True})),
    ("Portuguese mode", ("modo_ingles", {"ligar": False})),
    ("Volta pro português", ("modo_ingles", {"ligar": False})),
    ("Turn off English mode", ("modo_ingles", {"ligar": False})),
    ("Jarvis, modo oficina", ("modo_oficina", {})),
    ("Que peça é essa?", ("modo_oficina", {})),
    ("Liga a chegada automática", ("chegada_automatica", {"ligar": True})),
    ("Desliga a chegada automática", ("chegada_automatica", {"ligar": False})),
])
def test_atalhos_novos(frase, esperado):
    assert cerebro.atalho_direto(frase) == esperado


def test_treinar_ingles_nao_vira_modo_ingles():
    assert cerebro.atalho_direto("vamos treinar inglês") is None


def test_abrir_painel(monkeypatch):
    from ferramentas import painel

    abertos = []
    monkeypatch.setattr(painel.webbrowser, "open", abertos.append)
    monkeypatch.setitem(painel.endereco, "base", "http://127.0.0.1:9999/")
    assert "127.0.0.1:9999/painel/" in painel.abrir_painel()
    assert abertos == ["http://127.0.0.1:9999/painel/"]
    assert cerebro.atalho_direto("Jarvis, abre o painel") == ("abrir_painel", {})
    assert cerebro.atalho_direto("mostra o dashboard") == ("abrir_painel", {})


@pytest.mark.parametrize("frase", ["Abre o painel.", "Jarvis, abre o painel", "mostra o dashboard"])
def test_abre_o_painel_nao_vira_programa(frase):
    assert cerebro.alvo_de_abrir(frase) is None
    assert cerebro.atalho_direto(frase) == ("abrir_painel", {})


def test_painel_de_controle_continua_abrindo_o_do_windows():
    assert cerebro.alvo_de_abrir("abre o painel de controle") == "painel de controle"
    assert cerebro.alvo_de_abrir("abre o spotify") == "spotify"


def test_coach_acha_o_clone_do_github(tmp_path, monkeypatch):
    from ferramentas import coach

    monkeypatch.delenv("JARVIS_COACH_PASTA", raising=False)
    antiga = tmp_path / "Desktop" / "coach-lol" / "coach-lol" / "src"
    antiga.mkdir(parents=True)
    (antiga / "index.js").write_text("//")
    assert coach.pasta_coach(tmp_path) == antiga.parent
    clone = tmp_path / "Desktop" / "accelerator_v3.12" / "coach-lol"
    (clone / "src").mkdir(parents=True)
    (clone / ".git").mkdir()
    (clone / "src" / "index.js").write_text("//")
    assert coach.pasta_coach(tmp_path) == clone  # o clone ganha da pasta antiga
    monkeypatch.setenv("JARVIS_COACH_PASTA", str(antiga.parent))
    assert coach.pasta_coach(tmp_path) == antiga.parent  # o .env ganha de tudo
