"""A etiqueta de encostar (NFC) de um cômodo ou de uma zona: o código sorteado que o aplicativo do Android gravou nela fica no próprio cômodo, em
room["etiquetas"]: [{"codigo", "zona" (vazia: o cômodo todo)}]. Um lugar tem uma etiqueta, e a etiqueta é de um lugar só."""
import re

from helpers import text_inventario as text

CODE = re.compile(r"[A-Za-z0-9_-]{22}")
MAX_PER_ROOM = 60


def is_code(value) -> bool:
    return isinstance(value, str) and bool(CODE.fullmatch(value))


def clean_tags(value) -> list[dict]:
    """As etiquetas que vêm de um arquivo (um backup, um .json): só o que o app grava, uma por zona."""
    tags = {}
    for tag in value if isinstance(value, list) else []:
        zone = tag.get("zona", "") if isinstance(tag, dict) else None
        if isinstance(zone, str) and is_code(tag.get("codigo")) and tag["codigo"] not in [t["codigo"] for t in tags.values()]:
            tags[zone[:60]] = {"codigo": tag["codigo"], "zona": zone[:60]}
    return list(tags.values())[-MAX_PER_ROOM:]


def clean_rooms(rooms: list[dict]) -> None:
    """Num inventário inteiro, um código repetido fica só no primeiro cômodo."""
    seen = set()
    for room in rooms:
        tags = [t for t in clean_tags(room.pop("etiquetas", None)) if t["codigo"] not in seen]
        seen |= {t["codigo"] for t in tags}
        if tags:
            room["etiquetas"] = tags


def find_place(rooms: list[dict], items: list[dict], code: str) -> tuple[dict, str] | None:
    """(o cômodo, a zona) de uma etiqueta. A zona que mudou de nome ou acabou abre o cômodo todo, como no QR Code."""
    for room in rooms:
        for tag in room.get("etiquetas") or []:
            if tag["codigo"] == code:
                zones = {str(i["zone"]) for i in items if i.get("room") == room["id"] and i.get("zone")}
                same = (z for z in sorted(zones) if text.fold(z) == text.fold(tag["zona"]))
                return room, tag["zona"] if tag["zona"] in zones else next(same, "")
    return None


def place_name(room: dict, zone: str) -> str:
    return f"{zone}, em {room['name']}" if zone else str(room["name"])


def link(rooms: list[dict], room: dict, zone: str, code: str) -> str:
    """Liga a etiqueta ao lugar (code "": tira a dele). Devolve o nome do lugar que a usava, ou "" quando era nova."""
    before = ""
    for other in rooms:
        tags = other.get("etiquetas") or []
        for tag in tags:
            if tag["codigo"] == code and (other["id"] != room["id"] or tag["zona"] != zone):
                before = place_name(other, tag["zona"])
        kept = [t for t in tags if t["codigo"] != code and not (other["id"] == room["id"] and t["zona"] == zone)]
        if other["id"] == room["id"] and code:
            kept = [*kept, {"codigo": code, "zona": zone}][-MAX_PER_ROOM:]
        if kept:
            other["etiquetas"] = kept
        else:
            other.pop("etiquetas", None)
    return before
