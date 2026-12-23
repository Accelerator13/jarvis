"""Segurança do servidor do HUD: quem entra, quem não entra."""

import json
import urllib.error
import urllib.request

import pytest

from hud import push, servidor


@pytest.fixture
def hud(tmp_path, monkeypatch):
    monkeypatch.setattr(servidor, "ARQUIVO_TOKEN", tmp_path / "celular.token")
    monkeypatch.setattr(push, "ARQ_CHAVE", tmp_path / "push.pem")
    monkeypatch.setattr(push, "ARQ_INSCRICOES", tmp_path / "push.json")
    monkeypatch.setattr(servidor, "url_tailscale", lambda porta: None)
    h = servidor.Hud(porta=0, celular=True)
    h.iniciar()
    yield h
    h._servidor.shutdown()


def pedir(hud, caminho, cabecalhos=None, dados=None):
    pedido = urllib.request.Request(f"http://127.0.0.1:{hud.porta}{caminho}", headers=cabecalhos or {},
                                    data=json.dumps(dados).encode() if dados is not None else None)
    try:
        with urllib.request.urlopen(pedido, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read()


PROXY = {"X-Forwarded-For": "100.101.102.103", "X-Forwarded-Proto": "https",
         "Tailscale-User-Login": "alguem@exemplo.com"}


def test_o_proprio_pc_entra_direto(hud):
    assert pedir(hud, "/")[0] == 200


def test_qr_code_so_no_pc(hud):
    assert pedir(hud, "/celular")[0] == 200
    assert pedir(hud, "/celular", PROXY)[0] == 403


def test_pedido_pelo_tailscale_serve_precisa_da_chave(hud):
    """O 'tailscale serve' entrega pelo 127.0.0.1, mas isso não pode valer como 'o próprio PC'."""
    assert pedir(hud, "/", PROXY)[0] == 403
    assert pedir(hud, "/", {**PROXY, "Cookie": "jarvis=chave-errada"})[0] == 403
    assert pedir(hud, "/", {**PROXY, "Cookie": f"jarvis={hud.token}"})[0] == 200


def test_comando_pelo_proxy_sem_chave_e_recusado(hud):
    assert pedir(hud, "/comando", PROXY, {"texto": "desliga o pc"})[0] == 403
    assert hud.comando_digitado() is None


def test_coach_so_do_proprio_pc(hud):
    assert pedir(hud, "/coach", {**PROXY, "Cookie": f"jarvis={hud.token}"}, {"tipo": "fala"})[0] == 403


def test_cookie_seguro_no_https(hud):
    pedido = urllib.request.Request(f"http://127.0.0.1:{hud.porta}/?t={hud.token}", headers=PROXY)

    class SemRedirecionar(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    try:
        urllib.request.build_opener(SemRedirecionar).open(pedido, timeout=5)
    except urllib.error.HTTPError as resposta:
        assert resposta.code == 302
        biscoito = resposta.headers["Set-Cookie"]
        assert "HttpOnly" in biscoito and "SameSite=Lax" in biscoito and "Secure" in biscoito


def test_avisos_no_celular(hud):
    com_chave = {**PROXY, "Cookie": f"jarvis={hud.token}"}
    status, corpo = pedir(hud, "/push/chave", com_chave)
    assert status == 200 and len(json.loads(corpo)["chave"]) > 80
    assert pedir(hud, "/push/chave", PROXY)[0] == 403
    inscricao = {"endpoint": "https://fcm.googleapis.com/fcm/send/x", "keys": {"p256dh": "a" * 87, "auth": "b" * 22}}
    assert pedir(hud, "/push/inscrever", com_chave, inscricao)[0] == 204
    assert pedir(hud, "/push/inscrever", com_chave, {"endpoint": "http://site-estranho"})[0] == 400
    assert push.tem_aparelhos()


def test_manifesto_do_app(hud):
    status, corpo = pedir(hud, "/manifest.webmanifest")
    assert status == 200 and json.loads(corpo)["display"] == "standalone"


def test_icones_do_app_sao_publicos_mas_o_hud_nao(hud):
    assert pedir(hud, "/icone-192.png", PROXY)[0] == 200
    assert pedir(hud, "/sw.js", PROXY)[0] == 200
    assert pedir(hud, "/index.html", PROXY)[0] == 403
    assert pedir(hud, "/app.js", PROXY)[0] == 403


def test_nao_sai_da_pasta_do_hud(hud):
    assert pedir(hud, "/../celular.token")[0] == 404
    assert pedir(hud, "/%2e%2e/celular.token")[0] == 404


def _enviar_audio(hud, cabecalhos, dados):
    pedido = urllib.request.Request(f"http://127.0.0.1:{hud.porta}/audio", headers=cabecalhos, data=dados)
    try:
        with urllib.request.urlopen(pedido, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as erro:
        return erro.code


def test_audio_do_celular_precisa_da_chave_e_do_modo_voz(hud):
    import threading

    recebido = threading.Event()
    chegou = []
    com_chave = {**PROXY, "Cookie": f"jarvis={hud.token}"}
    assert _enviar_audio(hud, PROXY, b"x" * 3000) == 403
    assert _enviar_audio(hud, com_chave, b"x" * 3000) == 503  # modo texto: ninguém transcreve
    hud.ao_audio = lambda dados: (chegou.append(dados), recebido.set())
    assert _enviar_audio(hud, com_chave, b"x" * 3000) == 202
    assert recebido.wait(2) and chegou == [b"x" * 3000]
    assert _enviar_audio(hud, {**com_chave, "Content-Length": str(servidor.LIMITE_AUDIO + 1)}, b"") in (413, 400)


def test_enfileirar_comando(hud):
    hud.enfileirar_comando("  que horas são  ")
    assert hud.comando_digitado() == "que horas são"


def test_lista_de_microfones_so_no_pc(hud, monkeypatch):
    from ferramentas import microfone

    monkeypatch.setattr(microfone, "microfones", lambda: [
        {"numero": 1, "indice": 3, "nome": "Microfone (HyperX)", "padrao": True}])
    monkeypatch.delenv("JARVIS_MICROFONE", raising=False)
    status, corpo = pedir(hud, "/microfones")
    assert status == 200
    assert json.loads(corpo) == {"microfones": [{"numero": 1, "nome": "Microfone (HyperX)", "em_uso": True}]}
    assert pedir(hud, "/microfones", {**PROXY, "Cookie": f"jarvis={hud.token}"})[0] == 403


def test_painel_react_servido_pelo_hud(hud):
    status, corpo = pedir(hud, "/painel/")
    assert status == 200 and b'id="raiz"' in corpo
    assert pedir(hud, "/painel")[0] == 200            # o urllib segue o redirecionamento para /painel/
    assert pedir(hud, "/painel/", PROXY)[0] == 403    # de fora, só com a chave, como o resto do HUD


def test_timers_chegam_para_quem_abre_depois(hud):
    hud.emitir("timers", lista=[{"id": 1, "nome": "café", "fim": 99.0, "total": 60}])

    class PedidoFalso:
        def __init__(self):
            self.saida = []
            self.wfile = self

        def send_response(self, *_):
            pass

        def send_header(self, *_):
            pass

        def end_headers(self):
            pass

        def write(self, dados):
            self.saida.append(dados)
            if len(self.saida) >= 2:
                raise BrokenPipeError

        def flush(self):
            pass

    falso = PedidoFalso()
    hud._transmitir(falso)
    assert any(b'"timers"' in linha and "café".encode() in linha for linha in falso.saida)


def test_historico_e_protocolos_para_o_painel(hud, tmp_path, monkeypatch):
    from datetime import date

    from ferramentas import protocolos, semana

    monkeypatch.setattr(semana, "ARQ_ESTATISTICAS", tmp_path / "estatisticas.json")
    semana.registrar("comandos")
    semana.registrar("hora", 1, "21")
    semana.registrar("ferramenta", 1, "clima")
    semana.registrar("ferramenta", 1, "clima")
    arquivo = tmp_path / "protocolos.json"
    arquivo.write_text(json.dumps({"_ajuda": "x", "noite": {"passos": []}}), encoding="utf-8")
    monkeypatch.setattr(protocolos, "ARQUIVO", arquivo)

    status, corpo = pedir(hud, "/historico.json")
    dias = json.loads(corpo)["dias"]
    assert status == 200 and len(dias) == 30 and dias[-1]["dia"] == date.today().isoformat()
    assert dias[-1]["pedidos"] == 1 and dias[-1]["ferramentas"] == {"clima": 2} and dias[-1]["horas"] == {"21": 1}
    assert json.loads(pedir(hud, "/protocolos.json")[1]) == {"protocolos": [{"chave": "noite", "nome": "noite"}]}
    assert pedir(hud, "/historico.json", PROXY)[0] == 403  # de fora, só com a chave
