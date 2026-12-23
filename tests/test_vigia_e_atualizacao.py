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


NOTAS_GITHUB = """## Novidades
- **Modo oficina**: mostre uma peça na webcam
- Chegada automática: reconhece seu rosto
- Modo inglês: ouve e responde em inglês
- Atualização avisada: botão no HUD

## Instalar
1. Baixe o instalador
- não é novidade
"""


def test_le_as_novidades_das_notas_do_github():
    itens = atualizacao.novidades_do_texto(NOTAS_GITHUB)
    assert itens[0] == "Modo oficina: mostre uma peça na webcam" and len(itens) == 4
    assert atualizacao.resumo_das_novidades(itens) == (
        "Novidades: Modo oficina; Chegada automática; Modo inglês e mais 1.")
    assert atualizacao.resumo_das_novidades([]) == ""


def test_le_as_novidades_de_uma_versao_do_arquivo():
    from pathlib import Path

    texto = (Path(__file__).resolve().parent.parent / "NOVIDADES.md").read_text(encoding="utf-8")
    assert atualizacao.novidades_do_texto(texto, "1.7.0")[0].startswith("Modo apresentação")
    assert atualizacao.novidades_do_texto(texto)  # sem versão: a mais nova (a do topo)


def test_avisa_de_novo_no_outro_dia(instalado):
    assert atualizacao.checar_versao_nova("2026-12-19")["versao"] == "1.1.0"
    assert atualizacao.checar_versao_nova("2026-12-19") is None   # 'depois': não insiste no mesmo dia
    assert atualizacao.checar_versao_nova("2026-12-20")["versao"] == "1.1.0"


def test_frase_de_aviso_fala_as_novidades():
    frase = atualizacao.frase_de_aviso({"versao": "1.8.0", "novidades": ["Modo oficina: webcam"]}, "senhor")
    assert frase == ("senhor, há uma atualização disponível: versão 1.8.0. Novidades: Modo oficina. "
                     "Quer que eu instale agora?")


def test_conta_o_que_mudou_depois_de_atualizar(instalado, monkeypatch):
    novidades = instalado / "NOVIDADES.md"
    novidades.write_text("## 1.1.0\n- Modo oficina: webcam\n\n## 1.0.3\n- Antiga\n", encoding="utf-8")
    monkeypatch.setattr(atualizacao, "ARQ_NOVIDADES", novidades)
    assert atualizacao.recem_atualizado() is None          # primeira vez: só guarda a versão (1.0.3)
    atualizacao.ARQ_VERSAO.write_text("1.1.0")             # o instalador trocou a versão
    assert atualizacao.recem_atualizado() == ("Atualização concluída: agora estou na versão 1.1.0. "
                                              "Novidades: Modo oficina.")
    assert atualizacao.recem_atualizado() is None          # só uma vez


def test_ultima_publicada_traz_as_novidades(monkeypatch):
    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return {"tag_name": "v1.8.0", "body": NOTAS_GITHUB, "assets": [
                {"name": "Jarvis-Setup-1.8.0.exe", "size": 2**20,
                 "browser_download_url": atualizacao.ORIGEM_PERMITIDA + "v1.8.0/Jarvis-Setup-1.8.0.exe"}]}

    monkeypatch.setattr(atualizacao.requests, "get", lambda *a, **k: Resposta())
    nova = atualizacao.ultima_publicada()
    assert nova["versao"] == "1.8.0" and nova["novidades"][1].startswith("Chegada automática")


def test_vigia_avisa_quem_se_registrou(instalado, monkeypatch):
    avisos = []
    monkeypatch.setattr(atualizacao, "ao_ter_versao_nova", [avisos.append])
    monkeypatch.setitem(atualizacao._vigia, "thread", None)

    class ThreadNaHora:
        def __init__(self, target, **_):
            self.alvo = target

        def start(self):
            try:
                self.alvo()
            except StopIteration:
                pass

    dormidas = iter([None, StopIteration])  # espera inicial, depois para o laço

    def dormir(_):
        valor = next(dormidas)
        if valor is StopIteration:
            raise StopIteration

    monkeypatch.setattr(atualizacao.threading, "Thread", ThreadNaHora)
    monkeypatch.setattr(atualizacao.time, "sleep", dormir)
    atualizacao.iniciar_vigia()
    assert avisos and avisos[0]["versao"] == "1.1.0"


def test_script_do_instalador_espera_o_jarvis_e_grava_log():
    script = atualizacao.script_do_instalador(r"C:\Temp\Jarvis-Setup-1.9.1.exe", 4321, r"C:\Temp\Jarvis-Setup.log")
    assert script.startswith("$p = 4321;") and "Get-Process -Id $p" in script
    assert r"-FilePath 'C:\Temp\Jarvis-Setup-1.9.1.exe'" in script
    assert "'/SILENT','/SUPPRESSMSGBOXES','/NORESTART'" in script and r'/LOG="C:\Temp\Jarvis-Setup.log"' in script
    assert "-FilePath 'C:\\Users\\D''Ávila\\x.exe'" in atualizacao.script_do_instalador("C:\\Users\\D'Ávila\\x.exe", 1)


def test_instalador_roda_fora_da_tarefa_agendada_pelo_wmi():
    import base64

    comando = atualizacao.comando_fora_da_tarefa("Write-Output 'oi'")
    assert "Invoke-CimMethod -ClassName Win32_Process -MethodName Create" in comando
    codificado = comando.split("-EncodedCommand ")[1].split("'")[0]
    assert base64.b64decode(codificado).decode("utf-16-le") == "Write-Output 'oi'"


def test_executar_instalador_usa_o_wmi(monkeypatch):
    import types

    chamadas = []
    monkeypatch.setattr(atualizacao.subprocess, "run",
                        lambda args, **k: chamadas.append(args) or types.SimpleNamespace(stdout="0\n", stderr=""))
    monkeypatch.setattr(atualizacao.subprocess, "Popen", lambda *a, **k: pytest.fail("não devia cair no plano B"))
    assert atualizacao._executar_instalador(r"C:\Temp\setup.exe") is True
    assert "Win32_Process" in chamadas[0][-1]


def test_executar_instalador_cai_no_plano_b(monkeypatch):
    import types

    monkeypatch.setattr(atualizacao.subprocess, "run",
                        lambda args, **k: types.SimpleNamespace(stdout="2\n", stderr="acesso negado"))
    abertos = []
    monkeypatch.setattr(atualizacao.subprocess, "Popen", lambda args, **k: abertos.append(k["creationflags"]))
    assert atualizacao._executar_instalador(r"C:\Temp\setup.exe") is True
    assert abertos[0] & atualizacao.CREATE_BREAKAWAY_FROM_JOB


def test_atualizar_avisa_se_nao_conseguir_rodar_o_instalador(monkeypatch, tmp_path):
    class Resposta:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def raise_for_status(self):
            pass

        def iter_content(self, _):
            return [b"exe"]

    import os as os_real
    import types

    monkeypatch.setattr(atualizacao, "os", types.SimpleNamespace(name="nt", getpid=os_real.getpid,
                                                                  getenv=os_real.getenv, _exit=os_real._exit))
    monkeypatch.setattr(atualizacao.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(atualizacao, "ultima_publicada", lambda: {"versao": "1.9.1", "url": "x", "tamanho_mb": 4})
    monkeypatch.setattr(atualizacao.requests, "get", lambda *a, **k: Resposta())
    monkeypatch.setattr(atualizacao, "_executar_instalador", lambda caminho: False)
    monkeypatch.setattr(atualizacao.threading, "Timer", lambda *a, **k: pytest.fail("não pode fechar o Jarvis"))
    texto = atualizacao.atualizar_jarvis()
    assert "não deixou" in texto and "Jarvis-Setup-1.9.1.exe" in texto
