"""Regras que valem para todas as ferramentas."""

import ferramentas


def test_todas_tem_descricao_e_esquema_valido():
    for esquema in ferramentas.schemas():
        funcao = esquema["function"]
        assert len(funcao["description"]) > 15, funcao["name"]
        assert funcao["parameters"]["type"] == "object"
        for obrigatorio in funcao["parameters"].get("required", []):
            assert obrigatorio in funcao["parameters"]["properties"], funcao["name"]


def test_acoes_perigosas_sempre_tem_previa():
    perigosas = [n for n in ferramentas.registro.FERRAMENTAS if ferramentas.e_perigosa(n)]
    assert {"desligar_pc", "organizar_pasta", "criar_evento"} <= set(perigosas)
    for nome in perigosas:
        assert ferramentas.registro.FERRAMENTAS[nome]["prever"], nome


def test_ferramenta_inexistente_nao_quebra():
    assert "não existe" in ferramentas.executar("ferramenta_que_nao_existe", {})


def test_erro_numa_ferramenta_vira_mensagem(troca_ferramenta):
    def quebra(**kwargs):
        raise RuntimeError("deu ruim")
    troca_ferramenta("clima", quebra)
    assert "Erro ao executar 'clima': deu ruim" == ferramentas.executar("clima", {})


def test_ignora_argumentos_inventados_pela_ia(troca_ferramenta):
    chamadas = troca_ferramenta("clima", "ok")
    ferramentas.executar("clima", {"cidade": "Uberlândia", "inventado": 1})
    assert chamadas == [("clima", {"cidade": "Uberlândia"})]


def test_nenhuma_ferramenta_apaga_arquivos():
    """Regra do projeto: o Jarvis nunca apaga arquivos do usuário.
    (Só pode apagar os próprios arquivos de controle, que têm nome ARQ_, ARQUIVO_ ou REGISTRO_.)"""
    import inspect
    import re

    for nome, info in ferramentas.registro.FERRAMENTAS.items():
        codigo = inspect.getsource(info["func"])
        for proibido in ("os.remove(", "os.unlink(", "shutil.rmtree(", "send2trash"):  # rmdir() só apaga pasta vazia
            assert proibido not in codigo, f"{nome} usa {proibido}"
        for alvo in re.findall(r"([\w.]+)\.unlink\(", codigo):
            assert alvo.split(".")[-1].startswith(("ARQ_", "ARQUIVO_", "REGISTRO_")), f"{nome} apaga {alvo}"
