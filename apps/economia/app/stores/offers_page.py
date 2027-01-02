"""A página de ofertas e a busca do site da loja."""
import html as html_mod
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from flyers import weekly
from helpers import dates, money, text_economia as text
from integrations import page_browser, web
from matching import match, size, vocabulary
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import catalog, direct as stores_direct, house_stores, names, price_test, turns
from shared import robots

# A página de ofertas do site, lida sem IA. Muita farmácia pequena tem uma página com os produtos e os preços no próprio HTML, sem sitemap
# nem busca. O texto é lido por regras: os dados schema.org, os dados da página (JSON) ou os cartões "nome do produto" + "R$ 0,00". Os itens
# da lista são achados pelo nome, como no folheto. Respeita o robots.txt.
OFFER_PAGES = os.path.join(settings.DATA, "paginas_ofertas.json")
PRICE_BR = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2})")
INSTALLMENT = re.compile(r"(?i)(\b\d{1,2}\s*x\b|sem juros|parcela|/\s*m[eê]s)")
BLOCK_NOISE = re.compile(r"(?i)(comprar|adicionar|carrinho|whatsapp|ver mais|ver todos|saiba mais|entrar|login|cadastr|cookie|aceitar|recusar|"
                         r"configurar|pol[ií]tica|termos|busque|buscar|frete|economize|desconto|cupom|esgotado|indispon[ií]vel|avise-me|"
                         r"copyright|direitos reservados|cnpj|telefone|hor[aá]rio|acima de)")
JSON_NAME = re.compile(r'"(?:name|nome|title|titulo|productName|produto|descricao)"\s*:\s*"((?:[^"\\]|\\.){6,140})"')
PRICE_JSON = re.compile(r'"(price|preco|valor|sellingPrice|salePrice|bestPrice|finalPrice|precoPor|preco_por|precoVenda|preco_venda|'
                        r'special_price|promotional_price|price_promotional)"\s*:\s*"?(\d+(?:[.,]\d{1,2})?)"?', re.I)

PARCELA_JSON = re.compile(r'(?i)"[a-z_]{0,40}(?:installment|parcel|prestac)[a-z_]{0,40}"\s*:\s*([\[{])')  # o quadro das parcelas, com o preço de cada uma
MAX_PARCELAS = 20_000
TIMES = re.compile(r"(?i)(?:^|\s)\d{1,2}\s*x(?:\s*de)?$")  # «10x de», com o valor no pedaço seguinte
DEPOIS_DA_PARCELA = re.compile(r"(?i)^(?:sem juros|com juros|no cart[aã]o|/\s*m[eê]s|por m[eê]s|mensais)\b")


def looks_like_name(b):
    if len(b) < 6 or len(b) > 140 or PRICE_BR.search(b) or BLOCK_NOISE.search(b) or "~" in b:
        return False
    return len(re.findall(r"[A-Za-zÀ-ÿ]{2,}", b)) >= 2 and sum(ch.isdigit() for ch in b) <= len(b) / 3


def sem_parcelas(data):
    """Os dados da página sem o quadro das parcelas de cada produto: o preço de lá é o de uma parcela."""
    parts, src = [], 0
    for m in PARCELA_JSON.finditer(data):
        if m.start() < src:
            continue
        is_open, end = 0, m.end() - 1
        for end in range(m.end() - 1, min(len(data), m.end() + MAX_PARCELAS)):
            is_open += (data[end] in "[{") - (data[end] in "]}")
            if is_open <= 0:
                break
        parts.append(data[src:m.start()])
        src = end + 1
    return "".join(parts) + data[src:]


def embedded_offers_json(html_txt):
    """Produtos nos dados que a página traz em <script> (Next, Nuxt, lojas próprias): nome e preço vizinhos."""
    out = []
    for sc in re.findall(r"(?is)<script\b(?![^>]*ld\+json)[^>]*>(.*?)</script[^>]*>", html_txt):
        if len(sc) < 50 or '"' not in sc:
            continue
        sc = sem_parcelas(sc)
        name_list = []
        for m in JSON_NAME.finditer(sc):
            try:
                n = json.loads('"' + m.group(1) + '"')
            except ValueError:
                n = m.group(1)
            n = text.clipped_text(text.strip_tags(n), 120)
            if n and looks_like_name(n):
                name_list.append((m.start(), m.end(), n))
        if not name_list:
            continue
        p1 = PRICE_JSON.search(sc)
        price_before = bool(p1 and p1.start() < name_list[0][0])  # {"price": "name": "..."}: o preço vem antes do nome
        for i, (ini, end, n) in enumerate(name_list):
            if price_before:
                dialog = sc[max(name_list[i - 1][1] if i else 0, ini - 800):ini]
            else:
                dialog = sc[end:min(name_list[i + 1][0] if i + 1 < len(name_list) else len(sc), end + 800)]
            price_values = []
            for p in PRICE_JSON.finditer(dialog):
                raw = p.group(2)
                v = float(raw.replace(",", "."))
                if not re.search(r"[.,]", raw) and p.group(1).lower() in ("sellingprice", "bestprice"):
                    v /= 100  # VTEX: em centavos
                if 0.5 <= v <= 20000:
                    price_values.append(round(v, 2))
            if price_values:
                lk = LINK_JSON.search(dialog)
                link = None
                if lk:
                    link = lk.group(2).replace("\\/", "/")
                    if lk.group(1) == "linkText":
                        link = "/" + link.strip("/") + "/p"  # VTEX
                    elif not link.startswith(("http", "/")):
                        link = None  # um nome solto ("cafe-pilao") só vale no linkText da VTEX
                out.append(dict({"produto": n, "preco": min(price_values)}, **({"link": link} if link else {})))
    return out


# O link do produto nos dados da página (o Abrir na loja vai direto nele, não na página de ofertas)
LINK_JSON = re.compile(r'"(url|link|href|productUrl|linkText)"\s*:\s*"((?:https?:|\\?/)[^"\s]{2,300}|[a-z0-9][a-z0-9-]{3,200})"')


def mesmo_produto(a, b):
    """Os dois nomes são do mesmo produto? Um tem todas as palavras do outro."""
    a, b = set(text.norm(a).split()), set(text.norm(b).split())
    smaller = min(len(a), len(b))
    return a == b or smaller > 1 and len(a & b) == smaller


def product_link(link, base):
    """O link do produto, completo, só no mesmo site da página e que não seja a própria página nem o início."""
    if not link or not base:
        return None
    try:
        u = urllib.parse.urljoin(base, link)
        su, sb = urllib.parse.urlsplit(u), urllib.parse.urlsplit(base)
    except ValueError:
        return None
    same = su.netloc.lower().removeprefix("www.") == sb.netloc.lower().removeprefix("www.")
    if su.scheme not in ("http", "https") or not same or su.path.strip("/") in ("", sb.path.strip("/")):
        return None
    return u


def page_blocks(html_txt):
    t = re.sub(r"(?is)<(script|style|noscript|svg|head|template)\b[^>]*>.*?</\1>", " ", html_txt)
    t = re.sub(r"(?is)<(del|s|strike)\b[^>]*>(.*?)</\1>", lambda m: " ~" + re.sub(r"<[^>]+>", " ", m.group(2)) + "~ ", t)
    parts = [" ".join(html_mod.unescape(x).split()) for x in re.split(r"<[^>]+>", t)]
    s = "\n".join(x for x in parts if x)
    s = re.sub(r"R\$\s*\n\s*", "R$ ", s)  # <span>R$</span><span>159</span><span>,90</span>
    s = re.sub(r"(\d)\s*\n\s*(,\d{2})", r"\1\2", s)
    return s.split("\n")


def offers_text(html_txt):
    """Cartões de produto no texto da página: um nome de produto e, logo depois, o preço (o riscado é o preço "de")."""
    out, name, price_values = [], None, []

    def closes():
        if name and price_values:
            current = [v for v, r in price_values if not r] or [v for v, r in price_values]
            struck_prices = [v for v, r in price_values if r]
            p = min(current)
            normal = max(struck_prices) if struck_prices and max(struck_prices) > p else max(current) if max(current) > p else None
            out.append({"produto": name, "preco": p, "preco_normal": normal})
    blocks = page_blocks(html_txt)
    for i, b in enumerate(blocks):
        m = PRICE_BR.search(b)
        if m:
            if INSTALLMENT.search(b) or BLOCK_NOISE.search(b) or TIMES.search(" ".join(blocks[max(0, i - 2):i])) or DEPOIS_DA_PARCELA.search(" ".join(blocks[i + 1:i + 2])):
                continue  # "3x de R$ 53,30", também em pedaços; "frete grátis acima de R$ 99,00"
            before = b[:m.start()].strip(" -–:|~")
            if looks_like_name(before) and not re.match(r"(?i)^(de|por|ou|apenas|a partir)\b", before):
                closes()
                name, price_values = before, []
            if name:
                struck_price = "~" in b or bool(re.match(r"(?i)^\W*de\b", b))
                price_values += [(money.number(x.group(1)), struck_price) for x in PRICE_BR.finditer(b) if money.number(x.group(1))]
            continue
        if looks_like_name(b):
            if price_values:
                closes()
                name, price_values = b, []
            elif name and (b[:1].islower() or re.match(r"(?i)^(c/|com\b|cx|caixa|cont[eé]m|embalagem|\d)", b)) and len(name) + len(b) < 140:
                name = name + " " + b  # "Dipirona 500 mg" + "caixa com 10 comprimidos"
            else:
                name = b
    closes()
    return out


def page_offers(html_txt, base=None):
    """Produtos e preços que a página mostra, sem IA (com o link de cada um quando a página traz, a partir de base)."""
    correct = [{"produto": p["nome"], "preco": p["preco"], "link": p.get("url")} for p in catalog.produtos_publicados(html_txt)]
    out = list(correct)
    for le in (embedded_offers_json, offers_text):  # o jeito de adivinhar, só com pouco publicado, e nunca no lugar do que a página publica
        if len(out) < 3:
            out += [o for o in le(html_txt) if not any(mesmo_produto(o["produto"], c["produto"]) for c in correct)]
    seen_items, final = set(), []
    for o in out:
        k = text.norm(o["produto"])
        if k and k not in seen_items and o.get("preco") and 0.5 <= o["preco"] <= 20000:
            seen_items.add(k)
            item = {"produto": text.clipped_text(o["produto"], 120), "preco": o["preco"], "preco_normal": o.get("preco_normal")}
            lk = product_link(o.get("link"), base)
            if lk:
                item["link"] = lk
            final.append(item)
    return final[:300]


def read_offers_page(url, rule_list, force=False):
    """(ofertas, links para páginas de ofertas do mesmo site). Guardado por 12 horas. None se o robots.txt não deixa."""
    sp = urllib.parse.urlsplit(url)
    if rule_list and not robots.is_allowed(rule_list, (sp.path or "/") + (("?" + sp.query) if sp.query else "")):
        return None
    cache = data_files.read_json(OFFER_PAGES, {}) or {}
    half_day = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds")
    g = cache.get(url)
    if g and g.get("em", "") >= half_day and not force and not page_browser.is_stale(g):
        return g.get("ofertas") or [], g.get("links") or []
    html_txt, note = web.page_txt(url), {}
    ofs = page_offers(html_txt, url)
    if not ofs:  # os preços podem só aparecer num navegador
        ready, note = page_browser.read(url, html_txt)
        if ready:
            html_txt, ofs = ready, page_offers(ready, url)
    date_list = [dates.iso_date(m.group(1)) for m in re.finditer(r"(?i)v[aá]lid[oa]s?\b[^0-9<]{0,40}?(\d{1,2}/\d{1,2}/\d{2,4})", text.strip_tags(html_txt))]
    date_list = [d for d in date_list if d]
    if ofs and date_list and max(date_list) < dates.today_br():
        settings.log(f"ofertas de {url}: a página diz que valem até {max(date_list)}, ficam de fora")
        ofs = []
    links = []
    for h in re.findall(r"""(?i)<a\b[^>]*href=["']([^"'#]+)""", html_txt):
        u = urllib.parse.urljoin(url, html_mod.unescape(h))
        su = urllib.parse.urlsplit(u)
        if su.netloc == sp.netloc and re.search(r"(?i)oferta|promo", su.path) and u.rstrip("/") != url.rstrip("/") and u not in links:
            links.append(u)
    stale = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat(timespec="seconds")
    cache = {k: v for k, v in cache.items() if isinstance(v, dict) and v.get("em", "") >= stale}
    if note is not None:
        cache[url] = {"em": dates.now(), "ofertas": ofs, "links": links[:3], **note}
        data_files.write_json(OFFER_PAGES, cache)
    return ofs, links[:3]


def site_offers(site, info, force=False):
    """Ofertas da página do site (a que o morador informou, ou a inicial) e da página de ofertas ligada a ela."""
    rule_list = info.get("regras") or []
    r = read_offers_page(site, rule_list, force)
    if r is None:
        return None, []
    ofs, links = r
    read_items = [site]
    if links and len(ofs) < 60:
        r2 = read_offers_page(links[0], rule_list, force)
        if r2:
            seen_items = {text.norm(o["produto"]) for o in ofs}
            ofs = ofs + [o for o in r2[0] if text.norm(o["produto"]) not in seen_items]
            read_items.append(links[0])
    return ofs, read_items


SITE_SEARCHES = ["/pesquisa?terms={}", "/busca?q={}", "/search?q={}", "/busca?termo={}", "/pesquisa?q={}", "/busca/{}",
               "/catalogsearch/result/?q={}", "/search?type=product&q={}", "/{}?_q={}&map=ft"]
MAX_SEARCH_SITES = 6  # vezes SITE_SEARCH_ITEMS, quantas buscas em sites de loja cabem numa busca de ofertas; o resto vai na frente na próxima
SITE_SEARCH_ITEMS = 15  # por loja
MAX_OFFER_PAGES = 8  # páginas de ofertas abertas numa busca


def site_search(origin, info, search_term, force=False):
    """Usa a busca do próprio site, nos endereços que o robots.txt deixa, e lê os produtos com preço do resultado.
    O endereço que funcionou fica guardado (info["busca"]); sem nenhum, tenta de novo na semana seguinte."""
    rule_list = info.get("regras") or []
    tpl = info.get("busca")
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if tpl:
        attempt_to = [tpl]
    elif info.get("sem_busca", "") >= week and not force:
        return []
    else:
        attempt_to = SITE_SEARCHES
    q, q2 = urllib.parse.quote(search_term), match.core_term(search_term)
    for t in attempt_to:
        full_path = t.replace("{}", q)
        if not robots.is_allowed(rule_list, full_path):
            continue
        try:
            html_txt = web.page_txt(origin + full_path)
        except Exception as e:  # noqa: BLE001
            # O endereço que funciona não abriu: é o site que não respondeu, não o item que ele não tem (o 404)
            if tpl and not (isinstance(e, urllib.error.HTTPError) and e.code in (404, 410)):
                raise
            continue
        all_items = page_offers(html_txt, origin + full_path)
        vocabulary.learn_names([o["produto"] for o in all_items])
        ofs = [o for o, ok in zip(all_items, match.home_list(search_term, [o["produto"] for o in all_items])) if ok]
        if not ofs and q2 and robots.is_allowed(rule_list, t.replace("{}", urllib.parse.quote(q2))):  # "álcool perfumado" → "álcool"
            try:
                html2 = web.page_txt(origin + t.replace("{}", urllib.parse.quote(q2)))
                all2 = page_offers(html2, origin + t.replace("{}", urllib.parse.quote(q2)))
                vocabulary.learn_names([o["produto"] for o in all2])
                ofs = [o for o, ok in zip(all2, match.home_list(search_term, [o["produto"] for o in all2])) if ok]
            except Exception:  # noqa: BLE001
                ofs = []
        if ofs:
            info["busca"] = t
            info.pop("sem_busca", None)
            return ofs
    if not tpl:
        info["sem_busca"] = dates.now()
    return []


def site_searches():
    """{loja: endereço da busca do site, com {} no lugar das palavras}, das lojas em que a busca do site funcionou
    no teste. O Abrir na loja de uma oferta sem o link do produto procura nela, em vez de no Google."""
    memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
    return {names.store_key(m["nome"]): o + m["busca"] for o, m in memo.items()
            if isinstance(m, dict) and m.get("nome") and isinstance(m.get("busca"), str) and "{}" in m["busca"] and text.url_ok(o)}


def search_sites(cfg, items=None, cats=None):
    """Itens da lista pela busca do próprio site das lojas onde ela funcionou no teste. Devolve [(categoria, parcial)]."""
    every_item = items or shopping_list.list_names(cfg)
    memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
    near, mkts, followed = search_prompts.nearby_stores_cat(cfg), search_prompts.marked_mkts(cfg), house_stores.Followed(cfg)
    out, turn = [], turns.Round("busca", SITE_SEARCH_ITEMS, SITE_SEARCH_ITEMS * MAX_SEARCH_SITES)
    # A loja online que o Testar agora achou com busca no site, só com ela marcada
    for origin, m in turn.stores([(o, m) for o, m in memo.items() if m.get("busca") and m.get("nome") and not (m.get("marketplace") and names.mkt_id(m["nome"]) not in mkts)]):
        cat_id = "online" if m.get("marketplace") else search_prompts.store_category(m["nome"], near)  # fora do raio: loja que entrega
        if cats and cat_id not in cats or not followed.wants_name(m["nome"], cat_id):
            continue
        name_list = turn.items(origin, m["nome"], every_item)
        if not name_list:
            continue
        state.SEARCH["etapa"] = "busca do site · " + m["nome"]
        raw_list, errors, answered = [], 0, False
        for name in name_list:
            if errors >= silent_stores.GIVES_UP:
                silent_stores._queried(name, m["nome"], False)
                continue
            try:
                ofs = [dict(o, _q=a) for a in vocabulary.alternatives(name) for o in site_search(origin, m, a)]  # "asa ou sobrecoxa": cada lado
                if not ofs and vocabulary.fix_text(name):  # digitado errado: tenta como deve ser
                    ofs = [dict(o, _q=vocabulary.fix_text(name)) for o in site_search(origin, m, vocabulary.fix_text(name))]
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca do site de {m['nome']}: {e}")
                silent_stores._queried(name, m["nome"], False)
                errors += silent_stores._error_weight(e)
                continue
            silent_stores._queried(name, m["nome"], True)
            turn.done(origin, [name])
            errors, answered = 0, True
            time.sleep(0.4)  # devagar, para não pesar no site da loja
            cands = [{"nome": o["produto"], "preco": o["preco"], "de": o.get("preco_normal"), "tam": size.name_size(o["produto"]),
                      "link": o.get("link") or origin + (m.get("busca") or "").replace("{}", urllib.parse.quote(o["_q"]))} for o in ofs[:8]]
            if cands:
                ent, _ = search_direct.build_item(name, {m["nome"]: cands}, shipping="carrinho" if cat_id == "online" else None)
                raw_list.append(ent)
        if name_list and (errors >= silent_stores.GIVES_UP or not answered):
            silent_stores._went_mute(m["nome"])
        settings.log(f"busca do site de {m['nome']}: {len(raw_list)} de {len(name_list)} item(ns) com preço")
        if raw_list:
            stores_b = [] if cat_id == "online" else [{"rede": m["nome"], "site": origin, "fontes": ["Site"]}]
            out.append(results.normalize(cat_id, {"lojas": stores_b, "cupons": [], "ofertas": [], "lista": raw_list, "_via": "site"},
                                  dict(cfg, lista=[{"produto": x} for x in name_list])))
    turn.save(memo, shopping_list.list_names(cfg))
    return out


def _is_page_fresh(url):
    """A página lida nas últimas 12 horas sai do que está guardado, sem abrir o site."""
    kept = (data_files.read_json(OFFER_PAGES, {}) or {}).get(url) or {}
    return kept.get("em", "") >= (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds") and not page_browser.is_stale(kept)


def search_offer_pages(cfg, cats, already, items=None):
    """Lojas cuja página do site mostra os preços (achadas no teste do Encontrar lojas): itens da lista e ofertas, sem IA."""
    sources = data_files.read_json(price_test.PROBE_FILE, {}) or {}
    memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
    name_list = items or shopping_list.list_names(cfg)
    skip, followed = {text.norm(n) for v in already.values() for n in v}, house_stores.Followed(cfg)
    out, turn, opened = [], turns.Round("paginas", len(name_list), float("inf")), 0  # a página é uma só: serve à lista inteira
    pages = [(st["url"], (cat_id, k, st)) for cat_id, by in sources.items() if not cats or cat_id in cats for k, st in (by or {}).items()
             if isinstance(st, dict) and st.get("como") == "ofertas_site" and text.url_ok(st.get("url")) and k not in skip and followed.wants_name(st.get("nome") or k, cat_id)]
    for url, (cat_id, k, st) in turn.stores(pages):
        name = st.get("nome") or k
        opened += not _is_page_fresh(url)
        if opened > MAX_OFFER_PAGES:
            silent_stores.leave_for_next(name)
            continue
        turn.done(url, [])
        state.SEARCH["etapa"] = "ofertas do site · " + name
        try:
            ofs, _ = site_offers(url, memo.get(stores_direct.source_of(url)) or {})
        except Exception as e:  # noqa: BLE001
            settings.log(f"ofertas do site de {name}: {e}")
            silent_stores._went_mute(name, whole=True)
            continue
        if not ofs:
            continue
        item_list = weekly.prices_by_offer(ofs, name_list, set())
        brand = lambda x: dict(x, rede=name, fonte=x.get("fonte") or url)  # noqa: E731
        raw = {"_via": "site", "cupons": [],
                 "lojas": [{"rede": name, "endereco": None, "distancia_km": None, "fontes": ["Site"]}],
                 "ofertas": [dict(o, rede=name, preco_oferta=o["preco"], fonte=o.get("link") or url, encarte=True) for o in ofs[:20]],
                 "lista": [dict(it, precos=[brand(x) for x in it["precos"]], tamanhos=[brand(x) for x in it["tamanhos"]]) for it in item_list]}
        out.append(results.normalize(cat_id, raw, dict(cfg, lista=[{"produto": x} for x in name_list])))
        settings.log(f"ofertas do site de {name}: {len(ofs)} produto(s) na página, {len(item_list)} item(ns) da lista")
    turn.save({st.get("url") for by in sources.values() for st in (by or {}).values() if isinstance(st, dict)}, [])
    return out
