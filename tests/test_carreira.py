"""Busca de vagas e currículo adaptado."""

import json

import pytest

from ferramentas import carreira

CURRICULO = {
    "nome": "Fulano de Tal",
    "titulo": "Desenvolvedor Front-end Júnior",
    "contato": ["Cidade, UF"],
    "resumo": "Desenvolvedor júnior focado em interfaces responsivas.",
    "competencias": {"Front-end": ["HTML", "CSS", "JavaScript", "React"], "Ferramentas": ["Git", "Vite"]},
    "projetos": [{"nome": "Loja", "descricao": ["Site em HTML e CSS"]},
                 {"nome": "Painel", "descricao": ["App em React com testes no Vitest"]}],
    "experiencias": [{"cargo": "Vendedor", "empresa": "Loja X", "periodo": "2025", "descricao": ["Atendimento"]}],
    "formacao": ["Curso de TI"],
    "idiomas": ["Inglês intermediário"],
}

VAGAS = [
    {"id": 1, "name": "Desenvolvedor Front-end Júnior", "careerPageName": "Acme", "workplaceType": "remote",
     "isRemoteWork": True, "city": "São Paulo", "publishedDate": "2026-12-15", "jobUrl": "https://acme/1",
     "description": "<ul><li>React e TypeScript</li><li>HTML, CSS, Git</li></ul>"},
    {"id": 2, "name": "Desenvolvedor Front-end Pleno", "careerPageName": "Beta", "workplaceType": "remote",
     "isRemoteWork": True, "city": "", "publishedDate": "2026-12-16", "jobUrl": "x", "description": "React"},
    {"id": 3, "name": "Estágio em Desenvolvimento Web", "careerPageName": "Gama", "workplaceType": "on-site",
     "isRemoteWork": False, "city": "Uberlândia", "publishedDate": "2026-12-14", "jobUrl": "https://g/3",
     "description": "JavaScript, HTML, CSS"},
    {"id": 4, "name": "Dev Front-end Jr", "careerPageName": "Delta", "workplaceType": "hybrid",
     "isRemoteWork": False, "city": "Belo Horizonte", "publishedDate": "2026-12-16", "jobUrl": "y",
     "description": "Vue"},
]


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(carreira, "ARQ_CURRICULO", tmp_path / "curriculo.json")
    monkeypatch.setattr(carreira, "ARQ_VAGAS", tmp_path / "vagas.json")
    monkeypatch.setenv("JARVIS_VAGAS_CIDADE", "Uberlândia")
    monkeypatch.setenv("JARVIS_CURRICULOS", str(tmp_path / "curriculos"))
    monkeypatch.setattr(carreira, "_gupy", lambda termo, limite=60: VAGAS)
    carreira.ARQ_CURRICULO.write_text(json.dumps(CURRICULO), encoding="utf-8")
    return tmp_path


def test_compatibilidade_conta_o_que_a_vaga_pede():
    nota, tem, faltam = carreira._compatibilidade("Requisitos: React, TypeScript e Git", CURRICULO)
    assert tem == ["Git", "React"] and faltam == ["TypeScript"]
    assert nota == 67


def test_busca_filtra_senioridade_e_local(ambiente):
    texto = carreira.buscar_vagas()
    assert "Acme" in texto                 # remota
    assert "Gama" in texto                 # presencial na cidade dele
    assert "Beta" not in texto             # pleno
    assert "Delta" not in texto            # híbrida em outra cidade


def test_so_remoto(ambiente):
    texto = carreira.buscar_vagas(so_remoto=True)
    assert "Acme" in texto and "Gama" not in texto


def test_curriculo_adaptado_nao_inventa_experiencia(ambiente, ia):
    from docx import Document

    carreira.buscar_vagas()
    ia.respostas = [{"message": {"content": json.dumps(
        {"resumo": "Desenvolvedor júnior com React, HTML, CSS e Git, focado em interfaces responsivas "
                   "e com projetos publicados."})}}]
    vaga_acme = next(v for v in json.loads(carreira.ARQ_VAGAS.read_text("utf-8"))["vagas"] if v["empresa"] == "Acme")
    texto = carreira.adaptar_curriculo(str(vaga_acme["numero"]))
    assert "TypeScript" in texto  # aparece como lacuna, só para ele

    arquivo = next((ambiente / "curriculos").glob("*.docx"))
    conteudo = "\n".join(p.text for p in Document(arquivo).paragraphs)
    assert "Vendedor, Loja X" in conteudo          # experiência igual à original
    assert "TypeScript" not in conteudo             # não colocou o que ele não sabe


def test_sem_ia_mantem_o_resumo_original(ambiente, ia):
    from docx import Document

    ia.respostas = [RuntimeError("Ollama desligado")]
    texto = carreira.adaptar_curriculo("Vaga de front-end com React, HTML e CSS, trabalho remoto, júnior.")
    assert "mantive o resumo original" in texto
    arquivo = next((ambiente / "curriculos").glob("*.docx"))
    assert any(CURRICULO["resumo"] in p.text for p in Document(arquivo).paragraphs)


def test_sem_curriculo_explica_como_criar(ambiente):
    carreira.ARQ_CURRICULO.unlink()
    assert "curriculo.exemplo.json" in carreira.adaptar_curriculo("1")
