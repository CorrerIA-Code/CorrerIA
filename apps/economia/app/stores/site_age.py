"""Desde quando existe o site da loja."""
import copy
import os
import threading
import time
from datetime import datetime, timedelta

from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import store_rating
from search import compare, queue, results
from services import official_tables, price_history
import settings
from shared import site_registry

# Loja nova demais: o dia em que o endereço do site foi criado vem do registro público dele (shared/site_registry.py), sem chave e sem IA; só
# o domínio vai para fora. O do antigo vale um ano (a data não muda); o do novo e o que o registro não disse, 30 dias. Com menos de 6 meses,
# a oferta ganha a etiqueta Site novo e o preço fica fora do menor preço: isso é posto na leitura (mark_new_sites), sem mudar as ofertas guardadas.
SITES_SINCE = os.path.join(settings.DATA, "sites_desde.json")
SITES_MAX = 500
NEW_SITE_MONTHS = 6
SITE_DAYS, NEW_SITE_DAYS = 365, 30
SITES_BATCH, SITES_LOOP, SITES_BREATHER = 6, 3, 1  # por busca, por minuto no laço, e os segundos entre um e outro
SITES_PAUSE, SITES_ERROR = 6 * 3600, 600  # o registro que recusou (403 ou 429) espera 6 horas; o que não respondeu, 10 minutos
_SITES = {"falta": True, "de_novo": 0.0}
# OFERTAS_RDAP: só para testes, uma lista de registros falsos
REGISTRY = site_registry.Registry(os.path.join(settings.DATA, "rdap_servers.json"), lambda: os.environ.get("OFERTAS_RDAP") or official_tables.address("rdap_list"),
                                  "EconomIA (Home Assistant)", SITES_PAUSE)
_sites_lock = threading.Lock()
# as lojas montadas dentro de uma plataforma: o endereço é dela, e a data também (uma loja de ontem pareceria antiga)
PLATFORMS = {"myshopify.com", "lojaintegrada.com.br", "mercadoshops.com.br", "lojavirtualnuvem.com.br", "nuvemshop.com.br", "commercesuite.com.br",
               "tray.com.br", "myvtex.com", "vtexcommercestable.com.br", "wixsite.com", "wordpress.com", "blogspot.com", "blogspot.com.br", "weebly.com",
               "webnode.com", "webnode.com.br", "godaddysites.com", "000webhostapp.com", "herokuapp.com", "azurewebsites.net", "cloudfront.net",
               "facebook.com", "instagram.com", "whatsapp.com"}


SITE_MUTED = "Não consegui saber agora desde quando o site existe. Tente de novo."
MutedSite = site_registry.Silent


def site_do_link(link):
    """O domínio da loja de um link; "" quando ele é de um buscador, de um marketplace ou de uma plataforma de lojas."""
    d = store_rating.domain_of(link)
    return "" if store_rating.e_de_outro(d) or d in PLATFORMS else d


def new_site(since, today=None):
    """O site criado nesse dia tem menos de 6 meses?"""
    if not since:
        return False
    today = today or dates.today_br()
    a, m = divmod(int(today[:4]) * 12 + int(today[5:7]) - 1 - NEW_SITE_MONTHS, 12)
    return since > f"{a:04d}-{m + 1:02d}-{today[8:]}"


def sites_since():
    d = data_files.read_json(SITES_SINCE, {})
    return {k: g for k, g in d.items() if isinstance(g, dict)} if isinstance(d, dict) else {}


def _site_is_valid(g, today):
    """O que está guardado ainda vale? O do antigo, um ano; o do novo e o que o registro não disse, 30 dias."""
    if not g:
        return False
    days = SITE_DAYS if g.get("desde") and not new_site(g["desde"], today) else NEW_SITE_DAYS
    return str(g.get("em") or "") > (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")


def site_since(d):
    """{"site", "desde": o dia em que foi criado ou None, "novo": menos de 6 meses}, do guardado ou perguntado agora."""
    today = dates.today_br()
    g = sites_since().get(d)
    if not _site_is_valid(g, today):
        try:
            g = {"desde": REGISTRY.created(d) or None, "em": today}
        except MutedSite:
            if not (g and g.get("desde")):  # o que já se sabia continua valendo
                raise
        else:
            with _sites_lock:
                all_items = dict(sites_since(), **{d: g})
                data_files.write_json(SITES_SINCE, dict(sorted(all_items.items(), key=lambda kv: str(kv[1].get("em") or ""))[-SITES_MAX:]))
            settings.log(f"site {d}: " + (f"criado em {g['desde']}" if g["desde"] else "o registro não diz desde quando existe"))
    return {"site": d, "desde": g["desde"], "novo": new_site(g["desde"], today)}


def store_since(name, link=None):
    """Desde quando existe o site de um preço: o do link ou, sem ele, o do marketplace com esse nome. Sem saber qual é (o Google
    Shopping, a loja dentro de uma plataforma), {"site": "", "desde": None, "novo": False}."""
    d = site_do_link(link) or (store_rating._store_domain(name) if store_rating.domain_of(link) not in PLATFORMS else "")
    return site_since(d) if d else {"site": "", "desde": None, "novo": False}


def ask_sites(sites, maximum):
    """Pergunta por até `maximo` dos sites que faltam, um de cada vez; o registro que não responde fica para depois. Devolve os novos."""
    g, today = sites_since(), dates.today_br()
    still_missing = [d for d in dict.fromkeys(sites) if d and not _site_is_valid(g.get(d), today)]
    new_ones, done, muted_list = [], 0, set()
    for d in still_missing:
        final = d.rsplit(".", 1)[-1]
        if done >= maximum:
            break
        if final in muted_list:
            continue
        if done:
            time.sleep(min(SITES_BREATHER, settings.QUOTA_WAIT))  # nos testes, nada
        try:
            new_ones += [d] if site_since(d)["novo"] else []
            done += 1
        except MutedSite as e:
            muted_list.add(final)
            settings.log(f"sites das lojas: o registro do .{final} não respondeu ({e}); fica para depois")
    _SITES["falta"] = _SITES["falta"] or len(still_missing) > done
    if muted_list:
        _SITES["de_novo"] = time.time() + SITES_ERROR
    return new_ones


def _offer_sites(of, items=None):
    """Os sites das lojas da internet com preço guardado: na lista, nas promoções e nos Comparar preço; com `itens`, só os deles."""
    us, web = [], lambda x: isinstance(x, dict) and results.network_cat(x.get("rede")) == "online"
    so = None if items is None else {text.norm(n) for n in items}
    for i in (of or {}).get("lista") or []:
        if isinstance(i, dict) and (so is None or text.norm(i.get("produto")) in so):
            us += [u for r, u in (i.get("links") or {}).items() if results.network_cat(r) == "online"]
            us += [t.get("fonte") for k in ("tamanhos", "similares") for t in i.get(k) or [] if web(t)]
    if so is None:
        us += [o.get("fonte") for c in (of or {}).get("categorias") or [] if isinstance(c, dict) for o in c.get("ofertas") or [] if web(o)]
        us += [p.get("fonte") for c in compare.comparisons().values() if isinstance(c, dict) for p in c.get("precos") or [] if isinstance(p, dict) and p.get("online")]
    return [d for d in map(site_do_link, us) if d]


def check_sites(maximum=SITES_BATCH, items=None):
    """Os sites que faltam das ofertas guardadas, poucos por vez. O preço de um site novo sai do menor preço de hoje no histórico."""
    if items is None:
        _SITES.update(falta=False, de_novo=0.0)
    new_ones = ask_sites(_offer_sites(data_files.read_json(settings.OFFERS, {}) or {}, items), maximum)
    if new_ones:
        price_history.note_prices()
    return new_ones


def sites_on_the_spot():
    """No laço do servidor: os sites que ficaram para depois, três por minuto, fora de uma busca."""
    return check_sites(SITES_LOOP) if _SITES["falta"] and time.time() >= _SITES["de_novo"] and not queue._is_busy() else []


def _the_new_ones():
    """{site: o dia em que foi criado}, só os com menos de 6 meses."""
    today = dates.today_br()
    return {d: g["desde"] for d, g in sites_since().items() if new_site(g.get("desde"), today)}


def mark_new_sites(of):
    """As ofertas com o dia (`site_novo`) nas de um site com menos de 6 meses. Na lista, o preço vai para o `a_parte` («novo») e o dia,
    para o `sites_novos`; os outros são comparados de novo sem ele (perto de um preço falso, o certo parecia um kit)."""
    new_ones = _the_new_ones()
    if not new_ones or not isinstance(of, dict):
        return of
    of, usual = copy.deepcopy(of), None
    day = lambda r, u: new_ones.get(site_do_link(u)) if results.network_cat(r) == "online" else None  # noqa: E731

    def brand(xs):
        did_find = [x for x in xs or [] if isinstance(x, dict) and day(x.get("rede"), x.get("fonte"))]
        for x in did_find:
            x["site_novo"] = day(x["rede"], x["fonte"])
        return did_find
    for i in of.get("lista") or []:
        if not isinstance(i, dict):
            continue
        price_values, links = i.get("precos") or {}, i.get("links") or {}
        mine_list, size_list = {r: day(r, links.get(r)) for r in price_values if day(r, links.get(r))}, brand(i.get("tamanhos"))
        brand(i.get("similares"))
        if not mine_list and not size_list:
            continue
        usual = results.usual_prices() if usual is None else usual
        rest = dict(i, precos={r: v for r, v in price_values.items() if r not in mine_list}, tamanhos=[t for t in i.get("tamanhos") or [] if t not in size_list])
        ap = {r: v for r, v in (i.get("a_parte") or {}).items() if r in rest["precos"] and v == "tamanho"}
        ap.update(results.unusual(rest, ap, usual.get(text.norm(i.get("produto")))))
        i["a_parte"] = dict(ap if len(ap) < len(rest["precos"]) else {}, **dict.fromkeys(mine_list, "novo"))
        i["sites_novos"] = mine_list
    for c in of.get("categorias") or []:
        if isinstance(c, dict):
            brand(c.get("ofertas"))
    return of


def new_site_txt(o):
    """«, site novo (existe desde 14/12/2026): confira bem a loja antes de comprar» de uma oferta; "" nas outras."""
    return f', site novo (existe desde {dates.br_date(o["site_novo"])}): confira bem a loja antes de comprar' if o.get("site_novo") else ""


def new_sites_txt(i):
    """Os preços de um item em sites novos, que ficam fora do mais barato; "" sem nenhum."""
    ps = [f'{p["loja"]} {money.br_price(p["preco"])} (o site existe desde {dates.br_date(p["site_novo"])})' for p in i["precos"] if p.get("site_novo")][:3]
    return "fora do mais barato, em site novo: " + ", ".join(ps) if ps else ""
