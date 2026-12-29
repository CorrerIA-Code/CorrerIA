"""O código de barras de um produto."""
import json
import os
import re
import urllib.request

from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import inventory, web
from matching import size, vocabulary
from stores import direct as stores_direct


def casados():
    return data_files.ler_json(vocabulary.CASADOS, {}) or {}


def guarda_casados(item, eans, loja=None, secoes=()):
    """Guarda o código de barras dos produtos casados com certeza e, por loja, a seção onde eles ficam."""
    eans = [e for e in eans if re.fullmatch(r"\d{8,14}", str(e or ""))]
    secoes = [s for s in secoes if s]
    if not eans and not (loja and secoes):
        return
    c = casados()
    k = text.norm(item)
    atual = c.get(k) or {}
    novo = list(dict.fromkeys((atual.get("eans") or []) + eans))[-20:]
    secs = dict(atual.get("secoes") or {})
    if loja and secoes:
        secs[loja] = list(dict.fromkeys((secs.get(loja) or []) + secoes))[-4:]
    if novo != (atual.get("eans") or []) or secs != (atual.get("secoes") or {}):
        c[k] = dict({"eans": novo, "em": dates.agora()}, **({"secoes": secs} if secs else {}))
        data_files.gravar_json(vocabulary.CASADOS, c)


def eans_da_lista(cfg):
    """{item normalizado: código de barras} dos itens postos na lista pelo código de barras."""
    return {text.norm(config.nome_item(i)): str(i["ean"]) for i in (cfg.get("lista") or [])
            if isinstance(i, dict) and config.nome_item(i) and ean_valido(str(i.get("ean") or ""))}


def ean_valido(e):
    """EAN-8, UPC-A (12), EAN-13 ou GTIN-14 com o dígito verificador certo."""
    if not re.fullmatch(r"\d{8}|\d{12,14}", e or ""):
        return False
    d = [int(x) for x in e]
    soma = sum(x * (3 if i % 2 == 0 else 1) for i, x in enumerate(reversed(d[:-1])))
    return (10 - soma % 10) % 10 == d[-1]


OFF_API = os.environ.get("OFERTAS_OFF", "https://world.openfoodfacts.org")
# A API v3 (a v2 está marcada como antiga). Com product_type=all, um pedido só procura nas quatro bases: o Open Food Facts responde ou manda para a
# base certa, e o product_type diz qual foi. A versão fica presa na 3.6.
OPEN_FACTS = {"food": "Open Food Facts", "beauty": "Open Beauty Facts", "product": "Open Products Facts", "petfood": "Open Pet Food Facts"}


def _open_facts_le(ean, campos):
    """O produto de um código nas bases abertas, só com os campos pedidos: o dicionário, {} (o código não está lá) ou None (sem resposta)."""
    req = urllib.request.Request(
        f"{str(OFF_API).rstrip('/')}/api/v3.6/product/{ean}?product_type=all&fields=product_type,{campos}",
        headers={"User-Agent": "EconomIA (Home Assistant; +https://github.com/CorrerIA-Code/CorrerIA)", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(web._le(r, 500_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:  # o código que não existe vem como 404
        return {} if e.code == 404 else None
    except Exception:  # noqa: BLE001
        return None
    p = d.get("product") if isinstance(d, dict) and str(d.get("status") or "").startswith("success") else None
    return p if isinstance(p, dict) else {}


def _open_facts(ean):
    """O produto de um código nas bases abertas (Food, Beauty, Products e Pet Food): (nome, base), ou None."""
    p = _open_facts_le(ean, "product_name,product_name_pt,brands,quantity")
    if not p:
        return None
    nome = text.texto(p.get("product_name_pt") or p.get("product_name"), 80) or ""
    marca = text.texto(str(p.get("brands") or "").split(",")[0], 30) or ""
    qtd = text.texto(p.get("quantity"), 20) or ""
    if marca and text.norm(marca) not in text.norm(nome):
        nome = (nome + " " + marca).strip()
    if qtd and not size.tamanho_nome(nome):
        nome = (nome + " " + qtd).strip()
    return (nome, OPEN_FACTS.get(str(p.get("product_type") or "food"), "Open Food Facts")) if nome else None


def _ean_inventaria(ean):
    """Consulta o EAN no InventarIA conectado (aproveita cache local de EAN, Open Facts e chave da SI5 Global)."""
    j = inventory._integracao_de("inventario") or {}
    chave = str(j.get("chave") or "").strip()
    if not chave:
        return None
    for base in (j.get("url"), j.get("ip_url")):
        if not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(
            str(base).rstrip("/") + "/api/integracao/ean/" + ean,
            headers={"Authorization": "Bearer " + chave, "X-App": "EconomIA", "Accept": "application/json"},
        )
        try:
            with inventory._SEM_PROXY.open(req, timeout=8) as r:
                d = json.loads(web._le(r, 200_000).decode("utf-8", "replace") or "{}")
        except (urllib.error.HTTPError, OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("ok"):
            nome = text.texto(d.get("nome"), 120) or ""
            if nome:
                fonte = text.texto(d.get("fonte"), 40) or "InventarIA"
                return {"nome": nome, "fonte": f"{fonte} (InventarIA)" if fonte != "InventarIA" else "InventarIA"}
        if isinstance(d, dict) and d.get("ok") is False:
            return None
    return None


def produto_por_ean(ean, cfg):
    """O produto de um código de barras: primeiro nas lojas com busca direta (nome, preço e link da loja do CEP), depois
    na integração do InventarIA (cache local + SI5 Global + Open Facts) e nas bases Open Facts (Food, Beauty, Products e
    Pet Food). Diz também se o código já é de um item da lista."""
    ean = re.sub(r"\D", "", str(ean or ""))
    if len(ean) == 12:
        ean = "0" + ean  # UPC-A é um EAN-13 que começa com 0
    if not ean_valido(ean):
        return {"ok": False, "msg": "Esse número não é um código de barras válido. Confira os dígitos."}
    if len(ean) == 13 and ean[0] == "2":
        return {"ok": False, "ean": ean, "msg": "É um código de balança ou da própria loja: só vale lá. Escreva o nome do produto."}
    na_lista = [config.nome_item(i) for i in (cfg.get("lista") or []) if isinstance(i, dict) and str(i.get("ean") or "") == ean]
    na_lista += [k for k, v in casados().items() if ean in (v.get("eans") or []) and k not in map(text.norm, na_lista)]
    for k, loja in sorted(stores_direct.todas_diretas().items(), key=lambda kv: not kv[1].get("fixa")):
        try:
            reg = stores_direct.regiao_direta(k, cfg.get("cep"))[0] if cfg.get("cep") else None
            achou = [c for c in stores_direct.busca_vtex(k, ean, reg, 5) if c.get("ean") == ean]
        except Exception:  # noqa: BLE001
            continue
        if achou:
            c = achou[0]
            return {"ok": True, "ean": ean, "nome": c["nome"], "fonte": loja["nome"], "preco": c["preco"], "link": c["link"], "na_lista": na_lista[:1]}
    inv = _ean_inventaria(ean)
    if inv:
        return {"ok": True, "ean": ean, "nome": inv["nome"], "fonte": inv["fonte"], "na_lista": na_lista[:1]}
    achado = _open_facts(ean)
    if achado:
        return {"ok": True, "ean": ean, "nome": achado[0], "fonte": achado[1], "na_lista": na_lista[:1]}
    return {"ok": False, "ean": ean, "na_lista": na_lista[:1],
            "msg": "Não achei esse código nas lojas nem no Open Food Facts ou demais bases de códigos. Escreva o nome como está na embalagem: o código fica guardado no item."}


def quer_similares(cfg):
    return {text.norm(config.nome_item(i)) for i in (cfg.get("lista") or []) if isinstance(i, dict) and i.get("similares") and config.nome_item(i)}
