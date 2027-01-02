"""Os encartes que as lojas postam no Instagram."""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from flyers import store_site, weekly
from helpers import dates, text_economia as text
from integrations import keys, web
from search import answers
from services import options, shopping_list
import settings
import state
from shared import api_versions, key_domains

# Os encartes que as lojas postam no Instagram, pela API oficial (Business Discovery): com uma conta profissional ligada a uma página do
# Facebook e uma chave da Meta, o app lê os posts públicos das contas comerciais. Post de oferta (pela legenda) dos últimos dias é lido uma
# vez pela IA de fotos e guardado até vencer. Raspar o Instagram sem a API não é permitido.
GRAPH = os.environ.get("OFERTAS_GRAPH", "https://graph.facebook.com/{v}")  # a versão vem da tabela (shared/api_versions.py)
INSTAGRAM = os.path.join(settings.DATA, "instagram.json")
INSTA_DAYS = 8
PAGES_STOP = 100  # só contra uma resposta que nunca acaba
MAX_NEW_INSTA = 3
OFFER_CAPTION = re.compile(r"(?i)(oferta|promo|encarte|v[aá]lid|imbat|pre[cç]o|desconto|sald[aã]o|show de|feir[aã]o|"
                            r"ter[cç]a|quarta|quinta|sexta|fim de semana|semana|R\$|a[cç]ougue|hortifr|leve \d)")


def insta_key():
    i = keys.secret_keys().get("instagram") or {}
    return str(i.get("token") or "").strip() or None, str(i.get("ig_id") or "").strip() or None


def insta_ready():
    t, ig = insta_key()
    return bool(t and ig)


def insta_handle(u):
    """"https://www.instagram.com/mercado_boidourado/" ou "@mercado_boidourado" → "mercado_boidourado"."""
    t = str(u or "").strip()
    m = re.search(r"instagram\.com/([A-Za-z0-9._]{2,30})", t) or re.match(r"^@([A-Za-z0-9._]{2,30})$", t)
    if not m or m.group(1).lower() in ("p", "reel", "reels", "explore", "stories", "accounts", "tv"):
        return None
    return m.group(1).lower().rstrip(".")


EXPIRED = "venceu ou foi cancelada"
NOT_BUSINESS = "conta não encontrada ou não é comercial (a API só lê contas comerciais e de criador)"  # a única recusa que é da conta da loja


STOPS = (EXPIRED, "pediu para esperar", "não tem as permissões")  # é da chave: as outras lojas ouviriam o mesmo


def graph_get(full_path, params, token, timeout=25):
    q = urllib.parse.urlencode(dict(params, access_token=token))
    req = urllib.request.Request(f"{api_versions.address('meta_graph', GRAPH)}/{full_path.lstrip('/')}?{q}", headers={"Accept": "application/json"})
    try:
        with key_domains.open_with_key("meta", req, timeout=timeout) as r:
            return json.loads(web._read_it(r, 6_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(web._read_it(e, 100_000).decode("utf-8") or "{}").get("error") or {}
        except (ValueError, OSError):
            err = {}
        c, msg = err.get("code"), str(err.get("message") or "")
        if c == 190:
            raise settings.SearchError(f"A chave do Instagram {EXPIRED}. Gere outra e cole em Mais › Configurações › Integrações › Mais fontes de preço.") from e
        if c in (4, 17, 32, 613):
            raise settings.SearchError("O Instagram pediu para esperar (limite de consultas). Tento de novo mais tarde.") from e
        if c == 110 or err.get("error_subcode") == 2207013 or "cannot find user" in msg.lower():
            raise settings.SearchError(NOT_BUSINESS) from e
        if c in (10, 200) or "permission" in msg.lower():
            raise settings.SearchError("a chave não tem as permissões instagram_basic, instagram_manage_insights, pages_show_list e pages_read_engagement") from e
        raise settings.SearchError(settings.with_reason("O Instagram recusou o pedido. Veja o motivo no Registro do EconomIA.", f"{e.code}: {msg}")) from e


def insta_account(token):
    """A conta profissional do Instagram ligada a uma página do Facebook da chave: (id, usuário)."""
    after = ""
    for _ in range(PAGES_STOP):
        d = graph_get("me/accounts", {"fields": "name,instagram_business_account{id,username}", "limit": 50, **({"after": after} if after else {})}, token)
        for pg in d.get("data") or []:
            ig = pg.get("instagram_business_account") or {}
            if ig.get("id"):
                return ig["id"], ig.get("username")
        paging = d.get("paging") if isinstance(d.get("paging"), dict) else {}
        after = ((paging.get("cursors") or {}).get("after") or "") if paging.get("next") else ""
        if not after:
            break
    return None, None


def insta_validity(token):
    try:
        d = (graph_get("debug_token", {"input_token": token}, token, timeout=15).get("data") or {})
    except settings.SearchError:
        return ""
    exp = d.get("data_access_expires_at") if not d.get("expires_at") else d.get("expires_at")
    if d.get("expires_at") == 0:
        return " A chave não vence."
    if exp:
        day = dates.br_date(dates.house_day(int(exp)))
        return f" A chave vale até {day}."
    return ""


def testar_instagram():
    token, ig = insta_key()
    if not token:
        return {"ok": False, "msg": "Falta a chave do Instagram."}
    try:
        user_id = (keys.secret_keys().get("instagram") or {}).get("usuario")
        if not ig:
            ig, user_id = insta_account(token)
            if not ig:
                return {"ok": False, "msg": "A chave funciona, mas não achei conta profissional do Instagram ligada a uma página do Facebook. "
                                            "Ligue a conta à página (no app do Instagram: Configurações › Central de contas) e gere a chave de novo."}
            sec = keys.secret_keys()
            sec["instagram"] = dict(sec.get("instagram") or {}, ig_id=ig, usuario=user_id)
            keys.write_secrets(sec)
        d = graph_get(ig, {"fields": "business_discovery.username(instagram){username,media_count}"}, token)
        if not (d.get("business_discovery") or {}).get("username"):
            return {"ok": False, "msg": "O Instagram não respondeu como esperado."}
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.with_reason(settings.NO_TESTING, f"Instagram: {e}")}
    return {"ok": True, "msg": f"Pronta: conta @{user_id or '?'}. Consigo ler os posts das contas comerciais das lojas." + insta_validity(token)}


def insta_posts(handle, cache, force=False):
    """Posts recentes de uma conta comercial: (posts, erro). O que o Instagram disse da conta vale por 12 horas; o erro da chave e a falta de resposta, não: com
    outra chave, a loja continuava sem ser lida."""
    token, ig = insta_key()
    accounts = cache.setdefault("contas", {})
    c = accounts.get(handle) or {}
    half_day = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds")
    if c.get("em", "") >= half_day and not force and c.get("erro") in (None, NOT_BUSINESS):
        return c.get("posts") or [], c.get("erro")
    fields = ("business_discovery.username(" + handle + "){username,media.limit(12)"
              "{id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}}}")
    try:
        d = graph_get(ig, {"fields": fields}, token)
        posts = (((d.get("business_discovery") or {}).get("media") or {}).get("data") or [])
        accounts[handle] = {"em": dates.now(), "posts": posts}
        if keys.key_refusal("instagram"):
            keys.note_refusal("instagram", {"ok": True})
        return posts, None
    except settings.SearchError as e:
        if EXPIRED in str(e):
            keys.note_refusal("instagram", {"ok": False, "msg": str(e)})  # o cartão e a busca dizem, até entrar outra chave
        if str(e) == NOT_BUSINESS:
            accounts[handle] = {"em": dates.now(), "posts": [], "erro": str(e)}
        return [], str(e)
    except (OSError, ValueError) as e:  # sem conexão ou a resposta cortada: a próxima busca pergunta de novo, e os encartes já lidos continuam
        return [], settings.with_reason("o Instagram não respondeu", f"@{handle}: {e}")


def flyer_posts(posts):
    """Posts de oferta dos últimos dias, pela legenda: [{id, url, de, imgs, legenda}]."""
    limit = (datetime.fromisoformat(dates.today_br()) - timedelta(days=INSTA_DAYS)).date().isoformat()
    out = []
    for p in posts:
        if not isinstance(p, dict) or p.get("media_type") not in ("IMAGE", "CAROUSEL_ALBUM"):
            continue
        ts = dates.day_of(p.get("timestamp"))
        if not ts or ts < limit or not OFFER_CAPTION.search(str(p.get("caption") or "")):
            continue
        if p["media_type"] == "IMAGE":
            imgs = [p.get("media_url")]
        else:
            imgs = [c.get("media_url") for c in ((p.get("children") or {}).get("data") or []) if c.get("media_type") == "IMAGE"]
        imgs = [u for u in imgs if text.url_ok(u)]
        if imgs:
            out.append({"id": str(p.get("id")), "url": p.get("permalink"), "de": ts, "imgs": imgs, "legenda": str(p.get("caption") or "")[:400]})
    return out


def instagram_stores(cfg, cats=None, categories=None):
    """As lojas que você acompanha e que têm Instagram (do mapa ou informado por você): [{nome, categoria, handle}]."""
    stores_cfg = cfg.get("lojas") or {}
    ignore, keep = set(stores_cfg.get("ignorar") or []), set(stores_cfg.get("manter") or [])
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    out, seen_items = [], set()
    for a in stores_cfg.get("adicionar") or []:
        h = insta_handle(a.get("site")) if isinstance(a, dict) else None
        if h and h not in seen_items and (cats is None or a.get("categoria") in cats):
            seen_items.add(h)
            out.append({"nome": text.clipped_text(a.get("nome"), 60).split(",")[0].strip(), "categoria": a.get("categoria") or "mercados", "handle": h})
    if categories is None:
        categories = (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []
    for c in categories:
        if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops") or (cats and c["id"] not in cats):
            continue
        names = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid, d = l.get("rede"), l.get("distancia_km")
            h = insta_handle(l.get("social")) or insta_handle(l.get("instagram_perfil"))
            if not h or h in seen_items or not names.get(rid) or rid in ignore or (isinstance(d, (int, float)) and d > radius and rid not in keep):
                continue
            seen_items.add(h)
            out.append({"nome": names[rid], "categoria": c["id"], "handle": h})
    return out


def instagram_result(store, p, r, cfg):
    cat, partial = weekly.flyer_result(store, {"url": p["url"], "ate": p.get("ate")}, r, cfg)
    for l in cat["lojas"]:
        l["fontes"] = ["Instagram"]
        l["instagram"] = l.pop("folheto", None) or p["url"]
        l["instagram_ate"] = l.pop("folheto_ate", None)
        l.pop("folheto_lidas", None)
    return cat, partial


def _cleans(read_set, today):
    """Sai o encarte que venceu, pelo dia em que vence: pelo dia da leitura, o do mês inteiro sumia no décimo. O vencido espera o post envelhecer: antes, a IA o
    leria de novo."""
    oldest = (datetime.fromisoformat(today) - timedelta(days=INSTA_DAYS)).date().isoformat()
    stale = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds")
    for k in [k for k, v in read_set.items() if (v["ate"] < today if v.get("ate") else v.get("lido_em", "") < stale) and (v.get("de") or "") < oldest]:
        read_set.pop(k)


def _reads_post(store, p, cfg, today):
    """A IA lê o encarte de um post: a linha do guardado, ou None quando as imagens não abriram."""
    data = []
    for u in p["imgs"]:
        try:
            data.append(web.download(u, 8_000_000))
        except Exception:  # noqa: BLE001
            continue
    if not data:
        return None
    state.SEARCH["etapa"] = "Instagram · " + store["nome"] + " (lendo o encarte)"
    r = requests.ai_with_files(usage.task_ai("encarte"), store_site.flyer_instructions(dict(store, site=p["url"]), "Legenda do post: " + p["legenda"], len(data), cfg), data)
    r, names = r if isinstance(r, dict) else {}, shopping_list.list_names(cfg)
    r["lista"] = [dict({k: v for k, v in it.items() if k != "item"}, produto=shopping_list.match_item(it, names))
                  for it in r.get("lista") or [] if isinstance(it, dict) and shopping_list.match_item(it, names)]
    until = dates.data_ok(r.get("validade"))
    empty, expired = not [o for o in r.get("ofertas") or [] if isinstance(o, dict)], bool(until and until < today)
    settings.log(f"Instagram de {store['nome']}: post de {p['de']} " + ("sem ofertas" if empty else "vencido" if expired else f"{len(r.get('ofertas') or [])} oferta(s)"))
    return {"handle": store["handle"], "loja": store["nome"], "url": p["url"], "de": p["de"],
            "ate": until or (datetime.fromisoformat(p["de"]) + timedelta(days=7)).date().isoformat(), "lido_em": dates.now(), "r": None if empty or expired else r}


def search_instagram(cfg, cats, already, read=True, max_new=MAX_NEW_INSTA):
    """Encartes que as lojas postaram no Instagram. Devolve [(categoria, parcial)]."""
    if not insta_ready() or not options.option("folhetos", cfg):
        return []
    stores = instagram_stores(cfg, cats)
    if not stores:
        return []
    skip = {text.norm(n) for v in (already or {}).values() for n in v}
    today, out, new_ones, asks, silent = dates.today_br(), [], 0, read and options.is_ai_enabled(cfg), 0
    cache = data_files.read_json(INSTAGRAM, {}) or {}
    read_set = cache.setdefault("lidos", {})
    _cleans(read_set, today)
    for store in stores:
        if text.norm(store["nome"]) in skip:
            continue  # já tem preço pelo site
        for v in read_set.values():
            if v.get("handle") == store["handle"] and v.get("r") and (v.get("ate") or "9999") >= today:
                out.append(instagram_result(store, {"url": v.get("url"), "ate": v.get("ate")}, v["r"], cfg))
        if not asks or new_ones >= max_new:
            continue
        state.SEARCH["etapa"] = "Instagram · " + store["nome"]
        posts, error = insta_posts(store["handle"], cache)
        if error:
            settings.log(f"Instagram de {store['nome']} (@{store['handle']}): {error}")
            if error != NOT_BUSINESS and EXPIRED not in error:  # a chave vencida tem o aviso dela
                answers.note_unanswered("Instagram", answers.FLYERS_WAIT)
            silent += error != NOT_BUSINESS
            asks = silent < 2 and not any(t in error for t in STOPS)
            continue
        for p in flyer_posts(posts):
            if p["id"] in read_set or new_ones >= max_new:
                continue
            try:
                row = _reads_post(store, p, cfg, today)
            except settings.SearchError as e:
                settings.log(f"Instagram de {store['nome']}: {e}")
                answers.note_unanswered(answers.AI, answers.FLYERS_WAIT)
                break
            if not row:
                continue
            new_ones += 1
            read_set[p["id"]] = row
            data_files.write_json(INSTAGRAM, cache)
            if row["r"]:
                out.append(instagram_result(store, dict(p, ate=row["ate"]), row["r"], cfg))
    data_files.write_json(INSTAGRAM, cache)
    return out
