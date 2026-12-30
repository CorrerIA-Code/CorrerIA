"""A energia, a água, o gás, a luz do sol e o último backup, pelo Home Assistant."""

import json
import time
from datetime import datetime
from integrations import backup_ha
from shared import ws_ha
from ai import app_tools
from integrations import home_assistant
from services import config
import settings
from board import house
from board import states
from board import feeds


# Os aparelhos da Energia do Home Assistant são o automático das listas prontas da energia. A Energia só vem pelo WebSocket (energy/get_prefs);
# guardada 5 minutos.
ENERGY_AP = '{%- for e in ids -%}{%- set d = device_id(e) -%}{%- if d -%}{%- for x in device_entities(d) -%}' \
    "{%- if x.startswith('sensor.') and state_attr(x, 'unit_of_measurement') in ['W', 'kW'] -%}{{ e }}|{{ x }}\n{% endif -%}" \
    "{%- endfor -%}{%- endif -%}{%- endfor -%}"
ENERGY_BOARD_SAMPLE = {"device_consumption": [{"stat_consumption": "sensor.chuveiro_energia", "stat_rate": "sensor.chuveiro_potencia", "name": "Chuveiro"},
                                                 {"stat_consumption": "sensor.geladeira_energia", "stat_rate": "sensor.geladeira_potencia"},
                                                 {"stat_consumption": "sensor.tv_energia", "stat_rate": "sensor.tv_potencia"}]}
_energy_cache = {"t": 0.0, "v": None}


def energy_prefs():
    """A Energia do Home Assistant (energy/get_prefs) e {sensor de energia: sensor de potência do mesmo aparelho} dos que
    não guardam a potência; sem o Home Assistant ou sem resposta, ({}, {})."""
    if not settings.TOKEN:
        return (ENERGY_BOARD_SAMPLE, {}) if settings.DEV else ({}, {})
    now = time.time()
    if _energy_cache["v"] is not None and now - _energy_cache["t"] < 300:
        return _energy_cache["v"]
    try:
        prefs = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "energy/get_prefs"}) or {}
    except Exception as e:  # noqa: BLE001 (sem a Energia configurada, o Home Assistant responde erro)
        settings.log(f"Quadro: a Energia do Home Assistant não veio ({e})")
        prefs = {}
    devs = [d for d in (prefs.get("device_consumption") if isinstance(prefs, dict) else None) or [] if isinstance(d, dict)]
    missing = [d.get("stat_consumption") for d in devs if not d.get("stat_rate") and isinstance(d.get("stat_consumption"), str)]
    do_ap = {}
    if missing:
        try:
            for l in home_assistant.ha_text("/template", {"template": "{% set ids = " + json.dumps(missing) + " %}" + ENERGY_AP}).splitlines():
                cons, _, pot = l.strip().partition("|")
                if cons and pot:
                    do_ap.setdefault(cons, pot)
        except Exception as e:  # noqa: BLE001
            settings.log(f"Quadro: a potência dos aparelhos da Energia não veio ({e})")
    _energy_cache.update(t=now, v=(prefs if isinstance(prefs, dict) else {}, do_ap))
    return _energy_cache["v"]


# O quadro Energia de hoje (o histórico do dia dos medidores), guardado 10 minutos como as ferramentas dos apps
_energy_today_cache = {"t": 0.0, "v": None}
ENERGY_BOARD_TODAY_SAMPLE = [{"nome": "Casa toda", "hoje": 8.4, "antes": 11.2, "un": "kWh"}, {"nome": "Chuveiro", "hoje": 3.1, "antes": 4.0, "un": "kWh"}]
BOARD_WATER_TODAY_SAMPLE = [{"nome": "Hidrômetro", "hoje": 312.0, "antes": 405.0, "un": "L"}]
GAS_BOARD_TODAY_SAMPLE = [{"nome": "Medidor de gás", "hoje": 0.42, "antes": 0.55, "un": "m³"}]
_consumption_caches = {"energy": _energy_today_cache, "water": {"t": 0.0, "v": None}, "gas": {"t": 0.0, "v": None}}


def energy_board_today(dc="energy"):
    """Dc water, a Água de hoje (o mesmo, para os medidores de água)."""
    if not settings.TOKEN and settings.DEV:
        return {"energy": ENERGY_BOARD_TODAY_SAMPLE, "water": BOARD_WATER_TODAY_SAMPLE, "gas": GAS_BOARD_TODAY_SAMPLE}[dc]
    c = _consumption_caches[dc]
    if c["v"] is None or time.time() - c["t"] >= feeds.EXTRAS_BOARD_SEC:
        try:
            c["v"] = app_tools.HOME.energy_day(dc=dc)
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar: vale o de antes)
            settings.log(f"Quadro: a energia de hoje não veio ({e})")
            c["v"] = c["v"] or []
        c["t"] = time.time()
    return c["v"]


# A Energia do mês, pelas estatísticas do Home Assistant (o recorder/statistics_during_period, o change do mês de cada medidor), guardada 10 minutos;
# os reais pelo preço do kWh do GerencIA
_energy_month_cache = {"t": 0.0, "v": None}
ENERGY_BOARD_MONTH_SAMPLE = [{"nome": "Casa toda", "mes": 212.4, "un": "kWh", "reais": 201.78}, {"nome": "Chuveiro", "mes": 61.0, "un": "kWh", "reais": 57.95}]


def energy_board_month(est):
    if not settings.TOKEN and settings.DEV:
        return ENERGY_BOARD_MONTH_SAMPLE
    c = _energy_month_cache
    if c["v"] is not None and time.time() - c["t"] < feeds.EXTRAS_BOARD_SEC:
        return c["v"]
    med = [s for s in est or [] if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("sensor.")
           and (s.get("attributes") or {}).get("device_class") == "energy" and (s.get("attributes") or {}).get("state_class") in ("total_increasing", "total")][:20]
    out = []
    if med:
        now = datetime.now().astimezone()
        ini = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        try:
            r = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "recorder/statistics_during_period", "start_time": ini.isoformat(), "period": "month",
                                            "statistic_ids": [s["entity_id"] for s in med], "types": ["change"], "units": {"energy": "kWh"}}) or {}
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar: vale o de antes)
            settings.log(f"Quadro: a energia do mês não veio ({e})")
            return c["v"] or []
        price = config.kwh_from_gerencia()
        for s in med:
            month = sum(x.get("change") or 0 for x in r.get(s["entity_id"]) or [] if isinstance(x, dict))
            if month > 0:
                out.append({"nome": str((s.get("attributes") or {}).get("friendly_name") or s["entity_id"]), "mes": round(month, 2), "un": "kWh",
                            **({"reais": round(month * price, 2)} if price else {})})
        out.sort(key=lambda d: -d["mes"])
    c.update(t=time.time(), v=out)
    return out


# Onde está o último backup do Home Assistant, para o Casa em dia e o casa_manutencao. Ele pergunta a cada lugar de fora (o Google Drive…) na hora, e
# pode levar uns segundos: o quadro não espera, e o lugar entra na volta seguinte
BACKUP_WS_SEC = 30
BACKUP = backup_ha.Backup(lambda cmd: ws_ha.ask(settings.HA_WS, settings.TOKEN, cmd, timeout=BACKUP_WS_SEC), settings.log)
BACKUP_BOARD_SAMPLE = {"casa": True, "fora": ["google_drive.exemplo"], "falhou": [], "duvida": False, "tentou": None}


def backup_board():
    if not settings.TOKEN:
        return dict(BACKUP_BOARD_SAMPLE, quando=datetime.now().astimezone()) if settings.DEV else None
    return BACKUP.view(states.board_states()[0])


# A Energia solar de hoje (as fontes da Energia do Home Assistant: a geração solar e a rede; o change de hoje de cada medidor pelo
# recorder/statistics_during_period), guardada 10 minutos; sem painel solar na Energia, nada
_solar_cache = {"t": 0.0, "v": None}
SOLAR_BOARD_SAMPLE = {"gerado": 18.4, "para_rede": 6.1, "da_rede": 4.3, "un": "kWh"}


def solar_board():
    if not settings.TOKEN and settings.DEV:
        return SOLAR_BOARD_SAMPLE
    c = _solar_cache
    if c["v"] is not None and time.time() - c["t"] < feeds.EXTRAS_BOARD_SEC:
        return c["v"] or None
    sunshine, src, to = house.solar_sources(energy_prefs()[0])
    if not sunshine:
        c.update(t=time.time(), v={})
        return None
    ini = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        r = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "recorder/statistics_during_period", "start_time": ini.isoformat(), "period": "day",
                                        "statistic_ids": sunshine + src + to, "types": ["change"], "units": {"energy": "kWh"}}) or {}
    except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar: vale o de antes)
        settings.log(f"Quadro: a energia solar não veio ({e})")
        return c["v"] or None

    def total(ids):
        return round(sum(x.get("change") or 0 for i in ids for x in r.get(i) or [] if isinstance(x, dict)), 2)
    v = {"gerado": total(sunshine), "un": "kWh", **({"para_rede": total(to)} if to else {}), **({"da_rede": total(src)} if src else {})}
    c.update(t=time.time(), v=v)
    return v
