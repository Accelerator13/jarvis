"""
Notificações no celular (Web Push), mesmo com o app do Jarvis fechado.

Funciona quando o celular abre o HUD pelo endereço HTTPS do Tailscale e instala o app
(Adicionar à tela inicial). O PC precisa estar ligado e com o Jarvis aberto para mandar.

Arquivos (ficam só no PC, fora do Git):
    push_chave.pem         -> chave que assina as notificações (VAPID)
    push_inscricoes.json   -> os aparelhos que ativaram os avisos
"""

import base64
import json
import os
import threading
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
ARQ_CHAVE = PASTA / "push_chave.pem"
ARQ_INSCRICOES = PASTA / "push_inscricoes.json"
# O padrão Web Push pede um contato de quem manda (vai junto, assinado, para o serviço de push)
CONTATO = os.getenv("JARVIS_PUSH_CONTATO", "mailto:jarvis@users.noreply.github.com")
_trava = threading.Lock()


def _vapid():
    from py_vapid import Vapid02

    if ARQ_CHAVE.exists():
        return Vapid02.from_file(str(ARQ_CHAVE))
    chave = Vapid02()
    chave.generate_keys()
    chave.save_key(str(ARQ_CHAVE))
    return chave


def chave_publica():
    """Chave pública em base64url, no formato que o navegador pede (applicationServerKey)."""
    from cryptography.hazmat.primitives import serialization

    bruta = _vapid().public_key.public_bytes(serialization.Encoding.X962,
                                             serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(bruta).rstrip(b"=").decode()


def _ler():
    try:
        dados = json.loads(ARQ_INSCRICOES.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except (OSError, ValueError):
        return []


def _salvar(lista):
    ARQ_INSCRICOES.write_text(json.dumps(lista, indent=1), encoding="utf-8")


def inscrever(inscricao):
    """Guarda o aparelho que ativou os avisos. Devolve True se a inscrição for válida."""
    if not isinstance(inscricao, dict):
        return False
    endpoint = inscricao.get("endpoint", "")
    chaves = inscricao.get("keys") or {}
    if not endpoint.startswith("https://") or not chaves.get("p256dh") or not chaves.get("auth"):
        return False
    limpa = {"endpoint": endpoint, "keys": {"p256dh": chaves["p256dh"], "auth": chaves["auth"]}}
    with _trava:
        lista = [i for i in _ler() if i.get("endpoint") != endpoint]
        lista.append(limpa)
        _salvar(lista)
    return True


def tem_aparelhos():
    return bool(_ler())


def enviar(titulo, texto):
    """Manda a notificação para todos os aparelhos inscritos. Devolve quantos receberam."""
    lista = _ler()
    if not lista:
        return 0
    from pywebpush import WebPushException, webpush

    chave = _vapid()
    dados = json.dumps({"titulo": titulo, "texto": texto}, ensure_ascii=False)
    entregues, vencidas = 0, []
    for inscricao in lista:
        try:
            webpush(inscricao, data=dados, vapid_private_key=chave, vapid_claims={"sub": CONTATO},
                    ttl=3600, timeout=10)
            entregues += 1
        except WebPushException as erro:
            status = getattr(getattr(erro, "response", None), "status_code", None)
            if status in (404, 410):  # o aparelho desativou os avisos ou desinstalou o app
                vencidas.append(inscricao["endpoint"])
        except Exception:
            pass
    if vencidas:
        with _trava:
            _salvar([i for i in _ler() if i.get("endpoint") not in vencidas])
    return entregues


def enviar_em_segundo_plano(titulo, texto):
    if tem_aparelhos():
        threading.Thread(target=enviar, args=(titulo, texto), daemon=True).start()
