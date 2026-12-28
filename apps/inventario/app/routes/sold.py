"""Rotas: vender, os vendidos e os amados e odiados."""

from data import store
from helpers import text
from integrations import gerencia
from routes import items
from services import sale
import settings


def r_venda_ver(h, iid, query):
    """GET /api/items/<id>/ficou: o que é do item nos outros apps (vale para um vendido)."""
    h.send_json(sale.venda_ver(iid))


def r_sold_parar(h, iid, query):
    """POST /api/sold/<id>/parar {ids}: o Parar o resto de um vendido; {voltar: n} desfaz os n últimos."""
    body = h.read_body() or {}
    n = body.get("voltar")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return h.send_json(sale.venda_parar(iid, body.get("ids")))
    with store.STORE.lock:
        vend = store.STORE.sold_item(iid)
        if not vend:
            raise settings.ApiError(404, "Este item não está mais nos vendidos.")
        parou = list(vend.get("soldParou") or [])
        vend["soldParou"] = parou[:-n]
        store.STORE.save()
        out = {"sold": vend, "rev": store.STORE.data["rev"]}
    return h.send_json({**out, **sale._venda_volta(parou[-n:])})


def r_item_archive(h, iid, query):
    """POST /api/items/<id>/archive {on}: arquivar um consumível ou voltar a usar."""
    body = h.read_body() or {}
    with store.STORE.lock:  # a revisão: o rev desta mudança, não o de outra que entrou no meio
        out = {"item": store.STORE.archive_item(iid, body.get("on") is not False, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_item_gosto(h, iid, query):
    """POST /api/items/<id>/gosto {gosto: "amei", "odiei" ou "", porque?}: o Amei ou o Odiei de um consumível."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"item": store.STORE.set_gosto(iid, body, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_odiado_add(h, query):
    """POST /api/odiados {tipo: marca ou produto, nome, porque?} (o Desfazer manda também o id, o at e o by)."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"odiado": store.STORE.add_odiado(body, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_odiado_del(h, oid, query):
    """DELETE /api/odiados/<id>: tira dos odiados (devolve o que saiu, para o Desfazer)."""
    with store.STORE.lock:
        out = {"odiado": store.STORE.remove_odiado(oid), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_odiado_edit(h, lista, oid, query):
    """PUT /api/odiados/<id> e /api/amados/<id> {nome?, tipo?, porque?, lista?}: o lápis de Mais › Gostos (o Desfazer é o
    mesmo pedido com o de antes). Devolve o registro na chave da lista em que ficou: odiado ou amado."""
    body = h.read_body() or {}
    with store.STORE.lock:
        o = store.STORE.edit_odiado(oid, body, lista)
        out = {(body.get("lista") or lista)[:-1]: o, "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_amado_add(h, query):
    """POST /api/amados {tipo, nome, porque?, id?, at?, by?}: o Desfazer do Tirar dos amados (a marca ou o produto
    amado no EconomIA). Também o Amar marca ou produto da tela, sem id, at nem by (o quando é agora e o quem, a pessoa
    da tela); as mesmas regras dos odiados (o nome é obrigatório; o mesmo tipo e nome não repete)."""
    body = h.read_body() or {}
    with store.STORE.lock:
        out = {"amado": store.STORE.add_odiado(body, h.user(), "amados"), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_amado_del(h, oid, query):
    """DELETE /api/amados/<id>: tira dos amados (devolve o que saiu, para o Desfazer)."""
    with store.STORE.lock:
        out = {"amado": store.STORE.remove_odiado(oid, "amados"), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_item_substitute(h, iid, query):
    """POST /api/items/<id>/substitute {id} ou {name, details?, cat?, photos?, photoSrc?}, dur?."""
    body = h.read_body() or {}
    tirei = text.tirar_ids([body])
    with store.STORE.lock:
        out = dict(store.STORE.substitute(iid, body, h.user()), rev=store.STORE.data["rev"])
    h.send_json(items.com_tirei(out, tirei))


def r_item_sell(h, iid, query):
    body = h.read_body() or {}
    h.send_json(gerencia.vender(iid, body.get("value"), body.get("date"), h.user(), receber=body.get("receber") is True, parar=body.get("parar")))


def r_sold_restore(h, iid, query):
    h.read_body()
    h.send_json(sale.desvender(iid))


def r_sold_delete(h, iid, query):
    h.read_body()
    with store.STORE.lock:
        store.STORE.delete_sold(iid)
        rev = store.STORE.data["rev"]
    h.send_json({"ok": True, "rev": rev})


def r_sold_receber(h, iid, query):
    h.read_body()
    sold, rev = gerencia.receber_vendido(iid)
    h.send_json({"sold": sold, "rev": rev})
