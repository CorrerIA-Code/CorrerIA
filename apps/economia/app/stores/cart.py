"""O carrinho no site da loja."""
import re
import urllib.request

from data import files as data_files
from helpers import money, text_economia as text
from integrations import web
import settings
from shared.text_sizes import NAME
from stores import direct as stores_direct

# O carrinho de verdade no site da loja (VTEX): os itens de uma parada do roteiro, pelo CEP, com o preço de agora, o que tem no estoque, o
# frete (entregar ou retirar) e as promoções. O produto de cada item é o que a busca achou; pelo link dele, a VTEX diz o SKU. Nada fica
# guardado.


def store_cart(rid):
    """A loja com busca direta (VTEX) de um id de rede da busca ("solaris", "merc-solaris") ou do nome dela, ou None."""
    r = text.norm(str(rid or "")).replace(" ", "").replace("-", "")
    for k, store in stores_direct.all_direct().items():
        if r and any(r == c or r.endswith(c) for c in (k, text.norm(store["nome"]).replace(" ", ""))):
            return k
    return None


def vtex_sku(key, link):
    """O SKU de um produto da loja pelo link dele (/nome-do-produto/p), ou None."""
    m = re.search(r"/([^/?#]+)/p(?:[?#]|$)", str(link or ""))
    if not m:
        return None
    d = web.http_json(stores_direct.direct_site(key) + "/api/catalog_system/pub/products/search/" + urllib.parse.quote(m.group(1)) + "/p")
    its = (d[0].get("items") if isinstance(d, list) and d and isinstance(d[0], dict) else None) or []
    sku = str(its[0].get("itemId") or "") if its and isinstance(its[0], dict) else ""
    return sku if re.fullmatch(r"[\w-]{1,40}", sku) else None


def vtex_seller(key, cep):
    """A loja (o seller da VTEX) que atende o CEP, ou None."""
    d = web.http_json(stores_direct.direct_site(key) + "/api/checkout/pub/regions?country=BRA&postalCode=" + cep)
    vs = (d[0].get("sellers") if isinstance(d, list) and d and isinstance(d[0], dict) else None) or []
    v = str(vs[0].get("id") or "") if vs and isinstance(vs[0], dict) else ""
    return v or None


CART_MUTED = "O site da loja não respondeu. Tente de novo."


def simulate_cart(cfg, rid, items):
    """{loja, itens: [{produto, quantidade, preco, de?, total, disponivel}], fora: [produtos], sem_produto: [produtos],
    subtotal, entrega: {preco, prazo}?, retirada: {preco, prazo, onde}?, frete_gratis?, promocoes: [nomes]} de uma
    parada no carrinho do site. SearchError com a frase para a pessoa; outro erro é o site que respondeu estranho."""
    k = store_cart(rid)
    if not k:
        raise settings.SearchError("Essa loja não deixa simular o carrinho. Em Mais › Lojas, o Como foi testado mostra quais deixam.")
    name = (stores_direct.all_direct().get(k) or {}).get("nome") or k
    cep = re.sub(r"\D", "", str(cfg.get("cep") or ""))
    if len(cep) != 8:
        raise settings.SearchError("Falta o CEP da casa: salve em Mais › Configurações › Casa.")
    if not isinstance(items, list) or not items:
        raise settings.SearchError("Nenhum item para pôr no carrinho.")
    vend = vtex_seller(k, cep)
    if not vend:
        raise settings.SearchError(f"O {name} não entrega no seu CEP.")
    of = data_files.read_json(settings.OFFERS, {}) or {}
    # o link do produto desta loja em cada item da última busca (a chave do link é o id da rede: "solaris")
    links = {text.norm(i.get("produto")): next((v for r, v in (i.get("links") or {}).items() if store_cart(r) == k), None)
             for i in of.get("lista") or [] if isinstance(i, dict) and i.get("produto")}
    request, without = [], []
    for it in items:
        prod = text.clipped_text(it.get("produto"), NAME) if isinstance(it, dict) else None
        if not prod:
            continue
        n = max(1, min(money.integer(it.get("quantidade")) or 1, 99))
        sku = vtex_sku(k, links.get(text.norm(prod)))
        if sku:
            request.append((prod, sku, n))
        else:
            without.append(prod)
    if not request:
        raise settings.SearchError(f"Nenhum item desta parada tem o produto achado no site do {name}. Faça uma busca de preços antes.")
    body = {"items": [{"id": s, "quantity": n, "seller": vend} for _, s, n in request], "postalCode": cep, "country": "BRA"}
    d = web.http_post_json(stores_direct.direct_site(k) + "/api/checkout/pub/orderForms/simulation?RnbBehavior=1", body)
    if not isinstance(d, dict):
        raise settings.SearchError(f"O site do {name} não respondeu ao carrinho. Tente de novo.")
    by_sku = {}
    for x in d.get("items") or []:
        if isinstance(x, dict) and x.get("id") is not None:
            by_sku.setdefault(str(x["id"]), x)
    rows, outside = [], []
    for prod, sku, n in request:
        x = by_sku.get(sku) or {}
        price = money._cents(x.get("sellingPrice")) or money._cents(x.get("price"))
        if not price or x.get("availability") not in ("available", None):
            outside.append(prod)
            continue
        q = money.integer(x.get("quantity")) or n
        src, mult = money._cents(x.get("listPrice")), stores_direct.pack_weight(x)[1]
        price, src = round(price * mult, 2), round(src * mult, 2) if src else src
        rows.append(dict({"produto": prod, "quantidade": q, "preco": price, "total": round(price * q, 2), "disponivel": True},
                           **({"de": src} if src and src > price + 0.004 else {})))
    subtotal = round(sum(l["total"] for l in rows), 2)
    delivery = pickup = None
    for li in (d.get("logisticsInfo") or [])[:1]:
        for s in li.get("slas") or [] if isinstance(li, dict) else []:
            if not isinstance(s, dict):
                continue
            pr = money._cents(s.get("price")) or 0.0
            due_date = text.clipped_text(s.get("shippingEstimate"), 12) or ""
            if s.get("deliveryChannel") == "pickup-in-point":
                if pickup is None or pr < pickup["preco"]:
                    pickup = {"preco": pr, "prazo": due_date, "onde": text.clipped_text(s.get("name") or s.get("id"), 60) or ""}
            elif delivery is None or pr < delivery["preco"]:
                delivery = {"preco": pr, "prazo": due_date}
    promos = [text.clipped_text(b.get("name"), 80) for b in ((d.get("ratesAndBenefitsData") or {}).get("rateAndBenefitsIdentifiers") or [])
              if isinstance(b, dict) and text.clipped_text(b.get("name"), 80)]
    free_of_charge = next((p for p in promos if text.norm(p).startswith("frete gratis")), None)
    out = {"loja": name, "itens": rows, "fora": outside, "sem_produto": without, "subtotal": subtotal,
           "promocoes": [p for p in dict.fromkeys(promos) if p != free_of_charge][:6]}
    if delivery:
        out["entrega"] = delivery
    if pickup:
        out["retirada"] = pickup
    if free_of_charge:
        out["frete_gratis"] = free_of_charge
    settings.log(f"carrinho {name}: {len(rows)} item(ns), R$ {subtotal:.2f}")
    return out
