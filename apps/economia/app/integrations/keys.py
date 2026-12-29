"""As chaves dos serviços de preço, e a recusada."""
import hashlib
import os
import re

from data import files as data_files
import settings
from shared import safe_files


def segredos():
    d = data_files.ler_json(settings.SEGREDOS, {}) or {}
    return d if isinstance(d, dict) else {}


# A chave que o serviço recusou no último teste ou numa busca. Fica a frase e a marca de qual chave era, nunca a chave: com outra chave guardada, a
# recusa não vale mais.
RECUSADAS = os.path.join(settings.DATA, "chaves_recusadas.json")
CHAVE_RECUSADA = re.compile(r"recusou (a chave|o App ID|a assinatura|o pedido)|não reconheceu|venceu ou foi cancelada|congelada|não tem acesso")
SERVICOS = {"serpapi": "O SerpApi", "shopee": "A Shopee", "aliexpress": "O AliExpress"}


def _marca_da_chave(serv):
    s = segredos().get(serv)
    partes = [str(s.get(k) or "") for k in ("key", "token", "app_id", "app_key", "secret")] if isinstance(s, dict) else []
    return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()[:16] if any(partes) else ""


def recusa_da_chave(serv):
    """{"recusada": a frase} da chave guardada que o serviço recusou; {} nas outras."""
    r = (data_files.ler_json(RECUSADAS, {}) or {}).get(serv)
    return {"recusada": str(r.get("msg") or "")} if isinstance(r, dict) and r.get("de") and r["de"] == _marca_da_chave(serv) else {}


def anota_recusa(serv, teste):
    """O resultado {ok, msg} de um teste. A falha que não é da chave (a rede, a consulta) não muda nada."""
    msg = str(teste.get("msg") or "")
    recusou = not teste.get("ok") and CHAVE_RECUSADA.search(msg)
    if not recusou and not teste.get("ok") and not msg.startswith(("A chave vale", "A chave funciona")):
        return
    with safe_files.trava(RECUSADAS):
        d = data_files.ler_json(RECUSADAS, {}) or {}
        novo = {k: v for k, v in d.items() if k != serv}
        if recusou:
            novo[serv] = {"de": _marca_da_chave(serv), "msg": msg}
        if novo != d:
            data_files.gravar_json(RECUSADAS, novo)


# Gravar, trocar, apagar ou conectar uma chave da casa é só de quem administra. Testar a que está guardada e as opções (onde o SerpApi é usado, o
# Para reconhecer o mesmo produto) continuam de todos
COM_CHAVE = ("shopee", "aliexpress", "serpapi", "google", "brave", "ml", "instagram", "tomtom", "google_limites", "tomtom_limites")


def mexe_nas_chaves(dado):
    """O PUT do /api/integracoes muda uma chave da casa? Junto com uma opção também conta: recusa o pedido inteiro, e nada se perde calado."""
    sp = dado.get("serpapi")
    so_opcoes = isinstance(sp, dict) and bool(sp) and set(sp) <= {"amazon", "shopping", "ml"}
    return any(s in dado and not (s == "serpapi" and so_opcoes) for s in COM_CHAVE)


def grava_segredos(d):
    data_files.gravar_json(settings.SEGREDOS, d, modo=0o600)
