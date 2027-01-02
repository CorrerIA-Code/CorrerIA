"""Pôr uma oferta na lista: o item leva o preço dela, até o dia em que ela vale, e a loja escolhida. O mesmo da web/screens/offer-put.js."""
from helpers import dates, text_economia as text
from services import offers


def offer_named(cfg, of, product, store):
    """A oferta viva deste produto nesta loja, ou None; o nome pode vir sem o tamanho."""
    named = {n["id"]: text.norm(n["nome"]) for c in of.get("categorias") or [] for n in c.get("redes") or []}
    there = [o for o in offers._live_offers(cfg, of)[0] if text.norm(store) in (named.get(o.get("rede")) or "")]
    wanted = text.norm(product)
    return next((o for o in there if text.norm(o["produto"]) == wanted), None) or next((o for o in there if text.norm(o["produto"]).startswith(wanted)), None)


def offer_cost(offer):
    return round(float(offer["preco_oferta"]) + float(offer["frete"] if isinstance(offer.get("frete"), (int, float)) else 0), 2)


def offer_item_fields(item, offer):
    """O que o item passa a guardar: o preço visto nesta oferta e a loja como Sua escolha."""
    seen = {"preco": offer_cost(offer), "em": dates.today_br(), "oferta": True, **({"ate": offer["valido_ate"]} if offer.get("valido_ate") else {})}
    return {"prateleira": {**(item.get("prateleira") or {}), offer["rede"]: seen}, "escolha": {"rede": offer["rede"], "obs": ""}}
