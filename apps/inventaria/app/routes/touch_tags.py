"""Rotas: a etiqueta de encostar de um cômodo ou de uma zona, gravada e lida pelo aplicativo do Android."""
from data import backup, store
from integrations import notify
from reports import room_label
from services import touch_tags
import settings

NOT_OURS = "Esta etiqueta não é do CorrerIA."


def r_link(h, room_id, query):
    """{codigo, zona}: liga a etiqueta ao lugar; o código vazio tira a dele. de: o lugar que a usava."""
    body = h.read_body()
    code, zone = body.get("codigo"), body.get("zona") or ""
    if not isinstance(zone, str) or not (code == "" or touch_tags.is_code(code)):
        raise settings.ApiError(400, NOT_OURS)
    backup.exigir_dados()
    with store.STORE.lock:
        room, before = store.STORE.link_tag(room_id, zone, code)
        out = {"room": room, "rev": store.STORE.data["rev"], "de": before}
    h.send_json(out)


def r_touch(h, query):
    """Que lugar é o desta etiqueta: {conhece, lugar (o mesmo endereço do QR Code), nome}. O site pergunta em nome de quem encostou."""
    code = h.read_body().get("codigo")
    if not touch_tags.is_code(code):
        raise settings.ApiError(400, NOT_OURS)
    backup.exigir_dados()
    place = store.STORE.place_of_tag(code)
    if not place:
        return h.send_json({"conhece": False})
    room, zone = place
    return h.send_json({"conhece": True, "lugar": room_label.link("", notify.ingress_path() or "", room["id"], zone), "nome": zone or room["name"]})
