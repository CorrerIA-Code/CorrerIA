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
SCREEN_PATH = os.path.join(settings.DATA_DIR, "tela.txt")
INGRESS_SELF_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")
_SCREEN_SELF = None


def correria_screen():
    """Endereço do CorrerIA no navegador (/api/hassio_ingress/<token>) para outros apps da mesma origem embutirem /chrome/."""
    global _SCREEN_SELF
    if _SCREEN_SELF is None:
        try:
            with open(SCREEN_PATH, encoding="utf-8") as f:
                t = f.read().strip().rstrip("/")
            _SCREEN_SELF = t if INGRESS_SELF_RE.match(t) else ""
        except OSError:
            _SCREEN_SELF = ""
    if not _SCREEN_SELF and settings.TOKEN:
        try:
            u = str(public_door.supervisor_get("/addons/self/info").get("ingress_url") or "").strip().rstrip("/")
            if INGRESS_SELF_RE.match(u):
                _SCREEN_SELF = u
                store.write_file(SCREEN_PATH, u)
        except Exception:  # noqa: BLE001
            pass
    return _SCREEN_SELF


def note_screen(hdr):
    """O endereço da tela no navegador, do ingress. O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, com o mesmo endereço. Com os dois, vale o
    X-Ingress-Path: um Home Assistant mais velho deixa passar o outro como o navegador mandou."""
    global _SCREEN_SELF
    hdr = hdr or {}
    t = str(hdr.get("X-Ingress-Path") or hdr.get("X-Forwarded-Prefix") or "").strip().rstrip("/")
    if t and INGRESS_SELF_RE.match(t) and t != _SCREEN_SELF:
        _SCREEN_SELF = t
        with contextlib.suppress(OSError):
            store.write_file(SCREEN_PATH, t)
        publish_chrome()


def who_has_invoice():
    """Os logins que podem procurar a nota no Gmail, embaralhados (o chrome.json fica na pasta share, que os outros add-ons
    leem): quem está em Quem recebe, com o Gmail ligado."""
    if not (context.EMAILS.choices()["on"] and context.GOOGLE.allows(gov_mailbox.READ)):
        return []
    receives = set(context.EMAILS.choices()["recebe"])
    return sorted(hashlib.sha256(p["usuario"].encode()).hexdigest()[:16] for p in home_assistant.ha_people() if p["id"] in receives and p.get("usuario"))


def who_searches_invoice(who):
    """O login (ou a pessoa, person.x) que o InventarIA diz: tem de estar em Quem recebe. O Gmail é dela, e só ela procura nele."""
    if not context.EMAILS.choices()["on"]:
        raise ValueError("Ligue os e-mails no CorrerIA, em Mais › Configurações › Integrações › Conta do Google.")
    p = next((p for p in home_assistant.ha_people() if who and who in (p.get("usuario"), p["id"])), None)
    if not p or p["id"] not in context.EMAILS.choices()["recebe"]:
        raise ValueError("O e-mail ligado no CorrerIA é de outra pessoa.")
    return p["id"]


def note_changed():
    """O chrome.json de novo, quando muda quem pode procurar (ligou o Gmail, saiu da conta, mudou o Quem recebe)."""
    d = store.read_json(os.path.join(settings.SHARE_DIR, "correria", "chrome.json")) or {}
    if d and d.get("nota") != who_has_invoice():
        publish_chrome()


def publish_chrome(c=None):
    """Grava share/correria/chrome.json (sem segredo) para o InventarIA: o Chrome virtual (cupom fiscal NFC-e) e o que mais ele pode pedir aqui."""
    cfg = c or config.load_config()
    if store.did_not_open(settings.CONFIG_FILE):  # O que está publicado continua valendo
        return None
    url, ip_url = app_link.own_address("CORRERIA_URL_INTERNA", settings.PORT)
    file = os.path.join(settings.SHARE_DIR, "correria", "chrome.json")
    d = {
        "versao": 1, "url": url, "ip_url": ip_url, "tela": correria_screen(),
        "disponivel": bool(context.CHROME.is_available()), "ligado": bool(cfg.get("chrome_on")),
        "venda": 1,  # Atende /api/central/venda/* (o InventarIA só mostra o cartão com isto)
        "nota": who_has_invoice(),  # Atende /api/central/nota/* para estes logins
        "gravado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    try:
        os.makedirs(os.path.dirname(file), exist_ok=True)
        tmp = f"{file}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, file)
        return d
    except OSError:
        return None
