"""O que o app publica no Home Assistant: os sensores e a agenda do que sai."""
import http.client
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from integrations import notify_odisseia as notices
from ai import ai_odisseia as IA
from services import title_rules as R
from data import store, tables
from integrations import home_assistant
from services import prices
import settings
from shared import safe_files, sensor_lists
from shared.text import fold_symbols

# ---------------------------------------------------------------- Sensores no Home Assistant: com Integrações › Sensores ligado, publicados pela API
# REST a cada mudança (e a cada 15 minutos, para voltarem depois de o Home Assistant reiniciar); desligado, saem uma vez.
ALL_SENSORS = ("sensor.odisseia_quero_ver", "sensor.odisseia_em_andamento", "sensor.odisseia_proximo_episodio",
            "sensor.odisseia_proximo_jogo", "sensor.odisseia_concluidos_no_mes", "sensor.odisseia_sai_hoje",
            "binary_sensor.odisseia_promocao")
# Pub, os que foram ao Home Assistant na última vez; visto, quando o laço conferiu se ainda estão lá
_sensors = {"sig": None, "em": 0.0, "tirados": set(), "pub": set(), "visto": 0.0}
SENSOR_OUT_TODAY = "sensor.odisseia_sai_hoje"
SENSOR_PROMOTION = "binary_sensor.odisseia_promocao"
LISTS = ("titulos", "series", "proximos", "itens")
CHECK_SENSORS = 300  # 5 minutos
_sensors_lock = threading.Lock()


def ep_of(t, today):
    """O episódio que sai, «T1 E5», ou "" num filme e num jogo."""
    p = R.episode_of(t, today) if t["tipo"] == "serie" else None
    return R.ep_txt(p["temp"], p["ep"]) if p else ""


def sensor_states(d, today=None):
    """O estado de cada sensor, pelos tipos ligados (um tipo desligado não entra nas contas)."""
    today = (today or datetime.now().date()).isoformat()
    lig = R.enabled_kinds(d)
    # Sem guardar o que foi concluído, o que foi concluído fica de fora; O episódio de hoje, mesmo já saído
    ts = [dict(t, proximo=R.episode_of(t, today)) if t["tipo"] == "serie" else t for t in R.visible(d)]
    i_want = [t for t in ts if t["situacao"] == "quero"]
    seeing = [t for t in ts if R.in_progress(t)]
    # As séries em Visto também, como os Novos episódios do Agora e a ferramenta agora
    eps = sorted((t for t in ts if t["tipo"] == "serie" and t.get("proximo") and t["proximo"]["data"] >= today),
                 key=lambda t: (t["proximo"]["data"], t["nome"]))
    games = sorted((t for t in ts if t["tipo"] == "jogo" and t["situacao"] == "quero" and t.get("data") and t["data"] >= today), key=lambda t: t["data"])
    month = [t for t in ts if t["situacao"] == "visto" and (t.get("visto_em") or "")[:7] == today[:7]]
    by_kind = lambda xs: {R.PLURALS[k]: sum(1 for t in xs if t["tipo"] == k) for k in R.KINDS if k in lig}  # noqa: E731
    e = eps[0] if eps else None
    j = games[0] if games else None
    sens = {
        "sensor.odisseia_quero_ver": {"state": len(i_want), "attributes": {
            "friendly_name": "OdisseIA: quero ver", "icon": "mdi:playlist-play", "unit_of_measurement": "títulos", "state_class": "measurement",
            **by_kind(i_want), "titulos": [t["nome"] for t in i_want]}},
        "sensor.odisseia_em_andamento": {"state": len(seeing), "attributes": {
            "friendly_name": "OdisseIA: séries em andamento", "icon": "mdi:television-play", "unit_of_measurement": "séries", "state_class": "measurement",
            "series": [{"nome": t["nome"], "parou": R.ep_txt(t["temp"], t["ep"])} for t in seeing]}},
        "sensor.odisseia_proximo_episodio": {"state": e["proximo"]["data"] if e else "unknown", "attributes": {
            "friendly_name": "OdisseIA: próximo episódio", "icon": "mdi:calendar-star", "device_class": "date",
            "serie": e["nome"] if e else None, "episodio": R.ep_txt(e["proximo"]["temp"], e["proximo"]["ep"]) if e else None,
            "titulo": (e["proximo"].get("nome") or None) if e else None,
            "proximos": [{"serie": t["nome"], "episodio": R.ep_txt(t["proximo"]["temp"], t["proximo"]["ep"]), "data": t["proximo"]["data"]} for t in eps]}},
        "sensor.odisseia_proximo_jogo": {"state": j["data"] if j else "unknown", "attributes": {
            "friendly_name": "OdisseIA: próximo jogo", "icon": "mdi:gamepad-variant", "device_class": "date",
            "jogo": j["nome"] if j else None, "plataformas": (j.get("plataformas") or [])[:6] if j else [],
            "proximos": [{"jogo": t["nome"], "data": t["data"]} for t in games]}},
        "sensor.odisseia_concluidos_no_mes": {"state": len(month), "attributes": {
            "friendly_name": "OdisseIA: concluídos no mês", "icon": "mdi:check-decagram", "unit_of_measurement": "títulos", "state_class": "measurement",
            **by_kind(month), "titulos": [t["nome"] for t in month]}},
    }
    # Os episódios (das mesmas séries do próximo episódio) e os jogos de Quero jogar que saem hoje, todos (o proximo_episodio só vê o primeiro); E os
    # filmes que estreiam hoje
    leaves = [{"titulo": t["nome"], "episodio": ep_of(t, today) or None, "tipo": t["tipo"]} for _, t in R.they_leave(d, today)]
    sens[SENSOR_OUT_TODAY] = {"state": len(leaves), "attributes": {
        "friendly_name": "OdisseIA: sai hoje", "icon": "mdi:calendar-star" if leaves else "mdi:calendar-blank", "unit_of_measurement": "itens",
        "state_class": "measurement", "itens": leaves}}
    if R.prices_enabled(d):  # os jogos em promoção, com o Menor preço ligado
        promo = promotions(d)
        sens[SENSOR_PROMOTION] = {"state": "on" if promo else "off", "attributes": {
            "friendly_name": "OdisseIA: jogo em promoção", "icon": "mdi:sale" if promo else "mdi:tag-outline",
            "quantidade": len(promo), "itens": promo}}
    for ent in outside_sensors(d):
        sens.pop(ent, None)
    for x in sens.values():  # a lista vai inteira, até onde o Home Assistant guarda
        key = next((k for k in LISTS if k in x["attributes"]), None)
        if key:
            x["attributes"] = sensor_lists.fit(x["attributes"], key, tables.TABLES.data(sensor_lists.TABLE))
    return sens


def promotions(d):
    """os jogos que a casa quer em promoção, os mesmos do aviso (Quero jogar e a lista de desejos da Steam;
     prices_state), o maior desconto primeiro: [{nome, loja, preco, moeda, desconto}]."""
    est = prices.prices_state(d)
    item_list = [{"nome": v["nome"], "loja": a.get("loja") or "", "preco": a["valor"], "moeda": a.get("moeda") or "BRL", "desconto": a.get("corte") or 0}
             for v in est["jogos"].values() if v["promo"] for a in [v["atual"]]]
    return sorted(item_list, key=lambda x: (-x["desconto"], fold_symbols(x["nome"])))


def outside_sensors(d):
    """Os sensores do que está desligado, que saem do Home Assistant: os das séries, o dos jogos e, sem guardar o que foi concluído, o dos
    concluídos. O Quero ver fica: sempre há um tipo ligado."""
    lig = R.enabled_kinds(d)
    return ([] if "serie" in lig else ["sensor.odisseia_em_andamento", "sensor.odisseia_proximo_episodio"]) + \
        ([] if "jogo" in lig else ["sensor.odisseia_proximo_jogo"]) + ([] if R.store_completed(d) else [SENSOR_COMPLETED]) + \
        ([] if {"serie", "jogo", "filme"} & set(lig) else [SENSOR_OUT_TODAY]) + ([] if R.prices_enabled(d) else [SENSOR_PROMOTION])


def publish_app_sensors(force=False):
    """Manda os sensores que mudaram (ligado e dentro do Home Assistant). Devolve quantos foram."""
    if not settings.TOKEN:
        return 0
    with _sensors_lock:
        d = store.read()
        if not d["ajustes"]["sensores"]:
            return 0
        bodies = sensor_states(d)
        sig = json.dumps(bodies, sort_keys=True, ensure_ascii=False)
        if not force and sig == _sensors["sig"] and time.time() - _sensors["em"] < 900:
            return 0
        try:
            for ent, body in bodies.items():
                home_assistant.ha_post("/states/" + ent, body, timeout=10)
            # O que acabou de desligar (ou já estava, ao começar) sai do Home Assistant, uma vez
            outside = set(outside_sensors(d))
            for ent in sorted(outside - _sensors["tirados"]):
                _delete_state(ent)
            _sensors.update(sig=sig, em=time.time(), tirados=outside, pub=set(bodies))
            return len(bodies)
        except IA.AiError as e:
            settings.log("Sensores:", getattr(e, "detail", e))
            _sensors.update(sig=None)
            return 0


def sensors_iteration(now=None):
    """Uma volta do laço (a cada minuto). O Home
     Assistant que reinicia esquece os sensores mandados pela API; a cada 5 minutos, o primeiro dos mandados (em ordem
     alfabética) sumido (404) manda todos de novo na hora, sem esperar os 15 minutos."""
    now = now or time.time()
    force = False
    if settings.TOKEN and now - _sensors["visto"] >= CHECK_SENSORS:
        _sensors["visto"] = now
        if _sensors["pub"]:
            try:
                home_assistant.ha_get("/states/" + sorted(_sensors["pub"])[0])
            except urllib.error.HTTPError as e:
                force = e.code == 404
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                pass  # fora do ar: a volta seguinte vê
    publish_app_sensors(force)


SENSOR_COMPLETED = "sensor.odisseia_concluidos_no_mes"


def _delete_state(ent):
    req = urllib.request.Request(settings.HA_API + "/states/" + ent, method="DELETE", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass  # já não existia, ou o Home Assistant está fora


def remove_app_sensors(which_ones=None):
    if not settings.TOKEN:
        return
    with _sensors_lock:
        _sensors.update(sig=None, em=0.0, tirados=set(), pub=set())
        for ent in which_ones or ALL_SENSORS:
            _delete_state(ent)


def sensors_after(d):
    """Depois de gravar: publica em segundo plano (a resposta da tela não espera o Home Assistant)."""
    if settings.TOKEN and (d.get("ajustes") or {}).get("sensores") is True:
        threading.Thread(target=publish_app_sensors, daemon=True).start()


# ---------------------------------------------------------------- O que sai, na agenda da casa
INTEGRATION_FILE = os.path.join(settings.SHARE_DIR, "integracao.json")
CALENDAR_DAYS = 30
_calendar = {"corpo": None}


def calendar_body(d, today):
    """O que sai de hoje até 30 dias à frente, como a CronologIA lê (lib/odisseia.js). quem: os nomes, com o Marcar quem vê."""
    names = {p["id"]: p["nome"] for p in home_assistant.people_list()} if d["ajustes"]["quem"] else {}
    until = (datetime.fromisoformat(today) + timedelta(days=CALENDAR_DAYS)).date().isoformat()
    they_leave = []
    for day, t in R.they_leave(d, today, until):
        e = R.episode_of(t, today) if t["tipo"] == "serie" else None
        they_leave.append({"id": t["id"], "tipo": t["tipo"], "titulo": t["nome"], "episodio": R.ep_txt(e["temp"], e["ep"]) if e else "", "dia": day,
                     "quem": [names[p] for p in t["quem"] if p in names]})
    dashboard = notices.app_address()
    return {"app": "odisseia", "nome": "OdisseIA", "versao": settings.VERSION, "painel": dashboard + "/" if dashboard else None, "saem": they_leave}


def publish_calendar():
    """Grava share/odisseia/integracao.json (600) quando algo mudou. É a CronologIA que liga e lê, de minuto em minuto."""
    d = store.read()
    if isinstance(d, store._DidNotOpen):
        return
    body = calendar_body(d, settings.now_iso()[:10])
    if body == _calendar["corpo"] and os.path.exists(INTEGRATION_FILE):
        return
    safe_files.write(INTEGRATION_FILE, json.dumps(dict(body, gravado_em=datetime.now().astimezone().isoformat(timespec="seconds")), ensure_ascii=False, indent=1), 0o600)
    _calendar["corpo"] = body


def sensors_loop():
    while True:
        try:
            publish_calendar()  # Logo ao abrir, e de minuto em minuto
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Agenda da casa:", e)
        time.sleep(60)
        try:
            sensors_iteration()
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Sensores:", e)
