"""Os sensores que o app publica no Home Assistant."""
import json
import time

from services import graficos
from ai import requests, usage
from data import store
from helpers import dates, text
from integrations import home_assistant
from services import enabled, news as news_mod, news_settings, warranty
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
    return {"state": "on" if out else "off", "attributes": {
        "friendly_name": "InventarIA: recall", "device_class": "problem", "icon": "mdi:alert-octagon" if out else "mdi:shield-check-outline",
        "quantidade": len(out), "itens": out[:20]}}


def publish_recall_sensor(force: bool = False):
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK or not enabled.sensors_enabled() or not requests.ai_enabled() or not news_settings.news_enabled() or store.STORE.ruim:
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


# --: SE-IN1, os consumíveis que já acabaram (com Usar consumíveis), e SE-IN2, as garantias que acabam em 30 dias (com Controlar garantia e os itens
# da casa ou os bens). O nome de cada um é o id do indicadores (graficos.itens) e a conta é a dos Gráficos (o grupo «Já acabou» do vence_grupo; as
# garantias de 0 a 30 dias). Não dependem da IA. Mandados quando mudam e a cada 15 minutos, como o do recall.
CONS_SENSOR = "sensor.inventaria_consumiveis_acabaram"
GAR_SENSOR = "sensor.inventaria_garantias_30_dias"
SENSOR_ITENS = 30  # até 30 em cada sensor, o formato da família
_mais_sensores = {CONS_SENSOR: {"sig": None, "at": 0.0}, GAR_SENSOR: {"sig": None, "at": 0.0}}


def consumiveis_state(hoje=None) -> dict | None:
    """O sensor dos consumíveis que já acabaram ou, 1.226.0, venceram (os arquivados ficam de fora): o número no estado; itens
    (nome, cômodo onde se usa, com Consumíveis por cômodo, desde quando e, no que passou da validade, venceu), o que acabou há mais
    tempo primeiro; esta_semana, os nomes dos que acabam ou vencem até o domingo; proximo e proximo_em, o próximo. None com Usar
    consumíveis desligado."""
    if not enabled.consumiveis_enabled():
        return None
    hoje = hoje or news_mod.news_today()
    with store.STORE.lock:
        room = store.STORE.consumiveis_room()
        cons = [i for i in store.STORE.data.get("items") or [] if room and i.get("room") == room["id"] and not i.get("archived")]
        com = sorted(((it, f) for it in cons for f in [dates.fim_de(it)] if f), key=lambda x: (x[1], text.fold(x[0].get("name") or "")))
        acabou = [{"nome": it.get("name") or "", "comodo": ", ".join(r.get("name") or "" for r in enabled.used_in(it) if r), "desde": f,
                   **({"venceu": True} if dates.pela_validade(it) else {})}
                  for it, f in com if graficos.vence_grupo(f, hoje) == "acabou"]
    semana = [it.get("name") or "" for it, f in com if graficos.vence_grupo(f, hoje) == "esta_semana"]
    prox = next(((it, f) for it, f in com if f >= hoje.isoformat()), None)
    return {"state": len(acabou), "attributes": {
        "friendly_name": "InventarIA: consumíveis que já acabaram", "icon": "mdi:cart-remove" if acabou else "mdi:cart-check",
        "unit_of_measurement": "consumíveis", "state_class": "measurement",
        "itens": acabou[:SENSOR_ITENS], "esta_semana": semana[:SENSOR_ITENS],
        "proximo": prox[0].get("name") or "" if prox else None, "proximo_em": prox[1] if prox else None}}


def garantias_logo(hoje) -> list[tuple[int, dict]]:
    """[(quantos dias faltam, o item)] das garantias que acabam de hoje (0) a graficos.GAR_LOGO dias, dos itens da casa e dos bens que aparecem, a
    que acaba primeiro antes: o sensor e o aviso no celular (o Agora da tela faz a mesma conta). O warranty de cada um é até quando a garantia vai
    mesmo (com a do cartão)."""
    with store.STORE.lock:
        com = [(n, it) for it in enabled.visible_data(consumiveis=False)[1] for n in [warranty.warranty_days(it, hoje)] if n is not None and 0 <= n <= graficos.GAR_LOGO]
        return json.loads(json.dumps([(n, {**it, "warranty": warranty.garantia_ate(it)}) for n, it in sorted(com, key=lambda x: (x[0], text.fold(x[1].get("name") or "")))]))


def garantias_state(hoje=None) -> dict | None:
    """O sensor das garantias que acabam nos próximos 30 dias (de hoje, 0, a 30 dias; graficos.GAR_LOGO), dos itens da casa e
    dos bens que aparecem: o número no estado; itens (nome, cômodo, até quando e quantos dias faltam), a que acaba primeiro
    antes. None com Controlar garantia desligado ou sem os itens da casa e os bens."""
    if not warranty.garantia_enabled() or not (enabled.itens_enabled() or enabled.bens_enabled()):
        return None
    with store.STORE.lock:
        sala = {r["id"]: r.get("name") or "" for r in enabled.visible_data(consumiveis=False)[0]}
        linhas = [{"nome": it.get("name") or "", "comodo": sala.get(it.get("room"), ""), "ate": str(it.get("warranty"))[:10], "dias": n}
                  for n, it in garantias_logo(hoje or news_mod.news_today())]
    return {"state": len(linhas), "attributes": {
        "friendly_name": "InventarIA: garantias que acabam em 30 dias", "icon": "mdi:shield-alert-outline" if linhas else "mdi:shield-check-outline",
        "unit_of_measurement": "garantias", "state_class": "measurement", "itens": linhas[:SENSOR_ITENS]}}


MAIS_SENSORES = ((CONS_SENSOR, consumiveis_state), (GAR_SENSOR, garantias_state))


def _tirar_sensor(ent: str):
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    try:
        home_assistant.ha_request("DELETE", "/states/" + ent, timeout=10)
    except settings.ApiError:
        pass  # já não existia


def publish_mais_sensores(force: bool = False):
    """Os sensores que não dependem da IA: manda o que mudou (ou, com force, todos) e, de 15 em 15 minutos, de novo; o que
    tem o recurso desligado sai (com force, sempre; senão, só se tinha ido)."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK or not enabled.sensors_enabled() or store.STORE.ruim:  # Com os dados sem abrir, ficam os de antes
        return
    for ent, estado in MAIS_SENSORES:
        st = _mais_sensores[ent]
        body = estado()
        if body is None:
            if force or st["sig"] is not None:
                st.update(sig=None, at=0.0)
                _tirar_sensor(ent)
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


def remove_mais_sensores():
    for ent, _estado in MAIS_SENSORES:
        _mais_sensores[ent].update(sig=None, at=0.0)
        _tirar_sensor(ent)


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
    publish_mais_sensores(force=True)


def remove_sensors():
    usage.remove_usage_sensor()
    remove_recall_sensor()
    remove_mais_sensores()


# 1.192.0 (sensores.md, SE-VA2, como o rodada_sensores do CorrerIA 1.138.0): o Home Assistant que reinicia esquece os
# sensores mandados pela API; a cada 5 minutos, o primeiro dos mandados (em ordem alfabética) sumido (404) manda todos de
# novo na hora, sem esperar os 15 minutos
SENSORES_CONFERIR = 300
_volta_sensores = {"limpo": False, "sem_ia": False, "visto": 0.0}


def sensores_mandados() -> list[str]:
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética."""
    pub = [ent for ent, st in _mais_sensores.items() if st["sig"] is not None]
    if _recall_sensor["sig"] is not None:
        pub.append(RECALL_SENSOR)
    if usage._usage_sensor["day"] is not None:
        pub.append(usage.USAGE_SENSOR)
    return sorted(pub)


def sumiu_do_home_assistant(ent: str) -> bool:
    """True quando o Home Assistant responde que o sensor não existe (404); fora do ar ou outro erro, False."""
    try:
        home_assistant.ha_request("GET", "/states/" + ent, timeout=10)
    except settings.ApiError as e:
        return e.status == 502 and ("404" in e.tecnico or "not found" in e.tecnico.lower())
    return False


def sensores_volta(agora=None):
    """Uma volta do laço (a cada minuto): sem a opção, tira os sensores uma vez (os que ficaram de quando estava ligada, e
    os que as versões 1.9 e 1.10 criavam sem perguntar); sem a IA, tira uma vez os dois dela; com a opção, confere se o
    Home Assistant reiniciou, manda o que mudou e zera o de IA na virada do dia."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    if not enabled.sensors_enabled():
        if not _volta_sensores["limpo"]:
            _volta_sensores["limpo"] = True
            remove_sensors()
        return
    _volta_sensores["limpo"] = False
    agora = agora or time.time()
    if agora - _volta_sensores["visto"] >= SENSORES_CONFERIR:
        _volta_sensores["visto"] = agora
        pub = sensores_mandados()
        if pub and sumiu_do_home_assistant(pub[0]):
            publish_sensors()
            return
    if requests.ai_enabled():
        _volta_sensores["sem_ia"] = False
        if news_settings.news_enabled():
            publish_recall_sensor()
        elif _recall_sensor["sig"] is not None:
            remove_recall_sensor()
        if usage._usage_sensor["day"] != usage.usage_day():
            usage.publish_usage_sensor()
    elif not _volta_sensores["sem_ia"]:
        _volta_sensores["sem_ia"] = True
        usage.remove_usage_sensor()
        remove_recall_sensor()
    publish_mais_sensores()
