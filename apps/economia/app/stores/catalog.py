"""A lista de produtos do site da loja, e o preço na página."""
import gzip
import html as html_mod
import io
import os
import re
import time
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, text_economia as text
from integrations import page_browser, web
from matching import match, size, vocabulary
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import direct as stores_direct, house_stores, names, offers_page, turns
import contextlib
from shared import published_price, robots

# Para as lojas cujo site não deixa programas usarem a busca (/api/), mas deixa abrir as páginas de produto: a lista de produtos do sitemap
# é baixada uma vez por dia, os itens da lista são achados pelo nome, e o preço é lido na página de cada um (dados schema.org), sem IA. É o
# preço padrão do site.
CATALOGS = os.path.join(settings.DATA, "catalogos")
MAX_CATALOGS = 6  # quantas listas de produtos se baixam numa busca; as outras lojas vão na frente na próxima
CATALOG_ITEMS = 40  # por loja: cada item abre até ITEM_PAGES páginas dela
ITEM_PAGES = 2
MAX_URLS = 200_000


def catalog_file(origin):
    return os.path.join(CATALOGS, text.slug(origin.split("://", 1)[-1], 60) + ".json")


def _is_fresh(c):
    """A lista de produtos guardada é de hoje ou de ontem: a loja não é incomodada de novo."""
    return "urls" in c and c.get("em", "") >= (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")


def _by_sitemap(c):
    """{a lista do site: os produtos dela} do que está guardado; "" são os que não se sabe de qual vieram."""
    urls, out, at = c.get("urls") or [], {}, 0
    for sitemap, n in c.get("partes") or []:
        out[sitemap], at = urls[at:at + n], at + n
    return {**out, "": urls[at:]} if urls[at:] else out


def _still_listed(before, read, muted):
    """O que continua valendo da leitura de antes: só os produtos das listas que não responderam agora. A que nunca respondeu pode ser o índice das outras: ficam
    também os das que nem foram abertas."""
    unknown = any(sitemap not in before for sitemap in muted)
    return {sitemap: urls for sitemap, urls in before.items() if muted and (not sitemap or sitemap in muted or (unknown and sitemap not in read))}


def _flat(by_sitemap):
    """(os produtos sem repetir, [[a lista do site, quantos são dela]])."""
    seen_items, parts = {}, []
    for sitemap, urls in by_sitemap.items():
        had = len(seen_items)
        seen_items.update(dict.fromkeys(urls[:max(0, MAX_URLS - had)]))
        parts.append([sitemap, len(seen_items) - had])
    return list(seen_items), parts


def download_catalog(origin, info):
    """Endereços das páginas de produto que a loja publica no sitemap. Baixa de novo uma vez por dia. Da lista que não respondeu ficam os produtos de antes dela; se
    nada respondeu, a leitura não conta como nova, e a próxima busca tenta de novo."""
    file = catalog_file(origin)
    c = data_files.read_json(file, {}) or {}
    if _is_fresh(c):
        return c
    rule_list = info.get("regras") or []
    queue = list(info.get("sitemaps") or []) or [origin + "/sitemap.xml"]
    urls, seen_items, total, muted = {}, set(), 0, []
    while queue and len(seen_items) < 40 and total < 80 * 1024 * 1024:
        sm = queue.pop(0)
        if sm in seen_items or not robots.is_allowed(rule_list, urllib.parse.urlsplit(sm).path or "/"):
            continue
        seen_items.add(sm)
        try:
            datum, _ = web.download(sm, 30 * 1024 * 1024, timeout=45)
        except Exception as e:  # noqa: BLE001
            if isinstance(e, OSError) and getattr(e, "code", None) not in (404, 410):  # 404: a loja respondeu, e não tem a lista
                muted.append(sm)
            continue
        if datum[:2] == b"\x1f\x8b":
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(datum)) as z:  # Com limite; um .gz pequeno pode abrir em vários GB
                    datum = z.read(80 * 1024 * 1024 + 1)
            except (OSError, EOFError, zlib.error):
                continue
            if len(datum) > 80 * 1024 * 1024:
                continue
        total += len(datum)
        txt = datum.decode("utf-8", "ignore")
        locs = [html_mod.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", txt)]
        if "<sitemapindex" in txt[:3000]:
            prod = [u for u in locs if re.search(r"product|produto", u, re.I)]
            queue += prod or [u for u in locs if not re.search(r"categor|brand|marca|institucional|blog|image", u, re.I)]
        else:
            other_items = bool(re.search(r"categor|brand|marca|institucional|blog|image|bulario|receita|loja", sm, re.I))
            urls[sm] = [u for u in locs if re.search(r"/p/?$", u) or not other_items]
    if muted and not any(urls.values()):
        settings.log(f"lista de produtos de {origin}: o site não respondeu, fica a de antes ({len(c.get('urls') or [])} produto(s))")
        return dict(c, urls=c.get("urls") or [])
    every_one, parts = _flat({**urls, **_still_listed(_by_sitemap(c), seen_items, muted)})
    c = {"em": dates.now(), "urls": every_one, "partes": parts, "precos": c.get("precos") or {}}
    vocabulary.learn_names(text.url_text(u) for u in c["urls"][:40_000])  # os nomes do catálogo ensinam como o varejo chama cada coisa
    os.makedirs(CATALOGS, exist_ok=True)
    data_files.write_json(file, c)
    settings.log(f"lista de produtos de {origin}: {len(c['urls'])} produto(s)")
    return c


def search_catalog(urls, name, n=ITEM_PAGES):
    """As páginas de produto cujo endereço tem as palavras do item, das mais justas para as mais longas."""
    hdrs = [p[0] for p in (vocabulary.search_words(a) for a in vocabulary.alternatives(name)) if p]
    kind = [(u, t) for u in urls for t in [text.url_text(u)] if any(c[:4] in text.norm(t) for c in hdrs)]  # só os do mesmo tipo passam pelo casamento
    found = [(len(t), u) for (u, t), ok in zip(kind, match.home_list(name, [t for _, t in kind])) if ok]
    return [u for _, u in sorted(found)[:n]]


def _shown(p):
    """O Product do shared/published_price.py como o resto do módulo lê: {nome, marca, preco, disponivel, url?}."""
    r = {"nome": text.clipped_text(p.name, 100), "marca": text.clipped_text(p.brand or None, 30), "preco": p.price, "disponivel": p.stock is not False}
    return dict(r, url=p.url) if p.url else r  # o link do produto, para o Abrir na loja


def product_ld(x):
    """Um Product do schema.org com estoque: {nome, marca, preco, disponivel} ou None."""
    p = published_price.product(x)
    return _shown(p) if p and p.stock is not False else None


def produtos_publicados(html_txt):
    """Os produtos com preço e estoque que a página publica para os buscadores."""
    return [_shown(p) for p in published_price.read(html_txt).products if p.name and p.stock is not False]


def looks_like_product(u):
    """Nota de quanto o endereço parece página de produto (e não categoria, marca ou página institucional)."""
    full_path, t = urllib.parse.urlsplit(u).path, text.url_text(u)
    note = 3 if re.search(r"/p/?$", full_path) else 0
    note += 2 if re.search(r"(?i)\d+\s*(?:ml|g|kg|mg|mcg|l|un|unid|cps|caps|capsulas|comprimidos|cp)\b", t) else 0
    note += 1 if len(t.split()) >= 4 else 0
    if re.search(r"(?i)categor|/marca|brand|institucional|blog|como-comprar|politica|contato|sobre|login|carrinho|minha-conta|busca", full_path):
        note -= 5
    return note


def _title(html_txt, was_published=""):
    t = was_published or (re.search(r"<h1[^>]*>(.*?)</h1>", html_txt, re.S | re.I) or re.search(r"<title>(.*?)</title>", html_txt, re.S | re.I) or [None, ""])[1]
    return text.clipped_text(text.strip_tags(html_mod.unescape(t)), 120) or ""


def page_price(html_txt):
    """Nome, preço e se tem estoque do produto da página: o que ela publica para os buscadores e, sem isso, o de nome parecido com o título."""
    page = published_price.read(html_txt)
    title, meta = _title(html_txt, page.meta["title"]), page.meta
    if p := published_price.of_page(page.products, title):
        return _shown(p)
    if meta["price"]:  # as meta tags de produto (Magazord e outras)
        return {"nome": title[:100] or None, "marca": text.clipped_text(meta["brand"] or None, 30), "preco": round(meta["price"], 2), "disponivel": meta["stock"] is not False}
    # sem schema.org (lojas com página montada por JavaScript, como a da Cobasi): o produto de nome parecido com o título
    import difflib
    if not title or re.search(r"(?i)esgotado|indispon[ií]vel|avise-me quando chegar", text.strip_tags(html_txt)[:20000]):
        return None
    best = None
    for o in offers_page.embedded_offers_json(html_txt) + offers_page.offers_text(html_txt):
        note = difflib.SequenceMatcher(None, text.norm(title), text.norm(o["produto"])).ratio()
        if note >= 0.6 and (not best or note > best[0]):
            best = (note, o)
    if best:
        return {"nome": title, "marca": None, "preco": best[1]["preco"], "disponivel": True}
    return None


def product_price(origin, cat, u, notifies=False):
    """Preço da página do produto, guardado por um dia. A que não respondeu não fica guardada: None, ou o erro com avisa=True; a que não existe mais
    (404) fica, sem preço."""
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    g = (cat.get("precos") or {}).get(u)
    if g and g.get("em", "") >= yesterday and not page_browser.is_stale(g):
        return g.get("r")
    note = {}
    try:
        html_txt = web.page_txt(u)
        r = page_price(html_txt)
        if not r:  # o preço pode só aparecer num navegador
            ready, note = page_browser.read(u, html_txt)
            r = page_price(ready) if ready else None
        if r and not r.get("nome"):
            r["nome"] = text.url_text(u).strip().capitalize()[:100]
    except Exception as e:  # noqa: BLE001
        settings.log(f"página de produto {u}: {e}")
        if not (isinstance(e, urllib.error.HTTPError) and e.code in (404, 410)):
            if notifies:
                raise
            return None
        r, note = None, {"saiu": True}
    if note is not None:
        cat.setdefault("precos", {})[u] = {"em": dates.now(), "r": r, **note}
    time.sleep(0.3)  # devagar, para não pesar no site da loja
    return r


def _allowed_product(m, u):
    """a página de produto do sitemap só com http ou https e com o robots.txt da loja deixando."""
    if not text.url_ok(u):
        return False
    sp = urllib.parse.urlsplit(u)
    return robots.is_allowed(m.get("regras") or [], (sp.path or "/") + (("?" + sp.query) if sp.query else ""))


def _products_of(origin, m, cat, name):
    """(os produtos com preço nas páginas do item, se alguma foi aberta agora, o erro da que não respondeu)."""
    cands, opened, answered = [], 0, False
    for u in search_catalog(cat["urls"], name, ITEM_PAGES * 3):
        if opened >= ITEM_PAGES:
            break
        if not _allowed_product(m, u):
            continue
        before = (cat.get("precos") or {}).get(u)
        try:
            r = product_price(origin, cat, u, notifies=True)
        except Exception as e:  # noqa: BLE001
            return cands, answered, e
        page = (cat.get("precos") or {}).get(u) or {}
        answered = answered or page is not before  # aberta agora, não a guardada
        opened += not page.get("saiu")  # a do produto que saiu de linha não toma o lugar de outra
        if not r or not r.get("disponivel") or not r.get("preco"):
            continue
        pn = r.get("nome") or text.url_text(u)
        extent = size.name_size(pn) or size.name_size(text.url_text(u))
        short = (r["marca"] + " " + search_prompts.fmt_base({"quantidade": extent[0], "unidade": extent[1]})) if r.get("marca") and extent else pn[:60]
        cands.append({"nome": pn, "curto": short, "preco": r["preco"], "de": None, "tam": extent, "link": u})
    return cands, answered, None


def _items_on_pages(origin, m, cat, name_list, turn, shipping):
    """Cada item da lista com o preço nas páginas da loja. Com erros demais seguidos, ela fica para a próxima."""
    out, errors = [], 0
    for name in name_list:
        given_up = errors >= silent_stores.GIVES_UP
        cands, answered, error = ([], False, None) if given_up else _products_of(origin, m, cat, name)
        errors = (0 if answered else errors) + (silent_stores._error_weight(error) if error else 0)
        silent_stores._queried(name, m["nome"], not (given_up or error))
        if not (given_up or error):
            turn.done(origin, [name])
        if cands:
            ent, _ = search_direct.build_item(name, {m["nome"]: cands}, shipping=shipping)
            out.append(ent)
    if errors >= silent_stores.GIVES_UP:
        silent_stores._went_mute(m["nome"])
    return out


def search_catalogs(cfg, items=None, cats=None):
    """Preço dos itens da lista nas lojas que só deixam abrir as páginas de produto. Devolve [(categoria, parcial)]."""
    every_item = items or shopping_list.list_names(cfg)
    memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
    near, followed = search_prompts.nearby_stores_cat(cfg), house_stores.Followed(cfg)
    stores = [(o, m) for o, m in memo.items() if m.get("nome") and m.get("paginas") and not (m.get("vtex") and m.get("permite"))
             and not m.get("marketplace") and not names.is_marketplace(m["nome"])]  # o sitemap de marketplace tem milhões de páginas
    out, turn, downloads = [], turns.Round("produtos", CATALOG_ITEMS, CATALOG_ITEMS * MAX_CATALOGS), 0
    for origin, m in turn.stores(stores):
        cat_id = search_prompts.store_category(m["nome"], near)  # fora do raio: mercado que entrega
        if cats and cat_id not in cats or not followed.wants_name(m["nome"], cat_id):
            continue
        downloads += not _is_fresh(data_files.read_json(catalog_file(origin), {}) or {})
        if downloads > MAX_CATALOGS or turn.left <= 0:
            silent_stores.leave_for_next(m["nome"])
            continue
        turn.done(origin, [])
        state.SEARCH["etapa"] = "lista de produtos · " + m["nome"]
        try:
            cat = download_catalog(origin, m)
        except Exception as e:  # noqa: BLE001
            settings.log(f"lista de produtos de {m['nome']}: {e}")
            silent_stores._went_mute(m["nome"], whole=True)
            continue
        if not cat.get("urls"):
            if not _is_fresh(cat):
                silent_stores._went_mute(m["nome"], whole=True)
            continue
        name_list = turn.items(origin, m["nome"], every_item)
        state.SEARCH["etapa"] = "preços no site · " + m["nome"]
        raw_list = _items_on_pages(origin, m, cat, name_list, turn, shipping="carrinho" if cat_id == "online" else None)
        with contextlib.suppress(OSError):
            data_files.write_json(catalog_file(origin), cat)
        settings.log(f"site de {m['nome']}: {len(raw_list)} de {len(name_list)} item(ns) com preço pelas páginas de produto")
        if raw_list:
            stores_b = [] if cat_id == "online" else [{"rede": m["nome"], "site": origin, "fontes": ["Site"]}]
            out.append(results.normalize(cat_id, {"lojas": stores_b, "cupons": [], "ofertas": [], "lista": raw_list, "_via": "site"},
                                  dict(cfg, lista=[{"produto": x} for x in name_list])))
    turn.save(memo, shopping_list.list_names(cfg))
    return out
