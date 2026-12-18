"""Gestos: reconhecimento pela posição dos dedos, disparos sem querer, personalização e o guia."""

import json

import pytest

from ferramentas import gestos

PUNHO = (0.5, 0.8)
BASES = {"indicador": (5, (0.45, 0.60)), "medio": (9, (0.50, 0.58)),
         "anelar": (13, (0.55, 0.60)), "mindinho": (17, (0.60, 0.63))}


def mao(polegar=False, indicador=False, medio=False, anelar=False, mindinho=False, ok=False):
    """Monta os 21 pontos de uma mão de mentira, com os dedos pedidos esticados."""
    p = [None] * 21
    p[0] = PUNHO
    esticados = {"indicador": indicador, "medio": medio, "anelar": anelar, "mindinho": mindinho}
    for nome, (base, (x, y)) in BASES.items():
        p[base] = (x, y)
        if esticados[nome]:
            p[base + 1], p[base + 2], p[base + 3] = (x, y - 0.08), (x, y - 0.12), (x, y - 0.16)
        else:  # dobrado: a ponta volta para a palma
            p[base + 1], p[base + 2], p[base + 3] = (x, y - 0.05), (x + 0.01, y - 0.01), (x, y + 0.04)
    p[1], p[2] = (0.42, 0.75), (0.37, 0.70)
    if polegar:
        p[3], p[4] = (0.33, 0.65), (0.29, 0.60)
    else:
        p[3], p[4] = (0.42, 0.66), (0.50, 0.66)
    if ok:  # pontas do polegar e do indicador se encostando
        p[3], p[4] = (0.33, 0.65), (0.29, 0.60)
        p[6], p[7], p[8] = (0.42, 0.55), (0.36, 0.57), (0.31, 0.60)
    return p


@pytest.mark.parametrize("dedos, esperado", [
    (dict(indicador=True, mindinho=True), "rock"),
    (dict(polegar=True, mindinho=True), "hang_loose"),
    (dict(indicador=True, medio=True, anelar=True), "tres"),
    (dict(indicador=True, medio=True, anelar=True, mindinho=True), "quatro"),
    (dict(medio=True, anelar=True, mindinho=True, ok=True), "ok"),
    (dict(polegar=True, indicador=True, medio=True, anelar=True, mindinho=True), None),  # mão aberta
    (dict(indicador=True, medio=True), None),                                           # V é do MediaPipe
])
def test_reconhece_pelos_dedos(dedos, esperado):
    assert gestos.pose_pelos_dedos(mao(**dedos)) == esperado


def test_mediapipe_e_dedos_juntos():
    assert gestos.classificar("Victory", mao(indicador=True, medio=True)) == "vitoria"
    assert gestos.classificar("None", mao(indicador=True, mindinho=True)) == "rock"
    assert gestos.classificar("ILoveYou", mao(indicador=True, mindinho=True)) == "rock"  # sem polegar
    assert gestos.classificar("ILoveYou", mao(polegar=True, indicador=True, mindinho=True)) == "eu_te_amo"
    assert gestos.classificar("Open_Palm", mao(indicador=True, medio=True, anelar=True, mindinho=True)) == "mao_aberta"
    assert gestos.classificar("Closed_Fist", mao()) == "punho"
    assert gestos.classificar(None, None) is None


# ---------------------------------------------------------------- disparos

def quadros(g, sequencia, inicio=0.0, passo=0.08, repete=False):
    disparos, t = [], inicio
    for gesto in sequencia:
        d = g.atualizar(gesto, t, repete)
        if d:
            disparos.append(d)
        t += passo
    return disparos, t


def test_gesto_precisa_ficar_parado_um_instante():
    g = gestos.Gestos()
    assert quadros(g, ["mao_aberta"] * 2)[0] == []
    assert quadros(g, ["mao_aberta"] * 5)[0] == ["mao_aberta"]


def test_segurar_nao_repete_mas_volume_sim():
    assert quadros(gestos.Gestos(), ["mao_aberta"] * 60)[0] == ["mao_aberta"]
    assert len(quadros(gestos.Gestos(), ["joinha"] * 30, repete=True)[0]) >= 3


def test_mao_fechada_precisa_de_1_segundo():
    g = gestos.Gestos()
    assert quadros(g, ["punho"] * 10)[0] == []          # 0,8 s: ainda não
    g = gestos.Gestos()
    assert quadros(g, ["punho"] * 15)[0] == ["punho"]   # 1,2 s


def test_baixar_a_mao_permite_repetir():
    g = gestos.Gestos()
    a, t = quadros(g, ["vitoria"] * 6)
    b, t = quadros(g, [None] * 20, inicio=t)
    c, _ = quadros(g, ["vitoria"] * 6, inicio=t)
    assert a + b + c == ["vitoria", "vitoria"]


def test_passar_a_mao_para_os_lados():
    d = gestos.Deslize()
    resultados = [d.atualizar(0.75 - i * 0.06, True, i * 0.08) for i in range(8)]  # imagem: indo para a esquerda
    assert "deslizar_direita" in resultados  # a webcam não espelha: é a direita de quem está na frente
    d = gestos.Deslize()
    resultados = [d.atualizar(0.25 + i * 0.06, True, 5 + i * 0.08) for i in range(8)]
    assert "deslizar_esquerda" in resultados


def test_mao_parada_nao_e_deslize():
    d = gestos.Deslize()
    assert all(d.atualizar(0.5 + (i % 2) * 0.01, True, i * 0.08) is None for i in range(20))
    assert not d.movendo(1.6)


# ---------------------------------------------------------------- personalizar e guia

@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr(gestos, "ARQ_CONFIG", tmp_path / "gestos.json")
    return tmp_path


def test_todos_os_gestos_tem_acao_padrao():
    assert len(gestos.CATALOGO) == 14
    for g, acao in gestos.acoes().items():
        assert gestos.descrever(acao), g


def test_personalizar_por_voz(config):
    texto = gestos.configurar_gesto("rock", "abrir_programa", {"nome": "spotify"})
    assert texto == "Feito: 🤘 Rock agora abre spotify."
    assert gestos.acoes()["rock"] == {"ferramenta": "abrir_programa", "argumentos": {"nome": "spotify"}}
    assert "voltou" in gestos.configurar_gesto("rock", "padrao")
    assert gestos.acoes()["rock"]["ferramenta"] == "tocar_musica"


@pytest.mark.parametrize("nome, esperado", [
    ("três dedos", "tres"), ("3 dedos", "tres"), ("OK", "ok"), ("o gesto de rock", "rock"),
    ("joinha pra baixo", "joinha_baixo"), ("passar para a direita", "deslizar_direita"), ("xyz", None),
])
def test_entende_o_nome_do_gesto(nome, esperado):
    assert gestos.id_do_gesto(nome) == esperado


def test_gesto_nunca_faz_acao_perigosa(config):
    assert "segurança" in gestos.configurar_gesto("ok", "desligar_pc", {"acao": "desligar"})
    assert "segurança" in gestos.configurar_gesto("ok", "configurar_gesto")
    # mesmo se alguém editar o gestos.json na mão, o gesto não executa
    gestos.ARQ_CONFIG.write_text(json.dumps({"ok": {"ferramenta": "desligar_pc"}}))
    assert gestos.executar("ok") is None


def test_desligar_um_gesto(config):
    gestos.configurar_gesto("mão fechada", "nada")
    assert gestos.executar("punho") is None
    assert gestos.descrever(gestos.acoes()["punho"]) == "nada (desligado)"


def test_ferramenta_inexistente(config):
    assert "Não existe" in gestos.configurar_gesto("ok", "voar")


def test_gesto_executa_e_fala(config, troca_ferramenta):
    chamadas = troca_ferramenta("hora_e_data", "São 21:30.")
    falado = []
    gestos.ao_falar.append(falado.append)
    try:
        assert gestos.executar("ok") == "👌 Fala a hora"
    finally:
        gestos.ao_falar.remove(falado.append)
    assert chamadas == [("hora_e_data", {})] and falado == ["São 21:30."]


def test_guia_mostra_os_14_gestos_e_as_mudancas(config):
    gestos.configurar_gesto("rock", "abrir_programa", {"nome": "spotify"})
    caminho = gestos.gerar_guia(config / "guia.html")
    pagina = caminho.read_text(encoding="utf-8")
    assert pagina.count('class="cartao') == 14
    assert pagina.count("cartao mudou") == 1 and "abre spotify" in pagina
    assert "🤙" in pagina and "Passar para a direita" in pagina
