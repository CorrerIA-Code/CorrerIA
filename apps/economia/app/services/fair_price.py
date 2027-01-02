"""Esse preço está bom?."""
import os
import time
import urllib.request
from datetime import datetime, timedelta
from statistics import median

from ai import meaning, requests_economia as requests, usage
from data import files as data_files
from helpers import dates, money, text_economia as text
from matching import size
from search import compare
from services import offers, options, price_history
import settings
from shared.text_sizes import NAME

# «Esse preço está bom?»: o preço de uma oferta ou de um item comparado com o que o EconomIA já viu e com a faixa de preço no Brasil, pela
# IA de pesquisar na internet. Vão só o nome do produto e o tamanho (nada da casa, do CEP nem da cidade); a faixa de cada produto e tamanho
# fica guardada por 7 dias.
GOOD_PRICE_FILE = os.path.join(settings.DATA, "preco_bom.json")  # {chave: {em, min, max, tipico, resumo, fontes, modelo}} (600)
GOOD_PRICE_DAYS = 7
GOOD_PRICE_MAX = 300  # as faixas mais novas que ficam guardadas
GOOD_PRICE_HIST_DAYS = 180  # os preços daqui que contam
GOOD_PRICE_HIST_MIN = 3  # dias com preço para o histórico daqui decidir (antes da web)
GOOD_PRICE_CHEAP = 0.92  # até 92% da referência: bom
GOOD_PRICE_PRICEY = 1.08  # de 108% para cima: caro; no meio, normal
GOOD_PRICE_DISABLED = "Ligue o Usar IA em Mais › Configurações › Integrações."
GOOD_PRICE_NAMES = {"bom": "Bom", "normal": "Normal", "caro": "Caro"}
_GOOD_PRICE = {"espera_ate": 0.0, "erro": None}


def good_price_mode(cfg):
    """«ia» com o Usar IA ligado (a IA de pesquisar na internet), senão None."""
    return "ia" if options.is_ai_enabled(cfg) else None


def good_price_state(cfg):
    """Para a tela: se o botão aparece (modo) e o último erro."""
    return {"modo": good_price_mode(cfg) or "", "erro": _GOOD_PRICE["erro"]}


def _product_size(product, extent=None):
    t = " ".join(str(extent or "").split())[:30]
    if t:
        return t
    tn = size.stated(product)
    return offers.size_txt(tn) if tn else ""


def _product_hist(product, vet=None, extent=""):
    """Os preços que o EconomIA viu deste produto neste tamanho (o menor do dia de cada item da lista que é ele, pela regra das ofertas,
    com o sentido quando ligado: vet), dos últimos GOOD_PRICE_HIST_DAYS dias. O item sem tamanho no nome vale pelo de sempre dele nas lojas."""
    hist = data_files.read_json(price_history.DAY_PRICES, {}) or {}
    if not isinstance(hist, dict):
        return []
    since = (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=GOOD_PRICE_HIST_DAYS)).date().isoformat()
    o, out = {"produto": product if size.stated(product) or not extent else f"{product} · {extent}"}, []
    mine, usual = compare.offer_size(o), offers._list_bases(data_files.read_json(settings.OFFERS, {}) or {})
    for k, h in hist.items():
        if not isinstance(h, dict) or not isinstance(h.get("dias"), dict):
            continue
        name = str(h.get("nome") or k)
        base = None if size.stated(name) else usual.get(k)
        if (mine and base and (base[1] != mine[1] or not money.same_size(mine[0], base[0]))) or not offers.offers_for_item(name, [o], vet)[0]:
            continue
        out += [float(v[0]) for d, v in h["dias"].items() if str(d) >= since and isinstance(v, list) and v and money.number(v[0])]
    return out


def web_range(cfg, product, extent):
    """{em, min, max, tipico, resumo, fontes, modelo}: o preço do produto e do tamanho no Brasil, pela busca do Google;
    guardada por GOOD_PRICE_DAYS. None com tudo desligado, esperando depois de um 429 ou sem resposta que sirva."""
    k = text.norm(product) + "|" + text.norm(extent)
    d = data_files.read_json(GOOD_PRICE_FILE, {}) or {}
    d = d if isinstance(d, dict) else {}
    x = d.get(k)
    if isinstance(x, dict) and dates.data_ok(str(x.get("em") or "")) and \
            (datetime.strptime(dates.today_br(), "%Y-%m-%d") - datetime.strptime(x["em"], "%Y-%m-%d")).days < GOOD_PRICE_DAYS:
        return x
    mode = good_price_mode(cfg)
    if not mode or time.time() < _GOOD_PRICE["espera_ate"]:
        return None
    instructions = (f"Qual é o preço de «{product}»" + (f", na embalagem de {extent}," if extent else "") + " no Brasil hoje, nas lojas, "
                  "mercados e farmácias online? Use a busca na web. Só preços do Brasil, em reais, deste produto e deste tamanho: deixe "
                  "de fora kits, outros tamanhos, usados e o frete. A faixa é a do país, sem cidade.\n"
                  'Responda somente com um objeto JSON, sem texto antes ou depois: {"min": número, "max": número, "tipico": número, '
                  '"resumo": "uma frase curta", "fontes": [{"titulo": "nome do site", "url": "endereço da página"}]}, em reais e para '
                  "essa embalagem, com até 4 fontes. " + requests.NO_SEARCH_RULE)
    try:
        dd = requests.call_ai_task(usage.task_ai("preco_bom"), instructions, usage_info="busca")
    except settings.SearchError as e:  # o que houve e o que fazer (a cota, a IA que saiu, o formato); depois de um 429, 10 minutos sem pedir
        _GOOD_PRICE["erro"] = str(e)
        if isinstance(e, settings.QuotaError):
            _GOOD_PRICE["espera_ate"] = time.time() + 600
        settings.log(f"esse preço está bom: {e}")
        return None
    dd = dd if isinstance(dd, dict) else {}
    if dd.get("erro") == "sem_busca":
        _GOOD_PRICE["erro"] = requests.without_search()
        return None
    mn, mx, tp = money.number(dd.get("min")), money.number(dd.get("max")), money.number(dd.get("tipico"))
    if mn and mx and mn > mx:
        mn, mx = mx, mn
    tp = tp or (round((mn + mx) / 2, 2) if mn and mx else None)
    if not tp:
        _GOOD_PRICE["erro"] = "A busca não achou o preço desse produto."
        return None
    sources, sights = [], set()  # as páginas que serviram, sem repetir, até 4
    for f in dd.get("fontes") if isinstance(dd.get("fontes"), list) else []:
        if isinstance(f, dict) and text.url_ok(f.get("url")) and f["url"] not in sights and len(sources) < 4:
            sights.add(f["url"])
            sources.append({"titulo": text.clipped_text(f.get("titulo"), 80) or urllib.parse.urlsplit(f["url"]).netloc, "url": f["url"]})
    x = {"em": dates.today_br(), "min": mn, "max": mx, "tipico": tp, "resumo": text.clipped_text(dd.get("resumo"), 200), "fontes": sources}
    d.pop(k, None)
    d[k] = x
    for stale in list(d)[:-GOOD_PRICE_MAX]:
        del d[stale]
    data_files.write_json(GOOD_PRICE_FILE, d, mode=0o600)
    _GOOD_PRICE["erro"] = None
    return x


def good_price(cfg, product, price, extent=None):
    """O preço está bom? Primeiro o que o EconomIA já viu (com GOOD_PRICE_HIST_MIN dias ou mais), depois a faixa da web.
    → {"ok": True, "veredito": bom|normal|caro, "texto": uma linha, "fontes", "web", "hist"} ou {"ok": False, "msg"}."""
    product, price = " ".join(str(product or "").split())[:NAME], money.number(price)
    if not product or not price:
        return {"ok": False, "msg": "Falta o produto ou o preço."}
    if not good_price_mode(cfg):
        return {"ok": False, "msg": GOOD_PRICE_DISABLED}
    extent = _product_size(product, extent)
    hs = _product_hist(product, meaning._meaning_of(cfg), extent)
    hist = {"media": round(median(hs), 2), "dias": len(hs), "menor": min(hs)} if len(hs) >= GOOD_PRICE_HIST_MIN else None
    web = web_range(cfg, product, extent)
    ref = (hist or {}).get("media") or (web or {}).get("tipico")
    if not ref:
        return {"ok": False, "msg": _GOOD_PRICE["erro"] or "O EconomIA não viu esse produto antes, e a busca não respondeu. Tente de novo."}
    r = price / ref
    v = "bom" if r <= GOOD_PRICE_CHEAP else "caro" if r >= GOOD_PRICE_PRICEY else "normal"
    where = {"bom": "abaixo", "normal": "perto", "caro": "acima"}[v]
    band = ""
    if web:
        band = (f"de {money.br_price(web['min'])} a {money.br_price(web['max'])}, em geral {money.br_price(web['tipico'])}" if web.get("min") and web.get("max")
                 else f"em geral {money.br_price(web['tipico'])}")
    if hist:
        t = f"{money.br_price(price)}: {where} do que o EconomIA viu ({money.br_price(hist['media'])}, a mediana de {hist['dias']} dias)" + (f"; na web, {band}" if web else "") + "."
    else:
        t = f"{money.br_price(price)}: {where} do comum na web ({band})."
    return {"ok": True, "veredito": v, "texto": t, "fontes": (web or {}).get("fontes") or [], "web": web, "hist": hist,
            "produto": product, "tamanho": extent}
