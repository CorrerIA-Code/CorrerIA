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
QUADRO_EXEMPLO = [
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
QUADRO_AREAS_EXEMPLO = {"sensor.geladeira_potencia": "Cozinha", "sensor.chuveiro_potencia": "Banheiro", "sensor.tv_potencia": "Sala", "sensor.sala_temperatura": "Sala"}
_quadro_cache = {"t": 0.0, "estados": None, "ta": 0.0, "areas": None}


def quadro_estados():
    """(os estados, {id: área}) para o Quadro; sem resposta do Home Assistant, ([], {})."""
    if not settings.TOKEN:
        return (QUADRO_EXEMPLO, QUADRO_AREAS_EXEMPLO) if settings.DEV else ([], {})
    agora = time.time()
    with settings.TRAVA:
        velho = _quadro_cache["estados"] is None or agora - _quadro_cache["t"] > 10
        sem_areas = _quadro_cache["areas"] is None or agora - _quadro_cache["ta"] > 300
    if velho:
        try:
            est = [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)]
        except Exception as e:  # noqa: BLE001
            settings.log(f"Quadro: o Home Assistant não respondeu ({e})")
            est = None
        if est is not None:
            _quadro_cache.update(t=agora, estados=est)
    if sem_areas:
        _quadro_cache.update(ta=agora, areas=app_tools.CASA.areas() or _quadro_cache["areas"] or {})
    return _quadro_cache["estados"] or [], _quadro_cache["areas"] or {}


# O que está exposto ao Assist (Configurações › Assistentes de voz › Expor), pelo WebSocket: homeassistant/expose_entity/list →
# {exposed_entities: {id: {conversation: true|false, …}}}; guardado 60 s. É o que a IA pode ler da casa (casa.Casa e o texto do Quadro). Sem
# a resposta do Home Assistant, erro: a leitura não sai.
_expostos_cache = {"t": 0.0, "v": None}
EXPOSTOS_SEG = 60


def assist_expostos():
    """Os ids expostos ao Assist; None fora do Home Assistant (no computador, sem filtro)."""
    if not settings.TOKEN:
        return None
    agora = time.time()
    with settings.TRAVA:
        if _expostos_cache["v"] is not None and agora - _expostos_cache["t"] < EXPOSTOS_SEG:
            return _expostos_cache["v"]
    r = ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "homeassistant/expose_entity/list"}) or {}
    lista = r.get("exposed_entities") if isinstance(r, dict) else None
    if not isinstance(lista, dict):
        raise house_assist.ErroCasa("O Home Assistant não disse o que está exposto ao Assist.")
    v = frozenset(e for e, a in lista.items() if isinstance(a, dict) and a.get("conversation") is True)
    with settings.TRAVA:
        _expostos_cache.update(t=agora, v=v)
    return v


def quadro_energia(est):
    prefs, do_ap = energy.energia_prefs()
    return house.aparelhos(prefs, est, do_ap)


# A previsão do tempo da pronta Tempo (weather.get_forecasts, diária), guardada 15 minutos
def tempo_previsao_exemplo():
    """No computador, a previsão de mentira a partir de hoje (cinco dias, para a previsão desenhada)."""
    hoje = datetime.now().date()
    dias = (("rainy", 26, 18, 80), ("sunny", 29, 19, None), ("cloudy", 24, 17, 30), ("partlycloudy", 27, 18, 10), ("pouring", 22, 16, 90))
    return [{"datetime": f"{hoje + timedelta(days=i)}T12:00:00+00:00", "condition": c, "temperature": mx, "templow": mn,
             **({"precipitation_probability": ch} if ch is not None else {})} for i, (c, mx, mn, ch) in enumerate(dias)]


_tempo_cache = {"t": 0.0, "id": None, "v": []}


def tempo_previsao(est):
    w = house.tempo_de(est)
    if not w:
        return []
    if not settings.TOKEN:
        return tempo_previsao_exemplo() if settings.DEV else []
    agora = time.time()
    if _tempo_cache["id"] == w["entity_id"] and agora - _tempo_cache["t"] < 900:
        return _tempo_cache["v"]
    try:
        r = home_assistant.ha_post("/services/weather/get_forecasts?return_response", {"entity_id": w["entity_id"], "type": "daily"}, timeout=10)
        prev = (((r or {}).get("service_response") or {}).get(w["entity_id"]) or {}).get("forecast")
        prev = [d for d in prev if isinstance(d, dict)] if isinstance(prev, list) else []
    except Exception as e:  # noqa: BLE001 (a integração do tempo sem a previsão diária)
        settings.log(f"Quadro: a previsão do tempo não veio ({e})")
        prev = _tempo_cache["v"] if _tempo_cache["id"] == w["entity_id"] else []
    _tempo_cache.update(t=agora, id=w["entity_id"], v=prev)
    return prev


def previsao_da_chuva(est):
    """(as próximas horas, os dias) da previsão; por hora quando a integração do tempo tem, senão por dia."""
    w = house.tempo_de(est)
    if w and int((w.get("attributes") or {}).get("supported_features") or 0) & 2:  # WeatherEntityFeature.FORECAST_HOURLY
        try:
            r = home_assistant.ha_post("/services/weather/get_forecasts?return_response", {"entity_id": w["entity_id"], "type": "hourly"}, timeout=10)
            horas = r["service_response"][w["entity_id"]]["forecast"]
            if horas:
                return horas, []
        except Exception as e:  # noqa: BLE001 (sem ela, vale a do dia)
            settings.log(f"{last_one_out.CANAL}: a previsão por hora não veio ({e!r})")
    return [], tempo_previsao(est)
