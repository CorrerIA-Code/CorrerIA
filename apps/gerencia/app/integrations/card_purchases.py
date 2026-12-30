"""As compras do cartão pelo aviso do banco no celular."""
import hashlib
import re
import secrets
import time
from datetime import datetime, timedelta

from services import notice_sensors, purchase_notices
from integrations import emails
from data import store
from integrations import bill_emails, home_assistant, unread_purchases
from services import savings_tips
import settings
from shared import phone_notice, ws_ha

# As compras do cartão pelo aviso do banco (o purchase_notices.py tira a loja e o valor) se juntam num item só das faturas (a origem «celular»), para
# conferir com as do e-mail; o texto delas não se guarda. O aviso com valor que não se entende espera a pessoa no unread_purchases.py.
PURCHASES_MAX = 300
_house = {"t": 0, "v": None, "people": []}
_SIMULATED = [{"ent": "sensor.celular_da_ana_aviso", "nome": "Celular da Ana Última notificação", "agora": "Compra de R$ 25,90 APROVADA em PADARIA LUME", "pessoa": "Ana", "sugestao": True},
              {"ent": "sensor.celular_do_beto_aviso", "nome": "Celular do Beto Última notificação", "agora": "", "pessoa": "Beto", "sugestao": False}]


def notice_sensors_of_house(force=False):
    """Os sensores que podem trazer o aviso do banco (notice_sensors.candidates), por 5 minutos; None: não consegui ver."""
    if bill_emails._simulated_email():
        return _SIMULATED
    if not settings.TOKEN:
        return None
    if not force and _house["v"] is not None and time.time() - _house["t"] < 300:
        return _house["v"]
    try:
        reg = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config/entity_registry/list"})
        dev = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config/device_registry/list"})
        states = home_assistant.ha_request("GET", "/states")
        people = savings_tips.TIP_NOTICES.people_list()
        v = notice_sensors.candidates(states, _owners(reg, dev, states, people))
        _bring_old_choice(reg, states)
    except Exception as e:  # noqa: BLE001
        settings.log("Compras do cartão: não consegui ver os sensores da casa:", e)
        return _house["v"]
    _house.update(t=time.time(), v=v, people=sorted({p["nome"] for p in people}))
    return v


def _owners(reg, dev, states, people):
    """{o sensor: o nome da pessoa}: a que recebe os avisos naquele celular ou, sem eles, a que o celular rastreia."""
    phones = {c: p["nome"] for p in people for c in p["celulares"]}
    made = {x.get("id"): x.get("name") or "" for x in dev or [] if isinstance(x, dict)}
    by_device = {str(e.get("entity_id") or ""): phones.get("mobile_app_" + phone_notice.slug(made.get(e.get("device_id")) or "")) for e in reg or [] if isinstance(e, dict) and e.get("device_id")}
    return {**purchase_notices.owners(reg, states), **{ent: who for ent, who in by_device.items() if who}}


def _bring_old_choice(reg, states):
    """Quem já usava: os sensores que eram achados pelo nome ficam escolhidos, uma vez só."""
    if store.load()["ajustes"]["compras_sensores"] is not None:
        return
    with store.LOCK:
        d = store.load()
        aj = d["ajustes"]
        if aj["compras_sensores"] is None:
            aj["compras_sensores"] = notice_sensors.old_choice(reg, states, aj["compras_fora"])
            d["rev"] = d["rev"] + 1
            store.save(d, version=False)


def chosen_sensors(d=None):
    """{o sensor: de quem é, dito pela pessoa}."""
    if d is None:
        d = store.load()
    if d["ajustes"]["compras_sensores"] is None:
        notice_sensors_of_house(True)
        d = store.load()
    return d["ajustes"]["compras_sensores"] or {}


def owner_of(ent, d=None):
    """De quem é o aviso: a pessoa escolhida na tela ou o dono do celular."""
    return chosen_sensors(d).get(ent) or next((x["pessoa"] for x in notice_sensors_of_house() or [] if x["ent"] == ent), "")


def shopping_state(d, force=False):
    """Para o cartão das Configurações: os sensores escolhidos e os sugeridos, cada um com a chave dele, e os outros, para a caixa Outro sensor."""
    house = notice_sensors_of_house(force)
    chosen = chosen_sensors(d)
    if SHOPPING_LISTENING and not SHOPPING_LISTENING.is_connected:
        SHOPPING_LISTENING.wake_up()
    if house is None:
        return {"sensores": None, **unread_purchases.for_screen(d)}
    there = {x["ent"] for x in house}
    rows = [{**x, "on": x["ent"] in chosen, "dono": x["pessoa"], "pessoa": chosen.get(x["ent"]) or x["pessoa"]} for x in house if x["ent"] in chosen or x["sugestao"]]
    gone = [{"ent": ent, "nome": ent, "agora": "", "dono": "", "pessoa": who, "sugestao": False, "on": True, "sumiu": True} for ent, who in chosen.items() if ent not in there]
    return {"sensores": rows + gone, "outros": [{"ent": x["ent"], "nome": x["nome"], "agora": x["agora"]} for x in house if x["ent"] not in chosen and not x["sugestao"]],
            "pessoas": _house["people"], **unread_purchases.for_screen(d)}


def _purchases_request():
    ents = list(chosen_sensors())
    return {"type": "subscribe_trigger", "trigger": {"platform": "state", "entity_id": ents}} if ents else None


def _purchases_data(event):
    return ((event.get("variables") or {}).get("trigger") or {}).get("to_state")


def current_purchases():
    """A cada conexão: o aviso que está em cada celular (a compra feita com o app reiniciando não se perde)."""
    for ent in ((_purchases_request() or {}).get("trigger") or {}).get("entity_id") or []:
        purchase_arrived(home_assistant.ha_request("GET", "/states/" + ent) or {})


def purchase_arrived(state):
    """O sensor do aviso mudou: a compra aprovada entra nas que esperam a conferência, e o aviso com valor que não se entende, nos que esperam
    a pessoa. Devolve o id do item da conferência."""
    d, ent, a = store.load(), str(state.get("entity_id") or ""), state.get("attributes")
    hour = purchase_notices.when(state) if isinstance(a, dict) else None
    if d["ajustes"].get("compras") is not True or ent not in chosen_sensors(d) or not hour or not timedelta(days=-1) < datetime.now() - hour < timedelta(days=1):
        return None
    x = purchase_notices.of_sensor(state, [b.get("nome") for b in d.get("bancos", [])])
    notice, response = (None, None) if x else unread_purchases.read(state, d)
    if not x and not notice:
        return None
    person = owner_of(ent, d)
    if person:
        (x or notice)["pessoa"] = person
    text, sec = f"{a.get('package')}|{a.get('android.title')}|{a.get('android.text')}", int(hour.timestamp())
    brand = hashlib.sha256(text.encode()).hexdigest()[:12]
    key = f"compra:{ent}:{sec}:{brand}"
    with bill_emails._emails_lock:
        e = bill_emails.read_emails()
        if key in e["vistos"]:
            return None
        # o mesmo cartão em dois celulares da casa: o aviso igual, com o mesmo final do cartão, em até 3 minutos
        twin = re.search(r"\d{4}", text) and any(v.startswith("compra:") and v.endswith(":" + brand) and v.split(":")[1] != ent
                                                   and abs(int(v.split(":")[2]) - sec) <= 180 for v in e["vistos"])
        eid = None if twin else to_check([x]) if x else unread_purchases.arrived(notice, response)
        e = bill_emails.read_emails()  # anotado só depois de guardado: se a gravação falha no meio, o aviso não se perde
        e["vistos"] = (e["vistos"] + [key])[-bill_emails.SEEN_EMAILS:]
        bill_emails._write_emails(e)
        return eid


def to_check(rows):
    """As compras entram no item «Compras do cartão», aberto enquanto espera a conferência. Devolve o id dele."""
    if not rows:
        return None
    with bill_emails._emails_lock:
        e = bill_emails.read_emails()
        it = next((y for y in e["itens"] if y.get("origem") == "celular" and y.get("estado") == "conferir"), None)
        if it:
            e["itens"].remove(it)
        else:
            it = {"id": secrets.token_hex(6), "origem": "celular", "chave": "", "de": "Compras do cartão", "assunto": "", "arquivo": "",
                  "estado": "conferir", "erro": "", "resultado": {"lancamentos": [], "investimentos": []}}
        it.update(data=settings.now_iso(), recebido_em=settings.now_iso())
        it["resultado"]["lancamentos"] = (it["resultado"]["lancamentos"] + rows)[:PURCHASES_MAX]
        e["itens"].insert(0, it)
        for stale in e["itens"][bill_emails.EMAILS_MAX:]:
            bill_emails._email_delete_pdf(stale["id"])
        e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
        bill_emails._write_emails(e)
    settings.log("Compras do cartão: uma compra ficou para conferir" if len(rows) == 1 else f"Compras do cartão: {len(rows)} compras ficaram para conferir")
    return it["id"]


def _purchases_on():
    return store.load()["ajustes"].get("compras") is True


SHOPPING_LISTENING = emails.Listener(settings.HA_WS, settings.TOKEN, purchase_arrived, _purchases_on, settings.log, name="Compras do cartão", request=_purchases_request, data=_purchases_data,
                               on_enable=current_purchases) if settings.TOKEN else None
