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
- Fora de casa: pelo Tailscale (rede privada criptografada entre os SEUS aparelhos). Pedidos
  que chegam pelo "tailscale serve" (HTTPS) passam pelo próprio PC, mas NÃO contam como o PC:
  também precisam da chave.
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
REDE_TAILSCALE = ipaddress.ip_network("100.64.0.0/10")  # endereços que o Tailscale dá aos aparelhos
CABECALHOS_DE_PROXY = ("X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "Forwarded",
                       "Tailscale-User-Login")
mimetypes.add_type("application/manifest+json", ".webmanifest")
# Arquivos do "app" do celular que o navegador busca sem a chave (não têm nada de secreto)
PUBLICOS = {"/manifest.webmanifest", "/sw.js", "/icone-192.png", "/icone-512.png", "/apple-touch-icon.png"}


def _token():
    """Chave secreta do celular. Criada uma vez e guardada em celular.token (fora do Git)."""
    if ARQUIVO_TOKEN.exists():
        valor = ARQUIVO_TOKEN.read_text(encoding="utf-8").strip()
        if len(valor) >= 20:
            return valor
    valor = secrets.token_urlsafe(24)
    ARQUIVO_TOKEN.write_text(valor, encoding="utf-8")
    return valor


def url_tailscale(porta):
    """Endereço HTTPS do PC no Tailscale (ex.: https://meu-pc.tailnet.ts.net), se o
    "tailscale serve" estiver apontando para o Jarvis. None se não houver."""
    import os
    import shutil
    import subprocess

    manual = os.getenv("JARVIS_URL_EXTERNA", "").strip().rstrip("/")
    if manual:
        return manual
    programa = shutil.which("tailscale") or (r"C:\Program Files\Tailscale\tailscale.exe"
                                            if os.name == "nt" else None)
    if not programa or not os.path.exists(programa):
        return None
    extra = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    try:
        status = json.loads(subprocess.run([programa, "status", "--json"], capture_output=True,
                                           text=True, timeout=5, **extra).stdout or "{}")
        nome = (status.get("Self") or {}).get("DNSName", "").rstrip(".")
        servindo = subprocess.run([programa, "serve", "status", "--json"], capture_output=True,
                                  text=True, timeout=5, **extra).stdout or ""
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if nome and (f"127.0.0.1:{porta}" in servindo or f"localhost:{porta}" in servindo):
        return f"https://{nome}"
    return None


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
    "aguardando": 'Diga "Jarvis"',
    "ouvindo": "Ouvindo",
    "transcrevendo": "Processando sua voz",
    "pensando": "Pensando",
    "falando": "Respondendo",
}


LIMITE_AUDIO = 5_000_000  # ~5 MB: uns 30 s de áudio do celular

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
        self._timers = None
        self._ultimo_nivel = 0.0
        self.ao_ativar = None  # o modo voz registra aqui: começa a ouvir sem "Hey Jarvis"
        self.ao_coach = None   # recebe os avisos do Coach LoL (POST /coach)
        self.ao_audio = None   # recebe o áudio gravado no app do celular (POST /audio)

    # ---------- servidor ----------

    def iniciar(self):
        hud = self

        class Pedido(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # sem poluir o terminal

            # ---------- quem pode entrar ----------

            def _por_proxy(self):
                return any(self.headers.get(c) for c in CABECALHOS_DE_PROXY)

            def _local(self):
                # "tailscale serve" entrega os pedidos pelo próprio PC: esses não contam como locais
                return self.client_address[0] in LOCAIS and not self._por_proxy()

            def _token_do_pedido(self):
                consulta = parse_qs(urlsplit(self.path).query).get("t", [""])[0]
                if consulta:
                    return consulta
                biscoito = SimpleCookie(self.headers.get("Cookie", ""))
                return biscoito["jarvis"].value if "jarvis" in biscoito else ""

            def _rede_permitida(self):
                """Rede de casa, Tailscale ou o "tailscale serve" do próprio PC. Internet: nunca."""
                if self._local():
                    return True
                if not hud.celular:
                    return False
                try:
                    ip = ipaddress.ip_address(self.client_address[0])
                except ValueError:
                    return False
                return ip.is_private or ip in REDE_TAILSCALE or self.client_address[0] in LOCAIS

            def _autorizado(self):
                if self._local():
                    return True
                if not self._rede_permitida():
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

                # Painel do modo combate (dados da partida de LoL): só o próprio PC vê
                if caminho == "/combate.json":
                    if not self._local():
                        return self._negar()
                    try:
                        from ferramentas import lol

                        dados = lol.dados_combate()
                    except Exception:
                        dados = {"em_jogo": False}
                    corpo = json.dumps(dados).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(corpo)))
                    self.end_headers()
                    self.wfile.write(corpo)
                    return

                # Microfones do PC (para escolher no HUD): só o próprio PC vê
                if caminho == "/microfones":
                    if not self._local():
                        return self._negar()
                    try:
                        from ferramentas import microfone

                        escolhido = microfone.atual()
                        lista = [{"numero": m["numero"], "nome": m["nome"],
                                  "em_uso": microfone._e_o_atual(m, escolhido)} for m in microfone.microfones()]
                    except Exception:
                        lista = []
                    corpo = json.dumps({"microfones": lista}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(corpo)))
                    self.end_headers()
                    self.wfile.write(corpo)
                    return

                # Informações e QR code do celular: só o próprio PC vê
                if caminho.startswith("/celular"):
                    if not self._local():
                        return self._negar()
                    url = hud.url_celular()
                    fora = hud.url_celular_fora()
                    if "fora=1" in self.path and fora:
                        url = fora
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
                    return self._json({"ativo": bool(url), "url": url, "fora": bool(fora)})

                if caminho in PUBLICOS and self._rede_permitida():
                    return self._arquivo(caminho)  # ícones e manifesto do app: nada de secreto

                if not self._autorizado():
                    return self._negar()

                # Primeiro acesso do celular (link do QR com ?t=...): guarda a chave num cookie
                if not self._local() and "t=" in self.path:
                    self.send_response(302)
                    # SameSite=Lax: o link aberto pela câmera (vindo de "fora") ainda leva o cookie,
                    # mas outros sites continuam sem conseguir mandar comandos (POST) pro Jarvis.
                    seguro = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                    self.send_header("Set-Cookie", f"jarvis={hud.token}; Max-Age=31536000; Path=/; "
                                                   f"HttpOnly; SameSite=Lax{seguro}")
                    self.send_header("Location", "/")
                    self.end_headers()
                    return

                if caminho.startswith("/eventos"):
                    return hud._transmitir(self)
                if caminho == "/historico.json":  # painel web: últimos 30 dias
                    try:
                        from ferramentas import semana

                        return self._json({"dias": semana.historico(30)})
                    except Exception:
                        return self._json({"dias": []})
                if caminho == "/protocolos.json":  # painel web: botões dos protocolos
                    try:
                        from ferramentas import protocolos

                        lista = [{"chave": k, "nome": v.get("nome") or k} for k, v in protocolos.carregar().items()]
                    except Exception:
                        lista = []
                    return self._json({"protocolos": lista})
                if caminho == "/push/chave":
                    try:
                        from . import push

                        return self._json({"chave": push.chave_publica()})
                    except Exception:  # biblioteca faltando etc.: sem avisos, mas o HUD segue
                        self.send_error(503)
                        return
                if caminho == "/":
                    caminho = "/index.html"
                if caminho == "/painel":  # o painel React usa caminhos relativos: precisa da barra no fim
                    self.send_response(301)
                    self.send_header("Location", "/painel/")
                    self.end_headers()
                    return
                if caminho.endswith("/"):
                    caminho += "index.html"
                return self._arquivo(caminho)

            def _arquivo(self, caminho):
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
                if self.path == "/audio":
                    # Áudio gravado no app do celular: o PC transcreve com o Whisper e executa
                    tamanho = int(self.headers.get("Content-Length", 0))
                    if not hud.ao_audio or not 0 < tamanho <= LIMITE_AUDIO:
                        self.send_response(503 if not hud.ao_audio else 413)
                        self.end_headers()
                        return
                    dados = self.rfile.read(tamanho)
                    self.send_response(202)
                    self.end_headers()
                    threading.Thread(target=hud.ao_audio, args=(dados,), daemon=True).start()
                    return
                if self.path == "/push/inscrever":
                    from . import push

                    tamanho = min(int(self.headers.get("Content-Length", 0)), 8000)
                    try:
                        ok = push.inscrever(json.loads(self.rfile.read(tamanho) or b"{}"))
                    except ValueError:
                        ok = False
                    self.send_response(204 if ok else 400)
                    self.end_headers()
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

    def url_celular_fora(self):
        """Link HTTPS pelo Tailscale (funciona em casa e fora). None se não estiver configurado."""
        if not self.celular or not self.porta:
            return None
        agora = time.monotonic()
        if getattr(self, "_fora_cache", None) is None or agora - self._fora_cache[0] > 60:
            self._fora_cache = (agora, url_tailscale(self.porta))
        base = self._fora_cache[1]
        return f"{base}/?t={self.token}" if base else None

    def _transmitir(self, pedido):
        fila = queue.Queue()
        pedido.send_response(200)
        pedido.send_header("Content-Type", "text/event-stream; charset=utf-8")
        pedido.send_header("Cache-Control", "no-store")
        pedido.end_headers()

        # quem acabou de abrir a página recebe o estado atual e a conversa até aqui
        iniciais = [self._estado, *self._historico]
        if getattr(self, "_persona", None):
            iniciais.insert(0, self._persona)
        if self._telemetria:
            iniciais.append(self._telemetria)
        if self._timers:
            iniciais.append(self._timers)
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
        elif tipo == "timers":
            self._timers = evento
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

    def persona(self, titulo):
        self._persona = {"tipo": "persona", "titulo": titulo}
        self.emitir("persona", titulo=titulo)

    def chegada(self):
        """'Estou em casa': o HUD toca a sequência de inicialização."""
        self.emitir("chegada")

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

    def enfileirar_comando(self, texto):
        """Coloca um comando na fila, como se tivesse sido digitado."""
        if texto and texto.strip():
            self._comandos.put(texto.strip()[:500])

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
