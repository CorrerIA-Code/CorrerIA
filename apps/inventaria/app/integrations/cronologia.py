"""Os carros e as tarefas do CronologIA."""
import contextlib
import json
import os
import re

from services import merge_rules
from data import clean, store
from helpers import text_inventaria as text
from services import enabled
import settings

_cr = {"mtime": None, "info": None}


def cronologia_info() -> dict | None:
    """O share/cronologia/integracao.json (lido de novo quando o arquivo muda), ou None."""
    try:
        mt = os.path.getmtime(settings.CRONOLOGIA_FILE)
    except OSError:
        return None
    if _cr["mtime"] != mt:
        try:
            with open(settings.CRONOLOGIA_FILE, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = None
        # o id ("cronologia") ou o nome, como ela ainda grava
        ok = isinstance(info, dict) and info.get("app") in ("cronologia", "CronologIA")
        _cr.update(mtime=mt, info=info if ok else None)
    return _cr["info"]


def cronologia_screen() -> str | None:
    """O endereço da tela do CronologIA no navegador (a tela do integracao.json de lá), para a ficha abrir
     o Editar de lá (<tela>/?editar=<cal>|<ev>&janela=1). Sem ela, None."""
    t = (cronologia_info() or {}).get("tela")
    return t if isinstance(t, str) and re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}", t) else None


def cronologia_panel() -> str | None:
    """O painel do CronologIA no Home Assistant (/app/<slug>), para o Abrir no CronologIA. O integracao.json de lá não o traz:
    sai do endereço do correria.json (http://a1b2c3d4-cronologia:8099), como o CorrerIA faz. Dele, só o endereço é lido."""
    other = {}
    with contextlib.suppress(OSError, ValueError):
        with open(os.path.join(os.path.dirname(settings.CRONOLOGIA_FILE), "correria.json"), encoding="utf-8") as f:
            other = json.load(f)
    other = other if isinstance(other, dict) else {}
    m = re.fullmatch(r"https?://([a-z0-9]+-[a-z0-9-]+)(?::\d+)?/?", str(other.get("url") or ""))
    for p in ((cronologia_info() or {}).get("painel"), other.get("painel"), m and "/app/" + m[1].replace("-", "_")):
        if isinstance(p, str) and re.fullmatch(r"/app/[a-z0-9_]{1,64}", p):
            return p
    return None


def _car(c) -> dict | None:
    """Um carro do CronologIA como a ficha usa, conferido campo a campo: {nome, nomes, km, em, por_mes, manutencoes: [{nome, data, por,
    limite_km, cada}]}, com o que vence primeiro no alto."""
    if not isinstance(c, dict) or not str(c.get("nome") or "").strip():
        return None
    day = lambda v: clean.attachment_day(v) if isinstance(v, str) else ""  # noqa: E731
    km = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 10_000_000 else None  # noqa: E731
    row = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    man = [{"nome": row(m.get("nome"), 120), "data": day(m.get("data")), "por": "km" if m.get("por") == "km" else "tempo",
            "limite_km": km(m.get("limite_km")), "cada": row(m.get("cada"), 60)}
           for m in (c.get("manutencoes") if isinstance(c.get("manutencoes"), list) else []) if isinstance(m, dict) and row(m.get("nome"), 120)]
    return {"nome": row(c["nome"], 120), "nomes": [row(n, 120) for n in (c.get("nomes") if isinstance(c.get("nomes"), list) else []) if isinstance(n, str)],
            "km": km(c.get("km")), "em": day(c.get("em")), "por_mes": km(c.get("por_mes")),
            "manutencoes": sorted((m for m in man if m["data"] or m["limite_km"]), key=lambda m: m["data"] or "9999")[:20]}


def cronologia_cars() -> dict:
    """{id do item: o carro}, dos carros de lá (Mais › Carros) com o mesmo nome aqui. O nome atual vale mais que um anterior, e um veículo,
    mais que outro item de mesmo nome."""
    its = (cronologia_info() or {}).get("carros")
    cars = [x for x in map(_car, its) if x] if isinstance(its, list) else []
    if not cars:
        return {}
    with store.STORE.lock:
        items = [(it["id"], it.get("cat") == "veiculos", {text.fold(it.get("name") or "")}, {text.fold(j["name"]) for j in merge_rules.clean_joined(it.get("joined"))})
                 for it in enabled.visible_data(consumables=False)[1] if it.get("cat") != "imoveis"]
    out = {}
    for before in (False, True):  # primeiro o nome de agora dos dois lados; depois, os de antes
        for c in cars:
            names = {text.fold(c["nome"])} | ({text.fold(n) for n in c["nomes"]} if before else set())
            if any(x is c for x in out.values()):
                continue
            equal = [(iid, vei) for iid, vei, now, were in items if iid not in out and names & (now | (were if before else set()))]
            for iid, vei in equal:
                if vei or not any(v for _, v in equal):
                    out[iid] = c
    return out


def car_of(iid: str) -> dict | None:
    """O carro deste item, sem os nomes de antes; None quando não é um."""
    c = cronologia_cars().get(iid)
    return {k: v for k, v in c.items() if k != "nomes"} if c else None


def cronologia_mirror() -> dict:
    """As tarefas que o CronologIA leva às listas do ResolvIA e o evento de cada uma lá:
     {todo.x: {uid: {cal, ev}}} (o espelho, CronologIA). Com as Tarefas do ResolvIA desligadas lá, ou sem a tela, nada."""
    info = cronologia_info() or {}
    esp = info.get("espelho")
    if info.get("resolvia") is False or not isinstance(esp, dict) or not cronologia_screen():
        return {}
    out = {}
    for item_list, map_data in esp.items():
        if not re.fullmatch(r"todo\.[a-z0-9_]+", str(item_list)) or not isinstance(map_data, dict):
            continue
        for uid, v in map_data.items():
            cal = v.get("cal") if isinstance(v, dict) else None
            ev = v.get("ev").strip()[:300] if isinstance(v, dict) and isinstance(v.get("ev"), str) else ""
            if isinstance(cal, str) and re.fullmatch(r"calendar\.[a-z0-9_]+", cal) and ev:
                out.setdefault(item_list, {})[str(uid)[:300]] = {"cal": cal, "ev": ev}
    return out
