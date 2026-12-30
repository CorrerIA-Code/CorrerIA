"""Os aparelhos que o Home Assistant conhece e a pilha de cada item. Nada entra sozinho: a pessoa marca o que traz ou liga o aparelho a um
item que já existe. Aqui, só as contas, sem rede: os registros do Home Assistant (aparelhos, entidades, cômodos) e os estados viram uma
lista só.

O número de série, o MAC e os outros identificadores do registro nunca saem daqui: o item guarda só o id que o Home Assistant deu ao
aparelho (ha) e a pilha ({tipo, n})."""
import re

from shared.text import fold

BY_ITEM = 8  # quantos aparelhos do Home Assistant cabem num item (a mesma TV aparece uma vez por integração)
WEAK_ONE = 20  # a bateria fraca, em %, de início. O número da casa é o do CorrerIA (Avisar a bateria com), no share/correria/casa.json
KIND_MAX, N_MAX = 20, 20
RECHARGEABLE = "Recarregável"
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
NO_STATE = ("", "unknown", "unavailable", "none")
_TIMES = re.compile(r"^\s*(\d{1,2})\s*[x×]\s*(.+)$", re.I)


def weak_one(house) -> int:
    """A partir de quantos % a bateria é fraca nesta casa. house: o casa.json do CorrerIA."""
    n = house.get("bateria_fraca")
    return n if type(n) is int and 5 <= n <= 50 else WEAK_ONE


def clean_ha(v) -> list[str]:
    """Os ids dos aparelhos ligados a um item, sem repetir."""
    return list(dict.fromkeys(x for x in (v if isinstance(v, list) else []) if isinstance(x, str) and ID_RE.fullmatch(x)))[:BY_ITEM]


def clean_battery(v) -> dict | None:
    """A pilha de um item: {tipo, n}. Também o texto que a pessoa diz ao CorrerIA («2 AA», «CR2032»). Sem tipo, None."""
    if isinstance(v, str):
        m = re.match(r"^\s*(\d{1,2})\s*(?:[x×]\s*|\s)(\S.*)$", v, re.I)
        v = {"tipo": m.group(2), "n": m.group(1)} if m else {"tipo": v}
    if not isinstance(v, dict):
        return None
    kind = " ".join(str(v.get("tipo") or "").split())[:KIND_MAX].strip()
    if not kind:
        return None
    if fold(kind) in ("recarregavel", "rechargeable", "bateria interna"):
        return {"tipo": RECHARGEABLE, "n": 1}
    try:
        n = int(v.get("n") or 1)
    except (TypeError, ValueError):
        n = 1
    # cr2032 e aa viram CR2032 e AA; um nome comprido fica como a pessoa escreveu
    return {"tipo": kind.upper() if re.fullmatch(r"[A-Za-z]{0,3}\d{0,5}[A-Za-z]{0,2}", kind) else kind, "n": min(max(n, 1), N_MAX)}


def battery_txt(p) -> str:
    """«CR2032», «2 AA»; sem pilha, ""."""
    return "" if not p else p["tipo"] if p["n"] == 1 else f"{p['n']} {p['tipo']}"


def purchase_of(p) -> dict | None:
    """O que vai para a lista de compras: {id, name}. A recarregável não se compra."""
    if not p or p["tipo"] == RECHARGEABLE:
        return None
    return {"id": "pilha:" + (re.sub(r"[^a-z0-9]+", "-", fold(p["tipo"])).strip("-") or "outra"), "name": f"Pilha {p['tipo']}"}


def _diz_a_pilha(state) -> bool:
    """Um sensor que diz qual pilha o aparelho usa (o do Battery Notes é assim): ele traz o tipo num atributo, e não é o da carga."""
    a = state.get("attributes") or {}
    return "battery_type" in a and a.get("device_class") != "battery"


def _of_notes(state) -> dict | None:
    """O tipo e quantas, de um sensor que diz a pilha."""
    a, st = state.get("attributes") or {}, str(state.get("state") or "").strip()
    kind, n = a.get("battery_type"), a.get("battery_quantity")
    if not kind and fold(st) not in NO_STATE:
        m = _TIMES.match(st)
        kind, n = (m.group(2), m.group(1)) if m else (st, n)
    return clean_battery({"tipo": kind, "n": n}) if kind and fold(kind) not in (*NO_STATE, "manual") else None


def _battery(entity, state) -> int | None:
    """Quanto a bateria tem, de 0 a 100; -1 quando o aparelho só diz que está fraca, 100 quando diz que está boa. None: não é uma."""
    a, st = state.get("attributes") or {}, str(state.get("state") or "")
    if a.get("device_class") != "battery" or st in NO_STATE:
        return None
    if entity.startswith("binary_sensor."):
        return -1 if st == "on" else 100
    if not entity.startswith("sensor.") or str(a.get("unit_of_measurement") or "") != "%":
        return None
    try:
        return min(max(round(float(st)), 0), 100)
    except (ValueError, OverflowError):
        return None


def build(devs, ents, areas, states, clean=lambda s: s) -> list[dict]:
    """Os aparelhos da casa, um por linha: [{ids, nome, marca, modelo, area, bateria, pilha, sensores}], pelo cômodo e pelo nome. O mesmo
    nome no mesmo cômodo é um só (uma TV aparece uma vez por integração). Ficam de fora os serviços (o Sol, o Backup), os desligados, os
    sem nome e os sem nenhuma entidade ligada. limpa: tira o que o app nunca guarda (a série, o IMEI)."""
    dic = lambda xs: [x for x in (xs if isinstance(xs, list) else []) if isinstance(x, dict)]  # noqa: E731
    living_room = {a.get("area_id"): " ".join(str(a.get("name") or "").split()) for a in dic(areas)}
    est = {s.get("entity_id"): s for s in dic(states)}
    by_device = {}
    for e in dic(ents):
        if e.get("device_id") and not e.get("disabled_by"):
            by_device.setdefault(e["device_id"], []).append(e)
    together_list = {}
    for d in dic(devs):
        did, name = d.get("id"), clean(" ".join(str(d.get("name_by_user") or d.get("name") or "").split()))[:200]
        if not isinstance(did, str) or not ID_RE.fullmatch(did) or not name or d.get("disabled_by") or d.get("entry_type") == "service" or did not in by_device:
            continue
        area = living_room.get(d.get("area_id")) or next((living_room[e["area_id"]] for e in by_device[did] if living_room.get(e.get("area_id"))), "")
        x = together_list.setdefault((fold(area), fold(name)), {"ids": [], "nome": name, "marca": "", "modelo": "", "area": area, "bateria": None, "pilha": None, "sensores": []})
        x["ids"].append(did)
        brand, model = (clean(" ".join(str(d.get(k) or "").split()))[:60] for k in ("manufacturer", "model"))
        if brand and (not x["marca"] or (not x["modelo"] and model)):
            x["marca"], x["modelo"] = brand, model
        elif model and not x["modelo"] and not brand:
            x["modelo"] = model
        for e in by_device[did]:
            eid = str(e.get("entity_id") or "")
            s = est.get(eid)
            if not s:
                continue
            if eid.startswith("sensor.") and _diz_a_pilha(s):
                x["pilha"] = x["pilha"] or _of_notes(s)
                continue
            n = _battery(eid, s)
            if n is not None:
                x["sensores"].append(eid)
                x["bateria"] = n if x["bateria"] is None else min(x["bateria"], n)
    return sorted(({**x, "ids": x["ids"][:BY_ITEM]} for x in together_list.values()), key=lambda x: (not x["area"], fold(x["area"]), fold(x["nome"])))


def battery_label(n) -> str:
    return "" if n is None else "fraca" if n < 0 else f"{n}%"
