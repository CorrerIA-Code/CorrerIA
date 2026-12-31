"""Rotas: vender, os vendidos e os amados e odiados."""

from data import store
from helpers import text_inventaria as text
from integrations import gerencia
from routes import items
from services import access, sale
import settings


def r_sale_view(h, iid, query):
    """GET /api/items/<id>/ficou: o que é do item nos outros apps (vale para um vendido)."""
    out = sale.sale_view(iid)
    if not access.opens_gerencia(h.headers.get("X-Remote-User-Id")):  # Os fixos de lá, só para quem abre o GerencIA
        out["itens"] = [x for x in out["itens"] if not x["id"].startswith("gerencia|")]
    h.send_json(out)


def _touches_gerencia(h, ids, receive=False):
    if receive or isinstance(ids, list) and any(str(x).startswith("gerencia|") for x in ids):
        access.needs_gerencia(h.headers.get("X-Remote-User-Id"))


def r_sold_stop(h, iid, query):
    """POST /api/sold/<id>/parar {ids}: o Parar o resto de um vendido; {voltar: n} desfaz os n últimos."""
    body = h.read_body() or {}
    n = body.get("voltar")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        _touches_gerencia(h, body.get("ids"))
        return h.send_json(sale.sale_stop(iid, body.get("ids")))
    with store.STORE.lock:
        vend = store.STORE.sold_item(iid)
        if not vend:
            raise settings.ApiError(404, "Este item não está mais nos vendidos.")
        has_stopped = list(vend.get("soldParou") or [])
        vend["soldParou"] = has_stopped[:-n]
        store.STORE.save()
        out = {"sold": vend, "rev": store.STORE.data["rev"]}
    return h.send_json({**out, **sale._sale_return(has_stopped[-n:])})


def r_item_archive(h, iid, query):
    """POST /api/items/<id>/archive {on}: arquivar um consumível ou voltar a usar."""
    body = h.read_body() or {}
    with store.STORE.lock:  # o rev desta mudança, não o de outra que entrou no meio
        out = {"item": store.STORE.archive_item(iid, body.get("on") is not False, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_item_taste(h, iid, query):
    """POST /api/items/<id>/gosto {gosto: "amei", "odiei" ou "", porque?}: o Amei ou o Odiei de um consumível."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"item": store.STORE.set_taste(iid, body, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_disliked_add(h, query):
    """POST /api/odiados {tipo: marca ou produto, nome, porque?} (o Desfazer manda também o id, o at e o by)."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"odiado": store.STORE.add_disliked(body, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_disliked_del(h, oid, query):
    """DELETE /api/odiados/<id>: tira dos odiados (devolve o que saiu, para o Desfazer)."""
    with store.STORE.lock:
        out = {"odiado": store.STORE.remove_disliked(oid), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_disliked_edit(h, item_list, oid, query):
    """PUT /api/odiados/<id> e /api/amados/<id> {nome?, tipo?, porque?, lista?}: o lápis de Mais › Gostos (o Desfazer é o
    mesmo pedido com o de antes). Devolve o registro na chave da lista em que ficou: odiado ou amado."""
    body = h.read_body() or {}
    with store.STORE.lock:
        o = store.STORE.edit_disliked(oid, body, item_list)
        out = {(body.get("lista") or item_list)[:-1]: o, "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_loved_add(h, query):
    """POST /api/amados {tipo, nome, porque?, id?, at?, by?}: o Amar marca ou produto da tela (sem id, at nem by) e o Desfazer do Tirar dos
    amados. As mesmas regras dos odiados: o nome é obrigatório; o mesmo tipo e nome não repete."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"amado": store.STORE.add_disliked(body, h.user(), "amados"), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_loved_del(h, oid, query):
    """DELETE /api/amados/<id>: tira dos amados (devolve o que saiu, para o Desfazer)."""
    with store.STORE.lock:
        out = {"amado": store.STORE.remove_disliked(oid, "amados"), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_item_substitute(h, iid, query):
    """POST /api/items/<id>/substitute {id} ou {name, details?, cat?, photos?, photoSrc?}, dur?."""
    body = h.read_body() or {}
    i_removed = text.remove_ids([body])
    with store.STORE.lock:
        out = dict(store.STORE.substitute(iid, body, h.user()), rev=store.STORE.data["rev"])
    h.send_json(items.with_removed(out, i_removed))


def r_item_sell(h, iid, query):
    body = h.read_body() or {}
    _touches_gerencia(h, body.get("parar"), body.get("receber") is True)
    h.send_json(gerencia.sell(iid, body.get("value"), body.get("date"), h.user(), receive=body.get("receber") is True, stop=body.get("parar")))


def r_sold_restore(h, iid, query):
    h.read_body()
    h.send_json(sale.unsell(iid))


def r_sold_delete(h, iid, query):
    h.read_body()
    with store.STORE.lock:
        store.STORE.delete_sold(iid)
        rev = store.STORE.data["rev"]
    h.send_json({"ok": True, "rev": rev})


def r_sold_receive(h, iid, query):
    h.read_body()
    _touches_gerencia(h, None, True)
    sold, rev = gerencia.receive_sold(iid)
    h.send_json({"sold": sold, "rev": rev})
