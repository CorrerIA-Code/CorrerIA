"""Rotas: o Juntar."""

from data import store
from services import merge as services_merge


def r_juntar_antes(h, query):
    h.send_json(services_merge.juntar_antes([x for x in (query.get("ids") or [""])[0].split(",") if x]))


def r_juntar(h, query):
    body = h.read_body()
    out = services_merge.juntar_itens(str(body.get("fica") or ""), body.get("ids"), h.user(), body.get("mesmo") is not True)  # mesmo: É o mesmo item
    h.send_json({"item": out["item"], "sairam": [i["id"] for i in out["saem"]], "codigo": out["codigo"], "rev": store.STORE.data["rev"]})


def r_juntar_desfazer(h, query):
    itens = services_merge.juntar_desfazer(h.read_body().get("codigo"))
    h.send_json({"items": itens, "rev": store.STORE.data["rev"]})
