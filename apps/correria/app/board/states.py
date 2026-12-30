"""Os sensores da casa para o quadro: os estados, os expostos ao Assist e a previsão do tempo."""

import time
from datetime import datetime
from datetime import timedelta
from integrations import house_assist
from shared import ws_ha
from services import last_one_out
from ai import app_tools
from integrations import home_assistant
import settings
from board import house
from board import energy


# -- o Quadro da Tela cheia. Os estados do Home Assistant ficam guardados 10 s e as áreas, 5 minutos (o painel pede a cada 20 s). No
# computador, sem o Home Assistant, sensores de exemplo (inventados).
BOARD_SAMPLE = [
    {"entity_id": "sensor.geladeira_potencia", "state": "92", "attributes": {"friendly_name": "Geladeira", "device_class": "power", "unit_of_measurement": "W"}},
    {"entity_id": "sensor.chuveiro_potencia", "state": "1.2", "attributes": {"friendly_name": "Chuveiro", "device_class": "power", "unit_of_measurement": "kW"}},
    {"entity_id": "sensor.tv_potencia", "state": "58", "attributes": {"friendly_name": "TV da sala", "device_class": "power", "unit_of_measurement": "W"}},
    # o medidor da casa toda (fora dos aparelhos da Energia): o automático não soma ele com os aparelhos
    {"entity_id": "sensor.casa_toda_potencia", "state": "1.6", "attributes": {"friendly_name": "Casa toda Potência", "device_class": "power", "unit_of_measurement": "kW"}},
    {"entity_id": "sensor.roteador_clientes", "state": "12", "attributes": {"friendly_name": "Roteador Total de clientes"}},
    {"entity_id": "sensor.roteador_cpu", "state": "20.0", "attributes": {"friendly_name": "Roteador Uso do CPU", "unit_of_measurement": "%"}},
    {"entity_id": "sensor.sala_temperatura", "state": "23.4", "attributes": {"friendly_name": "Temperatura da sala", "device_class": "temperature", "unit_of_measurement": "°C"}},
    {"entity_id": "binary_sensor.porta_da_frente", "state": "off", "attributes": {"friendly_name": "Porta da frente", "device_class": "door"}},
    {"entity_id": "weather.casa", "state": "partlycloudy", "attributes": {"friendly_name": "Casa", "temperature": 23.4, "temperature_unit": "°C", "humidity": 61}},
]
AREAS_BOARD_SAMPLE = {"sensor.geladeira_potencia": "Cozinha", "sensor.chuveiro_potencia": "Banheiro", "sensor.tv_potencia": "Sala", "sensor.sala_temperatura": "Sala"}
_board_cache = {"t": 0.0, "estados": None, "ta": 0.0, "areas": None}


def board_states():
    """(os estados, {id: área}) para o Quadro; sem resposta do Home Assistant, ([], {})."""
    if not settings.TOKEN:
        return (BOARD_SAMPLE, AREAS_BOARD_SAMPLE) if settings.DEV else ([], {})
    now = time.time()
    with settings.LOCK:
        stale = _board_cache["estados"] is None or now - _board_cache["t"] > 10
        no_areas = _board_cache["areas"] is None or now - _board_cache["ta"] > 300
    if stale:
        try:
            est = [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)]
        except Exception as e:  # noqa: BLE001
            settings.log(f"Quadro: o Home Assistant não respondeu ({e})")
            est = None
        if est is not None:
            _board_cache.update(t=now, estados=est)
    if no_areas:
        _board_cache.update(ta=now, areas=app_tools.HOME.areas() or _board_cache["areas"] or {})
    return _board_cache["estados"] or [], _board_cache["areas"] or {}


# O que está exposto ao Assist (Configurações › Assistentes de voz › Expor), pelo WebSocket: homeassistant/expose_entity/list →
# {exposed_entities: {id: {conversation: true|false, …}}}; guardado 60 s. É o que a IA pode ler da casa (casa.Casa e o texto do Quadro). Sem
# a resposta do Home Assistant, erro: a leitura não sai.
_exposed_cache = {"t": 0.0, "v": None}
EXPOSED_SEC = 60


def exposed_assist():
    """Os ids expostos ao Assist; None fora do Home Assistant (no computador, sem filtro)."""
    if not settings.TOKEN:
        return None
    now = time.time()
    with settings.LOCK:
        if _exposed_cache["v"] is not None and now - _exposed_cache["t"] < EXPOSED_SEC:
            return _exposed_cache["v"]
    r = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "homeassistant/expose_entity/list"}) or {}
    item_list = r.get("exposed_entities") if isinstance(r, dict) else None
    if not isinstance(item_list, dict):
        raise house_assist.HomeError("O Home Assistant não disse o que está exposto ao Assist.")
    v = frozenset(e for e, a in item_list.items() if isinstance(a, dict) and a.get("conversation") is True)
    with settings.LOCK:
        _exposed_cache.update(t=now, v=v)
    return v


def energy_board(est):
    prefs, do_ap = energy.energy_prefs()
    return house.devices(prefs, est, do_ap)


# A previsão do tempo da pronta Tempo (weather.get_forecasts, diária), guardada 15 minutos
def sample_weather_forecast():
    """No computador, a previsão de mentira a partir de hoje (cinco dias, para a previsão desenhada)."""
    today = datetime.now().date()
    days = (("rainy", 26, 18, 80), ("sunny", 29, 19, None), ("cloudy", 24, 17, 30), ("partlycloudy", 27, 18, 10), ("pouring", 22, 16, 90))
    return [{"datetime": f"{today + timedelta(days=i)}T12:00:00+00:00", "condition": c, "temperature": mx, "templow": mn,
             **({"precipitation_probability": ch} if ch is not None else {})} for i, (c, mx, mn, ch) in enumerate(days)]


_weather_cache = {"t": 0.0, "id": None, "v": []}


def weather_forecast(est):
    w = house.time_of(est)
    if not w:
        return []
    if not settings.TOKEN:
        return sample_weather_forecast() if settings.DEV else []
    now = time.time()
    if _weather_cache["id"] == w["entity_id"] and now - _weather_cache["t"] < 900:
        return _weather_cache["v"]
    try:
        r = home_assistant.ha_post("/services/weather/get_forecasts?return_response", {"entity_id": w["entity_id"], "type": "daily"}, timeout=10)
        prev = (((r or {}).get("service_response") or {}).get(w["entity_id"]) or {}).get("forecast")
        prev = [d for d in prev if isinstance(d, dict)] if isinstance(prev, list) else []
    except Exception as e:  # noqa: BLE001 (a integração do tempo sem a previsão diária)
        settings.log(f"Quadro: a previsão do tempo não veio ({e})")
        prev = _weather_cache["v"] if _weather_cache["id"] == w["entity_id"] else []
    _weather_cache.update(t=now, id=w["entity_id"], v=prev)
    return prev


def rain_forecast(est):
    """(as próximas horas, os dias) da previsão; por hora quando a integração do tempo tem, senão por dia."""
    w = house.time_of(est)
    if w and int((w.get("attributes") or {}).get("supported_features") or 0) & 2:  # WeatherEntityFeature.FORECAST_HOURLY
        try:
            r = home_assistant.ha_post("/services/weather/get_forecasts?return_response", {"entity_id": w["entity_id"], "type": "hourly"}, timeout=10)
            hour_list = r["service_response"][w["entity_id"]]["forecast"]
            if hour_list:
                return hour_list, []
        except Exception as e:  # noqa: BLE001 (sem ela, vale a do dia)
            settings.log(f"{last_one_out.CHANNEL}: a previsão por hora não veio ({e!r})")
    return [], weather_forecast(est)
