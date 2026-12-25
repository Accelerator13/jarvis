"""Globo holográfico, PC em 3D, status dos projetos e Jarvis proativo."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from ferramentas import globo, pc3d, proativo, projetos_github


# ---------------------------------------------------------------- globo

class Resposta:
    def __init__(self, dados):
        self.dados = dados

    def json(self):
        return self.dados


@pytest.fixture
def emitidos(monkeypatch):
    lista = []
    monkeypatch.setattr("ferramentas.eventos.emitir", lambda tipo, **d: lista.append((tipo, d)))
    return lista


def test_globo_monta_cidades_com_clima_e_hora(monkeypatch, emitidos):
    globo._lugares.clear()
    lugares = {"Uberlândia": (-18.9, -48.3, "BR"), "Tóquio": (35.7, 139.7, "JP")}

    def falso_get(url, params=None, timeout=None):
        if "geocoding" in url:
            nome = params["name"]
            if nome not in lugares or (params.get("countryCode") == "BR" and lugares[nome][2] != "BR"):
                return Resposta({})
            lat, lon, pais = lugares[nome]
            return Resposta({"results": [{"name": nome, "latitude": lat, "longitude": lon, "country_code": pais}]})
        assert params["latitude"] == "-18.9,35.7"  # um pedido só para todas as cidades
        return Resposta([
            {"current": {"temperature_2m": 24.4, "weather_code": 0}, "utc_offset_seconds": -3 * 3600},
            {"current": {"temperature_2m": 3.2, "weather_code": 3}, "utc_offset_seconds": 9 * 3600},
        ])

    monkeypatch.setattr(globo.requests, "get", falso_get)
    monkeypatch.setattr("ferramentas.info.cidade_padrao", lambda: "Uberlândia")
    texto = globo.mostrar_globo("Tóquio")
    tipo, dados = emitidos[-1]
    assert tipo == "globo"
    casa, toquio = dados["cidades"]
    assert casa["casa"] and casa["temp"] == 24 and not toquio["casa"] and toquio["temp"] == 3
    assert texto.startswith("Globo na tela") and "Tóquio" in texto


def test_hora_local_pelo_fuso():
    agora = datetime(2026, 12, 24, 23, 30, tzinfo=timezone.utc)
    assert globo._hora_local(-3 * 3600, agora) == "20:30"
    assert globo._hora_local(9 * 3600, agora) == "08:30"


def test_globo_sem_internet_avisa(monkeypatch, emitidos):
    globo._lugares.clear()

    def sem_rede(*a, **k):
        raise OSError("offline")

    monkeypatch.setattr(globo.requests, "get", sem_rede)
    assert "sem internet" in globo.mostrar_globo()
    assert emitidos[-1] == ("globo", {"cidades": []})


def test_cidades_do_globo_usa_o_env(monkeypatch):
    monkeypatch.setattr("ferramentas.info.cidade_padrao", lambda: "Uberlândia")
    monkeypatch.setenv("JARVIS_GLOBO_CIDADES", "Lisboa, Dubai")
    assert globo.cidades_do_globo() == ["Uberlândia", "Lisboa", "Dubai"]
    assert globo.cidades_do_globo("Paris e Roma") == ["Uberlândia", "Paris", "Roma"]


# ---------------------------------------------------------------- PC em 3D

def test_pc_3d_manda_as_pecas_e_fala_o_estado(monkeypatch, emitidos):
    from hud import telemetria

    monkeypatch.setattr(telemetria, "ler", lambda: {
        "cpu": 37.0, "ram_usada": 9.2, "ram_total": 31.3, "disco": 61.0, "disco_total": 931.0,
        "gpu": {"nome": "RTX 3060", "uso": 88.0, "temp": 84.0, "vram_usada": 9.1, "vram_total": 12.0}})
    monkeypatch.setattr(pc3d, "nome_do_processador", lambda: "AMD Ryzen 5 8500G w/ Radeon 740M Graphics")
    monkeypatch.setenv("JARVIS_PC_COOLER", "DeepCool LP240")
    texto = pc3d.mostrar_pc_3d()
    tipo, dados = emitidos[-1]
    assert tipo == "pc3d"
    assert dados["pecas"]["gpu"] == "RTX 3060" and dados["pecas"]["cooler"] == "DeepCool LP240"
    assert dados["pecas"]["ram"] == "31 GB" and dados["pecas"]["disco"] == "931 GB"
    assert "88%" in texto and "84 graus" in texto and "quente" in texto


def test_telemetria_inclui_o_disco():
    from hud import telemetria

    leitura = telemetria.ler()
    assert 0 <= leitura["disco"] <= 100 and leitura["disco_total"] > 0


# ---------------------------------------------------------------- status dos projetos

def run(sha, nome, status="completed", conclusao="success"):
    return {"head_sha": sha, "name": nome, "status": status, "conclusion": conclusao}


def falso_github(runs):
    def get(caminho, agora=None):
        if caminho.endswith("/releases/latest"):
            return {"tag_name": "v1.11.0"}
        if "/commits" in caminho:
            return [{"sha": "abc", "commit": {"message": "IA na nuvem\n\ndetalhes", "committer": {"date": "2026-12-24T10:00:00Z"}}}]
        if "/actions/runs" in caminho:
            return {"workflow_runs": runs}
        return {"description": "Assistente", "stargazers_count": 2, "language": "Python", "default_branch": "main",
                "html_url": "https://github.com/x/jarvis"}
    return get


def test_projeto_com_um_workflow_falhando_conta_como_falhou(monkeypatch):
    monkeypatch.setattr(projetos_github, "_get", falso_github(
        [run("abc", "Testes"), run("abc", "Instalador", conclusao="failure"), run("velho", "Testes", conclusao="failure")]))
    p = projetos_github.ler_projeto("jarvis")
    assert p["ci"] == "falhou" and p["commit"] == "IA na nuvem" and p["versao"] == "v1.11.0"
    assert p["ci_nome"] == "Instalador, Testes" and p["estrelas"] == 2


def test_projeto_rodando_e_passando(monkeypatch):
    monkeypatch.setattr(projetos_github, "_get", falso_github([run("abc", "Testes", status="in_progress", conclusao=None)]))
    assert projetos_github.ler_projeto("jarvis")["ci"] == "rodando"
    monkeypatch.setattr(projetos_github, "_get", falso_github([run("abc", "Testes")]))
    assert projetos_github.ler_projeto("jarvis")["ci"] == "ok"


def test_fala_dos_projetos():
    lista = [{"nome": "jarvis", "ci": "ok", "estrelas": 2, "data": "2026-12-24T10:00:00Z", "quando": "há 2 h", "commit": "IA na nuvem"},
             {"nome": "coach-lol", "ci": "falhou", "estrelas": 1, "data": "2026-12-20T10:00:00Z", "quando": "há 4 dias", "commit": "x"}]
    texto = projetos_github.falado(lista)
    assert "CI de coach-lol falhou" in texto and "Último commit no jarvis" in texto and "3 estrelas" in texto
    lista[1]["ci"] = "ok"
    assert projetos_github.falado(lista).startswith("Todos os projetos com o CI passando")
    assert "Não consegui" in projetos_github.falado([{"nome": "a", "erro": "sem resposta do GitHub"}])


def test_status_dos_projetos_emite_os_cartoes(monkeypatch, emitidos):
    monkeypatch.setenv("JARVIS_PROJETOS", "jarvis,coach-lol")
    monkeypatch.setattr(projetos_github, "_get", falso_github([run("abc", "Testes")]))
    projetos_github.status_dos_projetos()
    tipo, dados = emitidos[-1]
    assert tipo == "projetos" and [p["nome"] for p in dados["projetos"]] == ["jarvis", "coach-lol"]


def test_ha_quanto():
    agora = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    assert projetos_github.ha_quanto("2026-12-24T11:45:00Z", agora) == "há 15 min"
    assert projetos_github.ha_quanto("2026-12-24T02:00:00Z", agora) == "há 10 h"
    assert projetos_github.ha_quanto("2026-12-21T12:00:00Z", agora) == "há 3 dias"


def test_cache_do_github(monkeypatch):
    projetos_github._cache.clear()
    chamadas = []
    monkeypatch.setattr(projetos_github.requests, "get", lambda url, headers=None, timeout=None: chamadas.append(url)
                        or SimpleNamespace(status_code=200, json=lambda: {"ok": 1}, text=""))
    assert projetos_github._get("/repos/a/b", agora=0) == {"ok": 1}
    projetos_github._get("/repos/a/b", agora=60)
    assert len(chamadas) == 1
    projetos_github._get("/repos/a/b", agora=200)
    assert len(chamadas) == 2


# ---------------------------------------------------------------- Jarvis proativo

BASE = datetime(2026, 12, 24, 20, 0)


def test_avisa_depois_de_3_horas_de_jogo_e_de_novo_a_cada_hora(monkeypatch):
    monkeypatch.delenv("JARVIS_PROATIVO_JOGO_MIN", raising=False)
    p = proativo.Proativo()
    falas = []
    for minuto in range(0, 250, 1):
        falas += p.passo(BASE + timedelta(minutes=minuto), jogo="League of Legends")
    assert len(falas) == 2
    assert "3 horas de League of Legends" in falas[0][0] and "4 horas" in falas[1][0]
    assert falas[0][1] is False


def test_fechar_o_jogo_por_mais_de_10_min_zera_a_sessao():
    p = proativo.Proativo()
    for minuto in range(0, 170):
        p.passo(BASE + timedelta(minutes=minuto), jogo="LoL")
    assert p.passo(BASE + timedelta(minutes=185), jogo="LoL") == []  # voltou depois de 15 min: sessão nova
    assert p.jogo_inicio == BASE + timedelta(minutes=185)


def test_madrugada_avisa_uma_vez_por_noite_so_com_o_pc_em_uso():
    p = proativo.Proativo()
    noite = datetime(2026, 12, 25, 2, 10)
    assert p.passo(noite, ativo=False) == []
    falas = p.passo(noite, ativo=True)
    assert len(falas) == 1 and "02h10" in falas[0][0]
    assert p.passo(noite + timedelta(minutes=20), ativo=True) == []
    assert p.passo(datetime(2026, 12, 25, 23, 0), ativo=True) == []  # fora do horário


def test_ci_avisa_quando_quebra_e_quando_volta():
    p = proativo.Proativo()
    ok = [{"nome": "coach-lol", "ci": "ok", "data": "1", "commit": "a"}]
    assert p.passo(BASE, projetos=ok) == []  # primeira olhada só aprende
    quebrou = [{"nome": "coach-lol", "ci": "falhou", "data": "2", "commit": "Overlay novo"}]
    falas = p.passo(BASE, projetos=quebrou)
    assert len(falas) == 1 and "Overlay novo" in falas[0][0]
    assert p.passo(BASE, projetos=quebrou) == []  # mesmo commit: não repete
    assert p.passo(BASE, projetos=[{"nome": "coach-lol", "ci": "rodando", "data": "3"}]) == []
    voltou = p.passo(BASE, projetos=[{"nome": "coach-lol", "ci": "ok", "data": "3", "commit": "fix"}])
    assert "voltou a passar" in voltou[0][0]


def test_agenda_avisa_10_minutos_antes_mesmo_no_modo_foco():
    p = proativo.Proativo()
    evento = {"id": "e1", "titulo": "Entrevista na FCamara", "inicio": BASE + timedelta(minutes=10)}
    assert p.passo(BASE - timedelta(minutes=5), eventos=[evento], foco=True) == []
    falas = p.passo(BASE, eventos=[evento], foco=True)
    assert falas == [("Senhor, em 10 minutos: Entrevista na FCamara.", True)]
    assert p.passo(BASE + timedelta(minutes=2), eventos=[evento]) == []


def test_modo_foco_cala_os_avisos_sociais():
    p = proativo.Proativo()
    assert p.passo(datetime(2026, 12, 25, 3, 0), ativo=True, foco=True) == []


def test_ferramenta_liga_e_desliga(monkeypatch):
    monkeypatch.delenv("JARVIS_PROATIVO", raising=False)
    proativo._estado["ligado"] = None
    assert proativo.ligado()
    assert "fico quieto" in proativo.jarvis_proativo(False) and not proativo.ligado()
    assert proativo.jarvis_proativo("true").startswith("Pode deixar") and proativo.ligado()
    proativo._estado["ligado"] = None
    monkeypatch.setenv("JARVIS_PROATIVO", "0")
    assert not proativo.ligado()


@pytest.mark.parametrize("frase, esperado", [
    ("mostra o globo", ("mostrar_globo", {})), ("Jarvis, mostra a Terra", ("mostrar_globo", {})),
    ("mostra o PC em 3D", ("mostrar_pc_3d", {})), ("raio-x do PC", ("mostrar_pc_3d", {})),
    ("status dos projetos", ("status_dos_projetos", {})), ("como estão meus projetos?", ("status_dos_projetos", {})),
    ("para de puxar assunto", ("jarvis_proativo", {"ligar": False})),
    ("pode puxar assunto", ("jarvis_proativo", {"ligar": True})),
])
def test_atalhos_do_pacote(frase, esperado):
    import cerebro

    assert cerebro.atalho_direto(frase) == esperado
