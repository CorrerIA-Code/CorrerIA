"""Rotas: o Juntar."""

from data import store
from services import merge as services_merge


def r_merge_before(h, query):
    h.send_json(services_merge.merge_before([x for x in (query.get("ids") or [""])[0].split(",") if x]))


def r_merge(h, query):
    body = h.read_body()
    out = services_merge.merge_items(str(body.get("fica") or ""), body.get("ids"), h.user(), body.get("mesmo") is not True)  # mesmo: É o mesmo item
    h.send_json({"item": out["item"], "sairam": [i["id"] for i in out["saem"]], "codigo": out["codigo"], "rev": store.STORE.data["rev"]})


def r_merge_undo(h, query):
    items = services_merge.merge_undo(h.read_body().get("codigo"))
    h.send_json({"items": items, "rev": store.STORE.data["rev"]})
