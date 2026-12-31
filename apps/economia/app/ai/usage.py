"""O Uso da IA: quantos pedidos, tokens e custo, e o sensor dele."""
import threading

from data import config, files as data_files
from helpers import dates
from integrations import home_assistant, sensors
from services import options
import settings
from shared.late_call import after
from shared import usage_days

# ---------- uso da IA: o HA não devolve tokens nem custo, então o add-on conta as chamadas ----------
_local_usage = threading.local()  # quantas chamadas a busca desta thread fez
SENSOR_USAGE = "sensor.economia_ia_hoje"


# O nome de cada pedido à IA: o task_name que vai para o Home Assistant e para o CorrerIA (o Uso da IA de lá agrupa por ele) e o nome do
# tipo no Uso da IA daqui (igual ao USAGE_TYPE da tela). Um nome por tipo, sem loja, clube nem categoria dentro. Até 40 letras: o CorrerIA
# corta o resto. O sentido (os vetores) não vai como task_name: o nome é o que o CorrerIA dá a esse uso.
AI_TASKS = {
    "busca": "Pesquisar preços da lista na internet",
    "itens": "Pesquisar de novo os itens sem preço",
    "encarte": "Ler os encartes das lojas",
    "fotos": "Ler a lista de uma foto ou mensagem",
    "fala": "Ler a lista de compras falada",
    "voz": "Passar a fala para texto",  # O Falar pelo Gemini do CorrerIA
    "cupons": "Ler os cupons de desconto de um print",
    "nota": "Ler a nota ou o cupom fiscal da compra",
    "conversa": "Conversa por chat",  # a tela Conversa
    "avaliar": "Avaliar um produto pelas avaliações",
    "preco_bom": "Conferir se o preço está bom",
    "sentido": "Reconhecer o mesmo produto nas lojas e ofertas",
    "clube": "Achar os benefícios do clube de uma loja",
    "sites": "Achar o site de cada loja",
    "teste": "Testar a IA",
}


def task_ai(kind):
    """O task_name de um tipo de pedido à IA: «EconomIA: » e o nome claro (AI_TASKS)."""
    return "EconomIA: " + AI_TASKS[kind]


def usage_kind(name):
    """O tipo de um pedido pelo task_name (o de task_ai); outro nome conta como busca."""
    n = str(name or "").replace("EconomIA: ", "")
    return next((k for k, v in AI_TASKS.items() if v == n), "busca")


USAGE = usage_days.UsageByDay("EconomIA", SENSOR_USAGE, lambda: data_files.read_json(settings.USAGE_FILE, {}), lambda u: data_files.write_json(settings.USAGE_FILE, u),
                         after(dates, "now"), today=after(dates, "today_br"), by_ai=False)
USAGE.options = lambda: config.load_config().get("opcoes")


def records_usage(name, entity, input_data, exit_, image_list, seconds, result, expense=None):
    USAGE.record(usage_kind(name), entity, input_data, exit_, image_list, seconds, result, expense=expense)
    if hasattr(_local_usage, "calls"):
        _local_usage.calls += 1
    threading.Thread(target=publishes_usage_sensor, daemon=True).start()


def usage_summary():
    return USAGE.summary()


_sensor_day = {"dia": None, "ligado": None, "uso": False}  # uso: o sensor da IA foi ao Home Assistant


def remove_usage_of_sensor():
    """Sensores no Home Assistant desligado: os sensores que o app criou somem do Home Assistant."""
    with sensors._sensors_lock:  # um publishes_list_sensors no meio do caminho não os cria de novo depois
        sensors._sensor_list.update(sig=None, em=0.0, pub=set())
        _sensor_day["uso"] = False
        for ent in (SENSOR_USAGE, *sensors.SENSOR_LIST):
            try:
                home_assistant.ha_api("DELETE", "/states/" + ent)
            except Exception:  # noqa: BLE001  (já não existia, ou o HA está fora: some no próximo reinício)
                pass


def publishes_usage_sensor():
    """Sensor no HA com as chamadas de hoje, para gráfico e automação (só com a opção ligada). Com o Usar IA desligado, só ele sai; os da lista
    ficam."""
    cfg = config.load_config()
    if config.DID_NOT_OPEN:  # Sem saber se estão ligados, os sensores ficam como estão
        return
    is_enabled, before = options.enabled_sensors(cfg), _sensor_day["ligado"]
    with_ai = is_enabled and options.is_ai_enabled(cfg)
    _sensor_day["ligado"] = is_enabled
    if not is_enabled:
        if before is not False:
            remove_usage_of_sensor()
        _sensor_day["dia"] = dates.today_br()
        return
    if not with_ai:
        _sensor_day["uso"] = False
        try:
            home_assistant.ha_api("DELETE", "/states/" + SENSOR_USAGE)
        except Exception:  # noqa: BLE001  (já não existia)
            pass
        _sensor_day["dia"] = dates.today_br()
        sensors.publishes_list_sensors()
        return
    try:
        home_assistant.ha_api("POST", "/states/" + SENSOR_USAGE, USAGE.state())
        _sensor_day.update(dia=dates.today_br(), uso=True)
    except Exception as e:  # noqa: BLE001
        if _sensor_day["dia"] != dates.today_br():
            settings.log(f"sensor de uso da IA: {e}")
        _sensor_day["dia"] = dates.today_br()
    sensors.publishes_list_sensors()
