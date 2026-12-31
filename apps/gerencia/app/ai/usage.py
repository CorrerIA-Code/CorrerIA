"""O Uso da IA: quantos pedidos, tokens e custo."""
import threading

from data import store
from integrations import home_assistant, sensors
import settings
from shared.late_call import after
from shared import usage_days

# -- uso da IA: o Home Assistant não devolve tokens nem custo, então o app conta as chamadas (como no InventarIA)
SENSOR_OF_USAGE = "sensor.gerencia_ia_hoje"
_sensor_of_usage = {"dia": None, "visto": 0.0}


def is_ai_enabled(d=None):
    return (d or store.load())["ajustes"].get("ia", True) is not False


def day_usage(ts=None):
    return usage_days.day_of(ts)


def _stored():
    try:
        return store.DATABASE.read("uso_ia")
    except (OSError, ValueError):
        return {}


USAGE = usage_days.UsageByDay("GerencIA", SENSOR_OF_USAGE, _stored, lambda u: store.DATABASE.write("uso_ia", u), after(settings, "now_iso"), usage_days.ENGLISH, after(__name__, "day_usage"))
USAGE.options = lambda: store.load()["ajustes"]


def record_usage(kind, entity, chars_in, chars_out, image_list, seconds, result, error="", usage=None):
    USAGE.record(kind, entity, chars_in, chars_out, image_list, seconds, result, error, usage)
    threading.Thread(target=publish_usage_of_sensor, daemon=True).start()


def usage_summary():
    return USAGE.summary()


def publish_usage_of_sensor():
    """Sensor no Home Assistant com as chamadas de IA de hoje, para painel e automação."""
    if not settings.TOKEN or settings.IA_MOCK:
        return
    try:
        d = store.load()
        if not sensors.enabled_sensors(d):
            return
        if not is_ai_enabled(d):  # A IA desligada tira o sensor do Home Assistant (uma vez, até ligar de novo)
            if _sensor_of_usage.get("apagado") is not True:
                sensors._delete_sensor(SENSOR_OF_USAGE)
                _sensor_of_usage["apagado"] = True
            return
        _sensor_of_usage["apagado"] = False
        home_assistant.ha_request("POST", "/states/" + SENSOR_OF_USAGE, USAGE.state(), timeout=10)
        _sensor_of_usage["dia"] = day_usage()
    except Exception as e:  # noqa: BLE001
        if _sensor_of_usage["dia"] != day_usage():
            settings.log("Sensor de uso da IA:", e)
        _sensor_of_usage["dia"] = day_usage()
