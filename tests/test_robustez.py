"""O Jarvis não pode travar nem cair por causa de um microfone mudo ou de um erro num pedido."""

import queue

import numpy as np
import pytest


def test_microfone_mudo_nao_trava_a_calibracao(monkeypatch):
    from voz import ouvido as modulo

    o = modulo.Ouvido.__new__(modulo.Ouvido)
    o.fila = queue.Queue()
    monkeypatch.setattr(modulo.queue.Queue, "get", lambda self, timeout=None: (_ for _ in ()).throw(queue.Empty()))
    with pytest.raises(RuntimeError, match="não mandou som"):
        o._calibrar(segundos=0.2)


def test_calibracao_normal(monkeypatch):
    from voz import ouvido as modulo

    o = modulo.Ouvido.__new__(modulo.Ouvido)
    o.fila = queue.Queue()
    for _ in range(10):
        o.fila.put(np.full(modulo.BLOCO, 50, dtype=np.int16))
    assert o._calibrar(segundos=0.3) >= modulo.LIMIAR_VOZ_MINIMO


@pytest.fixture
def transcricao(monkeypatch):
    import importlib
    import sys
    import types

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=None))
    from voz import gpu

    monkeypatch.setattr(gpu, "preparar_cuda", lambda: None)
    sys.modules.pop("voz.transcricao", None)
    modulo = importlib.import_module("voz.transcricao")
    yield modulo
    sys.modules.pop("voz.transcricao", None)


def test_whisper_abre_sem_internet_quando_ja_baixou(monkeypatch, transcricao):
    chamadas = []

    def falso(modelo, **opcoes):
        chamadas.append(opcoes.get("local_files_only", False))
        if opcoes.get("local_files_only"):
            raise FileNotFoundError("ainda não baixado")
        return "modelo"

    monkeypatch.setattr(transcricao, "WhisperModel", falso)
    assert transcricao.Transcritor._abrir("large-v3-turbo", device="cuda") == "modelo"
    assert chamadas == [True, False]  # tentou o local primeiro, depois baixou


def test_erro_da_placa_nao_vira_download(monkeypatch, transcricao):
    def falso(modelo, **opcoes):
        raise RuntimeError("Library cublas64_12.dll is not found")

    monkeypatch.setattr(transcricao, "WhisperModel", falso)
    with pytest.raises(RuntimeError, match="cublas"):
        transcricao.Transcritor._abrir("large-v3-turbo", device="cuda")
