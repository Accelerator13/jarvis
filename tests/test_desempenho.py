"""IA mais leve: só as ferramentas que importam, texto do sistema fixo e contexto no pedido."""

import json

import pytest

import cerebro
import ferramentas
from ferramentas import selecao
from tests.conftest import Mensagem


@pytest.mark.parametrize("pedido, precisa", [
    ("desliga o computador em 10 minutos", "desligar_pc"),
    ("quanto eu gastei esse mês", "financas_do_mes"),
    ("monta um PC gamer até 5 mil", "montar_pc"),
    ("me mostra os gestos", "guia_de_gestos"),
    ("quem eu preciso cobrar", "clientes_para_cobrar"),
    ("apaga a luz do quarto", "controlar_casa"),
    ("procura vagas de front-end", "buscar_vagas"),
    ("tenho e-mail novo?", "ler_emails"),
    ("o que tem na minha tela?", "ver_tela"),
    ("organiza meus downloads", "organizar_pasta"),
    ("qual o próximo compromisso", "proximo_compromisso"),
    ("simula uma entrevista de React", "iniciar_entrevista"),
    ("modo holograma", "modo_holograma"),
    ("tira um print", "tirar_print"),
    ("resumo da semana", "resumo_da_semana"),
    ("como tá o PC?", "status_pc"),
    ("que horas são", "hora_e_data"),
    ("toca Linkin Park", "tocar_musica"),
])
def test_escolhe_a_ferramenta_certa(pedido, precisa):
    escolhidas = selecao.escolher(pedido)
    assert precisa in escolhidas
    assert len(escolhidas) <= selecao.MAXIMO


def test_manda_bem_menos_texto_para_a_ia():
    todas = len(json.dumps(ferramentas.schemas(), ensure_ascii=False))
    algumas = len(json.dumps(ferramentas.schemas(selecao.escolher("desliga o computador")), ensure_ascii=False))
    assert algumas < todas / 2.5


def test_usadas_ha_pouco_vao_junto():
    assert "financas_do_mes" in selecao.escolher("e no mês passado?", recentes=["financas_do_mes"])


def test_sistema_fixo_e_contexto_no_pedido(ia, troca_ferramenta):
    ia.respostas = [Mensagem("Olá."), Mensagem("Tudo certo.")]
    jarvis = cerebro.Cerebro()
    jarvis.perguntar("oi")
    jarvis.perguntar("tudo bem?")
    primeiro, segundo = ia.pedidos
    # o texto do sistema é idêntico nos dois pedidos (o Ollama reaproveita o cálculo)
    assert primeiro["messages"][0] == segundo["messages"][0]
    assert "Agora é" not in primeiro["messages"][0]["content"]
    assert "Agora é" in segundo["messages"][-1]["content"]  # a hora vai no pedido atual
    assert "Agora é" not in segundo["messages"][1]["content"]  # e não fica no histórico
    assert primeiro["options"]["num_ctx"] == cerebro.CONTEXTO
    assert len(primeiro["tools"]) <= selecao.MAXIMO


def test_se_disser_que_nao_tem_como_tenta_com_todas(ia, troca_ferramenta):
    chamada = type("C", (), {"function": type("F", (), {"name": "ligar_coach_lol", "arguments": {}})})
    troca_ferramenta("ligar_coach_lol", "Coach ligado.")
    ia.respostas = [Mensagem("Essa função não está disponível nas ferramentas."),
                    Mensagem(tool_calls=[chamada]), Mensagem("Coach ligado, senhor.")]
    assert cerebro.Cerebro().perguntar("bota aquele treinador de partida pra rodar") == "Coach ligado, senhor."
    assert len(ia.pedidos[0]["tools"]) < len(ia.pedidos[1]["tools"]) == len(ferramentas.schemas())
