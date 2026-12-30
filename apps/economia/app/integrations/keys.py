"""As chaves dos serviços de preço, e a recusada."""
import hashlib
import os
import re

from data import files as data_files
import settings
from shared import safe_files


def secret_keys():
    d = data_files.read_json(settings.SECRETS, {}) or {}
    return d if isinstance(d, dict) else {}


# A chave que o serviço recusou no último teste ou numa busca. Fica a frase e a marca de qual chave era, nunca a chave: com outra chave guardada, a
# recusa não vale mais.
REFUSED_LIST = os.path.join(settings.DATA, "chaves_recusadas.json")
REFUSED_KEY = re.compile(r"recusou (a chave|o App ID|a assinatura|o pedido)|não reconheceu|venceu ou foi cancelada|congelada|não tem acesso")
SERVICE_LIST = {"serpapi": "O SerpApi", "shopee": "A Shopee", "aliexpress": "O AliExpress"}


def _key_brand(serv):
    s = secret_keys().get(serv)
    parts = [str(s.get(k) or "") for k in ("key", "token", "app_id", "app_key", "secret")] if isinstance(s, dict) else []
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16] if any(parts) else ""


def key_refusal(serv):
    """{"recusada": a frase} da chave guardada que o serviço recusou; {} nas outras."""
    r = (data_files.read_json(REFUSED_LIST, {}) or {}).get(serv)
    return {"recusada": str(r.get("msg") or "")} if isinstance(r, dict) and r.get("de") and r["de"] == _key_brand(serv) else {}


def note_refusal(serv, teste):
    """O resultado {ok, msg} de um teste. A falha que não é da chave (a rede, a consulta) não muda nada."""
    msg = str(teste.get("msg") or "")
    refused = not teste.get("ok") and REFUSED_KEY.search(msg)
    if not refused and not teste.get("ok") and not msg.startswith(("A chave vale", "A chave funciona")):
        return
    with safe_files.lock(REFUSED_LIST):
        d = data_files.read_json(REFUSED_LIST, {}) or {}
        new_item = {k: v for k, v in d.items() if k != serv}
        if refused:
            new_item[serv] = {"de": _key_brand(serv), "msg": msg}
        if new_item != d:
            data_files.write_json(REFUSED_LIST, new_item)


# Gravar, trocar, apagar ou conectar uma chave da casa é só de quem administra. Testar a que está guardada e as opções (onde o SerpApi é usado, o
# Para reconhecer o mesmo produto) continuam de todos
WITH_KEY = ("shopee", "aliexpress", "serpapi", "google", "brave", "ml", "instagram", "tomtom", "google_limites", "tomtom_limites")


def touches_keys(datum):
    """O PUT do /api/integracoes muda uma chave da casa? Junto com uma opção também conta: recusa o pedido inteiro, e nada se perde calado."""
    sp = datum.get("serpapi")
    options_only = isinstance(sp, dict) and bool(sp) and set(sp) <= {"amazon", "shopping", "ml"}
    return any(s in datum and not (s == "serpapi" and options_only) for s in WITH_KEY)


def write_secrets(d):
    data_files.write_json(settings.SECRETS, d, mode=0o600)
