"""LoL por voz (cliente do jogo) e olho nos erros."""

import pytest
from PIL import Image, ImageDraw

from ferramentas import lol_cliente, olho_erros

CAMPEOES = [{"id": -1, "name": "Nenhum", "alias": "None"}, {"id": 103, "name": "Ahri", "alias": "Ahri"},
            {"id": 157, "name": "Yasuo", "alias": "Yasuo"}, {"id": 21, "name": "Miss Fortune", "alias": "MissFortune"},
            {"id": 62, "name": "Wukong", "alias": "MonkeyKing"}, {"id": 145, "name": "Kai'Sa", "alias": "Kaisa"}]


def test_credenciais_da_linha_de_comando_e_do_lockfile():
    assert lol_cliente.credenciais_da_linha(["x.exe", "--app-port=51234", "--remoting-auth-token=abc"]) == (51234, "abc")
    assert lol_cliente.credenciais_da_linha(["x.exe"]) is None
    assert lol_cliente.credenciais_do_lockfile("LeagueClient:999:51234:abc:https") == (51234, "abc")


def test_acha_campeao_por_nome_apelido_e_erro_de_audicao(monkeypatch):
    lol_cliente.carregar_campeoes(CAMPEOES)
    assert lol_cliente.achar_campeao("ahri") == (103, "Ahri")
    assert lol_cliente.achar_campeao("MF") == (21, "Miss Fortune")
    assert lol_cliente.achar_campeao("wukong") == (62, "Wukong")
    assert lol_cliente.achar_campeao("kaisa") == (145, "Kai'Sa")
    assert lol_cliente.achar_campeao("yasuu") == (157, "Yasuo")  # o Whisper errou uma letra
    assert lol_cliente.achar_campeao("banana") is None


def sessao(em_andamento_pick=True):
    return {"localPlayerCellId": 2, "actions": [
        [{"id": 1, "actorCellId": 2, "type": "ban", "completed": True, "isInProgress": False}],
        [{"id": 7, "actorCellId": 1, "type": "pick", "completed": False, "isInProgress": True},
         {"id": 8, "actorCellId": 2, "type": "pick", "completed": False, "isInProgress": em_andamento_pick}]]}


@pytest.fixture
def cliente(monkeypatch):
    lol_cliente.carregar_campeoes(CAMPEOES)
    chamadas = []
    estado = {"sessao": sessao()}

    def lcu(metodo, caminho, corpo=None):
        chamadas.append((metodo, caminho, corpo))
        if caminho == "/lol-champ-select/v1/session":
            if estado["sessao"] is None:
                raise RuntimeError("404: not in champ select")
            return estado["sessao"]
        return None

    monkeypatch.setattr(lol_cliente, "lcu", lcu)
    return chamadas, estado


def test_escolhe_e_trava_na_minha_vez(cliente):
    chamadas, _ = cliente
    assert lol_cliente.escolher_campeao("Ahri") == "Ahri travado. Boa partida, senhor."
    assert ("PATCH", "/lol-champ-select/v1/session/actions/8", {"championId": 103}) in chamadas
    assert chamadas[-1][0:2] == ("POST", "/lol-champ-select/v1/session/actions/8/complete")


def test_fora_da_vez_so_marca(cliente):
    chamadas, estado = cliente
    estado["sessao"] = sessao(em_andamento_pick=False)
    assert "marcado" in lol_cliente.escolher_campeao("Yasuo")
    assert not any(c[1].endswith("/complete") for c in chamadas)


def test_ban_ja_feito_e_fora_da_selecao(cliente):
    _, estado = cliente
    assert "Não tem mais nada para banir" in lol_cliente.banir_campeao("Yasuo")
    estado["sessao"] = None
    assert "seleção de campeões" in lol_cliente.escolher_campeao("Ahri")


def test_sem_cliente_aberto(monkeypatch):
    def sem(*a, **k):
        raise lol_cliente.SemCliente("O cliente do League of Legends não está aberto.")

    monkeypatch.setattr(lol_cliente, "lcu", sem)
    assert "não está aberto" in lol_cliente.aceitar_partida()
    assert "não está aberto" in lol_cliente.procurar_partida()


def test_aceitar_partida(monkeypatch):
    chamadas = []
    monkeypatch.setattr(lol_cliente, "lcu", lambda m, c, corpo=None: chamadas.append((m, c)))
    assert lol_cliente.aceitar_partida() == "Partida aceita, senhor."
    assert chamadas == [("POST", "/lol-matchmaking/v1/ready-check/accept")]


@pytest.mark.parametrize("frase, esperado", [
    ("aceita a partida", ("aceitar_partida", {})),
    ("aceita as partidas sozinho", ("aceitar_sozinho", {"ligar": True})),
    ("para de aceitar sozinho", ("aceitar_sozinho", {"ligar": False})),
    ("procura partida", ("procurar_partida", {})),
    ("Jarvis, escolhe a Ahri", ("escolher_campeao", {"campeao": "ahri"})),
    ("trava o Lee Sin", ("escolher_campeao", {"campeao": "lee sin"})),
    ("bane o Yasuo", ("banir_campeao", {"campeao": "yasuo"})),
    ("fica de olho nos erros", ("olho_nos_erros", {"ligar": True})),
    ("para de olhar os erros", ("olho_nos_erros", {"ligar": False})),
])
def test_atalhos(frase, esperado):
    import cerebro

    assert cerebro.atalho_direto(frase) == esperado


@pytest.mark.parametrize("frase", ["escolhe uma música", "trava o PC", "escolhe outra playlist"])
def test_frases_que_nao_sao_campeao(frase):
    import cerebro

    assert (cerebro.atalho_direto(frase) or ("",))[0] != "escolher_campeao"


# ---------------------------------------------------------------- olho nos erros

def tela(vermelho=False, texto="ok"):
    imagem = Image.new("RGB", (1280, 720), (30, 30, 30))
    desenho = ImageDraw.Draw(imagem)
    desenho.text((20, 20), texto, fill=(220, 220, 220))
    if vermelho:
        desenho.rectangle((20, 400, 900, 430), fill=(240, 70, 70))
    return imagem


@pytest.fixture(autouse=False)
def olho_limpo():
    olho_erros._estado.update(ultimo_hash=None, ultimo_aviso=-1000.0, ultimo_erro="")


def test_avisa_erro_no_vscode(olho_limpo):
    perguntas = []
    aviso = olho_erros.passo("app.js - jarvis - Visual Studio Code", lambda: tela(True),
                             lambda png: perguntas.append(png) or "SIM: variável 'usuario' não definida.", agora=0)
    assert aviso.startswith("Senhor, apareceu um erro no código: variável 'usuario' não definida")
    assert len(perguntas) == 1


def test_nao_olha_fora_do_codigo_nem_jogando_nem_sem_vermelho(olho_limpo):
    nunca = lambda png: pytest.fail("não devia chamar o modelo")  # noqa: E731
    assert olho_erros.passo("YouTube - Brave", lambda: tela(True), nunca, agora=0) is None
    assert olho_erros.passo("Visual Studio Code", lambda: tela(True), nunca, jogando=True, agora=0) is None
    assert olho_erros.passo("Visual Studio Code", lambda: tela(False), nunca, agora=0) is None


def test_tela_igual_e_espera_entre_avisos(olho_limpo):
    resposta = lambda png: "SIM: teste falhou"  # noqa: E731
    assert olho_erros.passo("Windows PowerShell", lambda: tela(True, "a"), resposta, agora=0).startswith(
        "Senhor, apareceu um erro no terminal")
    assert olho_erros.passo("Windows PowerShell", lambda: tela(True, "b"), resposta, agora=60) is None  # 3 min
    olho_erros._estado["ultimo_aviso"] = -1000
    assert olho_erros.passo("Windows PowerShell", lambda: tela(True, "b"), resposta, agora=300) is None  # mesmo erro


def test_modelo_diz_que_nao_tem_erro(olho_limpo):
    assert olho_erros.passo("Visual Studio Code", lambda: tela(True), lambda png: "NAO", agora=0) is None


def test_ler_resposta():
    assert olho_erros.ler_resposta("SIM: falta fechar parêntese.") == "falta fechar parêntese"
    assert olho_erros.ler_resposta("Sim - import quebrado") == "import quebrado"
    assert olho_erros.ler_resposta("NÃO") is None
    assert olho_erros.ler_resposta("") is None
