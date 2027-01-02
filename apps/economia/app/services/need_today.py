"""O Preciso hoje: as lojas da rua que têm o item, ou que vendem aquele tipo de coisa, da mais perto para a mais longe, com o horário e o telefone. As fechadas agora ficam
no fim. A irmã da tela é o web/helpers/need-today.js (o tests/test_need_today.py compara as duas)."""
from helpers import dates, money, text_economia as text
from matching import store_parts
from services import cheapest, item_fields
from stores import opening_hours, store_contact

KIND_OF_PART = {"remedio": "farmacias", "carne": "mercados", "hortifruti": "mercados", "padaria": "mercados"}
NEAR = 8  # quantas cabem numa resposta


def kind_of(book, product):
    """Em que tipo de loja se acha este item; "" quando não se sabe, e aí entram todas."""
    return book.department(product) or KIND_OF_PART.get(store_parts.part_of(product), "")


def stores(cfg, of, product, kind="", moment=None):
    """[{rede, nome, tipo, dist, preco: o total da quantidade pedida ou None, aberta, horario, fone, zap, endereco}]."""
    book, moment = cheapest.Prices(cfg, of), moment or dates.house_now()
    item = book.items.get(text.norm(product))
    times = item_fields.price_times(item, book.entry(product).get("base")) if item else 1
    kind = kind or kind_of(book, product)
    priced = {r["rede"]: r["total"] for r in book.ranked(product, times) if not r["online"] and not r.get("a_parte") and not r.get("parecido")}
    out = []
    for c in of.get("categorias") or []:
        for l in c.get("lojas") or [] if isinstance(c, dict) else []:
            r = l.get("rede")
            store = book.info.get(r)
            if not store or store["cat"] == "online" or not book.is_tracking(r) or r not in priced and (kind and store["cat"] != kind or store_parts.not_bought(cfg, r, product)):
                continue
            contact = store_contact.of_store(cfg, r, l, store["nome"])
            out.append({"rede": r, "nome": store["nome"], "tipo": store["tipo"], "dist": l.get("distancia_km"), "preco": priced.get(r), "endereco": l.get("endereco") or "",
                        "aberta": opening_hours.state_at(contact["horas"], moment, store_contact.is_holiday)["aberta"], "horario": store_contact.open_txt(contact, moment), "fone": contact["fone"] or contact["zap"]})
    return sorted(out, key=lambda s: (s["aberta"] is False, 99 if s["dist"] is None else s["dist"]))


def rows_txt(found):
    """As lojas em linhas, para a IA dizer."""
    return [f'{i}. {s["nome"]} ({s["tipo"]}' + (f', {str(round(s["dist"], 1)).replace(".", ",")} km' if s["dist"] is not None else "") + "): " + "; ".join(x for x in (
        money.br_price(s["preco"]) if s["preco"] else "vende esse tipo de coisa, sem preço guardado", s["horario"] or "sem horário", f'telefone {s["fone"]}' if s["fone"] else "sem telefone", s["endereco"]) if x) + "." for i, s in enumerate(found[:NEAR], 1)]
