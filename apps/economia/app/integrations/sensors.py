"""Os sensores que o app publica no Home Assistant."""
import json
import threading
import time
import urllib.request

from ai import meaning, usage
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import home_assistant
from services import fuel, fuel_chart, fuel_choice, numbers, offers, official_tables, options, refuels, running_out, shopping_list, tastes
import settings
from shared import sensor_lists

# Os sensores: a melhor loja e as ofertas da lista, a hora de repor e a gasolina (só com os Postos). Publicados quando mudam (o laço olha a
# cada minuto) e a cada 15 minutos (o Home Assistant pode ter reiniciado). O nome de cada um é o id do indicadores. pub: os que foram ao
# Home Assistant na última vez (o que sai da lista é tirado de lá); visto: quando o laço conferiu se ainda estão lá.
SENSOR_RESTOCK = "sensor.economia_hora_de_repor"
SENSOR_GASOLINE = "sensor.economia_gasolina"
SENSOR_LIST = ("sensor.economia_melhor_loja", "binary_sensor.economia_oferta", SENSOR_RESTOCK, SENSOR_GASOLINE)
CHECK_SENSORS = 300  # 5 minutos
_sensor_list = {"sig": None, "em": 0.0, "erro": False, "pub": set(), "visto": 0.0}
_sensors_lock = threading.Lock()


_found = {"de": None, "ofertas": ([], set())}


def _list_offers(cfg, of):
    """O offers.list_offers, feito de novo só quando os itens da lista, as ofertas à vista, o dia ou o jeito de comparar mudam: com 60 itens e 900 ofertas são 2 s, e o
    relógio passa aqui a cada minuto."""
    src = (shopping_list.list_names(cfg), offers._live_offers(cfg, of)[0], dates.today_br(), meaning.comparing_now(cfg))
    if _found["de"] != src:
        _found.update(ofertas=offers.list_offers(cfg, of), de=(*src[:3], meaning.comparing_now(cfg)))
    found, with_ = _found["ofertas"]
    return [dict(x) for x in found], with_


def list_states(cfg=None, of=None):
    """{entidade: corpo} dos dois sensores da lista. A melhor loja é, entre as do Roteiro, a que tem preço de mais itens da lista e, entre
    elas, a de menor total; a economia é contra a média das lojas em cada item. A oferta liga com uma oferta das lojas acompanhadas que é
    um item da lista (ofertas_da_lista)."""
    cfg = config.load_config() if cfg is None else cfg
    of = tastes.without_disliked((data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of, cfg)
    order, n_items, _, info = offers.totals_by_store(cfg, of)
    items = [(config.name_of_item(it), config.item_qty(it)) for it in cfg.get("lista") or [] if config.name_of_item(it)]
    attrs = {"friendly_name": "EconomIA: melhor loja", "icon": "mdi:store-check-outline", "atualizado": of.get("gerado_em")}
    if order:
        (r, t), sec = order[0], (order[1] if len(order) > 1 else None)
        best = {"state": info[r]["nome"], "attributes": dict(
            attrs, tipo=info[r]["tipo"], total=round(t["total"], 2), itens=t["itens"], faltam=len(items) - t["itens"],
            economia=max(0.0, round(t["economia"], 2)), distancia_km=info[r]["dist"],
            segunda={"loja": info[sec[0]]["nome"], "total": round(sec[1]["total"], 2), "itens": sec[1]["itens"]} if sec else None)}
    else:
        best = {"state": "unknown", "attributes": dict(attrs, total=None, itens=0, faltam=len(items))}
    found, with_ = _list_offers(cfg, of)
    offer = {"state": "on" if found else "off", "attributes": {
        "friendly_name": "EconomIA: oferta da lista", "icon": "mdi:sale" if found else "mdi:tag-outline",
        "itens": len(with_), "maior_desconto": found[0]["desconto"] if found else None, "ofertas": found}}
    out = {"sensor.economia_melhor_loja": best, "binary_sensor.economia_oferta": offer, SENSOR_RESTOCK: restock_time_state(cfg)}
    if fuel.gas_stations_on(cfg):
        out[SENSOR_GASOLINE] = gas_state(cfg=cfg)
    limits = official_tables.TABLES.data(sensor_lists.TABLE)
    for x in out.values():  # as listas vão inteiras, até onde o Home Assistant guarda
        for key in ("proximos_7_dias", "ofertas", "itens"):
            if isinstance(x["attributes"].get(key), list):
                x["attributes"] = sensor_lists.fit(x["attributes"], key, limits)
    return out


def restock_time_state(cfg, today=None):
    """O que já acabou e não está na lista, pela Reposição e pelo InventarIA (running_out), a mesma conta do hora_de_repor do indicadores: o número no
    estado; itens (nome e desde quando), o mais antigo primeiro; proximos_7_dias (nome e quando), os que acabam na semana."""
    today = today or dates.today_br()
    in_list = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if config.name_of_item(i)}
    hour, nxt = [], []
    for x in running_out.running_out(cfg, today=today):
        if text.norm(x["nome"]) in in_list:
            continue
        if x["quando"] <= today:
            hour.append({"nome": x["nome"], "desde": x["quando"]})
        else:
            nxt.append({"nome": x["nome"], "quando": x["quando"]})
    return {"state": len(hour), "attributes": {
        "friendly_name": "EconomIA: hora de repor", "icon": "mdi:cart-arrow-down" if hour else "mdi:cart-check",
        "unit_of_measurement": "itens", "state_class": "measurement", "itens": hour, "proximos_7_dias": nxt}}


def gas_state(today=None, cfg=None):
    """O preço médio da gasolina do mês, o mesmo do gráfico Combustível; sem preço deste mês, unknown. R$/L sem device_class: o monetary do
    Home Assistant não aceita por litro. etanol, abasteca_com (pelo carro da casa), media (de que postos ela é) e variacao_mes (em %, contra o mês
    de antes, na cidade; vazio sem ele)."""
    cfg = config.load_config() if cfg is None else cfg
    today = today or dates.today_br()
    series = data_files.read_json(numbers.COMB_MONTH, {}) or {}
    c = fuel_chart.by_month(series if isinstance(series, dict) else {}, today, refuels.ethanol_limit(cfg), fuel_choice.saved_answer(cfg))
    with_ = [x for x in c["meses"] if x["gasolina"]]
    var = None
    if c["atual"] and len(with_) >= 2 and c["meses"].index(with_[-2]) == c["meses"].index(with_[-1]) - 1:
        var = round((with_[-1]["gasolina"] / with_[-2]["gasolina"] - 1) * 100, 1)
    return {"state": round(c["gasolina"], 2) if c["atual"] else "unknown", "attributes": {
        "friendly_name": "EconomIA: gasolina", "icon": "mdi:gas-station", "unit_of_measurement": "R$/L", "state_class": "measurement",
        "etanol": round(c["etanol"], 2) if c["atual"] and c["etanol"] else None,
        "abasteca_com": c["abasteca"],
        "media": c["onde"] or None,
        "variacao_mes": var}}


def publishes_list_sensors(force=False):
    if not home_assistant.ha_token():
        return
    with _sensors_lock:
        _publishes_list_sensors(force)


def _publishes_list_sensors(force):
    cfg = config.load_config()
    if not options.enabled_sensors(cfg):
        return
    bodies = list_states(cfg)
    sig = json.dumps(bodies, sort_keys=True, ensure_ascii=False)
    if not force and sig == _sensor_list["sig"] and time.time() - _sensor_list["em"] < 900:
        return
    try:
        for ent, body in bodies.items():
            home_assistant.ha_api("POST", "/states/" + ent, body)
        # O que saiu da lista (a gasolina sem os Postos) sai do Home Assistant; forçado, também o que ficou de antes
        for ent in sorted(set(SENSOR_LIST) - set(bodies)):
            if force or ent in _sensor_list["pub"]:
                try:
                    home_assistant.ha_api("DELETE", "/states/" + ent)
                except settings.SearchError:
                    pass  # já não existia
        _sensor_list.update(sig=sig, em=time.time(), erro=False, pub=set(bodies))
    except Exception as e:  # noqa: BLE001
        if not _sensor_list["erro"]:
            settings.log(f"sensores da lista: {e}")
        _sensor_list.update(sig=None, erro=True)


def sent_sensors():
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética."""
    return sorted(set(_sensor_list["pub"]) | ({usage.SENSOR_USAGE} if usage._sensor_day.get("uso") else set()))


def sensors_iteration(now=None):
    """Uma volta do laço (a cada minuto): os sensores da lista que mudaram. O Home Assistant que reinicia esquece os sensores mandados pela
    API; a cada 5
     minutos, o primeiro dos mandados sumido (404) manda todos de novo na hora, sem esperar os 15 minutos."""
    now = now or time.time()
    if home_assistant.ha_token() and now - _sensor_list["visto"] >= CHECK_SENSORS:
        _sensor_list["visto"] = now
        pub = sent_sensors()
        if pub:
            try:
                home_assistant.ha_api("GET", "/states/" + pub[0])
            except settings.SearchError as e:
                if isinstance(e.__cause__, urllib.error.HTTPError) and e.__cause__.code == 404:
                    _sensor_list["sig"] = None
                    usage.publishes_usage_sensor()  # o da IA (com ela ligada) e os da lista
                    return
    publishes_list_sensors()
