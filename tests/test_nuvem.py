import json
from types import SimpleNamespace

import pytest

from ferramentas import nuvem


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    for v in ("JARVIS_GEMINI_CHAVE", "JARVIS_GROQ_CHAVE", "JARVIS_IA", "JARVIS_NUVEM_ORDEM"):
        monkeypatch.delenv(v, raising=False)
    nuvem._estado.update(modo=None, pausados={}, jogando=(0.0, False), ultimo="local", descarregou=False)
    monkeypatch.setattr(nuvem, "descarregar_local", lambda: True)
    yield


def jogo(monkeypatch, aberto):
    monkeypatch.setattr(nuvem, "jogando", lambda agora=None: aberto)


def resposta(status=200, dados=None, headers=None):
    return SimpleNamespace(status_code=status, json=lambda: dados or {}, text=json.dumps(dados or {}),
                           headers=headers or {})


def test_sem_chave_nunca_usa_a_nuvem(monkeypatch):
    jogo(monkeypatch, True)
    monkeypatch.setenv("JARVIS_IA", "nuvem")
    assert nuvem.configurados() == []
    assert nuvem.usar_nuvem() is False
    with pytest.raises(nuvem.SemNuvem):
        nuvem.chat([{"role": "user", "content": "oi"}])


def test_modo_auto_so_usa_a_nuvem_jogando(monkeypatch):
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "x")
    jogo(monkeypatch, False)
    assert nuvem.usar_nuvem() is False
    jogo(monkeypatch, True)
    assert nuvem.usar_nuvem() is True
    monkeypatch.setenv("JARVIS_IA", "local")
    assert nuvem.usar_nuvem() is False
    monkeypatch.setenv("JARVIS_IA", "nuvem")
    jogo(monkeypatch, False)
    assert nuvem.usar_nuvem() is True


def test_ordem_dos_servicos(monkeypatch):
    monkeypatch.setenv("JARVIS_GEMINI_CHAVE", "g")
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "q")
    assert nuvem.configurados() == ["gemini", "groq"]
    monkeypatch.setenv("JARVIS_NUVEM_ORDEM", "groq,gemini")
    assert nuvem.configurados() == ["groq", "gemini"]


def test_converte_chamadas_e_resultados_para_o_formato_openai():
    chamada = SimpleNamespace(function=SimpleNamespace(name="abrir_programa", arguments={"nome": "spotify"}))
    mensagens = [
        {"role": "system", "content": "sistema"},
        {"role": "user", "content": "abre o spotify"},
        SimpleNamespace(role="assistant", content="", tool_calls=[chamada]),
        {"role": "tool", "content": "Abri o Spotify.", "tool_name": "abrir_programa"},
        {"role": "assistant", "content": "Pronto."},
        {"role": "tool", "content": "solto", "tool_name": "clima"},  # chamada saiu do histórico
    ]
    saida = nuvem.para_openai(mensagens)
    assert saida[2]["tool_calls"][0]["id"] == "call_1"
    assert json.loads(saida[2]["tool_calls"][0]["function"]["arguments"]) == {"nome": "spotify"}
    assert saida[3] == {"role": "tool", "tool_call_id": "call_1", "content": "Abri o Spotify."}
    assert saida[5]["role"] == "user" and "clima" in saida[5]["content"]


def test_chamada_sem_resultado_ganha_um_resultado_vazio():
    chamada = {"function": {"name": "x", "arguments": {}}}
    saida = nuvem.para_openai([{"role": "assistant", "content": "", "tool_calls": [chamada]},
                               {"role": "user", "content": "e aí?"}])
    assert [m["role"] for m in saida] == ["assistant", "tool", "user"]


def test_le_a_resposta_com_ferramenta(monkeypatch):
    monkeypatch.setenv("JARVIS_GEMINI_CHAVE", "g")
    enviados = []

    def post(url, chave, corpo):
        enviados.append((url, chave, corpo))
        return resposta(dados={"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "a", "type": "function", "function": {"name": "tocar_musica", "arguments": '{"busca": "AC/DC"}'}}]}}]})

    monkeypatch.setattr(nuvem, "_post", post)
    r = nuvem.chat([{"role": "user", "content": "toca AC/DC"}], tools=[{"type": "function"}])
    assert r.provedor == "gemini"
    assert r.message.tool_calls[0].function.name == "tocar_musica"
    assert r.message.tool_calls[0].function.arguments == {"busca": "AC/DC"}
    assert "generativelanguage" in enviados[0][0] and enviados[0][1] == "g"
    assert enviados[0][2]["tools"] == [{"type": "function"}]


def test_limite_do_gemini_passa_para_a_groq_e_pausa(monkeypatch):
    monkeypatch.setenv("JARVIS_GEMINI_CHAVE", "g")
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "q")
    tentativas = []

    def post(url, chave, corpo):
        tentativas.append(chave)
        if chave == "g":
            return resposta(429, headers={"retry-after": "120"})
        return resposta(dados={"choices": [{"message": {"content": "Oi, senhor."}}]})

    monkeypatch.setattr(nuvem, "_post", post)
    r = nuvem.chat([{"role": "user", "content": "oi"}], agora=1000)
    assert r.provedor == "groq" and r.message.content == "Oi, senhor." and r.message.tool_calls is None
    assert nuvem._estado["pausados"]["gemini"] == 1120
    nuvem.chat([{"role": "user", "content": "oi"}], agora=1050)
    assert tentativas == ["g", "q", "q"]  # em pausa: nem tenta o Gemini


def test_tudo_falhando_avisa_para_usar_a_local(monkeypatch):
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "q")

    def post(url, chave, corpo):
        raise OSError("sem internet")

    monkeypatch.setattr(nuvem, "_post", post)
    with pytest.raises(nuvem.SemNuvem, match="groq"):
        nuvem.chat([{"role": "user", "content": "oi"}])


def test_cerebro_usa_a_nuvem_e_cai_para_a_local(monkeypatch):
    import cerebro

    chamadas = []
    monkeypatch.setattr(cerebro.ollama, "chat", lambda **k: chamadas.append("local") or SimpleNamespace(
        message=SimpleNamespace(content="local", tool_calls=None)))
    monkeypatch.setattr(nuvem, "usar_nuvem", lambda: True)
    monkeypatch.setattr(nuvem, "chat", lambda m, t: SimpleNamespace(
        message=SimpleNamespace(content="da nuvem", tool_calls=None), provedor="gemini"))
    jarvis = cerebro.Cerebro()
    assert jarvis._chat([], []).message.content == "da nuvem" and jarvis.onde == "gemini"

    def falha(m, t):
        raise nuvem.SemNuvem("limite")

    monkeypatch.setattr(nuvem, "chat", falha)
    assert jarvis._chat([], []).message.content == "local" and jarvis.onde == "local"
    assert chamadas == ["local"]


def test_vigia_libera_a_placa_de_video_uma_vez(monkeypatch):
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "q")
    descargas, avisos = [], []
    monkeypatch.setattr(nuvem, "descarregar_local", lambda: descargas.append(1) or True)
    jogo(monkeypatch, True)
    assert nuvem.verificar(avisos.append) and nuvem.verificar(avisos.append)
    assert descargas == [1] and len(avisos) == 1
    jogo(monkeypatch, False)
    assert nuvem.verificar(avisos.append) is False
    jogo(monkeypatch, True)
    nuvem.verificar(avisos.append)
    assert descargas == [1, 1]  # abriu o jogo de novo: libera de novo


def test_ferramenta_troca_o_modo(monkeypatch):
    assert "JARVIS_GEMINI_CHAVE" in nuvem.modo_da_ia("nuvem")  # sem chave: explica como pôr
    monkeypatch.setenv("JARVIS_GEMINI_CHAVE", "g")
    jogo(monkeypatch, False)
    assert "modo nuvem" in nuvem.modo_da_ia("nuvem") and nuvem.usar_nuvem()
    assert "modo local" in nuvem.modo_da_ia("local") and not nuvem.usar_nuvem()
    assert "nenhum jogo" in nuvem.modo_da_ia("auto")


@pytest.mark.parametrize("frase, args", [
    ("modo nuvem", {"modo": "nuvem"}), ("usa a ia da nuvem", {"modo": "nuvem"}),
    ("volta pro modo local", {"modo": "local"}), ("modo automático", {"modo": "auto"}),
    ("qual IA você está usando", {}),
])
def test_atalhos_do_modo_da_ia(frase, args):
    import cerebro

    assert cerebro.atalho_direto(frase) == ("modo_da_ia", args)


def test_assinatura_do_gemini_volta_so_para_o_gemini(monkeypatch):
    monkeypatch.setenv("JARVIS_GEMINI_CHAVE", "g")
    monkeypatch.setenv("JARVIS_GROQ_CHAVE", "q")
    assinatura = {"google": {"thought_signature": "abc"}}
    monkeypatch.setattr(nuvem, "_post", lambda url, chave, corpo: resposta(dados={"choices": [{"message": {
        "tool_calls": [{"id": "1", "function": {"name": "clima", "arguments": "{}"}, "extra_content": assinatura}]}}]}))
    r = nuvem.chat([{"role": "user", "content": "clima"}])
    historico = [{"role": "user", "content": "clima"}, r.message, {"role": "tool", "content": "Sol", "tool_name": "clima"}]
    assert nuvem.para_openai(historico, extras=True)[1]["tool_calls"][0]["extra_content"] == assinatura
    assert "extra_content" not in nuvem.para_openai(historico)[1]["tool_calls"][0]  # a Groq não aceita
