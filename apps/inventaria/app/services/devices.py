"""Os aparelhos do Home Assistant, as pilhas, as peças e a luz de cada item."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from integrations import ha_devices
from ai import web_search
from services import item_energy
from services import spare_parts
from data import store
from helpers import dates, text_inventaria as text
from integrations import home_assistant
from services import enabled
import settings
from shared import safe_files, strip_ids

# Os aparelhos do Home Assistant (ha_devices.py), só com a chave deles. A janela das Configurações lê de novo; o Agora e a ferramenta pilhas
# usam o que foi lido há menos de DEVICES_VALID segundos. Cada comando do WebSocket é uma conexão: os três registros vão juntos, em linhas
# separadas
DEVICES_VALID = 120
_devices = {"em": None, "v": [], "luz": []}
_DEVICES_LOCK = threading.Lock()


def devices_on() -> bool:
    return store.STORE.settings.get("aparelhos") is True and enabled.items_enabled()


def read_devices(new_item=False) -> list:
    """O que o Home Assistant conhece agora (o montar do ha_devices.py). ApiError quando ele não responde."""
    with _DEVICES_LOCK:
        if not new_item and _devices["em"] is not None and time.monotonic() - _devices["em"] < DEVICES_VALID:
            return _devices["v"]
        if not settings.SUPERVISOR_TOKEN:
            raise settings.ApiError(503, "Só com o InventarIA instalado no Home Assistant.")
        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                regs = [ex.submit(home_assistant.ha_ws, {"type": f"config/{t}_registry/list"}) for t in ("device", "entity", "area")]
                states = ex.submit(home_assistant.ha_request, "GET", "/states", timeout=15)
                devs, ents, areas = (r.result() for r in regs)
                gauges = item_energy.meters(devs, ents, areas, states.result())
                v = ha_devices.build(devs, ents, areas, states.result(), lambda t: strip_ids.without_ids(t)[0].strip() if not web_search.forbidden(t) else "")
        except (settings.ApiError, OSError, ValueError) as e:
            settings.log.warning("aparelhos do Home Assistant: não vieram (%s)", getattr(e, "msg", None) or e)
            raise settings.ApiError(502, "O Home Assistant não respondeu. Tente de novo em instantes.") from None
        _devices.update(em=time.monotonic(), v=v, luz=gauges)
        return v


def item_devices(it: dict) -> list:
    """Dos últimos lidos, os ligados a este item (sem perguntar ao Home Assistant)."""
    ha = set(it.get("ha") or [])
    return [a for a in _devices["v"] if ha & set(a["ids"])] if ha else []


def item_battery(it: dict) -> dict | None:
    """A pilha escrita no item ou, sem ela, a que o complemento Battery Notes diz do aparelho dele."""
    return ha_devices.clean_battery(it.get("pilha")) or next((a["pilha"] for a in item_devices(it) if a["pilha"]), None)


def batteries_to_buy() -> list:
    """As pilhas dos itens ligados a um aparelho, uma de cada tipo: [{id: "pilha:cr2032", name: "Pilha CR2032"}]."""
    if not devices_on():
        return []
    with store.STORE.lock:
        with_ = [ha_devices.purchase_of(item_battery(it)) for it in store.STORE.data.get("items") or [] if it.get("ha")]
    return list({c["id"]: c for c in with_ if c}.values())


# ---- O que ele usa (spare_parts.py): as peças de um item da casa, com o código e de quanto em quanto tempo se troca
def parts_on() -> bool:
    return store.STORE.settings.get("pecas") is True and enabled.items_enabled()


def parts_to_buy() -> list:
    """O que os itens da casa usam, para a lista de compras: [{id: "peca:<item>:<peça>", name: "Filtro de água F123"}]."""
    if not parts_on():
        return []
    with store.STORE.lock:
        outside = {r["id"] for r in store.STORE.data["rooms"] if r.get("kind")}
        return [spare_parts.purchase_of(it["id"], p) for it in store.STORE.data.get("items") or [] if it.get("room") not in outside for p in it.get("pecas") or []]


def part_txt(p: dict) -> str:
    """«Filtro de água F123, troca a cada 6 meses»."""
    return spare_parts.name_of(p) + (f", troca a cada {dates.dur_text(p['cada'])}" if p.get("cada") else "")


def weak_one():
    """A partir de quantos % a bateria é fraca: o número que a casa escolheu no CorrerIA."""
    return ha_devices.weak_one(safe_files.read_dict(settings.CORRERIA_HOUSE_FILE))


def low_batteries() -> list:
    """Os itens ligados a um aparelho com a bateria fraca e a pilha conhecida, a mais fraca antes: [{id, valor, pilha, compra}]. A
    recarregável fica de fora: não há o que comprar."""
    if not devices_on():
        return []
    read_devices()
    low = weak_one()
    with store.STORE.lock:
        with_ = [(min(ns), it.get("name") or "", it["id"], item_battery(it)) for it in store.STORE.data.get("items") or []
               for ns in [[a["bateria"] for a in item_devices(it) if a["bateria"] is not None]] if ns and min(ns) <= low]
    return [{"id": iid, "valor": ha_devices.battery_label(n), "pilha": ha_devices.battery_txt(p), "compra": ha_devices.purchase_of(p)}
            for n, _name, iid, p in sorted(with_, key=lambda x: (x[0], text.fold(x[1]))) if ha_devices.purchase_of(p)]


# ---- quanto cada item gasta de luz (item_energy.py), só com a chave Gasto de luz. As estatísticas dos últimos 30 dias inteiros mudam uma vez por
# dia: valem LIGHT_VALID_FOR segundos, ou até um item ganhar ou perder um medidor
LIGHT_VALID_FOR = 3600
_light = {"em": None, "de": None, "r": {}}
_ELECTRICITY_LOCK = threading.Lock()


def electricity_on() -> bool:
    return store.STORE.settings.get("luz") is True and devices_on()


def gerencia_kwh() -> float | None:
    """O preço do kWh da Conta de luz do GerencIA, do integracao.json ou, num que não o põe ali, do correria.json."""
    for file in (settings.GERENCIA_FILE, os.path.join(os.path.dirname(settings.GERENCIA_FILE), "correria.json")):
        v = safe_files.read_dict(file).get("kwh_preco")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 20:
            return float(v)
    return None


def read_electricity() -> dict:
    """{gastos: [{id, kwh, reais, dias}], preco, medidores: [{id, nome}]}. ApiError quando o Home Assistant não responde."""
    if not electricity_on():
        return {"gastos": [], "preco": None, "medidores": []}
    read_devices()
    read_set, now = _devices["luz"], datetime.now().astimezone()
    with store.STORE.lock:
        of_item = item_energy.of_items([it for it in store.STORE.data["items"] if not store.STORE.is_cons(it["room"])], read_set)
    ids = {m for ms in of_item.values() for m in ms}
    with _ELECTRICITY_LOCK:
        src = (now.date(), frozenset(ids))
        if ids and (_light["de"] != src or time.monotonic() - _light["em"] > LIGHT_VALID_FOR):
            _light.update(r=home_assistant.ha_ws(item_energy.request(ids, now), timeout=20) or {}, em=time.monotonic(), de=src)
        r = _light["r"] if ids else {}
    price = gerencia_kwh()
    return {"gastos": item_energy.expenses(of_item, r, price, now), "preco": price, "medidores": [{"id": x["id"], "nome": x["nome"]} for x in read_set]}


def r_electricity(h, query):
    """O gasto de luz de cada item com medidor, para a ficha, os Gráficos e o Editar. Sempre 200: sem o Home Assistant, erro diz por quê."""
    try:
        h.send_json(read_electricity())
    except settings.ApiError as e:
        settings.log.warning("gasto de luz: não veio (%s)", e.msg)
        h.send_json({"gastos": [], "preco": None, "medidores": [], "erro": "O Home Assistant não respondeu. Tente de novo em instantes."})


def r_devices(h, query):
    """A janela Aparelhos do Home Assistant: {aparelhos: [{ids, nome, marca, modelo, area, comodo, pilha, item}]}. comodo: o do inventário com
    o mesmo nome; item: a quem está ligado. Sempre lê de novo."""
    if not devices_on():
        raise settings.ApiError(409, "Ligue Usar aparelhos do Home Assistant em Mais › Configurações › Integrações.")
    read_set = read_devices(new_item=True)
    with store.STORE.lock:
        living_rooms = {text.fold(r.get("name") or ""): r["id"] for r in store.STORE.data["rooms"] if not r.get("kind")}
        owner = {x: it["id"] for it in store.STORE.data["items"] for x in it.get("ha") or []}
    h.send_json({"aparelhos": [{**{k: a[k] for k in ("ids", "nome", "marca", "modelo", "area")}, "pilha": a["pilha"], "comodo": living_rooms.get(text.fold(a["area"]), "") if a["area"] else "",
                                "item": next((owner[x] for x in a["ids"] if x in owner), "")} for a in read_set]})


def r_batteries(h, query):
    """O cartão Pilhas fracas do Agora. Sempre 200: sem o Home Assistant, nenhuma."""
    try:
        h.send_json({"pilhas": low_batteries()})
    except settings.ApiError:
        h.send_json({"pilhas": []})
