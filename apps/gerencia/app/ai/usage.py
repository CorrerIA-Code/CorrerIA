"""O Uso da IA: quantos pedidos, tokens e custo."""
import threading

from data import store
from integrations import home_assistant, sensors
import settings
from shared.late_call import depois
from shared import usage_days

# -- uso da IA: o Home Assistant não devolve tokens nem custo, então o app conta as chamadas (como no InventarIA)
USO_SENSOR = "sensor.gerencia_ia_hoje"
_uso_sensor = {"dia": None, "visto": 0.0}


def ia_ligada(d=None):
    return (d or store.ler())["ajustes"].get("ia", True) is not False


def uso_dia(ts=None):
    return usage_days.dia_de(ts)


def _guardado():
    try:
        return store.BANCO.ler("uso_ia")
    except (OSError, ValueError):
        return {}


USO = usage_days.UsoPorDia("GerencIA", USO_SENSOR, _guardado, lambda u: store.BANCO.gravar("uso_ia", u), depois(settings, "agora_iso"), usage_days.INGLES, depois(__name__, "uso_dia"))


def registrar_uso(tipo, entidade, chars_in, chars_out, imagens, segundos, resultado, erro="", uso=None):
    USO.registrar(tipo, entidade, chars_in, chars_out, imagens, segundos, resultado, erro, uso)
    threading.Thread(target=publicar_uso_sensor, daemon=True).start()


def resumo_uso():
    return USO.resumo()


def publicar_uso_sensor():
    """Sensor no Home Assistant com as chamadas de IA de hoje, para painel e automação."""
    if not settings.TOKEN or settings.IA_MOCK:
        return
    try:
        d = store.ler()
        if not sensors.sensores_ligados(d):
            return
        if not ia_ligada(d):  # A IA desligada tira o sensor do Home Assistant (uma vez, até ligar de novo)
            if _uso_sensor.get("apagado") is not True:
                sensors._apagar_sensor(USO_SENSOR)
                _uso_sensor["apagado"] = True
            return
        _uso_sensor["apagado"] = False
        home_assistant.ha_request("POST", "/states/" + USO_SENSOR, USO.estado(), timeout=10)
        _uso_sensor["dia"] = uso_dia()
    except Exception as e:  # noqa: BLE001
        if _uso_sensor["dia"] != uso_dia():
            settings.log("Sensor de uso da IA:", e)
        _uso_sensor["dia"] = uso_dia()
