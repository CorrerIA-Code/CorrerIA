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
from services import options, shopping_list
import settings
import state
from shared import api_versions

# Os encartes que as lojas postam no Instagram, pela API oficial (Business Discovery): com uma conta profissional ligada a uma página do
# Facebook e uma chave da Meta, o app lê os posts públicos das contas comerciais. Post de oferta (pela legenda) dos últimos dias é lido uma
# vez pela IA de fotos e guardado até vencer. Raspar o Instagram sem a API não é permitido.
GRAPH = os.environ.get("OFERTAS_GRAPH", "https://graph.facebook.com/{v}")  # a versão vem da tabela (shared/api_versions.py)
INSTAGRAM = os.path.join(settings.DATA, "instagram.json")
INSTA_DIAS = 8
MAX_INSTA_NOVOS = 3
LEGENDA_OFERTA = re.compile(r"(?i)(oferta|promo|encarte|v[aá]lid|imbat|pre[cç]o|desconto|sald[aã]o|show de|feir[aã]o|"
                            r"ter[cç]a|quarta|quinta|sexta|fim de semana|semana|R\$|a[cç]ougue|hortifr|leve \d)")


def insta_chave():
    i = keys.segredos().get("instagram") or {}
    return str(i.get("token") or "").strip() or None, str(i.get("ig_id") or "").strip() or None


def insta_pronto():
    t, ig = insta_chave()
    return bool(t and ig)


def insta_handle(u):
    """"https://www.instagram.com/mercado_boidourado/" ou "@mercado_boidourado" → "mercado_boidourado"."""
    t = str(u or "").strip()
    m = re.search(r"instagram\.com/([A-Za-z0-9._]{2,30})", t) or re.match(r"^@([A-Za-z0-9._]{2,30})$", t)
    if not m or m.group(1).lower() in ("p", "reel", "reels", "explore", "stories", "accounts", "tv"):
        return None
    return m.group(1).lower().rstrip(".")


EXPIRED = "venceu ou foi cancelada"


def graph_get(caminho, params, token, timeout=25):
    q = urllib.parse.urlencode(dict(params, access_token=token))
    req = urllib.request.Request(f"{api_versions.address('meta_graph', GRAPH)}/{caminho.lstrip('/')}?{q}", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(web._le(r, 6_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(web._le(e, 100_000).decode("utf-8") or "{}").get("error") or {}
        except (ValueError, OSError):
            err = {}
        c, msg = err.get("code"), str(err.get("message") or "")
        if c == 190:
            raise settings.ErroBusca(f"A chave do Instagram {EXPIRED}. Gere outra e cole em Mais › Configurações › Integrações › Mais fontes de preço.") from e
        if c in (4, 17, 32, 613):
            raise settings.ErroBusca("O Instagram pediu para esperar (limite de consultas). Tento de novo mais tarde.") from e
        if c == 110 or err.get("error_subcode") == 2207013 or "cannot find user" in msg.lower():
            raise settings.ErroBusca("conta não encontrada ou não é comercial (a API só lê contas comerciais e de criador)") from e
        if c in (10, 200) or "permission" in msg.lower():
            raise settings.ErroBusca("a chave não tem as permissões instagram_basic, instagram_manage_insights, pages_show_list e pages_read_engagement") from e
        raise settings.ErroBusca(settings.com_motivo("O Instagram recusou o pedido. Veja o motivo no Registro do EconomIA.", f"{e.code}: {msg}")) from e


def insta_conta(token):
    """A conta profissional do Instagram ligada a uma página do Facebook da chave: (id, usuário)."""
    d = graph_get("me/accounts", {"fields": "name,instagram_business_account{id,username}", "limit": 50}, token)
    for pg in d.get("data") or []:
        ig = pg.get("instagram_business_account") or {}
        if ig.get("id"):
            return ig["id"], ig.get("username")
    return None, None


def insta_validade(token):
    try:
        d = (graph_get("debug_token", {"input_token": token}, token, timeout=15).get("data") or {})
    except settings.ErroBusca:
        return ""
    exp = d.get("data_access_expires_at") if not d.get("expires_at") else d.get("expires_at")
    if d.get("expires_at") == 0:
        return " A chave não vence."
    if exp:
        dia = (datetime.fromtimestamp(int(exp), timezone.utc) - timedelta(hours=3)).strftime("%d/%m/%Y")
        return f" A chave vale até {dia}."
    return ""


def testar_instagram():
    token, ig = insta_chave()
    if not token:
        return {"ok": False, "msg": "Falta a chave do Instagram."}
    try:
        usuario = (keys.segredos().get("instagram") or {}).get("usuario")
        if not ig:
            ig, usuario = insta_conta(token)
            if not ig:
                return {"ok": False, "msg": "A chave funciona, mas não achei conta profissional do Instagram ligada a uma página do Facebook. "
                                            "Ligue a conta à página (no app do Instagram: Configurações › Central de contas) e gere a chave de novo."}
            seg = keys.segredos()
            seg["instagram"] = dict(seg.get("instagram") or {}, ig_id=ig, usuario=usuario)
            keys.grava_segredos(seg)
        d = graph_get(ig, {"fields": "business_discovery.username(instagram){username,media_count}"}, token)
        if not (d.get("business_discovery") or {}).get("username"):
            return {"ok": False, "msg": "O Instagram não respondeu como esperado."}
    except settings.ErroBusca as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.com_motivo(settings.SEM_TESTAR, f"Instagram: {e}")}
    return {"ok": True, "msg": f"Pronta: conta @{usuario or '?'}. Consigo ler os posts das contas comerciais das lojas." + insta_validade(token)}


def insta_posts(handle, cache, forcar=False):
    """Posts recentes de uma conta comercial, guardados por 12 horas: (posts, erro)."""
    token, ig = insta_chave()
    contas = cache.setdefault("contas", {})
    c = contas.get(handle) or {}
    meio_dia = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds")
    if c.get("em", "") >= meio_dia and not forcar:
        return c.get("posts") or [], c.get("erro")
    campos = ("business_discovery.username(" + handle + "){username,media.limit(12)"
              "{id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}}}")
    try:
        d = graph_get(ig, {"fields": campos}, token)
        posts = (((d.get("business_discovery") or {}).get("media") or {}).get("data") or [])
        contas[handle] = {"em": dates.agora(), "posts": posts}
        if keys.recusa_da_chave("instagram"):
            keys.anota_recusa("instagram", {"ok": True})
        return posts, None
    except settings.ErroBusca as e:
        if EXPIRED in str(e):
            keys.anota_recusa("instagram", {"ok": False, "msg": str(e)})  # o cartão e a busca dizem, até entrar outra chave
        contas[handle] = {"em": dates.agora(), "posts": [], "erro": str(e)}
        return [], str(e)


def posts_encarte(posts):
    """Posts de oferta dos últimos dias, pela legenda: [{id, url, de, imgs, legenda}] (até 3)."""
    limite = (datetime.now(timezone.utc) - timedelta(days=INSTA_DIAS)).date().isoformat()
    out = []
    for p in posts:
        if not isinstance(p, dict) or p.get("media_type") not in ("IMAGE", "CAROUSEL_ALBUM"):
            continue
        ts = str(p.get("timestamp") or "")[:10]
        if not ts or ts < limite or not LEGENDA_OFERTA.search(str(p.get("caption") or "")):
            continue
        if p["media_type"] == "IMAGE":
            imgs = [p.get("media_url")]
        else:
            imgs = [c.get("media_url") for c in ((p.get("children") or {}).get("data") or []) if c.get("media_type") == "IMAGE"]
        imgs = [u for u in imgs if text.url_ok(u)][:6]
        if imgs:
            out.append({"id": str(p.get("id")), "url": p.get("permalink"), "de": ts, "imgs": imgs, "legenda": str(p.get("caption") or "")[:400]})
    return out[:3]


def lojas_instagram(cfg, cats=None, categorias=None):
    """As lojas que você acompanha e que têm Instagram (do mapa ou informado por você): [{nome, categoria, handle}]."""
    lojas_cfg = cfg.get("lojas") or {}
    ignorar, manter = set(lojas_cfg.get("ignorar") or []), set(lojas_cfg.get("manter") or [])
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    out, vistos = [], set()
    for a in lojas_cfg.get("adicionar") or []:
        h = insta_handle(a.get("site")) if isinstance(a, dict) else None
        if h and h not in vistos and (cats is None or a.get("categoria") in cats):
            vistos.add(h)
            out.append({"nome": text.texto(a.get("nome"), 60).split(",")[0].strip(), "categoria": a.get("categoria") or "mercados", "handle": h})
    if categorias is None:
        categorias = (data_files.ler_json(settings.OFERTAS, {}) or {}).get("categorias") or []
    for c in categorias:
        if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops") or (cats and c["id"] not in cats):
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid, d = l.get("rede"), l.get("distancia_km")
            h = insta_handle(l.get("social")) or insta_handle(l.get("instagram_perfil"))
            if not h or h in vistos or not nomes.get(rid) or rid in ignorar or (isinstance(d, (int, float)) and d > raio and rid not in manter):
                continue
            vistos.add(h)
            out.append({"nome": nomes[rid], "categoria": c["id"], "handle": h})
    return out


def resultado_instagram(loja, p, r, cfg):
    cat, parcial = weekly.resultado_folheto(loja, {"url": p["url"], "ate": p.get("ate")}, r, cfg)
    for l in cat["lojas"]:
        l["fontes"] = ["Instagram"]
        l["instagram"] = l.pop("folheto", None) or p["url"]
        l["instagram_ate"] = l.pop("folheto_ate", None)
    return cat, parcial


def busca_instagram(cfg, cats, ja, ler=True, max_novos=MAX_INSTA_NOVOS):
    """Encartes que as lojas postaram no Instagram. Devolve [(categoria, parcial)]."""
    if not insta_pronto() or not options.opcao("folhetos", cfg):
        return []
    lojas = lojas_instagram(cfg, cats)
    if not lojas:
        return []
    pular = {text.norm(n) for v in (ja or {}).values() for n in v}
    hoje = dates.hoje_br()
    out, novos = [], 0
    cache = data_files.ler_json(INSTAGRAM, {}) or {}
    lidos = cache.setdefault("lidos", {})
    velho = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds")
    for k in [k for k, v in lidos.items() if (v.get("ate") or "9999") < hoje or v.get("lido_em", "") < velho]:
        lidos.pop(k, None)
    for loja in lojas:
        if text.norm(loja["nome"]) in pular:
            continue  # já tem preço pelo site
        for k, v in lidos.items():
            if v.get("handle") == loja["handle"] and v.get("r") and (v.get("ate") or "9999") >= hoje:
                out.append(resultado_instagram(loja, {"url": v.get("url"), "ate": v.get("ate")}, v["r"], cfg))
        if not ler or not options.ia_ligada(cfg) or novos >= max_novos:
            continue
        state.BUSCA["etapa"] = "Instagram · " + loja["nome"]
        posts, erro = insta_posts(loja["handle"], cache)
        if erro:
            settings.log(f"Instagram de {loja['nome']} (@{loja['handle']}): {erro}")
            continue
        for p in posts_encarte(posts):
            if p["id"] in lidos or novos >= max_novos:
                continue
            dados = []
            for u in p["imgs"]:
                try:
                    dados.append(web.baixar(u, 8_000_000))
                except Exception:  # noqa: BLE001
                    continue
            if not dados:
                continue
            state.BUSCA["etapa"] = "Instagram · " + loja["nome"] + " (lendo o encarte)"
            try:
                r = requests.ia_com_arquivos(usage.tarefa_ia("encarte"),
                                    store_site.instrucoes_encarte(dict(loja, site=p["url"]), "Legenda do post: " + p["legenda"], len(dados), cfg), dados)
            except settings.ErroBusca as e:
                settings.log(f"Instagram de {loja['nome']}: {e}")
                break
            novos += 1
            r = r if isinstance(r, dict) else {}
            nomes = shopping_list.nomes_da_lista(cfg)
            r["lista"] = [dict({k: v for k, v in it.items() if k != "item"}, produto=shopping_list.casar_item(it, nomes))
                          for it in r.get("lista") or [] if isinstance(it, dict) and shopping_list.casar_item(it, nomes)]
            ate = dates.data_ok(r.get("validade"))
            vazio = not [o for o in r.get("ofertas") or [] if isinstance(o, dict)]
            vencido = bool(ate and ate < hoje)
            lidos[p["id"]] = {"handle": loja["handle"], "loja": loja["nome"], "url": p["url"], "de": p["de"],
                              "ate": ate or (datetime.fromisoformat(p["de"]) + timedelta(days=7)).date().isoformat(),
                              "lido_em": dates.agora(), "r": None if (vazio or vencido) else r}
            data_files.gravar_json(INSTAGRAM, cache)
            settings.log(f"Instagram de {loja['nome']}: post de {p['de']} " + ("sem ofertas" if vazio else "vencido" if vencido else f"{len(r.get('ofertas') or [])} oferta(s)"))
            if not vazio and not vencido:
                out.append(resultado_instagram(loja, dict(p, ate=lidos[p["id"]]["ate"]), r, cfg))
    data_files.gravar_json(INSTAGRAM, cache)
    return out
