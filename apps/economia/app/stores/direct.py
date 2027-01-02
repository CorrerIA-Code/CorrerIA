"""As lojas em que o próprio site responde com o preço (VTEX)."""
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import config, files as data_files
from flyers import flyer_sites
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from matching import size, vocabulary
import settings
from stores import home_mark, house_stores, names, region, store_list, turns
from shared import robots

# ---------- busca direta nas lojas: o próprio site responde com o preço da loja do CEP ----------
# Muita loja usa a VTEX: /api/checkout/pub/regions diz qual loja da rede atende o CEP, e a busca do site (intelligent-search) devolve produto, preço
# e estoque dessa loja. Não precisa de login nem de IA. Nenhuma vem escrita aqui: o EconomIA testa o site das que o mapa mostra perto da casa e das
# que a pessoa cadastrou, e guarda em lojas_site.json as que têm a busca e deixam usar.
VTEX_TEST = os.environ.get("OFERTAS_VTEX_TESTE")  # só para testes: um servidor falso no lugar dos sites
_regions = {}
_sellers = {}  # Id da região -> os vendedores (sellers) que atendem o CEP, na ordem do site: o primeiro é a loja
EMPTY_SEARCHES = {"de", "da", "do", "das", "dos", "para", "com", "em", "e", "a", "o", "p", "c", "sem", "tipo", "ou"}
UNIT_NAME = size.UNIT_NAME  # o número e a medida, que as buscas por nome tiram


VTEX_FOUND = {}  # lojas cadastradas ou achadas no mapa, com site VTEX que permite consulta automática
_read = {"memo": False, "casa": None}  # casa: a marca da casa de quem são as que estão na memória
SITE_STORES = os.path.join(settings.DATA, "lojas_site.json")
FIRST_TIME = 15  # quantos sites se testam na primeira busca da casa, quando nenhum foi testado ainda
VTEX_PATHS = ("/api/checkout/pub/regions", "/api/io/_v/api/intelligent-search/product_search/")


def all_direct():
    """{chave: {nome, site, categoria, da_casa?}} das lojas com busca direta. Depois de abrir o módulo, vêm do que ficou guardado."""
    now = home_mark.mark_of()
    if _read["casa"] and not home_mark.same_home(_read["casa"], now):
        VTEX_FOUND.clear()
        _read["memo"] = False
    if not _read["memo"]:
        for k, v in _from_memo(house_stores.keep_used(), config.load_config()).items():
            VTEX_FOUND.setdefault(k, v)
        _read["memo"] = True
    _read["casa"] = now
    return dict(VTEX_FOUND)


def _from_memo(memo, cfg):
    marked, out = search_prompts.marked_mkts(cfg), {}
    for o, m in memo.items():
        if m.get("marketplace") and names.mkt_id(m.get("nome") or "") not in marked:
            continue  # A loja online que o Testar agora achou, só com ela marcada
        if m.get("vtex") and m.get("permite") and m.get("nome"):
            out[text.slug(m["nome"], 30)] = {"nome": m["nome"], "site": o, "categoria": m.get("categoria") or "mercados", **({"da_casa": True} if m.get("da_casa") else {})}
    return out


def direct_name(name):
    """Nome de uma loja com busca direta escrito do jeito dela (Solaris Supermercados → Solaris)."""
    words = text.norm(name).split()
    starts = {"".join(words[:n + 1]) for n in range(len(words))}
    return next((store["nome"] for k, store in all_direct().items() if k.replace("-", "") in starts and not names.two_formats(name, store["nome"])), name)


def direct_site(key):
    return VTEX_TEST.rstrip("/") + "/" + key if VTEX_TEST else (all_direct().get(key) or {}).get("site")


def source_of(u):
    if VTEX_TEST and u.startswith(VTEX_TEST):  # nos testes cada loja é uma pasta do servidor falso
        return VTEX_TEST.rstrip("/") + "/" + u[len(VTEX_TEST):].strip("/").split("/")[0]
    sp = urllib.parse.urlsplit(u)
    return f"{sp.scheme}://{sp.netloc}".lower()


def testa_site(origin, cep):
    """O site é uma loja VTEX que permite consulta automática? Primeiro lê o robots.txt; só consulta se ele deixar."""
    res = {"vtex": False, "permite": False, "em": dates.now()}
    try:
        txt = web.page_txt(origin + "/robots.txt")
    except urllib.error.HTTPError as e:
        txt = "" if e.code == 404 else None
        if txt is None:
            res["erro"] = (f"recusou o acesso de programas (erro {e.code})" if e.code in (401, 403, 429)
                           else f"respondeu com erro {e.code}")
            res["bloqueio"] = e.code in (401, 403, 429)
    except Exception as e:  # noqa: BLE001
        txt = None
        r = getattr(e, "reason", None) or e
        raw = f"{type(r).__name__}: {r}"[:140]
        t = raw.lower()
        res["detalhe"] = raw
        if "timed out" in t or "timeout" in t:
            res["erro"] = "demorou demais para responder"
        elif any(x in t for x in ("remotedisconnected", "closed connection", "connection reset", "connectionreset",
                                  "connection aborted", "eof occurred", "unexpected_eof", "incompleteread")):
            res["erro"] = "fechou a conexão sem responder ao EconomIA. No navegador ele abre: é a proteção do site contra acesso de programas"
            res["bloqueio"] = True
        elif "ssl" in t or "certificate" in t:
            res["erro"] = "teve erro de conexão segura"
        elif "name or service" in t or "getaddrinfo" in t or "nodename" in t:
            res["erro"] = "não foi encontrado"
        else:
            res["erro"] = "não respondeu"
    if txt is None:
        res["em"] = (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(timespec="seconds")  # sem resposta: tenta amanhã
        res["sem_resposta"] = True
        return res
    rule_list = robots.parse_rules(txt)
    res["regras"] = rule_list[:80]
    res["sitemaps"] = [u for u in re.findall(r"(?im)^\s*sitemap:\s*(\S+)", txt) if text.url_ok(u)][:6]
    res["paginas"] = robots.is_allowed(rule_list, "/")
    res["permite"] = all(robots.is_allowed(rule_list, c) for c in VTEX_PATHS)
    if res["permite"]:
        try:
            res["vtex"] = isinstance(web.http_json(origin + "/api/checkout/pub/regions?country=BRA&postalCode=" + re.sub(r"\D", "", str(cep or "")), timeout=10), list)
        except Exception:  # noqa: BLE001
            pass
    return res


def network_site(name, city=""):
    """O site de uma rede conhecida, da tabela das lojas, para a loja que o mapa mostra sem site ("Atacadão Exemplópolis" → atacadao.com.br; "Atacadão Dia a
    Dia" não é a mesma rede). O nome de farmácia costuma vir com a filial depois ("FarmaSesi - Centro", "Droga Raia Centro")."""
    strip = set(text.norm(city or "").split())
    k = " ".join(w for w in names.store_key(name).split() if w not in strip)
    if k in store_list.CHAINS:
        return store_list.CHAINS[k][0]
    return next((site for key, (site, branches) in store_list.CHAINS.items() if branches and k.startswith(key + " ")), None)


def site_candidates(cfg):
    """Sites das lojas cadastradas e das achadas pela última busca: {origem: (nome, categoria)}."""
    out = {}
    for a in ((cfg.get("lojas") or {}).get("adicionar") or []):
        if isinstance(a, dict) and text.url_ok(a.get("site")) and a.get("categoria") in ("mercados", "farmacias", "petshops") and text.clipped_text(a.get("nome"), 60):
            out[source_of(a["site"])] = (text.clipped_text(a["nome"], 60).split(",")[0].strip(), a["categoria"])
    try:
        city = postal_code.home_city(cfg)
    except Exception:  # noqa: BLE001
        city = ""
    for c in (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops"):
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            if not isinstance(l, dict) or not name_list.get(l.get("rede")) or "folheto" in l:
                continue
            site = l.get("site") if text.url_ok(l.get("site")) else network_site(name_list[l["rede"]], city)
            if site:
                out.setdefault(source_of(site), (name_list[l["rede"]], c["id"]))
    for cat, stores in house_stores.on_the_map().items():  # na primeira busca, só o mapa sabe quais há perto
        for l in stores:
            site = l.get("site") if text.url_ok(l.get("site")) else network_site(l["nome"], city)
            if site:
                out.setdefault(source_of(site), (names.pretty_name(l["nome"]) if l["nome"] == l["nome"].upper() else l["nome"], cat))
    of = data_files.read_json(settings.OFFERS, {}) or {}
    links = {}
    for i in of.get("lista") or []:
        for rid, u in ((i.get("links") or {}).items() if isinstance(i, dict) else []):
            links.setdefault(rid, u)
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") != "online":
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("fonte"):
                links.setdefault(o.get("rede"), o["fonte"])
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid = l.get("rede") if isinstance(l, dict) else None
            if l.get("regional") and name_list.get(rid) and text.url_ok(links.get(rid)):
                out.setdefault(source_of(links[rid]), (name_list[rid], "online"))
    # Os mercados da região que o site diz que entregam no CEP (fora do raio: entram como Online)
    for m in region.stored_region(cfg):
        if (m.get("entrega") or {}).get("atende") and text.url_ok(m.get("site")):
            out.setdefault(source_of(m["site"]), (m["nome"], "online"))
    flyers = {a["base"] for a in flyer_sites.AGGREGATORS}
    return {o: v for o, v in out.items() if o not in flyers}


def test_again(memo, o, cep, name, category):
    """Testa o site e guarda em memo. Fora do ar hoje, o que já se sabia dele continua: a loja não perde a busca por um dia ruim."""
    before = memo.get(o) or {}
    memo[o] = dict(testa_site(o, cep), nome=name, categoria=category)
    if before.get("da_casa"):
        memo[o].update({k: before[k] for k in ("nome", "categoria", "da_casa")})
    if memo[o].get("sem_resposta"):
        memo[o].update({k: before[k] for k in ("vtex", "permite", "paginas", "regras", "sitemaps") if before.get(k)})
    return memo[o]


def refreshes_direct(cfg, max_novas=6):
    """Testa o site das lojas (uma vez por semana cada) e liga a busca direta nas que são VTEX e permitem consulta."""
    memo = house_stores.keep_used()
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    new_list, max_novas = 0, max_novas if memo or not max_novas else max(max_novas, FIRST_TIME)
    for o, (name, cat) in turns.longest_waiting(site_candidates(cfg).items(), lambda row: (memo.get(row[0]) or {}).get("em")):
        m = memo.get(o)
        if m and m.get("em", "") >= week:
            if not m.get("da_casa"):  # a da casa fica com o nome de antes: é por ele que se acham o histórico e o que se aprendeu dela
                m.update({"nome": name, "categoria": cat})
            continue
        if new_list >= max_novas:
            continue
        new_list += 1
        test_again(memo, o, cfg.get("cep"), name, cat)
        settings.log(f"site de {name}: " + (f"sem resposta ({memo[o].get('detalhe') or memo[o].get('erro')}), tento de novo amanhã" if memo[o].get("sem_resposta") else "busca direta ligada" if memo[o]["vtex"] else
                                   "não deixa programas usarem a busca do site" + (", mas deixa abrir as páginas de produto" if memo[o].get("paginas") else "")
                                   if not memo[o]["permite"] else "sem busca direta"))
    if new_list:
        data_files.write_json(SITE_STORES, memo)
    VTEX_FOUND.clear()
    VTEX_FOUND.update(_from_memo(memo, cfg))
    _read.update(memo=True, casa=home_mark.mark_of(cfg))
    return memo


def direct_region(key, cep):
    """(id da região, nome da loja) que atende o CEP; (None, None) se a loja não entrega nele."""
    cep = re.sub(r"\D", "", str(cep or ""))
    k = (key, cep)
    if k in _regions and time.time() - _regions[k][2] < 6 * 3600:
        return _regions[k][:2]
    d = web.http_json(direct_site(key) + "/api/checkout/pub/regions?country=BRA&postalCode=" + cep)
    r = d[0] if isinstance(d, list) and d else {}
    vend = (r.get("sellers") or [{}])[0] if r.get("sellers") else {}
    name = str(vend.get("name") or "").strip()
    if re.fullmatch(r"[a-z]+\d*", name):  # "solaris01": código, não nome de loja
        name = ""
    val = (r.get("id") if vend else None, name)
    _regions[k] = (*val, time.time())
    if val[0]:
        _sellers[val[0]] = [str(v.get("id") or "") for v in r["sellers"] if isinstance(v, dict)]
    return val


def vtex_section(prod):
    """A seção onde a loja cadastrou o produto, do nível mais fundo: ("acougue/aves/frango", "Frango"), ou ("", "")."""
    cats = [str(c) for c in (prod.get("categories") or []) if str(c).strip("/ ")]
    if not cats:
        return "", ""
    background = [x.strip() for x in max(cats, key=lambda c: c.strip("/").count("/")).strip("/").split("/") if x.strip()]
    return "/".join(text.norm(x) for x in background), background[-1]


def same_section(a, b):
    """Uma seção dentro da outra (Açougue ⊃ Açougue › Aves) conta como a mesma; seções irmãs não."""
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def store_offer(key, it, area=None):
    """(a oferta com estoque, quem vende). Vale a da própria loja: a que atende o CEP, o vendedor 1 ou um com o nome dela; depois, outra que atende o
    CEP. Sem a loja entre os vendedores, a que o site mostra (sellerDefault) ou a mais barata, dizendo de quem é. (None, ""): a loja não tem."""
    vs = [v for v in it.get("sellers") or [] if isinstance(v, dict)]
    code_id, of_region = lambda v: str(v.get("sellerId") or ""), _sellers.get(area) or []
    together = lambda t: text.norm(str(t or "")).replace(" ", "").replace("-", "")  # noqa: E731
    name_list = {n for n in (together(key), together((all_direct().get(key) or {}).get("nome"))) if len(n) > 2}
    its = [v for v in vs if code_id(v) in ["1", *of_region[:1]] or any(n in together(v.get(k)) for n in name_list for k in ("sellerId", "sellerName"))]
    groups = [[v for v in vs if code_id(v) in of_region[:1]], its, [v for v in vs if code_id(v) in of_region]]
    if not its:
        groups += [[v for v in vs if v.get("sellerDefault") is True], vs]
    for g in groups:
        has = [v for v in g if money.number((v.get("commertialOffer") or {}).get("Price")) and (v["commertialOffer"].get("AvailableQuantity") or 0) > 0]
        if has:
            v = min(has, key=lambda x: money.number(x["commertialOffer"].get("Price")))
            who = "" if v in its else str(v.get("sellerName") or "").strip()
            return v["commertialOffer"], "" if re.fullmatch(r"[a-z]*\d*", who) else who[:24]  # "loja78": código, não nome
    return None, ""


def pack_weight(it):
    """(a unidade, quantas vêm na embalagem) do produto vendido por peso ou volume, de que a VTEX dá o preço por kg ou litro; ("", 1) nos outros."""
    unit = str(it.get("measurementUnit") or "").strip().lower()
    if unit not in money.UNITS or money.UNITS[unit][0] not in ("kg", "L"):
        return "", 1
    return unit, money.qty_ok(it.get("unitMultiplier")) or 1


def search_vtex(key, search_term, area, count=12, facets=None):
    params = {"query": search_term, "count": count, "locale": "pt-BR"}
    if area:
        params["regionId"] = area
    full_path = (facets.strip("/") + "/") if facets else ""
    d = web.http_json(direct_site(key) + "/api/io/_v/api/intelligent-search/product_search/" + full_path + "?" + urllib.parse.urlencode(params)) or {}
    out = []
    for prod in d.get("products") or []:
        name = str(prod.get("productName") or "").strip()
        if not name or size.several_products(name) or text.norm(name).startswith("kit "):
            continue
        search_in = " ".join([name, str(prod.get("brand") or ""), *[str(c) for c in prod.get("categories") or []][:4]])
        vocabulary.learn_names([name], [prod.get("brand") or ""])
        for it in (prod.get("items") or [])[:1]:
            o, who = store_offer(key, it, area)
            if not o:
                continue
            price, src = money.number(o.get("Price")), money.number(o.get("ListPrice"))
            extent = size.name_size(name)
            unit, mult = pack_weight(it)  # "Sobrecoxa 2,3 kg": R$ 14,98/kg × 2,3 = R$ 34,45 a bandeja
            if unit and abs(mult - 1) > 0.001:
                price = round(price * mult, 2)
                src = round(src * mult, 2) if src else src
                extent = money.measurement(mult, unit) or extent
            elif unit and not extent:
                extent = money.measurement(1, unit)
            brand = text.clipped_text(prod.get("brand"), 30) or ""
            short = (brand + " " + search_prompts.fmt_base({"quantidade": extent[0], "unidade": extent[1]})) if brand and extent else name[:60]
            if who:
                short = f"{short[:60 - 14 - len(who)]}, vendido por {who}"
            sec, section_name = vtex_section(prod)
            img = next((str(x.get("imageUrl") or "") for x in it.get("images") or [] if isinstance(x, dict)), "")
            out.append({"nome": name, "curto": short, "busca_em": search_in, "preco": price, "de": src if src and src > price + 0.004 else None, "tam": extent,
                        "ean": str(it.get("ean") or ""), "secao": sec, "secao_nome": section_name, "marca": brand,
                        **({"foto": img[:500]} if text.url_ok(img) else {}),
                        "link": str((all_direct().get(key) or {}).get("site") or "") + str(prod.get("link") or "")})
    return out


def direct_stores_status(cfg):
    out = []
    memo = refreshes_direct(cfg, 0)
    for k, store in all_direct().items():
        try:
            reg, name = direct_region(k, cfg.get("cep"))
            out.append({"id": k, "nome": store["nome"], "atende": bool(reg), "loja": name})
        except Exception as e:  # noqa: BLE001
            out.append({"id": k, "nome": store["nome"], "atende": None, "erro": str(e)[:120]})
    page_no = sorted(m["nome"] for m in memo.values() if m.get("nome") and m.get("paginas") and not (m.get("vtex") and m.get("permite")))
    return out + [{"id": text.slug(n, 30), "nome": n, "atende": None, "paginas": True} for n in page_no]
