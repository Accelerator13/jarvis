"""
Servidor local do HUD.

- Serve a página (hud/web) em http://127.0.0.1:<porta>/
- Manda eventos em tempo real pra página via Server-Sent Events (/eventos)
- Recebe comandos digitados na página (POST /comando)

Segurança:
- O próprio PC (127.0.0.1) entra direto.
- Com o modo celular ligado, aparelhos da REDE DE CASA também entram, mas só com a
  chave secreta (celular.token). O celular recebe a chave uma vez, pelo QR code do HUD,
  e ela fica guardada num cookie. Endereços de fora da rede local são sempre recusados.
- /coach e o QR code só respondem ao próprio PC.
"""

import hmac
import io
import ipaddress
import json
import mimetypes
import queue
import secrets
import socket
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PASTA_WEB = (Path(__file__).parent / "web").resolve()
ARQUIVO_TOKEN = Path(__file__).resolve().parent.parent / "celular.token"
LOCAIS = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}


def _token():
    """Chave secreta do celular. Criada uma vez e guardada em celular.token (fora do Git)."""
    if ARQUIVO_TOKEN.exists():
        valor = ARQUIVO_TOKEN.read_text(encoding="utf-8").strip()
        if len(valor) >= 20:
            return valor
    valor = secrets.token_urlsafe(24)
    ARQUIVO_TOKEN.write_text(valor, encoding="utf-8")
    return valor


def ip_da_rede():
    """IP do PC na rede de casa (ex.: 192.168.0.15). Não envia nada pela internet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return None

TEXTOS_ESTADO = {
    "iniciando": "Inicializando sistemas",
    "aguardando": 'Diga "Hey Jarvis"',
    "ouvindo": "Ouvindo",
    "transcrevendo": "Processando sua voz",
    "pensando": "Pensando",
    "falando": "Respondendo",
}


class Hud:
    def __init__(self, porta=8765, celular=False):
        self.porta_desejada = porta
        self.celular = celular
        self.token = _token() if celular else None
        self.porta = None
        self._clientes = set()
        self._trava = threading.Lock()
        self._comandos = queue.Queue()
        self._estado = {"tipo": "estado", "estado": "iniciando", "texto": TEXTOS_ESTADO["iniciando"]}
        self._historico = deque(maxlen=80)
        self._telemetria = None
        self._ultimo_nivel = 0.0
        self.ao_ativar = None  # o modo voz registra aqui: começa a ouvir sem "Hey Jarvis"
        self.ao_coach = None   # recebe os avisos do Coach LoL (POST /coach)

    # ---------- servidor ----------

    def iniciar(self):
        hud = self

        class Pedido(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # sem poluir o terminal

            # ---------- quem pode entrar ----------

            def _local(self):
                return self.client_address[0] in LOCAIS

            def _token_do_pedido(self):
                consulta = parse_qs(urlsplit(self.path).query).get("t", [""])[0]
                if consulta:
                    return consulta
                biscoito = SimpleCookie(self.headers.get("Cookie", ""))
                return biscoito["jarvis"].value if "jarvis" in biscoito else ""

            def _autorizado(self):
                if self._local():
                    return True
                if not hud.celular:
                    return False
                try:
                    if not ipaddress.ip_address(self.client_address[0]).is_private:
                        return False  # só a rede de casa, nunca a internet
                except ValueError:
                    return False
                return hmac.compare_digest(self._token_do_pedido(), hud.token)

            def _negar(self):
                corpo = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                         "<body style='background:#02060b;color:#d8f6ff;font-family:sans-serif;padding:32px'>"
                         "<h2>J.A.R.V.I.S.</h2><p>Acesso negado. Pra conectar este aparelho, "
                         "escaneie o QR code no HUD do PC (botão do celular, no topo).</p>").encode("utf-8")
                self.send_response(403)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def _json(self, dados):
                corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self):
                caminho = self.path.split("?")[0]

                # Informações e QR code do celular: só o próprio PC vê
                if caminho.startswith("/celular"):
                    if not self._local():
                        return self._negar()
                    url = hud.url_celular()
                    if caminho == "/celular/qr.png" and url:
                        import qrcode

                        buffer = io.BytesIO()
                        qrcode.make(url, border=2).save(buffer, format="PNG")
                        dados = buffer.getvalue()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/png")
                        self.send_header("Content-Length", str(len(dados)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(dados)
                        return
                    return self._json({"ativo": bool(url), "url": url})

                if not self._autorizado():
                    return self._negar()

                # Primeiro acesso do celular (link do QR com ?t=...): guarda a chave num cookie
                if not self._local() and "t=" in self.path:
                    self.send_response(302)
                    # SameSite=Lax: o link aberto pela câmera (vindo de "fora") ainda leva o cookie,
                    # mas outros sites continuam sem conseguir mandar comandos (POST) pro Jarvis.
                    self.send_header("Set-Cookie", f"jarvis={hud.token}; Max-Age=31536000; Path=/; "
                                                   "HttpOnly; SameSite=Lax")
                    self.send_header("Location", "/")
                    self.end_headers()
                    return

                if caminho.startswith("/eventos"):
                    return hud._transmitir(self)
                if caminho == "/":
                    caminho = "/index.html"
                arquivo = (PASTA_WEB / caminho.lstrip("/")).resolve()
                if PASTA_WEB not in arquivo.parents or not arquivo.is_file():
                    self.send_error(404)
                    return
                dados = arquivo.read_bytes()
                tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
                if tipo.startswith("text/") or tipo.endswith("javascript"):
                    tipo += "; charset=utf-8"
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(dados)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(dados)

            def do_POST(self):
                if self.path == "/coach" and not self._local():
                    return self._negar()  # só o coach rodando no próprio PC
                if not self._autorizado():
                    return self._negar()
                if self.path == "/ativar":
                    hud.pedir_ativacao()
                    self.send_response(204)
                    self.end_headers()
                    return
                if self.path == "/coach":
                    tamanho = min(int(self.headers.get("Content-Length", 0)), 200_000)
                    try:
                        evento = json.loads(self.rfile.read(tamanho) or b"{}")
                    except ValueError:
                        evento = {}
                    self.send_response(204)
                    self.end_headers()
                    if isinstance(evento, dict) and hud.ao_coach:
                        threading.Thread(target=hud.ao_coach, args=(evento,), daemon=True).start()
                    return
                if self.path != "/comando":
                    self.send_error(404)
                    return
                tamanho = min(int(self.headers.get("Content-Length", 0)), 4000)
                try:
                    texto = json.loads(self.rfile.read(tamanho) or b"{}").get("texto", "").strip()
                except (ValueError, AttributeError):
                    texto = ""
                if texto:
                    hud._comandos.put(texto[:500])
                self.send_response(204)
                self.end_headers()

        endereco = "0.0.0.0" if self.celular else "127.0.0.1"
        for porta in (self.porta_desejada, 0):  # se a porta estiver ocupada, usa qualquer uma livre
            try:
                self._servidor = ThreadingHTTPServer((endereco, porta), Pedido)
                break
            except OSError:
                continue
        self._servidor.daemon_threads = True
        self.porta = self._servidor.server_address[1]
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.porta}/"

    def url_celular(self):
        """Link (com a chave) que o celular abre. None se o modo celular estiver desligado."""
        ip = ip_da_rede() if self.celular else None
        if not ip or not self.porta:
            return None
        return f"http://{ip}:{self.porta}/?t={self.token}"

    def _transmitir(self, pedido):
        fila = queue.Queue()
        pedido.send_response(200)
        pedido.send_header("Content-Type", "text/event-stream; charset=utf-8")
        pedido.send_header("Cache-Control", "no-store")
        pedido.end_headers()

        # quem acabou de abrir a página recebe o estado atual e a conversa até aqui
        iniciais = [self._estado, *self._historico]
        if self._telemetria:
            iniciais.append(self._telemetria)
        for evento in iniciais:
            fila.put(self._formatar(evento))

        with self._trava:
            self._clientes.add(fila)
        try:
            while True:
                try:
                    mensagem = fila.get(timeout=15)
                except queue.Empty:
                    mensagem = b": ping\n\n"  # mantém a conexão viva
                pedido.wfile.write(mensagem)
                pedido.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with self._trava:
                self._clientes.discard(fila)

    @staticmethod
    def _formatar(evento):
        return f"data: {json.dumps(evento, ensure_ascii=False)}\n\n".encode("utf-8")

    # ---------- eventos que o Jarvis manda ----------

    def emitir(self, tipo, **dados):
        evento = {"tipo": tipo, "hora": time.strftime("%H:%M:%S"), **dados}
        if tipo == "estado":
            self._estado = evento
        elif tipo in ("usuario", "resposta", "ferramenta", "aviso", "coach"):
            self._historico.append(evento)
        elif tipo == "telemetria":
            self._telemetria = evento
        mensagem = self._formatar(evento)
        with self._trava:
            for fila in self._clientes:
                fila.put(mensagem)

    def estado(self, estado, texto=None):
        self.emitir("estado", estado=estado, texto=texto or TEXTOS_ESTADO.get(estado, estado))

    def usuario(self, texto):
        self.emitir("usuario", texto=texto)

    def resposta(self, texto):
        self.emitir("resposta", texto=texto)

    def ferramenta(self, nome, argumentos, resultado):
        self.emitir("ferramenta", nome=nome, argumentos=argumentos, resultado=str(resultado)[:300])

    def aviso(self, texto):
        self.emitir("aviso", texto=texto)

    def coach(self, texto):
        self.emitir("coach", texto=texto)

    def nivel(self, valor):
        agora = time.time()
        if agora - self._ultimo_nivel >= 0.05:  # no máximo 20 por segundo
            self._ultimo_nivel = agora
            self.emitir("nivel", valor=round(float(valor), 3))

    def envelope_fala(self, valores, passo):
        self.emitir("fala", envelope=valores, passo=passo)

    def telemetria(self, dados):
        self.emitir("telemetria", **dados)

    def pedir_ativacao(self):
        if self.ao_ativar:
            self.ao_ativar()

    # ---------- comandos digitados na página ----------

    def comando_digitado(self):
        try:
            return self._comandos.get_nowait()
        except queue.Empty:
            return None

    def esperar_comando(self, timeout=None):
        try:
            return self._comandos.get(timeout=timeout)
        except queue.Empty:
            return None
