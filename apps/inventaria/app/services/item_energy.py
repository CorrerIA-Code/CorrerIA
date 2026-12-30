"""Quanto cada item gasta de luz por mês, pelo medidor dele no Home Assistant: uma tomada que mede, um aparelho que diz o próprio consumo ou
um medidor escolhido no Editar do item. O app não estima o resto. Aqui, só as contas, sem rede: quais são os medidores, o pedido das
estatísticas dos últimos 30 dias inteiros e o gasto por mês."""
import re
from datetime import datetime, timedelta

from integrations.ha_devices import fold

DAYS = 30  # os dias inteiros que contam: até ontem
MINIMUM = 7  # com menos dias do que isso, o mês seria um chute
METER_RE = re.compile(r"sensor\.[a-z0-9_]{1,150}")
# o medidor do que a casa produz ou devolve à rede (a placa solar) não é um gasto
PRODUCES = re.compile(r"solar|return|devolv|export|injet|produc|produz|gerad|geracao|generat|feed.?in")


def clean_meter(v) -> str:
    """O medidor escolhido num item (o id do sensor); vazio, o do aparelho associado."""
    v = v.strip() if isinstance(v, str) else ""
    return v if METER_RE.fullmatch(v) else ""


def meters(devs, ents, areas, states) -> list[dict]:
    """Os medidores de energia que somam o consumo: [{id, nome, aparelho, produz}], pelo nome. O nome leva o do aparelho e o do cômodo
    («Consumo total · Tomada da geladeira · Cozinha»): muitos se chamam só «Energia»."""
    dic = lambda xs: [x for x in (xs if isinstance(xs, list) else []) if isinstance(x, dict)]  # noqa: E731
    cleaned = lambda t: " ".join(str(t or "").split())  # noqa: E731
    living_room, dev, ent = {a.get("area_id"): cleaned(a.get("name")) for a in dic(areas)}, {d.get("id"): d for d in dic(devs)}, {e.get("entity_id"): e for e in dic(ents)}
    out = []
    for s in dic(states):
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") if isinstance(s.get("attributes"), dict) else {}
        if not METER_RE.fullmatch(eid) or a.get("device_class") != "energy" or a.get("state_class") not in ("total", "total_increasing"):
            continue
        e = ent.get(eid) or {}
        d = dev.get(e.get("device_id")) or {}
        parts = [cleaned(a.get("friendly_name")) or eid]
        for p in (cleaned(d.get("name_by_user") or d.get("name")), living_room.get(e.get("area_id")) or living_room.get(d.get("area_id")) or ""):
            if p and all(fold(p) not in fold(x) for x in parts):
                parts.append(p)
        out.append({"id": eid, "nome": " · ".join(parts)[:120], "aparelho": d.get("id") or "", "produz": bool(PRODUCES.search(fold(f"{eid} {parts[0]}")))})
    times = [fold(x["nome"]) for x in out]
    for x in [x for x in out if times.count(fold(x["nome"])) > 1]:  # dois iguais: o id diz qual é
        x["nome"] = f"{x['nome']} ({x['id'].split('.', 1)[1]})"
    return sorted(out, key=lambda x: fold(x["nome"]))


def of_items(items, read_set) -> dict:
    """{id do item: [medidores]}. O escolhido no Editar vale sozinho, e deixa de contar no aparelho associado a outro item (a tomada que
    também está no inventário). Sem escolher, os do aparelho associado."""
    chosen = {it["id"]: clean_meter(it.get("medidor")) for it in items}
    owners, exists = {m for m in chosen.values() if m}, {x["id"] for x in read_set}
    out = {}
    for it in items:
        if chosen[it["id"]]:
            ms = [chosen[it["id"]]] if chosen[it["id"]] in exists else []
        else:
            ha = set(it.get("ha") or [])
            ms = [x["id"] for x in read_set if x["aparelho"] in ha and not x["produz"] and x["id"] not in owners]
        if ms:
            out[it["id"]] = ms
    return out


def request(ids, now: datetime) -> dict:
    """O comando das estatísticas do Home Assistant: quanto cada medidor andou em cada um dos últimos DIAS dias inteiros, em kWh."""
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    ini = (end - timedelta(days=DAYS)).replace(hour=0)
    return {"type": "recorder/statistics_during_period", "start_time": ini.isoformat(), "end_time": end.isoformat(), "statistic_ids": sorted(ids),
            "period": "day", "types": ["change"], "units": {"energy": "kWh"}}


def _day(v, tz):
    try:
        return (datetime.fromtimestamp(v / 1000, tz) if isinstance(v, (int, float)) and not isinstance(v, bool) else datetime.fromisoformat(str(v)).astimezone(tz)).date()
    except (ValueError, OverflowError, OSError):
        return None


def consumption(r, mid, now: datetime) -> dict | None:
    """{kwh: por mês de 30 dias, dias: quantos dias medidos}; kwh None com menos de MINIMO dias. Conta do primeiro dia com medida até
    ontem: um aparelho que ficou dias parado gasta isso mesmo por mês. None sem nenhuma medida."""
    rows = [(d, float(x["change"])) for x in (r.get(mid) if isinstance(r, dict) else None) or [] if isinstance(x, dict)
              and isinstance(x.get("change"), (int, float)) and not isinstance(x["change"], bool) for d in [_day(x.get("start"), now.tzinfo)] if d and d < now.date()]
    if not rows:
        return None
    days = min((now.date() - min(d for d, _n in rows)).days, DAYS)
    total = sum(n for _d, n in rows if n > 0)
    return {"kwh": round(total / days * 30, 2) if days >= MINIMUM else None, "dias": days}


def expenses(of_item: dict, r, price, now: datetime) -> list[dict]:
    """[{id, kwh, reais, dias}], do que mais gasta para o que menos. Um item com vários medidores (o do dia, o do mês e o total da mesma
    tomada) conta o maior: somar contaria a mesma luz duas vezes. reais: None sem o preço do kWh."""
    out = []
    for iid, ms in of_item.items():
        cs = [c for c in (consumption(r, m, now) for m in ms) if c]
        if cs:
            c = max(cs, key=lambda c: (c["kwh"] is not None, c["kwh"] or 0, c["dias"]))
            out.append({"id": iid, "kwh": c["kwh"], "reais": round(c["kwh"] * price, 2) if price and c["kwh"] is not None else None, "dias": c["dias"]})
    return sorted(out, key=lambda x: (x["kwh"] is None, -(x["kwh"] or 0)))


def _br(n, homes) -> str:
    return f"{n:,.{homes}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def brl(v) -> str:
    """Sem os centavos a partir de R$ 10: é a média de um mês (o electricity_brl da tela)."""
    return f"R$\u00a0{_br(v, 0 if v >= 10 else 2)}"


def kwh_txt(n) -> str:
    return f"{_br(n, 0 if n >= 10 else 1)}\u00a0kWh"


def txt(g) -> str:
    """«R$ 62 por mês», «58 kWh por mês» (sem o preço) ou «medindo há 3 dias»."""
    if g["kwh"] is None:
        return f"medindo há {g['dias']} dia{'s' if g['dias'] > 1 else ''}"
    return f"{brl(g['reais']) if g['reais'] is not None else kwh_txt(g['kwh'])} por mês"
