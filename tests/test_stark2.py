"""Mais Tony Stark: scanner, rosto, humor, música de entrada, house party, WhatsApp e defesas."""

import json

import numpy as np
import pytest

import cerebro
from ferramentas import eventos, rosto, scanner, stark


@pytest.fixture
def estado(tmp_path, monkeypatch):
    monkeypatch.setattr(stark, "ARQ_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(stark, "ARQ_CONTATOS", tmp_path / "contatos.json")
    return tmp_path


@pytest.mark.parametrize("resposta, texto, busca", [
    ("É um SSD Kingston NV2 de 1 TB.\nBUSCA: ssd kingston 1tb", "É um SSD Kingston NV2 de 1 TB.", "ssd kingston 1tb"),
    ("Uma caneca de café.\nBUSCA: nada", "Uma caneca de café.", None),
    ("Um mouse gamer.\n**BUSCA:** mouse gamer", "Um mouse gamer.", "mouse gamer"),
    ("Só a descrição.", "Só a descrição.", None),
])
def test_scanner_separa_a_busca(resposta, texto, busca):
    assert scanner.separar_busca(resposta) == (texto, busca)


def test_scanner_procura_no_catalogo(monkeypatch):
    from ferramentas import camera, orcamentos, visao

    emitidos = []
    monkeypatch.setattr(eventos, "ao_evento", [lambda tipo, **d: emitidos.append((tipo, d.get("fase")))])
    monkeypatch.setattr(camera, "foto_da_camera", lambda: np.zeros((48, 64, 3), dtype=np.uint8))
    monkeypatch.setattr(scanner, "_jpeg", lambda quadro: b"jpeg")
    monkeypatch.setattr(visao, "_perguntar_ao_modelo", lambda img, p, **k: "Um SSD Kingston NV2.\nBUSCA: ssd kingston")
    monkeypatch.setattr(orcamentos, "buscar_produto", lambda termo: "SSD Kingston NV2 1TB: R$ 429,90, 3 em estoque.")
    texto = scanner.escanear_objeto()
    assert "Um SSD Kingston NV2." in texto and "R$ 429,90" in texto
    assert emitidos == [("scan", "inicio"), ("scan", "fim")]


def test_scanner_sem_camera(monkeypatch):
    from ferramentas import camera

    monkeypatch.setattr(camera, "foto_da_camera", lambda: None)
    assert "webcam" in scanner.escanear_objeto()


def test_rosto_dono_ou_visitante(tmp_path, monkeypatch):
    monkeypatch.setattr(rosto, "ARQ_ROSTO", tmp_path / "rosto_dono.npy")
    monkeypatch.setitem(rosto._cache, "dono_mtime", None)
    assert rosto.quem_e("quadro") is None  # sem rosto cadastrado
    dono = np.ones(128, dtype=np.float32) / np.sqrt(128)
    np.save(rosto.ARQ_ROSTO, dono)
    monkeypatch.setattr(rosto, "impressao", lambda q: {"eu": dono, "outro": -dono, "vazio": None}[q])
    assert rosto.quem_e("eu") == "dono"
    assert rosto.quem_e("outro") == "visitante"
    assert rosto.quem_e("vazio") is None


def test_aprender_rosto(tmp_path, monkeypatch):
    from ferramentas import camera

    monkeypatch.setattr(rosto, "ARQ_ROSTO", tmp_path / "rosto_dono.npy")
    monkeypatch.setattr(rosto.time, "sleep", lambda s: None)
    monkeypatch.setattr(camera, "foto_da_camera", lambda: "quadro")
    monkeypatch.setattr(rosto, "impressao", lambda q: np.ones(128, dtype=np.float32))
    assert "aprendi o seu rosto" in rosto.aprender_meu_rosto()
    assert rosto.ARQ_ROSTO.exists()
    precisa, texto = rosto._prever_esquecer()
    assert precisa and "rosto_dono.npy" in texto


def test_humor(estado):
    assert stark.nivel_humor() == 1
    assert "Sarcasmo no máximo" in stark.ajustar_humor(3)
    assert "sarcasmo no máximo" in stark.instrucao_humor(hora=15)
    assert "dormindo" in stark.instrucao_humor(hora=3)
    stark.ajustar_humor(0)
    assert stark.instrucao_humor(hora=3) == ""


def test_musica_de_entrada_no_estou_em_casa(estado, monkeypatch, troca_ferramenta):
    from ferramentas import protocolos

    stark.definir_musica_de_entrada("Back in Black AC/DC")
    assert stark.musica_de_entrada() == "Back in Black AC/DC"
    musica = troca_ferramenta("tocar_musica", "Tocando.")
    troca_ferramenta("controlar_casa", "ok")
    troca_ferramenta("ajustar_volume", "ok")
    monkeypatch.setattr(protocolos, "_status_da_chegada", lambda: ["Bem-vindo."])
    texto = protocolos.cheguei_em_casa()
    assert "Back in Black" in texto
    tocadas = [a for n, a in musica if n == "tocar_musica"]
    assert tocadas == [{"busca": "Back in Black AC/DC", "tipo": "musica"}]  # só a música de entrada


def test_batida_das_luzes():
    batida = stark.Batida(intervalo_min=0.5)
    picos = [0.1] * 20 + [0.6] + [0.1] * 3 + [0.7] + [0.1] * 12 + [0.7]  # o 2º pico vem rápido demais
    agora, batidas = 0.0, 0
    for pico in picos:
        agora += 0.05
        batidas += batida.atualizar(pico, agora)
    assert batidas == 2


@pytest.mark.parametrize("telefone, esperado", [
    ("(34) 99999-1234", "5534999991234"), ("34 3333-1234", "553433331234"),
    ("+55 34 99999-1234", "5534999991234"), ("123", None),
])
def test_numero_limpo(telefone, esperado):
    assert stark.numero_limpo(telefone) == esperado


def test_whatsapp_pede_confirmacao_e_contato(estado):
    precisa, texto = stark._prever_whatsapp("mãe", "chego às 8")
    assert not precisa and "salva o contato" in texto
    assert "salvo" in stark.salvar_contato("Mãe", "34 99999-1234")
    assert json.loads((estado / "contatos.json").read_text(encoding="utf-8")) == {"Mãe": "5534999991234"}
    precisa, texto = stark._prever_whatsapp("mae", "chego às 8")
    assert precisa and "Mãe" in texto and "chego às 8" in texto


def test_whatsapp_so_depois_do_sim(ia, troca_ferramenta, estado):
    from tests.conftest import Mensagem

    stark.salvar_contato("mãe", "34 99999-1234")
    envio = troca_ferramenta("mandar_whatsapp", "Mensagem enviada.")
    chamada = type("C", (), {"function": type("F", (), {"name": "mandar_whatsapp",
                                                         "arguments": {"contato": "mãe", "mensagem": "chego às 8"}})})
    ia.respostas = [Mensagem(tool_calls=[chamada])]
    jarvis = cerebro.Cerebro()
    assert jarvis.perguntar("manda pra minha mãe que eu chego às 8").endswith("Confirma?")
    assert envio == []
    assert jarvis.perguntar("pode mandar").startswith("Feito.")
    assert envio == [("mandar_whatsapp", {"contato": "mãe", "mensagem": "chego às 8"})]


def test_defesas_com_rede_nova(estado, monkeypatch):
    monkeypatch.setattr(stark, "_powershell", lambda comando, tempo=25: "9")
    stark._salvar_estado(aparelhos_rede=5)
    item = stark._rede()
    assert item["estado"] == "atencao" and "9 aparelhos" in item["detalhe"]


def test_inicializacao_aponta_programa_novo(estado, monkeypatch):
    saidas = iter(["Discord\nSteam", "Discord\nSteam\nProgramaEstranho"])
    monkeypatch.setattr(stark, "_powershell", lambda comando, tempo=25: next(saidas))
    assert stark._inicializacao()["estado"] == "ok"
    item = stark._inicializacao()
    assert item["estado"] == "atencao" and "ProgramaEstranho" in item["detalhe"]


@pytest.mark.parametrize("frase, esperado", [
    ("Jarvis, escaneia isso", ("escanear_objeto", {})),
    ("o que é isso que eu estou segurando", ("escanear_objeto", {})),
    ("aprende o meu rosto", ("aprender_meu_rosto", {})),
    ("house party protocol", ("festa_de_luzes", {"ligar": True})),
    ("ativa o house party", ("festa_de_luzes", {"ligar": True})),
    ("para a house party", ("festa_de_luzes", {"ligar": False})),
    ("status de segurança", ("status_de_seguranca", {})),
    ("meu PC está seguro?", ("status_de_seguranca", {})),
])
def test_atalhos_novos(frase, esperado):
    assert cerebro.atalho_direto(frase) == esperado


# ---------------------------------------------------------------- correções do teste real (19/12, 00:28-00:43)

def test_musica_abre_no_app_do_youtube_music():
    from ferramentas import musica

    indice = {"youtube music": ("YouTube Music", r"C:\\Users\\x\\Start Menu\\Chrome Apps\\YouTube Music.lnk")}
    atalho = lambda caminho: (r"C:\\Program Files\\Google\\Chrome\\Application\\chrome_proxy.exe",  # noqa: E731
                              "--profile-directory=Default --app-id=cinhimbnkkaeohfgghhklpknlkffjgod")
    comando = musica.app_youtube_music(indice, atalho)
    assert comando[0].endswith("chrome_proxy.exe") and "--app-id=cinhimbnkkaeohfgghhklpknlkffjgod" in comando
    assert musica.app_youtube_music({}, atalho) is None  # sem o app: navegador
    sem_app = lambda caminho: (r"C:\\Programs\\YouTube Music\\YouTube Music.exe", "")  # noqa: E731
    assert musica.app_youtube_music(indice, sem_app) is None


@pytest.mark.parametrize("frase, esperado", [
    ("Minha música de entrada é Back in Black", "Back in Black"),
    ("música de entrada: Back in Black, AC/DC", None),
    ("minha música de entrada vai ser Thunderstruck", "Thunderstruck"),
    ("quando eu chegar em casa toca Back in Black", "Back in Black"),
    ("Minha música", None),
])
def test_entende_musica_de_entrada(frase, esperado):
    assert cerebro.pedido_de_musica_de_entrada(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("Modo holograma.", ("modo_holograma", {"ligar": True})),
    ("Holograma.", ("modo_holograma", {"ligar": True})),
    ("desliga o holograma", ("modo_holograma", {"ligar": False})),
    ("volta pro reator normal", ("modo_holograma", {"ligar": False})),
])
def test_holograma_direto(frase, esperado):
    assert cerebro.atalho_direto(frase) == esperado


@pytest.mark.parametrize("ouvido", ["Satologram.", "Sato holograma", "solta holograma"])
def test_corrige_solta_o_holograma(ouvido):
    assert cerebro.atalho_direto(cerebro.corrigir_transcricao(ouvido)) == ("holograma_com_a_mao", {"ligar": False})


def test_ia_que_diz_que_fez_sem_fazer_e_cobrada(ia, troca_ferramenta):
    from tests.conftest import Mensagem

    humor = troca_ferramenta("ajustar_humor", "Humor no nível 2.")
    chamada = type("C", (), {"function": type("F", (), {"name": "ajustar_humor", "arguments": {"nivel": 2}})})
    ia.respostas = [Mensagem("Pronto, senhor. Ajustei o humor para o nível 2."),
                    Mensagem(tool_calls=[chamada]), Mensagem("Humor no nível 2, senhor.")]
    assert cerebro.Cerebro().perguntar("deixa o humor mais irônico") == "Humor no nível 2, senhor."
    assert humor == [("ajustar_humor", {"nivel": 2})]


@pytest.mark.parametrize("estado, esperado", [(397568, (True, True)), (393472, (False, True)), (397584, (True, False))])
def test_estado_do_antivirus(estado, esperado):
    assert stark.estado_do_antivirus(estado) == esperado


# ---------------------------------------------------------------- registro de 19/12

def test_corrige_controla_o_holograma():
    assert cerebro.atalho_direto(cerebro.corrigir_transcricao("Controlo, logra.")) == (
        "holograma_com_a_mao", {"ligar": True})


@pytest.mark.parametrize("manchete, fora", [
    ("Homem de 30 anos morre em acidente de moto na BR-304", True),
    ("Homem é encontrado morto a tiros na zona rural", True),
    ("Mega-Sena acumula e prêmio vai a R$ 50 milhões", True),
    ("ANTT autoriza empresa a deixar de operar nove linhas de ônibus", False),
    ("Nova placa de vídeo é anunciada", False),
])
def test_bom_dia_sem_noticia_policial(manchete, fora, monkeypatch):
    from ferramentas import briefing

    monkeypatch.delenv("JARVIS_NOTICIAS_POLICIAIS", raising=False)
    assert briefing._irrelevante(manchete) is fora


def test_visao_tenta_de_novo_se_vier_vazio(monkeypatch):
    import sys
    import types

    from ferramentas import visao

    respostas = iter(["", "<think>hmm</think>Um editor de código com um erro na linha 3."])
    falso = types.SimpleNamespace(chat=lambda **k: types.SimpleNamespace(
        message=types.SimpleNamespace(content=next(respostas))))
    monkeypatch.setitem(sys.modules, "ollama", falso)
    assert visao._perguntar_ao_modelo(b"png", "o que tem?") == "Um editor de código com um erro na linha 3."


def test_chegada_com_musica_de_entrada_nao_fala_da_playlist(estado, monkeypatch, troca_ferramenta):
    from ferramentas import protocolos

    stark.definir_musica_de_entrada("Back in Black")
    for nome in ("tocar_musica", "controlar_casa", "ajustar_volume"):
        troca_ferramenta(nome, "ok")
    monkeypatch.setattr(protocolos, "_status_da_chegada", lambda: ["Bem-vindo."])
    texto = protocolos.cheguei_em_casa()
    assert "playlist" not in texto and "Back in Black" in texto
