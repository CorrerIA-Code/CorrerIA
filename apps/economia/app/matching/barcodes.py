"""O código de barras de um produto."""
import json
import os
import re
import urllib.request

from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import inventory, web
from matching import size, vocabulary
from shared import open_facts
from stores import direct as stores_direct


def matched():
    return data_files.read_json(vocabulary.MATCHED, {}) or {}


def store_matched(item, eans, store=None, sections=()):
    """Guarda o código de barras dos produtos casados com certeza e, por loja, a seção onde eles ficam."""
    eans = [e for e in eans if re.fullmatch(r"\d{8,14}", str(e or ""))]
    sections = [s for s in sections if s]
    if not eans and not (store and sections):
        return
    c = matched()
    k = text.norm(item)
    current = c.get(k) or {}
    new_item = list(dict.fromkeys((current.get("eans") or []) + eans))[-20:]
    secs = dict(current.get("secoes") or {})
    if store and sections:
        secs[store] = list(dict.fromkeys((secs.get(store) or []) + sections))[-4:]
    if new_item != (current.get("eans") or []) or secs != (current.get("secoes") or {}):
        c[k] = dict({"eans": new_item, "em": dates.now()}, **({"secoes": secs} if secs else {}))
        data_files.write_json(vocabulary.MATCHED, c)


def list_eans(cfg):
    """{item normalizado: código de barras} dos itens postos na lista pelo código de barras."""
    return {text.norm(config.name_of_item(i)): str(i["ean"]) for i in (cfg.get("lista") or [])
            if isinstance(i, dict) and config.name_of_item(i) and valid_ean(str(i.get("ean") or ""))}


def valid_ean(e):
    """EAN-8, UPC-A (12), EAN-13 ou GTIN-14 com o dígito verificador certo."""
    if not re.fullmatch(r"\d{8}|\d{12,14}", e or ""):
        return False
    d = [int(x) for x in e]
    total = sum(x * (3 if i % 2 == 0 else 1) for i, x in enumerate(reversed(d[:-1])))
    return (10 - total % 10) % 10 == d[-1]


OFF_API = os.environ.get("OFERTAS_OFF", "")  # só para testes, no lugar do endereço da tabela


def _tables():
    """Na hora: o official_tables usa o valid_ean daqui para conferir a tabela dos remédios."""
    from services import official_tables
    return official_tables


def _limit():
    return _tables().barcode_limit()


FACTS = open_facts.OpenFacts("EconomIA", lambda: OFF_API or _tables().address(open_facts.ADDRESS), _limit)


def _open_facts_read(ean, fields):
    """O produto de um código nas bases abertas, só com os campos pedidos: o dicionário, {} (o código não está lá) ou None (sem resposta)."""
    try:
        return FACTS.read(ean, fields)
    except open_facts.NoAnswer:
        return None


def _open_facts(ean):
    """O produto de um código nas bases abertas (Food, Beauty, Products e Pet Food): (nome, base), ou None."""
    p = _open_facts_read(ean, "product_name,product_name_pt,brands,quantity")
    if not p:
        return None
    name = text.clipped_text(p.get("product_name_pt") or p.get("product_name"), 80) or ""
    brand = text.clipped_text(str(p.get("brands") or "").split(",")[0], 30) or ""
    qty_count = text.clipped_text(p.get("quantity"), 20) or ""
    if brand and text.norm(brand) not in text.norm(name):
        name = (name + " " + brand).strip()
    if qty_count and not size.name_size(name):
        name = (name + " " + qty_count).strip()
    return (name, open_facts.base_name(p)) if name else None


def _ean_inventaria(ean):
    """Consulta o EAN no InventarIA conectado (aproveita cache local de EAN, Open Facts e chave da SI5 Global)."""
    j = inventory._integration_of("inventario") or {}
    key = str(j.get("chave") or "").strip()
    if not key:
        return None
    for base in (j.get("url"), j.get("ip_url")):
        if not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(
            str(base).rstrip("/") + "/api/integracao/ean/" + ean,
            headers={"Authorization": "Bearer " + key, "X-App": "EconomIA", "Accept": "application/json"},
        )
        try:
            with inventory._NO_PROXY.open(req, timeout=8) as r:
                d = json.loads(web._read_it(r, 200_000).decode("utf-8", "replace") or "{}")
        except (urllib.error.HTTPError, OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("ok"):
            name = text.clipped_text(d.get("nome"), 120) or ""
            if name:
                source = text.clipped_text(d.get("fonte"), 40) or "InventarIA"
                return {"nome": name, "fonte": f"{source} (InventarIA)" if source != "InventarIA" else "InventarIA"}
        if isinstance(d, dict) and d.get("ok") is False:
            return None
    return None


def product_by_ean(ean, cfg):
    """O produto de um código de barras: primeiro nas lojas com busca direta (nome, preço e link da loja do CEP), depois
    na integração do InventarIA (cache local + SI5 Global + Open Facts) e nas bases Open Facts (Food, Beauty, Products e
    Pet Food). Diz também se o código já é de um item da lista."""
    ean = re.sub(r"\D", "", str(ean or ""))
    if len(ean) == 12:
        ean = "0" + ean  # UPC-A é um EAN-13 que começa com 0
    if not valid_ean(ean):
        return {"ok": False, "msg": "Esse número não é um código de barras válido. Confira os dígitos."}
    if len(ean) == 13 and ean[0] == "2":
        return {"ok": False, "ean": ean, "msg": "É um código de balança ou da própria loja: só vale lá. Escreva o nome do produto."}
    in_list = [config.name_of_item(i) for i in (cfg.get("lista") or []) if isinstance(i, dict) and str(i.get("ean") or "") == ean]
    in_list += [k for k, v in matched().items() if ean in (v.get("eans") or []) and k not in map(text.norm, in_list)]
    for k, store in sorted(stores_direct.all_direct().items(), key=lambda kv: not kv[1].get("da_casa")):
        try:
            reg = stores_direct.direct_region(k, cfg.get("cep"))[0] if cfg.get("cep") else None
            did_find = [c for c in stores_direct.search_vtex(k, ean, reg, 5) if c.get("ean") == ean]
        except Exception:  # noqa: BLE001
            continue
        if did_find:
            c = did_find[0]
            return {"ok": True, "ean": ean, "nome": c["nome"], "fonte": store["nome"], "preco": c["preco"], "link": c["link"], "na_lista": in_list[:1]}
    inv = _ean_inventaria(ean)
    if inv:
        return {"ok": True, "ean": ean, "nome": inv["nome"], "fonte": inv["fonte"], "na_lista": in_list[:1]}
    found = _open_facts(ean)
    if found:
        return {"ok": True, "ean": ean, "nome": found[0], "fonte": found[1], "na_lista": in_list[:1]}
    return {"ok": False, "ean": ean, "na_lista": in_list[:1],
            "msg": "Não achei esse código nas lojas nem no Open Food Facts ou demais bases de códigos. Escreva o nome como está na embalagem: o código fica guardado no item."}


def wants_similar(cfg):
    return {text.norm(config.name_of_item(i)) for i in (cfg.get("lista") or []) if isinstance(i, dict) and i.get("similares") and config.name_of_item(i)}
