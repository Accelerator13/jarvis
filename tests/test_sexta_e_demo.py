"""Protocolo sexta-feira (rotina embutida) e a demonstração web do HUD."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ferramentas import rotinas

RAIZ = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("frase", ["sextou", "modo sexta", "protocolo sexta-feira", "sexta à noite", "Jarvis, sextou!"])
def test_atalho_da_sexta(frase):
    import cerebro

    assert cerebro.atalho_direto(frase) == ("executar_rotina", {"nome": "sexta a noite"})


def test_sexta_vem_embutida_mesmo_com_rotinas_json_antigo(tmp_path, monkeypatch):
    antigo = tmp_path / "rotinas.json"
    antigo.write_text(json.dumps({"modo jogo": [{"ferramenta": "ajustar_volume", "argumentos": {"nivel": 40}}]}), encoding="utf-8")
    monkeypatch.setattr(rotinas, "ARQUIVO", antigo)
    assert {"modo jogo", "sexta a noite"} <= set(rotinas._carregar())


def test_sexta_roda_os_passos_e_fala_o_protocolo(monkeypatch, tmp_path):
    monkeypatch.setattr(rotinas, "ARQUIVO", tmp_path / "nao_existe.json")
    feitos = []
    monkeypatch.setattr(rotinas, "executar", lambda nome, args: feitos.append(nome) or "ok")
    monkeypatch.setattr(rotinas.time, "sleep", lambda s: None)
    texto = rotinas.executar_rotina("sexta à noite")
    assert texto.startswith("Protocolo sexta-feira ativado")
    assert feitos == ["cancelar_foco", "controlar_casa", "abrir_programa", "abrir_programa", "ajustar_volume", "aceitar_sozinho"]


def test_rotina_do_usuario_com_o_mesmo_nome_vale_mais(tmp_path, monkeypatch):
    meu = tmp_path / "rotinas.json"
    meu.write_text(json.dumps({"sexta a noite": [{"ferramenta": "ajustar_volume", "argumentos": {"nivel": 10}}]}), encoding="utf-8")
    monkeypatch.setattr(rotinas, "ARQUIVO", meu)
    assert len(rotinas._carregar()["sexta a noite"]) == 1


def test_rotinas_json_padrao_tem_a_sexta():
    dados = json.loads((RAIZ / "rotinas.json").read_text(encoding="utf-8"))
    assert dados["sexta a noite"] == rotinas.EMBUTIDAS["sexta a noite"]


def test_demo_web_simula_o_servidor():
    codigo = (RAIZ / "hud" / "web" / "demo-web.js").read_text(encoding="utf-8")
    assert "window.JARVIS_DEMO = true" in codigo and "window.EventSource =" in codigo
    for comando in ("globo", "pc3d", "projetos", "timers", "modo_holograma"):
        assert comando in codigo
    app = (RAIZ / "hud" / "web" / "app.js").read_text(encoding="utf-8")
    assert app.index("const DEMO") < app.index("prepararApp();")  # declarado antes do primeiro uso


@pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"), reason="o site é montado no Linux (GitHub Actions)")
def test_montar_demo(tmp_path):
    r = subprocess.run(["bash", "tools/montar_demo.sh", str(tmp_path)], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    html = (tmp_path / "demo" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<script src="demo-web.js"></script>\s*<script src="app.js"></script>', html)
    assert 'rel="manifest"' not in html and not (tmp_path / "demo" / "painel").exists()
