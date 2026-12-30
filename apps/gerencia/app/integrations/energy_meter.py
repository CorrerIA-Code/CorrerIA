"""A conta de luz pelo consumo: o consumo do mês de um medidor do Home Assistant vira o valor de um fixo, com o que já foi gasto até hoje e
a projeção do mês inteiro. A conta: kWh × preço do kWh × (1 + percentual a mais). O preço é o da conta de luz (o total dividido pelos
kWh); o percentual cobre o que o medidor não vê (a iluminação pública, outras cobranças). Quem fala com o Home Assistant e grava é o
energy.py."""
import calendar
from datetime import datetime

UNITS = {"kwh": 1.0, "wh": 0.001, "mwh": 1000.0}


def meter_ids(states):
    """Os ids dos medidores de energia que somam o consumo."""
    out = []
    for s in states if isinstance(states, list) else []:
        a = s.get("attributes") if isinstance(s, dict) and isinstance(s.get("attributes"), dict) else {}
        eid = str(s.get("entity_id") or "") if isinstance(s, dict) else ""
        if (eid.startswith("sensor.") and a.get("device_class") == "energy" and a.get("state_class") in ("total_increasing", "total")
                and str(a.get("unit_of_measurement") or "").lower() in UNITS):
            out.append(eid)
    return out


def label(name, device="", area=""):
    """O nome do medidor com o aparelho e o cômodo (a área do Home Assistant), sem repetir o que o nome já diz:
    «Consumo total · Geladeira · Cozinha»."""
    parts = [name]
    for p in (device, area):
        p = " ".join(str(p or "").split())
        if p and all(p.lower() not in x.lower() for x in parts):
            parts.append(p)
    return " · ".join(parts)[:100]


def meters(states, where=None):
    """Os medidores de energia que somam o consumo: [{id, nome}], pelo nome. `onde` ({id: [aparelho, área]}) põe o aparelho e o cômodo no nome
    (vários «Consumo total» iguais não se distinguiam); o que ainda ficar igual leva o id."""
    where = where if isinstance(where, dict) else {}
    names = {}
    for s in states if isinstance(states, list) else []:
        if isinstance(s, dict) and isinstance(s.get("attributes"), dict):
            names[str(s.get("entity_id") or "")] = s["attributes"].get("friendly_name")
    out = []
    for eid in meter_ids(states):
        v = where.get(eid)
        ap, air = ((v if isinstance(v, list) else []) + ["", ""])[:2]
        out.append({"id": eid, "nome": label(str(names.get(eid) or eid)[:80], ap, air)})
    times = {}
    for x in out:
        times[x["nome"].lower()] = times.get(x["nome"].lower(), 0) + 1
    for x in out:
        if times[x["nome"].lower()] > 1:
            x["nome"] = f'{x["nome"]} ({x["id"].split(".", 1)[1]})'
    return sorted(out, key=lambda x: x["nome"].lower())[:60]


def request(sensor, now):
    """O comando das estatísticas do Home Assistant: quanto o medidor andou em cada dia, do dia 1 até agora, em kWh."""
    ini = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return {"type": "recorder/statistics_during_period", "start_time": ini.isoformat(), "end_time": now.isoformat(),
            "statistic_ids": [sensor], "period": "day", "types": ["change"], "units": {"energy": "kWh"}}


def kwh_from_response(r, sensor):
    """A soma do que o medidor andou (kWh), ou None sem nenhum dia."""
    rows = r.get(sensor) if isinstance(r, dict) else None
    ns = [x.get("change") for x in rows if isinstance(x, dict)] if isinstance(rows, list) else []
    ns = [float(n) for n in ns if isinstance(n, (int, float)) and not isinstance(n, bool) and n > 0]
    return round(sum(ns), 3) if ns else None


def number(v, minimum, maximum):
    """Um número escrito como a pessoa escreve («0,95», «20%», «R$ 1,20»); None fora da faixa."""
    if isinstance(v, bool) or v is None:
        return None
    try:
        n = float("".join(c for c in str(v) if c.isdigit() or c in ",.-").replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):  # uma lista ou um objeto no lugar do número
        return None
    return n if minimum <= n <= maximum else None


def account(kwh, price, extra, now):
    """{kwh, atual, projetado, dia, dias}: o que já deu até agora e a projeção do mês (o mesmo ritmo até o último dia)."""
    days = calendar.monthrange(now.year, now.month)[1]
    passed = max(1.0, (now.day - 1) + (now.hour * 60 + now.minute) / 1440)
    current = kwh * price * (1 + extra / 100)
    return {"kwh": round(kwh, 1), "atual": round(current, 2), "projetado": round(current * days / passed, 2), "dia": now.day, "dias": days,
            "kwh_projetado": round(kwh * days / passed, 1)}


def obs(c):
    """A linha que fica na observação do lançamento do mês."""
    f = lambda v: f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
    k = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    return f"Energia: {k(c['kwh'])} kWh até o dia {c['dia']} (R$ {f(c['atual'])}) · projeção do mês: {k(c['kwh_projetado'])} kWh (R$ {f(c['projetado'])})"


def local_now():
    return datetime.now().astimezone()
