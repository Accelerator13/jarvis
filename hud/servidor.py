"""
Servidor local do HUD.

- Serve a página (hud/web) em http://127.0.0.1:<porta>/
- Manda eventos em tempo real pra página via Server-Sent Events (/eventos)
- Recebe comandos digitados na página (POST /comando)

Só aceita conexões do próprio PC (127.0.0.1).
"""

import json
import mimetypes
import queue
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PASTA_WEB = (Path(__file__).parent / "web").resolve()

TEXTOS_ESTADO = {
    "iniciando": "Inicializando sistemas",
    "aguardando": 'Diga "Hey Jarvis"',
    "ouvindo": "Ouvindo",
    "transcrevendo": "Processando sua voz",
    "pensando": "Pensando",
    "falando": "Respondendo",
}


class Hud:
    def __init__(self, porta=8765):
        self.porta_desejada = porta
        self.porta = None
        self._clientes = set()
        self._trava = threading.Lock()
        self._comandos = queue.Queue()
        self._estado = {"tipo": "estado", "estado": "iniciando", "texto": TEXTOS_ESTADO["iniciando"]}
        self._historico = deque(maxlen=80)
        self._telemetria = None
        self._ultimo_nivel = 0.0
        self.ao_ativar = None  # o modo voz registra aqui: começa a ouvir sem "Hey Jarvis"

    # ---------- servidor ----------

    def iniciar(self):
        hud = self

        class Pedido(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # sem poluir o terminal

            def do_GET(self):
                if self.path.startswith("/eventos"):
                    return hud._transmitir(self)
                caminho = self.path.split("?")[0]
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
                if self.path == "/ativar":
                    hud.pedir_ativacao()
                    self.send_response(204)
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

        for porta in (self.porta_desejada, 0):  # se a porta estiver ocupada, usa qualquer uma livre
            try:
                self._servidor = ThreadingHTTPServer(("127.0.0.1", porta), Pedido)
                break
            except OSError:
                continue
        self._servidor.daemon_threads = True
        self.porta = self._servidor.server_address[1]
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.porta}/"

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
        elif tipo in ("usuario", "resposta", "ferramenta", "aviso"):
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
