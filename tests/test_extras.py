"""Modo apresentação, timers holográficos e celular Android."""

import pytest

import cerebro
from ferramentas import android, apresentacao, eventos, timers


@pytest.fixture
def emitidos(monkeypatch):
    lista = []
    monkeypatch.setattr(eventos, "ao_evento", [lambda tipo, **d: lista.append((tipo, d))])
    return lista


def test_apresentacao_narra_e_executa(monkeypatch, emitidos):
    feitos = []
    monkeypatch.setattr(apresentacao, "executar", lambda nome, args: feitos.append((nome, args)))
    falas = []
    monkeypatch.setattr(apresentacao, "ao_apresentar",
                        [lambda passos: [(apresentacao.executar_passo(p), falas.append(p[2])) for p in passos]])
    assert apresentacao.modo_apresentacao() == "Apresentação concluída."
    assert ("chegada", {}) in emitidos
    assert ("modo_holograma", {"ligar": True}) in feitos and ("diagnostico_completo", {}) in feitos
    assert falas[0].startswith("Iniciando o modo apresentação") and "Fim da apresentação" in falas[-1]


def test_apresentacao_no_modo_texto(monkeypatch):
    monkeypatch.setattr(apresentacao, "ao_apresentar", [])
    assert apresentacao.modo_apresentacao().startswith("Roteiro da apresentação")


def test_timer_avisa_no_fim(monkeypatch, emitidos):
    avisos = []
    monkeypatch.setattr(timers, "ao_terminar", [avisos.append])
    texto = timers.criar_timer(0, 1, "pizza")
    assert "pizza" in texto and "1 segundo" in texto
    assert emitidos[-1][0] == "timers" and emitidos[-1][1]["lista"][0]["nome"] == "pizza"
    numero = emitidos[-1][1]["lista"][0]["id"]
    timers._ativos[numero]["timer"].cancel()
    timers._acabou(numero)  # simula o fim sem esperar
    assert avisos == ["Senhor, o timer pizza terminou."]
    assert emitidos[-1][1]["lista"] == []


def test_cancelar_e_listar_timers(monkeypatch, emitidos):
    timers.criar_timer(5, nome="miojo")
    timers.criar_timer(10, nome="pizza")
    assert "miojo: faltam 4min" in timers.listar_timers()
    assert timers.cancelar_timer("pizza") == "Timer cancelado."
    assert timers.cancelar_timer("todos") == "Timer cancelado."
    assert timers.listar_timers() == "Nenhum timer ativo."
    assert "entre 1 segundo" in timers.criar_timer(0)


@pytest.mark.parametrize("frase, esperado", [
    ("timer de 10 minutos pra pizza", {"minutos": 10, "segundos": 0, "nome": "pizza"}),
    ("Jarvis, coloca um timer de cinco minutos", {"minutos": 5, "segundos": 0, "nome": "timer"}),
    ("me avisa em 30 segundos", {"minutos": 0, "segundos": 30, "nome": "timer"}),
    ("cronômetro de 1 hora para o bolo", {"minutos": 60, "segundos": 0, "nome": "bolo"}),
    ("timer", None), ("que horas são", None),
])
def test_entende_timer(frase, esperado):
    assert cerebro.pedido_de_timer(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("modo apresentação", ("modo_apresentacao", {})),
    ("Jarvis, se apresenta", ("modo_apresentacao", {})),
    ("mostra o que você sabe fazer", ("modo_apresentacao", {})),
    ("cancela o timer", ("cancelar_timer", {})),
    ("quanto falta no timer", ("listar_timers", {})),
])
def test_atalhos_extras(frase, esperado):
    assert cerebro.atalho_direto(frase) == esperado


DUMPSYS = """
  NotificationRecord(0x1 pkg=com.whatsapp user=UserHandle{0} id=1 tag=null importance=4 key=0|com.whatsapp|1)
      android.title=String (Mãe)
      android.text=String (Chego às 8)
  NotificationRecord(0x2 pkg=com.android.systemui user=UserHandle{0} id=2)
      android.title=String (USB debugging connected)
      android.text=String (Tap to turn off)
  NotificationRecord(0x3 pkg=com.whatsapp user=UserHandle{0} id=1)
      android.title=String (Mãe)
      android.text=String (Chego às 8)
  NotificationRecord(0x4 pkg=com.linkedin.android user=UserHandle{0} id=7)
      android.title=Nova vaga
      android.text=Desenvolvedor Front-end Jr
"""


def test_le_notificacoes_do_android():
    assert android.ler_notificacoes(DUMPSYS) == [
        ("com.whatsapp", "Mãe", "Chego às 8"),
        ("com.linkedin.android", "Nova vaga", "Desenvolvedor Front-end Jr"),
    ]


def test_android_sem_adb(monkeypatch):
    monkeypatch.setattr(android, "_adb", lambda: None)
    assert "platform-tools" in android.notificacoes_do_celular()
    assert "platform-tools" in android.status_do_celular()
