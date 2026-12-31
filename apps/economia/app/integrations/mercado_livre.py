"""O Mercado Livre."""
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text_economia as text
from integrations import keys, web
from matching import barcodes, vocabulary
import settings
from shared import key_domains

# O previsor de categorias do Mercado Livre diz de que tipo é cada produto, pelo nome. O item da lista e cada produto achado ganham uma
# categoria; produto de outra (hambúrguer para "carne moída") sai. Precisa de um app de desenvolvedor do Mercado Livre, autorizado uma vez;
# o EconomIA renova o acesso sozinho. As chaves ficam em segredos.json, e as respostas, em categorias_ml.json (90 dias).
ML_API = os.environ.get("OFERTAS_ML_API", "https://api.mercadolibre.com")
ML_AUTH = os.environ.get("OFERTAS_ML_AUTH", "https://auth.mercadolivre.com.br/authorization")
ML_CATEGORIES = os.path.join(settings.DATA, "categorias_ml.json")
ML_PER_HOUR = 400  # consultas novas por hora, para uma busca não demorar demais (o resto fica para a próxima). Não é o limite dele, que não é publicado: quando é demais, ele responde 429
PAUSE, LONGEST_PAUSE = 600, 6 * 3600  # sem o Retry-After, 10 minutos, e o dobro a cada recusa seguida
_ml_lock = threading.Lock()
_ml = {"cache": None, "mudou": False, "horas": [], "pausa": 0.0, "recusas": 0, "erro": None}


def ml_conf():
    c = keys.secret_keys().get("ml")
    return c if isinstance(c, dict) else {}


def is_ml_enabled():
    c = ml_conf()
    return bool(c.get("app_id") and c.get("secret") and c.get("refresh_token"))


def ml_authorize_url(c=None):
    c = c or ml_conf()
    if not (c.get("app_id") and c.get("url_retorno")):
        return None
    return ML_AUTH + "?" + urllib.parse.urlencode({"response_type": "code", "client_id": c["app_id"], "redirect_uri": c["url_retorno"]})


def _wait_after_429(headers):
    """Os segundos até perguntar de novo: os que o Mercado Livre disse ou, sem eles, cada vez mais."""
    said = str(headers.get("Retry-After") or "")
    wait = int(said) if said.isdigit() and int(said) else PAUSE * 2 ** min(_ml["recusas"], 6)
    _ml["recusas"] += 1
    return min(wait, LONGEST_PAUSE)


def _wait_text(seconds):
    minutes = max(1, round(seconds / 60))
    return f"{minutes} {'minuto' if minutes == 1 else 'minutos'}" if minutes < 60 else f"{round(minutes / 60)} {'hora' if round(minutes / 60) == 1 else 'horas'}"


def ml_request(full_path, data=None, token=None):
    """Chamada à API do Mercado Livre: POST de formulário (dados) ou GET; devolve o JSON ou levanta SearchError."""
    h = {"Accept": "application/json", "User-Agent": "EconomIA (Home Assistant)"}
    if token:
        h["Authorization"] = "Bearer " + token
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    if body is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(ML_API + full_path, data=body, headers=h, method="POST" if body is not None else "GET")
    try:
        with key_domains.open_with_key("mercado_livre", req, timeout=20) as r:
            answer = json.loads(web._read_it(r, 2_000_000).decode("utf-8") or "null")
        _ml["recusas"] = 0
        return answer
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(web._read_it(e, 20000).decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            j = {}
        reason = str((j or {}).get("error") or "")
        msg = str((j or {}).get("message") or (j or {}).get("error_description") or reason or "")[:160]
        if e.code == 429:
            wait = _wait_after_429(e.headers)
            _ml["pausa"] = time.time() + wait
            raise settings.SearchError(f"O Mercado Livre pediu para esperar (consultas demais). Tento de novo em {_wait_text(wait)}.") from e
        if reason == "invalid_grant":
            raise settings.SearchError("O Mercado Livre não aceitou a autorização, que pode ter vencido. Autorize de novo em Mais › Configurações › Integrações › Mais fontes de preço.") from e
        if reason == "invalid_client":
            raise settings.SearchError("O Mercado Livre recusou o App ID ou a chave secreta. Confira em Mais › Configurações › Integrações › Mais fontes de preço.") from e
        raise settings.SearchError(settings.with_reason("O Mercado Livre não respondeu. Tente de novo.", f"erro {e.code}: {msg}")) from e


def ml_store_token(d, app_id=None):
    """Guarda o acesso. app_id: o app que o pediu; apagado ou trocado enquanto o Mercado Livre respondia, o acesso não volta."""
    if not isinstance(d, dict) or not d.get("access_token"):
        raise settings.SearchError("O Mercado Livre não devolveu o acesso.")
    sec = keys.secret_keys()
    c = dict(sec.get("ml") or {})
    if app_id is not None and c.get("app_id") != app_id:
        raise settings.SearchError("As chaves do Mercado Livre mudaram agora. Tente de novo.")
    c.update({"access_token": str(d["access_token"]), "refresh_token": str(d.get("refresh_token") or c.get("refresh_token") or ""),
              "expira": time.time() + max(600, int(d.get("expires_in") or 10800)) - 300})
    sec["ml"] = c
    keys.write_secrets(sec)


def ml_connect(pasted_text):
    """Troca o código da autorização (o endereço inteiro que abriu, ou só o código TG-...) pelo acesso."""
    c = ml_conf()
    if not (c.get("app_id") and c.get("secret") and c.get("url_retorno")):
        raise settings.SearchError("Salve antes o App ID, a chave secreta e a URL de retorno.")
    t = str(pasted_text or "").strip()
    m = re.search(r"[?&#]code=([^&#\s]+)", t)
    code_id = urllib.parse.unquote(m.group(1)) if m else t
    if not re.fullmatch(r"[\w.\-]{6,300}", code_id):
        raise settings.SearchError("Cole o endereço que abriu depois de autorizar (ele tem code=TG-…).")
    with _ml_lock:
        ml_store_token(ml_request("/oauth/token", {"grant_type": "authorization_code", "client_id": c["app_id"], "client_secret": c["secret"],
                                                 "code": code_id, "redirect_uri": c["url_retorno"]}), c["app_id"])


def ml_token():
    """O acesso válido, renovado pelo refresh_token quando vence (o Mercado Livre troca o refresh_token a cada uso)."""
    with _ml_lock:
        c = ml_conf()
        if c.get("access_token") and float(c.get("expira") or 0) > time.time():
            return c["access_token"]
        if not (c.get("refresh_token") and c.get("app_id") and c.get("secret")):
            return None
        try:
            d = ml_request("/oauth/token", {"grant_type": "refresh_token", "client_id": c["app_id"], "client_secret": c["secret"],
                                        "refresh_token": c["refresh_token"]})
        except settings.SearchError as e:
            if "autorização" in str(e) or "recusou" in str(e):  # sem volta: precisa autorizar de novo
                sec = keys.secret_keys()
                x = dict(sec.get("ml") or {})
                if x.get("app_id") == c["app_id"]:
                    for k in ("access_token", "refresh_token", "expira"):
                        x.pop(k, None)
                    sec["ml"] = x
                    keys.write_secrets(sec)
            raise
        ml_store_token(d, c["app_id"])
        return d["access_token"]


def cache_ml():
    if _ml["cache"] is None:
        d = data_files.read_json(ML_CATEGORIES, {}) or {}
        _ml["cache"] = d if isinstance(d, dict) else {}
    return _ml["cache"]


def write_ml():
    with _ml_lock:
        if _ml["mudou"] and _ml["cache"] is not None:
            c = _ml["cache"]
            if len(c) > 8000:  # ficam os mais recentes
                for k in sorted(c, key=lambda k: c[k].get("em", ""))[:len(c) - 8000]:
                    c.pop(k, None)
            data_files.write_json(ML_CATEGORIES, c)
            _ml["mudou"] = False


def ml_predict(title):
    """[{"d": domínio, "c": categoria, "n": nome da categoria}] para o nome, do mais provável para o menos;
    [] se o Mercado Livre não soube; None se não deu para perguntar agora (sem conexão, limite da hora)."""
    k = text.norm(title)[:120]
    if not k:
        return []
    cache = cache_ml()
    ninety = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat(timespec="seconds")
    if k in cache and cache[k].get("em", "") >= ninety:
        return cache[k].get("p") or []
    now_s = time.time()
    _ml["horas"] = [t for t in _ml["horas"] if t > now_s - 3600]
    if now_s < _ml["pausa"] or len(_ml["horas"]) >= ML_PER_HOUR:
        return None
    tok = ml_token()
    if not tok:
        return None
    _ml["horas"].append(now_s)
    d = ml_request("/sites/MLB/domain_discovery/search?" + urllib.parse.urlencode({"limit": 3, "q": str(title)[:150]}), token=tok)
    p = [{"d": str(x.get("domain_id") or ""), "c": str(x.get("category_id") or ""), "n": text.clipped_text(x.get("category_name"), 60) or ""}
         for x in (d if isinstance(d, list) else []) if isinstance(x, dict) and (x.get("domain_id") or x.get("category_id"))]
    with _ml_lock:
        cache[k] = {"p": p, "em": dates.now()}
        _ml["mudou"] = True
    return p


def check_ml(item, names):
    """Para cada nome de produto: True se o Mercado Livre põe o produto numa das categorias do item, False se põe em
    outra (hambúrguer para "carne moída"), None se não dá para saber (sem conexão, sem resposta)."""
    if not names or not is_ml_enabled():
        return [None] * len(names)
    try:
        target = set()
        for a in vocabulary.alternatives(item):
            for x in ml_predict(a) or []:
                target |= {x["d"], x["c"]} - {""}
        if not target:
            return [None] * len(names)
        out = []
        for n in names:
            p = ml_predict(n)
            out.append(None if not p else bool({p[0]["d"], p[0]["c"]} & target))
        _ml["erro"] = None
        return out
    except settings.SearchError as e:
        _ml["erro"] = str(e)
        settings.log(f"Mercado Livre (categorias): {e}")
    except Exception as e:  # noqa: BLE001
        settings.log(f"Mercado Livre (categorias): {e}")
    return [None] * len(names)


def filter_ml(item, cands):
    """Tira os produtos que o Mercado Livre põe em outra categoria, mas só quando ele confirma pelo menos um produto
    na categoria do item: se não confirma nenhum, quem pode estar errado é o palpite para o item, e nada sai.
    O produto achado antes pelo código de barras (o mesmo produto) nunca sai."""
    if not cands or not is_ml_enabled():
        return cands
    ok = check_ml(item, [c.get("nome") or "" for c in cands])
    if True not in ok:
        return cands
    eans = set((barcodes.matched().get(text.norm(item)) or {}).get("eans") or [])
    stays = [c for c, o in zip(cands, ok) if o is not False or (c.get("ean") and c.get("ean") in eans)]
    if len(stays) < len(cands):
        settings.log(f"Mercado Livre (categorias): {len(cands) - len(stays)} produto(s) de outra categoria fora de '{item}' "
            f"({'; '.join(c.get('nome', '')[:40] for c in cands if c not in stays)[:200]})")
    return stays


def testar_ml():
    c = ml_conf()
    if not (c.get("app_id") and c.get("secret")):
        return {"ok": False, "msg": "Falta o App ID ou a chave secreta."}
    if not c.get("refresh_token"):
        return {"ok": False, "msg": "Falta autorizar: toque em Autorizar no Mercado Livre e cole aqui o endereço que abrir."}
    try:
        _ml["pausa"] = 0.0
        a = ml_request("/sites/MLB/domain_discovery/search?" + urllib.parse.urlencode({"limit": 1, "q": "Carne moída bovina de primeira 500 g"}), token=ml_token())
        b = ml_request("/sites/MLB/domain_discovery/search?" + urllib.parse.urlencode({"limit": 1, "q": "Hambúrguer bovino congelado 672 g"}), token=ml_token())
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.with_reason(settings.NO_TESTING, f"Mercado Livre: {e}")}
    na = (a[0].get("category_name") if isinstance(a, list) and a else None) or "?"
    nb = (b[0].get("category_name") if isinstance(b, list) and b else None) or "?"
    return {"ok": True, "msg": f"Conectado. Teste: carne moída → {na}; hambúrguer → {nb}."}
