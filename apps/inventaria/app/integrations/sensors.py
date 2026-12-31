"""Os sensores que o app publica no Home Assistant."""
import json
import time

from services import charts_inventaria as charts
from ai import requests_inventaria as requests, usage
from data import store, tables
from helpers import dates, text_inventaria as text
from integrations import home_assistant
from services import enabled, news as news_mod, news_settings, warranty
from shared import sensor_lists
import settings

# -- binary_sensor.inventaria_recall: ligado quando as Novidades acharam um recall de um item (sem os boatos), para um aviso ou um painel; com
# Sensores, a IA e as Novidades ligados. Republicado quando muda e a cada 15 minutos.
RECALL_SENSOR = "binary_sensor.inventaria_recall"
_recall_sensor = {"sig": None, "at": 0.0}


def recall_state() -> dict:
    d = news_mod.news_read()
    rooms, items = enabled.visible_data()
    rname = {r["id"]: r.get("name") or "" for r in rooms}
    out, seen = [], set()
    for it in sorted(items, key=lambda i: text.fold(i.get("name") or "")):
        v = d["itens"].get(it["id"])
        news = v.get("news") if isinstance(v, dict) else None
        for n in (news.get("novidades") or []) if isinstance(news, dict) else []:
            if not isinstance(n, dict) or n.get("tipo") != "recall" or n.get("boato"):
                continue
            r = {"item": it.get("name") or "", "comodo": rname.get(it.get("room"), ""), "titulo": n.get("titulo") or "",
                 "data": n.get("data") or None, "fonte": n.get("fonte") or None}
            k = (r["item"], r["comodo"], r["titulo"])
            if k not in seen:
                seen.add(k)
                out.append(r)
    return {"state": "on" if out else "off", "attributes": _that_fit({
        "friendly_name": "InventarIA: recall", "device_class": "problem", "icon": "mdi:alert-octagon" if out else "mdi:shield-check-outline",
        "quantidade": len(out), "itens": out})}


def publish_recall_sensor(force: bool = False):
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK or not enabled.sensors_enabled() or not requests.ai_enabled() or not news_settings.news_enabled() or store.STORE.bad:
        return
    body = recall_state()
    sig = json.dumps(body, sort_keys=True)
    if not force and sig == _recall_sensor["sig"] and time.time() - _recall_sensor["at"] < 900:
        return
    try:
        home_assistant.ha_request("POST", "/states/" + RECALL_SENSOR, body, timeout=10)
        _recall_sensor.update(sig=sig, at=time.time())
    except settings.ApiError as e:
        if _recall_sensor["sig"] is not None:
            settings.log.info("sensor de recall: %s", e.msg)
        _recall_sensor["sig"] = None


def remove_recall_sensor():
    _recall_sensor.update(sig=None, at=0.0)
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    try:
        home_assistant.ha_request("DELETE", "/states/" + RECALL_SENSOR, timeout=10)
    except settings.ApiError:
        pass  # já não existia


# Os sensores dos consumíveis que já acabaram (com Usar consumíveis) e das garantias que acabam em 30 dias (com Controlar garantia). O nome
# de cada um é o id do indicadores, e a conta é a dos Gráficos. Não dependem da IA. Mandados quando mudam e a cada 15 minutos.
CONS_SENSOR = "sensor.inventaria_consumiveis_acabaram"
WAR_SENSOR = "sensor.inventaria_garantias_30_dias"
_more_sensors = {CONS_SENSOR: {"sig": None, "at": 0.0}, WAR_SENSOR: {"sig": None, "at": 0.0}}


def _that_fit(attributes: dict) -> dict:
    """Os atributos com a lista do tamanho que o histórico do Home Assistant guarda; o que não couber é dito no «mais»."""
    return sensor_lists.fit(attributes, "itens", tables.LIMITS.tables.data(sensor_lists.TABLE))


def consumables_state(today=None) -> dict | None:
    """O sensor dos consumíveis que já acabaram ou venceram (sem os arquivados): o número no estado; itens (nome, cômodo onde se usa, com
    Consumíveis por cômodo, desde quando e, no que passou da validade, venceu), o que acabou há mais tempo primeiro; esta_semana: os que
    acabam ou vencem até o domingo; proximo e proximo_em. None com Usar consumíveis desligado."""
    if not enabled.consumables_enabled():
        return None
    today = today or news_mod.news_today()
    with store.STORE.lock:
        room = store.STORE.consumables_room()
        cons = [i for i in store.STORE.data.get("items") or [] if room and i.get("room") == room["id"] and not i.get("archived")]
        with_ = sorted(((it, f) for it in cons for f in [dates.end_of(it)] if f), key=lambda x: (x[1], text.fold(x[0].get("name") or "")))
        ran_out = [{"nome": it.get("name") or "", "comodo": ", ".join(r.get("name") or "" for r in enabled.used_in(it) if r), "desde": f,
                   **({"venceu": True} if dates.by_expiry(it) else {})}
                  for it, f in with_ if charts.due_group(f, today) == "acabou"]
    week = [it.get("name") or "" for it, f in with_ if charts.due_group(f, today) == "esta_semana"]
    nxt = next(((it, f) for it, f in with_ if f >= today.isoformat()), None)
    return {"state": len(ran_out), "attributes": _that_fit({
        "friendly_name": "InventarIA: consumíveis que já acabaram", "icon": "mdi:cart-remove" if ran_out else "mdi:cart-check",
        "unit_of_measurement": "consumíveis", "state_class": "measurement",
        "itens": ran_out, "esta_semana": week,
        "proximo": nxt[0].get("name") or "" if nxt else None, "proximo_em": nxt[1] if nxt else None})}


def warranties_logo(today, days: int = charts.WAR_LOGO) -> list[tuple[int, dict]]:
    """[(quantos dias faltam, o item)] das garantias que acabam nos próximos dias, dos itens da casa e dos bens, a que acaba
    primeiro antes: o sensor, de 30 dias, e o aviso no celular, com os que a casa escolheu (o Agora da tela faz a mesma conta). O warranty de cada um é até quando a garantia vai
    mesmo (com a do cartão)."""
    with store.STORE.lock:
        with_ = [(n, it) for it in enabled.visible_data(consumables=False)[1] for n in [warranty.warranty_days(it, today)] if n is not None and 0 <= n <= days]
        return json.loads(json.dumps([(n, {**it, "warranty": warranty.warranty_until(it)}) for n, it in sorted(with_, key=lambda x: (x[0], text.fold(x[1].get("name") or "")))]))


def warranties_state(today=None) -> dict | None:
    """O sensor das garantias do warranties_logo: o número no estado; itens (nome, cômodo, até quando e quantos dias faltam). None com
    Controlar garantia desligado ou sem os itens da casa e os bens."""
    if not warranty.warranty_enabled() or not (enabled.items_enabled() or enabled.assets_enabled()):
        return None
    with store.STORE.lock:
        living_room = {r["id"]: r.get("name") or "" for r in enabled.visible_data(consumables=False)[0]}
        rows = [{"nome": it.get("name") or "", "comodo": living_room.get(it.get("room"), ""), "ate": str(it.get("warranty"))[:10], "dias": n}
                  for n, it in warranties_logo(today or news_mod.news_today())]
    return {"state": len(rows), "attributes": _that_fit({
        "friendly_name": "InventarIA: garantias que acabam em 30 dias", "icon": "mdi:shield-alert-outline" if rows else "mdi:shield-check-outline",
        "unit_of_measurement": "garantias", "state_class": "measurement", "itens": rows})}


MORE_SENSORS = ((CONS_SENSOR, consumables_state), (WAR_SENSOR, warranties_state))


def _remove_sensor(ent: str):
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    try:
        home_assistant.ha_request("DELETE", "/states/" + ent, timeout=10)
    except settings.ApiError:
        pass  # já não existia


def publish_more_sensors(force: bool = False):
    """Os sensores que não dependem da IA: manda o que mudou (ou, com force, todos) e, de 15 em 15 minutos, de novo; o que
    tem o recurso desligado sai (com force, sempre; senão, só se tinha ido)."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK or not enabled.sensors_enabled() or store.STORE.bad:  # Com os dados sem abrir, ficam os de antes
        return
    for ent, state in MORE_SENSORS:
        st = _more_sensors[ent]
        body = state()
        if body is None:
            if force or st["sig"] is not None:
                st.update(sig=None, at=0.0)
                _remove_sensor(ent)
            continue
        sig = json.dumps(body, sort_keys=True)
        if not force and sig == st["sig"] and time.time() - st["at"] < 900:
            continue
        try:
            home_assistant.ha_request("POST", "/states/" + ent, body, timeout=10)
            st.update(sig=sig, at=time.time())
        except settings.ApiError as e:
            if st["sig"] is not None:
                settings.log.info("sensor %s: %s", ent, e.msg)
            st["sig"] = None


def remove_more_sensors():
    for ent, _state in MORE_SENSORS:
        _more_sensors[ent].update(sig=None, at=0.0)
        _remove_sensor(ent)


def publish_sensors():
    """Sensores ligados: cada um com o recurso dele (o de IA com o Usar IA; o do recall com a IA e as Novidades; o dos
    consumíveis com Usar consumíveis; o das garantias com Controlar garantia); o que tem o recurso desligado sai."""
    if requests.ai_enabled():
        usage.publish_usage_sensor()
    else:
        usage.remove_usage_sensor()
    if requests.ai_enabled() and news_settings.news_enabled():
        publish_recall_sensor(force=True)
    else:
        remove_recall_sensor()
    publish_more_sensors(force=True)


def remove_sensors():
    usage.remove_usage_sensor()
    remove_recall_sensor()
    remove_more_sensors()


# o Home Assistant que reinicia esquece os sensores mandados pela API; a cada 5 minutos, o primeiro dos mandados (em ordem alfabética)
# sumido (404) manda todos de novo na hora, sem esperar os 15 minutos
CHECK_SENSORS = 300
_restore_sensors = {"limpo": False, "sem_ia": False, "visto": 0.0}


def sent_sensors() -> list[str]:
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética."""
    pub = [ent for ent, st in _more_sensors.items() if st["sig"] is not None]
    if _recall_sensor["sig"] is not None:
        pub.append(RECALL_SENSOR)
    if usage._usage_sensor["day"] is not None:
        pub.append(usage.USAGE_SENSOR)
    return sorted(pub)


def gone_from_home_assistant(ent: str) -> bool:
    """True quando o Home Assistant responde que o sensor não existe (404); fora do ar ou outro erro, False."""
    try:
        home_assistant.ha_request("GET", "/states/" + ent, timeout=10)
    except settings.ApiError as e:
        return e.status == 502 and ("404" in e.technical or "not found" in e.technical.lower())
    return False


def sensors_back(now=None):
    """Uma volta do laço (a cada minuto): sem a opção, tira os sensores uma vez (os que ficaram de quando estava ligada); sem a IA, tira uma
    vez os dois dela; com a opção, confere se o Home Assistant reiniciou, manda o que mudou e zera o de IA na virada do dia."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    if not enabled.sensors_enabled():
        if not _restore_sensors["limpo"]:
            _restore_sensors["limpo"] = True
            remove_sensors()
        return
    _restore_sensors["limpo"] = False
    now = now or time.time()
    if now - _restore_sensors["visto"] >= CHECK_SENSORS:
        _restore_sensors["visto"] = now
        pub = sent_sensors()
        if pub and gone_from_home_assistant(pub[0]):
            publish_sensors()
            return
    if requests.ai_enabled():
        _restore_sensors["sem_ia"] = False
        if news_settings.news_enabled():
            publish_recall_sensor()
        elif _recall_sensor["sig"] is not None:
            remove_recall_sensor()
        if usage._usage_sensor["day"] != usage.usage_day():
            usage.publish_usage_sensor()
    elif not _restore_sensors["sem_ia"]:
        _restore_sensors["sem_ia"] = True
        usage.remove_usage_sensor()
        remove_recall_sensor()
    publish_more_sensors()
