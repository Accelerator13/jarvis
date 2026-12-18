"""Vigia do PC (avisos por voz) e atualização automática."""

import pytest

from ferramentas import atualizacao, vigia_pc


@pytest.fixture(autouse=True)
def regras_novas(monkeypatch):
    monkeypatch.setattr(vigia_pc, "_regras", {"gpu": vigia_pc.Regra(0), "ram": vigia_pc.Regra(30),
                                              "cpu": vigia_pc.Regra(60), "disco": vigia_pc.Regra(0)})
    monkeypatch.setattr(vigia_pc, "_programa_mais_pesado", lambda: "chrome")


def leitura(temp=60, cpu=10, ram=8):
    return {"cpu": cpu, "ram_usada": ram, "ram_total": 16, "gpu": {"temp": temp}}


def test_tudo_normal_nao_avisa():
    assert vigia_pc.verificar(leitura(), disco_livre_gb=200, agora=0) == []


def test_gpu_quente_avisa_uma_vez_so():
    assert "85 graus" in vigia_pc.verificar(leitura(temp=85), agora=0)[0]
    assert vigia_pc.verificar(leitura(temp=86), agora=10) == []      # continua quente: não repete
    assert vigia_pc.verificar(leitura(temp=70), agora=20) == []      # esfriou: rearma
    assert vigia_pc.verificar(leitura(temp=85), agora=100) == []     # esquentou de novo, mas faz pouco tempo
    assert vigia_pc.verificar(leitura(temp=85), agora=700) != []     # depois de 10 minutos, avisa de novo


def test_limite_da_gpu_pelo_env(monkeypatch):
    monkeypatch.setenv("JARVIS_LIMITE_GPU", "90")
    assert vigia_pc.verificar(leitura(temp=85), agora=0) == []


def test_memoria_so_avisa_depois_de_30_segundos():
    assert vigia_pc.verificar(leitura(ram=15.5), agora=0) == []
    avisos = vigia_pc.verificar(leitura(ram=15.5), agora=31)
    assert "memória está 97% cheia" in avisos[0]


def test_processador_no_limite_diz_o_programa():
    vigia_pc.verificar(leitura(cpu=100), agora=0)
    avisos = vigia_pc.verificar(leitura(cpu=100), agora=61)
    assert "chrome" in avisos[0]


def test_disco_cheio():
    assert "só 4 GB livres" in vigia_pc.verificar(leitura(), disco_livre_gb=4, agora=0)[0]


def test_sem_placa_nvidia_nao_quebra():
    assert vigia_pc.verificar({"cpu": 5, "ram_usada": 4, "ram_total": 16, "gpu": None}, agora=0) == []


# ---------------------------------------------------------------- atualização

@pytest.mark.parametrize("remota, local, esperado", [
    ("1.0.10", "1.0.9", True), ("v1.1.0", "1.0.3", True), ("1.0.3", "1.0.3", False),
    ("1.0.2", "1.0.3", False), ("lixo", "1.0.0", False),
])
def test_compara_versoes(remota, local, esperado):
    assert atualizacao.mais_nova(remota, local) is esperado


@pytest.fixture
def instalado(tmp_path, monkeypatch):
    monkeypatch.setattr(atualizacao, "ARQ_VERSAO", tmp_path / "versao.txt")
    monkeypatch.setattr(atualizacao, "ARQ_ESTADO", tmp_path / "estado.json")
    atualizacao.ARQ_VERSAO.write_text("1.0.3")
    monkeypatch.setattr(atualizacao, "ultima_publicada", lambda: {
        "versao": "1.1.0", "url": atualizacao.ORIGEM_PERMITIDA + "v1.1.0/Jarvis-Setup-1.1.0.exe",
        "tamanho_mb": 3.1})
    return tmp_path


def test_avisa_atualizacao_uma_vez_por_dia(instalado):
    assert atualizacao.checar_no_inicio()["versao"] == "1.1.0"
    assert atualizacao.checar_no_inicio() is None  # já checou hoje


def test_copia_de_desenvolvimento_nao_se_atualiza(instalado):
    atualizacao.ARQ_VERSAO.write_text("")
    assert atualizacao.checar_no_inicio() is None
    precisa, texto = atualizacao._prever()
    assert not precisa and "git" in texto


def test_atualizar_pede_confirmacao(instalado):
    import ferramentas

    assert ferramentas.e_perigosa("atualizar_jarvis")
    precisa, texto = ferramentas.prever("atualizar_jarvis", {})
    assert precisa and "1.1.0" in texto and "1.0.3" in texto


def test_ja_atualizado_nao_pergunta(instalado):
    atualizacao.ARQ_VERSAO.write_text("1.1.0")
    precisa, texto = atualizacao._prever()
    assert not precisa and "mais recente" in texto


def test_so_aceita_instalador_do_repositorio_oficial(monkeypatch):
    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return {"tag_name": "v9.9.9", "assets": [
                {"name": "Jarvis-Setup.exe", "browser_download_url": "https://site-estranho.com/x.exe", "size": 1}]}

    monkeypatch.setattr(atualizacao.requests, "get", lambda *a, **k: Resposta())
    assert atualizacao.ultima_publicada() is None
