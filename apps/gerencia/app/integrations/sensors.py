"""Os sensores que o app publica no Home Assistant."""
import json
import threading
import time
import urllib.request
from datetime import date, datetime

from services import calc
from services import financing
from services import charts_gerencia as charts
from integrations import shared_data
from ai import usage
from data import store, tables
from integrations import apps
from shared import sensor_lists
import settings

# ---------------------------------------------------------------- sensores no HA

ALL_SENSORS = ("sensor.gerencia_patrimonio", "sensor.gerencia_meu", "sensor.gerencia_terceiros",
            "sensor.gerencia_rendimento_mensal", "sensor.gerencia_saldo_caixa", "sensor.gerencia_entradas_mes",
            "sensor.gerencia_saidas_mes", "sensor.gerencia_ia_hoje", "sensor.gerencia_bens",
            "sensor.gerencia_proxima_conta", "binary_sensor.gerencia_conta_vencida",
            "sensor.gerencia_saldo_previsto_mes", "sensor.gerencia_renda_comprometida")
# O último estado visto (desligar apaga os sensores uma vez; o dos bens, quando eles se desligam), os sensores das faturas já criados (um por cartão) e a vez da última
# publicação: cada salvar publica numa thread, e uma de dados mais velhos que chega depois não publica por cima. pub: os mandados na última
# publicação; visto: a última conferida de que estão lá
_sensors = {"ligado": None, "bens": None, "faturas": set(), "vez": 0, "publicada": 0, "pub": set(), "visto": 0.0}
CHECK_SENSORS = 300  # a cada 5 minutos, um GET do primeiro mandado: o Home Assistant que reiniciou esquece todos
_sensors_lock = threading.Lock()


def enabled_sensors(d):
    return (d or {}).get("ajustes", {}).get("sensores") is True


def _delete_sensor(ent):
    req = urllib.request.Request(f"{settings.HA_API}/states/{ent}", method="DELETE",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:  # noqa: BLE001  (já não existia, ou o Home Assistant está fora: some no próximo reinício)
        pass


def remove_app_sensors(d=None):
    """Sensores no Home Assistant desligado: os sensores que o app criou somem do Home Assistant (as faturas: as
    criadas desde que o app abriu e as dos cartões de agora)."""
    statements = set(_sensors.get("faturas") or ())
    try:
        statements |= {e for e in shared_data.bill_sensors(d) if e.startswith("sensor.gerencia_fatura_")} if d else set()
    except Exception:  # noqa: BLE001
        pass
    _sensors["faturas"], _sensors["pub"] = set(), set()
    for ent in sorted(statements) + list(ALL_SENSORS):
        _delete_sensor(ent)


def publish_app_sensors(d):
    if not settings.TOKEN:
        return
    is_enabled = enabled_sensors(d)
    before, _sensors["ligado"] = _sensors["ligado"], is_enabled
    if not is_enabled:
        if before is not False:
            remove_app_sensors(d)
        return
    t = calc.totals_list(d)
    base = {"unit_of_measurement": "BRL", "device_class": "monetary", "state_class": "total"}
    sensor_list = {
        # o patrimônio é só o seu: o dinheiro de terceiros fica de fora (em de_terceiros e com_terceiros)
        "sensor.gerencia_patrimonio": (t["meu"], "GerencIA: patrimônio", "mdi:cash-multiple",
                                       {"seu": t["meu"], "de_terceiros": t["terceiros"], "com_terceiros": t["total"],
                                        "investimentos": t["quantidade"]}),
        "sensor.gerencia_meu": (t["meu"], "GerencIA: seu dinheiro", "mdi:account-cash", {}),
        "sensor.gerencia_terceiros": (t["terceiros"], "GerencIA: de terceiros", "mdi:account-group",
                                      {"por_pessoa": t["pessoas"]}),
        "sensor.gerencia_rendimento_mensal": (t["rende_mes"], "GerencIA: rende por mês", "mdi:chart-line", {}),
    }
    cx = calc.box(d)
    sensor_list.update({
        "sensor.gerencia_saldo_caixa": (cx["saldo"], "GerencIA: saldo em caixa", "mdi:wallet", {}),
        "sensor.gerencia_entradas_mes": (cx["entrou_mes"], "GerencIA: entrou no mês", "mdi:arrow-down-bold-circle",
                                         {"a_receber": cx["a_receber_mes"]}),
        "sensor.gerencia_saidas_mes": (cx["saiu_mes"], "GerencIA: saiu no mês", "mdi:arrow-up-bold-circle",
                                       {"a_pagar": cx["a_pagar_mes"], "atrasado": cx["atrasado"]}),
    })
    b = apps.assets_state(d)
    if b.get("ok"):
        sensor_list["sensor.gerencia_bens"] = (b["hoje"], "GerencIA: bens da casa", "mdi:sofa", {"registrado": b["registrado"], "perde_por_ano": b["perde_ano"], "itens": b["n"]})
        sensor_list["sensor.gerencia_patrimonio"][3]["com_bens"] = round(t["meu"] + b["hoje"], 2)
    if financing.is_enabled(d):
        sensor_list["sensor.gerencia_patrimonio"][3]["financiamentos"] = financing.missing_total(d)
    bodies = {ent: {"state": value, "attributes": {**base, "friendly_name": name, "icon": icon_name, **extra}}
              for ent, (value, name, icon_name, extra) in sensor_list.items()}
    # o que entrou e o que saiu zeram no começo do mês do caixa; o last_reset diz isso ao Home Assistant, e o gráfico de estatística não
    # mostra o dia da virada negativo
    resets = datetime.fromisoformat(cx["inicio"]).astimezone().isoformat()
    for ent in ("sensor.gerencia_entradas_mes", "sensor.gerencia_saidas_mes"):
        bodies[ent]["attributes"]["last_reset"] = resets
    bodies.update(month_sensors(d))
    # A próxima conta, a conta vencida e a fatura de cada cartão (sem state_class: não é um total que só cresce)
    accounts = shared_data.bill_sensors(d)
    bodies.update({ent: {"state": value, "attributes": attrs} for ent, (value, attrs) in accounts.items()})
    for ent, key in (("sensor.gerencia_proxima_conta", "proximas"), ("binary_sensor.gerencia_conta_vencida", "contas")):  # inteiras, até onde o Home Assistant guarda
        bodies[ent]["attributes"] = sensor_lists.fit(bodies[ent]["attributes"], key, tables.TABLES.data(sensor_lists.TABLE))
    statements = {e for e in accounts if e.startswith("sensor.gerencia_fatura_")}
    for ent in sorted(_sensors["faturas"] - statements):  # um cartão que saiu (ou mudou de nome): o sensor dele some
        _delete_sensor(ent)
    if b.get("desligado") and _sensors["bens"] is not False:  # sem os Bens no InventarIA, o deles não fica com o valor velho; sem resposta, fica com o último
        _delete_sensor("sensor.gerencia_bens")
    _sensors["bens"] = not b.get("desligado")
    _sensors["faturas"] = statements
    for ent, body in bodies.items():
        req = urllib.request.Request(
            f"{settings.HA_API}/states/{ent}", data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensor", ent, "não publicado:", e)
            return
    _sensors["pub"] = set(bodies)
    if before is not True:
        usage.publish_usage_of_sensor()


def month_sensors(d, today=None):
    """sensor.gerencia_saldo_previsto_mes: quanto sobra ou falta no fim do mês do caixa (o calc.fim_do_mes), em BRL sem state_class, porque
    não é um total; com negativo_em (o primeiro dia de caixa negativo, ou vazio), mes, entra, sai e dia_a_dia.
    sensor.gerencia_renda_comprometida: a parte da renda do mês que vai em fixos, parcelas e assinaturas, em %, com detalhe e sinal; sem
    renda, unknown."""
    today = today or date.today()
    f = calc.month_end(d, today)
    neg = charts.month_cash(d, today)["negativo_em"]
    res = f["resultado"]
    r = charts.data(d, today)["renda"]
    return {
        "sensor.gerencia_saldo_previsto_mes": {"state": res, "attributes": {
            "friendly_name": "GerencIA: fim do mês", "icon": "mdi:cash-minus" if res < 0 or neg else "mdi:cash-plus",
            "unit_of_measurement": "BRL", "device_class": "monetary",
            "negativo_em": neg, "mes": f["mes"], "entra": f["entra"], "sai": f["sai"], "dia_a_dia": f["dia_a_dia"]}},
        "sensor.gerencia_renda_comprometida": {"state": r["pct"] if r["pct"] is not None else "unknown", "attributes": {
            "friendly_name": "GerencIA: renda comprometida", "icon": "mdi:chart-donut",
            "unit_of_measurement": "%", "state_class": "measurement",
            "detalhe": charts.income_text(r) or None, "sinal": r["sinal"]}},
    }


def sent_sensors():
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética (o da IA, com ela ligada)."""
    return sorted(set(_sensors["pub"]) | ({usage.SENSOR_OF_USAGE} if usage._sensor_of_usage.get("apagado") is False and _sensors["pub"] else set()))


def gone_from_home_assistant(ent):
    """O Home Assistant respondeu 404 ao GET do sensor (fora do ar ou outro erro: não dá para saber; a volta seguinte vê)."""
    req = urllib.request.Request(f"{settings.HA_API}/states/{ent}", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except urllib.error.HTTPError as e:
        e.close()
        return e.code == 404
    except Exception:  # noqa: BLE001
        return False
    return False


def sensors_iteration(now=None):
    """o Home Assistant que reinicia esquece os
     sensores mandados pela API, e a rotina só manda de novo em até 15 minutos. A cada CHECK_SENSORS, o primeiro dos
     mandados sumido (404) manda todos de novo na hora. Devolve se mandou."""
    now = time.time() if now is None else now
    if not settings.TOKEN or now - _sensors["visto"] < CHECK_SENSORS:
        return False
    _sensors["visto"] = now
    pub = sent_sensors()
    if not pub or not gone_from_home_assistant(pub[0]):
        return False
    d = store.load()
    if not enabled_sensors(d):
        return False
    publish_sensors_async(d)
    usage.publish_usage_of_sensor()
    return True


def sensors_loop():
    """Uma volta por minuto: o sensors_iteration (a conferida mesmo é a cada 5 minutos)."""
    while True:
        time.sleep(60)
        try:
            sensors_iteration()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensores:", e)


def _publish_in_turn(d, occasion):
    if store._BAD_FILE["erro"]:
        return  # os dados não abriram: os sensores ficam com os últimos valores, e não zerados
    with _sensors_lock:  # uma publicação de cada vez: o _sensors (as faturas, o ligado) não se atropela
        if occasion < _sensors["publicada"]:
            return  # uma gravação mais nova já publicou
        _sensors["publicada"] = occasion
        publish_app_sensors(d)


def publish_sensors_async(d):
    with _sensors_lock:
        _sensors["vez"] += 1
        occasion = _sensors["vez"]
    threading.Thread(target=_publish_in_turn, args=(json.loads(json.dumps(d)), occasion), daemon=True).start()
