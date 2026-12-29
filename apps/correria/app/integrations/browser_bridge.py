"""O Chrome virtual para o InventarIA e o endereço da tela."""
import hashlib
import json
import os
import re
from datetime import datetime

from integrations import gov_mailbox
import context
from data import store
from integrations import home_assistant
from services import config, public_door
import settings
from shared import app_link
import contextlib

# ---------- Ponte do Chrome virtual para o InventarIA (share/correria/chrome.json, sem segredo) ----------
TELA_ARQ = os.path.join(settings.DATA_DIR, "tela.txt")
INGRESS_SELF_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")
_TELA_SELF = None


def tela_correria():
    """Endereço do CorrerIA no navegador (/api/hassio_ingress/<token>) para outros apps da mesma origem embutirem /chrome/."""
    global _TELA_SELF
    if _TELA_SELF is None:
        try:
            with open(TELA_ARQ, encoding="utf-8") as f:
                t = f.read().strip().rstrip("/")
            _TELA_SELF = t if INGRESS_SELF_RE.match(t) else ""
        except OSError:
            _TELA_SELF = ""
    if not _TELA_SELF and settings.TOKEN:
        try:
            u = str(public_door.supervisor_get("/addons/self/info").get("ingress_url") or "").strip().rstrip("/")
            if INGRESS_SELF_RE.match(u):
                _TELA_SELF = u
                store.gravar_arquivo(TELA_ARQ, u)
        except Exception:  # noqa: BLE001
            pass
    return _TELA_SELF


def notar_tela(cab):
    """O endereço da tela no navegador, do ingress. O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, com o mesmo endereço. Com os dois, vale o
    X-Ingress-Path: um Home Assistant mais velho deixa passar o outro como o navegador mandou."""
    global _TELA_SELF
    cab = cab or {}
    t = str(cab.get("X-Ingress-Path") or cab.get("X-Forwarded-Prefix") or "").strip().rstrip("/")
    if t and INGRESS_SELF_RE.match(t) and t != _TELA_SELF:
        _TELA_SELF = t
        with contextlib.suppress(OSError):
            store.gravar_arquivo(TELA_ARQ, t)
        publicar_chrome()


def quem_tem_nota():
    """Os logins que podem procurar a nota no Gmail, embaralhados (o chrome.json fica na pasta share, que os outros add-ons
    leem): quem está em Quem recebe, com o Gmail ligado."""
    if not (context.EMAILS.escolhas()["on"] and context.GOOGLE.permite(gov_mailbox.LER)):
        return []
    recebe = set(context.EMAILS.escolhas()["recebe"])
    return sorted(hashlib.sha256(p["usuario"].encode()).hexdigest()[:16] for p in home_assistant.pessoas_ha() if p["id"] in recebe and p.get("usuario"))


def quem_procura_nota(quem):
    """O login (ou a pessoa, person.x) que o InventarIA diz: tem de estar em Quem recebe. O Gmail é dela, e só ela procura nele."""
    if not context.EMAILS.escolhas()["on"]:
        raise ValueError("Ligue os e-mails no CorrerIA, em Mais › Configurações › Integrações › Conta do Google.")
    p = next((p for p in home_assistant.pessoas_ha() if quem and quem in (p.get("usuario"), p["id"])), None)
    if not p or p["id"] not in context.EMAILS.escolhas()["recebe"]:
        raise ValueError("O e-mail ligado no CorrerIA é de outra pessoa.")
    return p["id"]


def nota_mudou():
    """O chrome.json de novo, quando muda quem pode procurar (ligou o Gmail, saiu da conta, mudou o Quem recebe)."""
    d = store.ler_json(os.path.join(settings.SHARE_DIR, "correria", "chrome.json")) or {}
    if d and d.get("nota") != quem_tem_nota():
        publicar_chrome()


def publicar_chrome(c=None):
    """Grava share/correria/chrome.json (sem segredo) para o InventarIA: o Chrome virtual (cupom fiscal NFC-e) e o que mais ele pode pedir aqui."""
    cfg = c or config.ler_config()
    if store.nao_abriu(settings.CONFIG_ARQ):  # O que está publicado continua valendo
        return None
    url, ip_url = app_link.endereco("CORRERIA_URL_INTERNA", settings.PORTA)
    arq = os.path.join(settings.SHARE_DIR, "correria", "chrome.json")
    d = {
        "versao": 1, "url": url, "ip_url": ip_url, "tela": tela_correria(),
        "disponivel": bool(context.CHROME.disponivel()), "ligado": bool(cfg.get("chrome_on")),
        "venda": 1,  # Atende /api/central/venda/* (o InventarIA só mostra o cartão com isto)
        "nota": quem_tem_nota(),  # Atende /api/central/nota/* para estes logins
        "gravado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    try:
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        tmp = f"{arq}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, arq)
        return d
    except OSError:
        return None
