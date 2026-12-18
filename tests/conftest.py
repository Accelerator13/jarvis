"""
Configuração dos testes.

Os testes rodam sem placa de vídeo, sem microfone, sem Ollama e sem internet:
tudo o que fala com o mundo de fora é trocado por uma versão falsa.
"""

import importlib.util
import inspect
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

# Bibliotecas que só funcionam com tela/Windows: no servidor de testes viram módulos vazios
for nome in ("pyautogui", "sounddevice", "keyboard", "pystray", "webview"):
    if importlib.util.find_spec(nome) is None:
        sys.modules[nome] = types.ModuleType(nome)
    elif nome == "pyautogui":
        try:
            import pyautogui  # noqa: F401  (pode falhar sem tela)
        except Exception:
            sys.modules[nome] = types.ModuleType(nome)


class Mensagem:
    """Imita a resposta do Ollama: .content e .tool_calls."""

    def __init__(self, content="", tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls


class OllamaFalso:
    """Devolve as respostas da fila, na ordem, e guarda o que recebeu."""

    def __init__(self):
        self.respostas = []
        self.pedidos = []

    def chat(self, **kwargs):
        self.pedidos.append(kwargs)
        if not self.respostas:
            raise AssertionError("A IA foi chamada, mas o teste não esperava isso")
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        if isinstance(resposta, dict):  # formato de ollama.chat(format="json")
            return resposta
        return types.SimpleNamespace(message=resposta)


@pytest.fixture
def ia(monkeypatch):
    """IA falsa para o cérebro e para as ferramentas que usam o Ollama."""
    import ollama

    import cerebro

    falsa = OllamaFalso()
    monkeypatch.setattr(cerebro.ollama, "chat", falsa.chat)
    monkeypatch.setattr(ollama, "chat", falsa.chat)
    return falsa


@pytest.fixture
def troca_ferramenta(monkeypatch):
    """Troca a função de uma ferramenta registrada e anota as chamadas."""
    import ferramentas

    chamadas = []

    def trocar(nome, retorno="ok"):
        original = ferramentas.registro.FERRAMENTAS[nome]["func"]

        def falsa(**kwargs):
            chamadas.append((nome, kwargs))
            return retorno(**kwargs) if callable(retorno) else retorno
        falsa.__signature__ = inspect.signature(original)  # recebe os mesmos argumentos
        monkeypatch.setitem(ferramentas.registro.FERRAMENTAS[nome], "func", falsa)
        return chamadas

    return trocar


@pytest.fixture(autouse=True)
def estatisticas_temporarias(tmp_path, monkeypatch):
    """Os testes nunca escrevem nas estatísticas de verdade (estatisticas.json)."""
    from ferramentas import semana

    monkeypatch.setattr(semana, "ARQ_ESTATISTICAS", tmp_path / "estatisticas.json")
