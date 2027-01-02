"""O preço por lavagem, dose, xícara ou metro, segundo a embalagem: o concentrado contra o comum. A irmã da tela é o web/helpers/yield-price.js: mudou uma,
mude a outra (o tests/test_yields.py compara as duas)."""
from helpers import money
from matching import store_parts, yields
from services import not_this

PLURALS = {"lavagem": "lavagens", "dose": "doses", "xícara": "xícaras", "metro": "metros"}


def each_by_yield(price, found):
    return money.half_up(price / found[0] * 100) / 100


def by_yield(book, product):
    """{"un", "linhas": [{"loja", "nome", "preco", "rende", "cada"}]} do que diz quanto rende, do mais barato ao mais caro por lavagem; None com menos de dois."""
    entry, rows = book.entry(product), []
    found = {r["rede"]: r for r in book.ranked(product) if not r.get("a_parte") and not r.get("parecido") and not r.get("pago")}
    for network, row in found.items():
        value = (entry.get("precos") or {}).get(network)
        rows.append((row, not_this.product_of(value)[0], yields.yield_of(value)))
    for t in entry.get("tamanhos") or []:
        network, name = t.get("rede"), not_this.product_of(t)[0]
        if network in book.info and book.is_tracking(network) and not t.get("site_novo") and not store_parts.not_bought(book.cfg, network, product):
            row = book.price_here(product, network, {k: t[k] for k in ("preco", "frete") if k in t}, tiered=False, there=t.get("embalagem") or "")
            if row:
                rows.append((dict(row, loja=book.info[network]["nome"]), name, yields.yield_of(t)))
    kinds = [y[1] for _, _, y in rows if y]
    unit = max(sorted(set(kinds)), key=kinds.count, default="")
    said = [{"loja": row["loja"], "nome": name, "preco": row["preco"], "rende": y[0], "cada": each_by_yield(row["preco"], y)} for row, name, y in rows if y and y[1] == unit]
    return {"un": unit, "linhas": sorted(said, key=lambda r: (r["preco"] / r["rende"], r["loja"]))} if len(said) > 1 else None


def yield_txt(found):
    return f'Por {found["un"]}, segundo a embalagem: ' + "; ".join(f'{r["nome"]} ({r["rende"]:g} {PLURALS[found["un"]]}) {money.br_price(r["cada"])} no {r["loja"]}' for r in found["linhas"][:6]) + "."
