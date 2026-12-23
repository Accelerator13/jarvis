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
    ("Desligar o computador.", {"acao": "desligar", "minutos": 0}),
    ("desliga o PC", {"acao": "desligar", "minutos": 0}),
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
    assert chamadas == [("desligar_pc", {"acao": "desligar", "minutos": 0})]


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


# ---------------------------------------------------------------- respostas tortas da IA

def _chamada(nome, argumentos):
    return type("C", (), {"function": type("F", (), {"name": nome, "arguments": argumentos})})


@pytest.mark.parametrize("bruto, limpo", [
    ("Okay, the user wants X. Let me think. </think> Claro, senhor.", "Claro, senhor."),
    ("<think>hmm</think>\nPronto.", "Pronto."),
    ("Resposta normal.", "Resposta normal."),
])
def test_tira_o_pensamento_vazado(bruto, limpo):
    assert cerebro.sem_pensamento(bruto) == limpo


def test_resposta_sem_o_pensamento(ia):
    ia.respostas = [Mensagem("Okay, the user said hi. I should greet. </think> Olá, senhor!")]
    assert cerebro.Cerebro().perguntar("oi tudo bem") == "Olá, senhor!"


def test_nao_digita_o_proprio_pedido(ia, troca_ferramenta):
    """'Abrir o navegador' virou digitar_texto('Abrir o navegador'): agora é recusado."""
    digitar = troca_ferramenta("digitar_texto")
    ia.respostas = [Mensagem(tool_calls=[_chamada("digitar_texto", {"texto": "Abrir o navegador"})]),
                    Mensagem("Não consegui abrir.")]
    cerebro.Cerebro().perguntar("hmm o navegador sabe")
    assert digitar == []


def test_digita_quando_pede_para_escrever(ia, troca_ferramenta):
    digitar = troca_ferramenta("digitar_texto", "Colei o texto.")
    ia.respostas = [Mensagem(tool_calls=[_chamada("digitar_texto", {"texto": "Chego às 8"})]),
                    Mensagem("Pronto.")]
    cerebro.Cerebro().perguntar("escreve que eu chego às 8")
    assert digitar == [("digitar_texto", {"texto": "Chego às 8"})]


def test_nao_repete_a_mesma_acao_no_mesmo_pedido(ia, troca_ferramenta):
    foco = troca_ferramenta("modo_foco", "Modo foco por 50 minutos.")
    chamada = _chamada("modo_foco", {"minutos": 50})
    ia.respostas = [Mensagem(tool_calls=[chamada]), Mensagem(tool_calls=[chamada])]
    resposta = cerebro.Cerebro().perguntar("ativa o modo foco")
    assert foco == [("modo_foco", {"minutos": 50})]
    assert resposta == "Modo foco por 50 minutos."


def test_abrir_o_navegador_vai_direto(monkeypatch):
    from ferramentas import programas

    monkeypatch.setattr(programas, "_obter_indice", lambda recarregar=False: {"brave": ("Brave", "b.lnk")})
    assert programas.encontrar_certeiro("navegador") == ("Brave", "b.lnk")
    assert cerebro.alvo_de_abrir("Abrir o navegador.") == "navegador"


@pytest.mark.parametrize("frase, esperado", [
    ("Gestos.", True), ("Modo Gestos.", True), ("Jarvis, liga os gestos", True),
    ("ativa o controle por gestos", True), ("modo de gestos", True), ("desliga os gestos", False),
    ("sai do modo gestos", False), ("me mostra os gestos", None), ("quais gestos existem", None),
    ("quando eu fizer rock abre o spotify gesto", None), ("que horas são", None),
])
def test_entende_modo_gestos(frase, esperado):
    assert cerebro.pedido_de_gestos(frase) is esperado


def test_modo_gestos_sem_chamar_a_ia(ia, troca_ferramenta):
    chamadas = troca_ferramenta("controle_por_gestos", "Gestos ligados.")
    assert cerebro.Cerebro().perguntar("Modo Gestos.") == "Gestos ligados."
    assert chamadas == [("controle_por_gestos", {"ligar": True})] and ia.pedidos == []


@pytest.mark.parametrize("frase, acao, esperado", [
    ("Desliga.", "desligar_pc", True), ("Jarvis, pode desligar", "desligar_pc", True),
    ("desliga o pc", "desligar_pc", True), ("reinicia", "desligar_pc", True),
    ("certo", None, True), ("fechou", None, True), ("aham", None, True),
    ("não", "desligar_pc", False), ("para com isso", None, False), ("espera", None, False),
    ("desliga a luz da sala e toca música", "desligar_pc", None),
    ("que horas são", "desligar_pc", None), ("desliga", "organizar_pasta", None),
    ("pode ir para a próxima música", None, None), ("pode tocar música", "desligar_pc", None),
    ("sim, pode desligar o computador agora", "desligar_pc", True), ("manda ver", None, True),
])
def test_confirmacao_mais_tolerante(frase, acao, esperado):
    assert cerebro.resposta_de_confirmacao(frase, acao) is esperado


def test_repetir_o_pedido_confirma_o_desligamento(ia, troca_ferramenta):
    desligar = troca_ferramenta("desligar_pc", "Desligando em 1 minuto.")
    jarvis = cerebro.Cerebro()
    assert jarvis.perguntar("desliga o computador").endswith("Confirma?")
    assert jarvis.perguntar("Desliga!").startswith("Feito.")
    assert desligar == [("desligar_pc", {"acao": "desligar", "minutos": 0})]


@pytest.mark.parametrize("frase, esperado", [
    ("Minha cidade é Uberlândia.", "Uberlândia"), ("eu moro em Uberlândia, MG", "Uberlândia  MG"),
    ("Jarvis, eu moro em São Paulo", "São Paulo"), ("qual a minha cidade?", None), ("moro", None),
])
def test_entende_a_cidade(frase, esperado):
    resultado = cerebro.pedido_de_cidade(frase)
    assert (resultado and " ".join(resultado.split())) == (esperado and " ".join(esperado.split()))


def test_definir_cidade_grava_no_env(tmp_path, monkeypatch):
    from ferramentas import info

    monkeypatch.setattr(info, "ARQ_ENV", tmp_path / ".env")
    (tmp_path / ".env").write_text("JARVIS_USUARIO=senhor\nJARVIS_CIDADE=São Paulo\n", encoding="utf-8")
    monkeypatch.setattr(info, "clima", lambda cidade=None: f"{cidade}: 25°C.")
    monkeypatch.delenv("JARVIS_CIDADE", raising=False)
    texto = info.definir_cidade("Uberlândia")
    assert "Uberlândia" in texto
    conteudo = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "JARVIS_CIDADE=Uberlândia" in conteudo and "São Paulo" not in conteudo and "JARVIS_USUARIO=senhor" in conteudo
    assert info.cidade_padrao() == "Uberlândia"
    monkeypatch.delenv("JARVIS_CIDADE", raising=False)


@pytest.mark.parametrize("frase", ["Jarvis, acabei de chegar em casa", "tô chegando em casa"])
def test_mais_jeitos_de_chegar(frase):
    assert cerebro.pedido_de_chegada(frase) is True


# ---------------------------------------------------------------- erros reais do registro (18/12)

@pytest.mark.parametrize("ouvido, esperado", [
    ("Desativar o modo justo.", "Desativar o modo gestos."),
    ("Cancelar os justos.", "Cancelar os gestos."),
    ("Modo ou gestos.", "modo gestos."),
    ("A brick auto-strike.", "abre o counter-strike."),
    ("Retornar ao Jair.", "Retornar o jarvis."),
    ("Isso é justo", "Isso é justo"),
])
def test_corrige_o_que_o_whisper_ouviu_errado(ouvido, esperado):
    assert cerebro.corrigir_transcricao(ouvido) == esperado


@pytest.mark.parametrize("nome, frase, bloqueia", [
    ("trocar_assistente", "Abilirsa S2.", True),
    ("trocar_assistente", "chama a Friday", False),
    ("encerrar_treino", "Seguimos que depois pôs muito.", True),
    ("encerrar_treino", "encerra o treino", False),
    ("modo_foco", "Abrir, low.", True),
    ("modo_foco", "modo foco por 20 minutos", False),
    ("reconhecer_so_minha_voz", "Desativar o modo gestos.", True),
    ("abrir_programa", "qualquer coisa", False),  # sem guarda
])
def test_bloqueia_ferramenta_no_chute(nome, frase, bloqueia):
    assert cerebro.ferramenta_fora_de_contexto(nome, frase) is bloqueia


def test_frase_sem_sentido_nao_troca_para_a_friday(ia, troca_ferramenta):
    trocar = troca_ferramenta("trocar_assistente", "F.R.I.D.A.Y. online.")
    ia.respostas = [Mensagem(tool_calls=[_chamada("trocar_assistente", {"nome": "friday"})]),
                    Mensagem("Não entendi, pode repetir?")]
    assert cerebro.Cerebro().perguntar("Abilirsa S2.") == "Não entendi, pode repetir?"
    assert trocar == []


@pytest.mark.parametrize("frase, esperado", [
    ("Retornar ao Jair.", "jarvis"), ("volta o Jarvis", "jarvis"), ("Jarvis, troca para a Friday", "friday"),
    ("chama a Friday", "friday"), ("Jarvis, que horas são", None), ("Jarvis", None),
])
def test_entende_troca_de_assistente(frase, esperado):
    assert cerebro.pedido_de_persona(cerebro.corrigir_transcricao(frase)) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("Abre a agenda.", "hoje"), ("minha agenda de amanhã", "amanha"), ("agenda da semana", "semana"),
    ("marca dentista na agenda sexta", None),
])
def test_entende_agenda(frase, esperado):
    assert cerebro.pedido_de_agenda(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("Modo ou gestos.", True), ("Desativar o modo justo.", False), ("Cancelar os justos.", False),
])
def test_gestos_com_erro_de_transcricao(frase, esperado):
    assert cerebro.pedido_de_gestos(cerebro.corrigir_transcricao(frase)) is esperado


def test_abre_o_counter_strike_e_o_lol():
    assert cerebro.alvo_de_abrir(cerebro.corrigir_transcricao("A brick auto-strike.")) == "counter strike"
    assert cerebro.alvo_de_abrir("Abrir, low.") == "low"
    from ferramentas import programas

    assert programas.APELIDOS["low"] == "league of legends"
    assert programas.APELIDOS["counter strike"] == "counter strike 2"


def test_desligar_agora_espera_so_alguns_segundos(monkeypatch):
    from ferramentas import sistema

    monkeypatch.delenv("JARVIS_DESLIGAR_SEGUNDOS", raising=False)
    assert sistema.segundos_de_espera(0) == 10
    assert sistema.segundos_de_espera(None) == 10
    assert sistema.segundos_de_espera(10) == 600
    monkeypatch.setenv("JARVIS_DESLIGAR_SEGUNDOS", "0")
    assert sistema.segundos_de_espera(0) == 0
    assert "agora" in sistema._prever_energia("desligar", 0)[1]
    monkeypatch.setenv("JARVIS_DESLIGAR_SEGUNDOS", "5")
    assert "em 5 segundos" in sistema._prever_energia("reiniciar", 0)[1]
