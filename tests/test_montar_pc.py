import json
from datetime import datetime

from ferramentas import orcamentos

CATALOGO = [
    {"nome": "Processador AMD Ryzen 5 5600", "preco": "699.00", "estoque": 2},
    {"nome": "Processador AMD Ryzen 7 7700", "preco": "1599.00", "estoque": 1},
    {"nome": "Processador AMD Ryzen 5 8500G", "preco": "899.00", "estoque": 4},
    {"nome": "Placa Mãe ASUS B550M Ryzen AM4 DDR4", "preco": "799.00", "estoque": 3},
    {"nome": "Placa Mãe Gigabyte B650M AM5 DDR5", "preco": "1199.00", "estoque": 2},
    {"nome": "Placa Mãe MSI A620M AM5 DDR5", "preco": "749.00", "estoque": 2},
    {"nome": "Placa de Vídeo RTX 4060 8GB", "preco": "1999.00", "estoque": 2},
    {"nome": "Placa de Vídeo RTX 4070 Super 12GB", "preco": "4299.00", "estoque": 1},
    {"nome": "Placa de Vídeo RTX 3050 6GB", "preco": "1199.00", "estoque": 0},
    {"nome": "Memória Kingston Fury 16GB DDR4 3200", "preco": "289.00", "estoque": 5},
    {"nome": "Memória Kingston Fury 16GB DDR5 5600", "preco": "399.00", "estoque": 5},
    {"nome": "SSD Kingston NV2 1TB NVMe", "preco": "429.90", "estoque": 3},
    {"nome": "Fonte Corsair 650W 80 Plus Bronze", "preco": "449.00", "estoque": 3},
    {"nome": "Gabinete Gamer Hayom GB1710", "preco": "299.00", "estoque": 2},
    {"nome": "Water Cooler DeepCool LP240 Ryzen", "preco": "399.00", "estoque": 1},
]


def _por_peca(pecas):
    return {peca: p["nome"] for peca, p in pecas}


def test_identifica_as_pecas():
    assert orcamentos._peca("Placa Mãe ASUS B550M Ryzen AM4 DDR4") == "placa-mãe"
    assert orcamentos._peca("Water Cooler DeepCool LP240 Ryzen") is None
    assert orcamentos._peca("Placa de Vídeo RTX 4060 8GB") == "placa de vídeo"
    assert orcamentos._soquete("Processador AMD Ryzen 7 7700") == "AM5"
    assert orcamentos._soquete("Processador AMD Ryzen 5 5600") == "AM4"
    assert orcamentos._soquete("Processador Intel Core i5-12400F") == "LGA1700"
    assert orcamentos._video_integrado("Ryzen 5 8500G")
    assert not orcamentos._video_integrado("Ryzen 5 5600")
    assert not orcamentos._video_integrado("Intel Core i5-12400F")
    assert orcamentos._video_integrado("Intel Core i5-12400")


def test_pc_gamer_combina_soquete_e_memoria():
    pecas, total, faltando = orcamentos.montar(CATALOGO, 5000, "jogos")
    nomes = _por_peca(pecas)
    assert total <= 5000
    assert set(nomes) == {"placa de vídeo", "processador", "placa-mãe", "memória", "armazenamento", "fonte", "gabinete"}
    assert "RTX 3050" not in nomes["placa de vídeo"]  # sem estoque
    soquete = orcamentos._soquete(nomes["processador"])
    assert orcamentos._soquete(nomes["placa-mãe"]) == soquete
    assert orcamentos._ddr(nomes["memória"]) == orcamentos._ddr(nomes["placa-mãe"])
    assert faltando == []


def test_pc_de_trabalho_sem_placa_de_video_usa_integrado():
    pecas, total, _ = orcamentos.montar(CATALOGO, 3500, "estudo")
    nomes = _por_peca(pecas)
    assert "placa de vídeo" not in nomes
    assert "8500G" in nomes["processador"]
    assert total <= 3500


def test_ferramenta_fala_o_total(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ORCAMENTO_PASTA", str(tmp_path))
    (tmp_path / "backup_sistema_vendas_2026-12-10.json").write_text(
        json.dumps({"historico": [], "catalogo": CATALOGO}), encoding="utf-8")
    texto = orcamentos.montar_pc(5)  # "5 mil"
    assert "limite R$ 5.000,00" in texto and "Confira a compatibilidade" in texto


def test_aviso_de_cobranca_uma_vez_por_dia(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ORCAMENTO_PASTA", str(tmp_path))
    monkeypatch.setattr(orcamentos, "ARQ_ESTADO", tmp_path / "estado.json")
    velho = int(datetime(2026, 12, 1, 10).timestamp() * 1000)
    historico = [
        {"numero": "1", "cliente": "Ana", "total": "R$ 3.500,00", "status": "Pendente", "timestampCriacao": velho},
        {"numero": "2", "cliente": "Bruno", "total": "R$ 900,00", "status": "Aprovado", "timestampCriacao": velho},
    ]
    (tmp_path / "backup_sistema_vendas_2026-12-10.json").write_text(
        json.dumps({"historico": historico, "catalogo": []}), encoding="utf-8")
    cedo = datetime(2026, 12, 15, 8)
    assert orcamentos.aviso_de_cobranca(cedo) is None
    hora = datetime(2026, 12, 15, 11)
    texto = orcamentos.aviso_de_cobranca(hora)
    assert "1 orçamento" in texto and "Ana" in texto and "Bruno" not in texto
    orcamentos.marcar_cobranca(hora)
    assert orcamentos.aviso_de_cobranca(hora) is None
    assert orcamentos.aviso_de_cobranca(datetime(2026, 12, 20, 11)) is None  # domingo
