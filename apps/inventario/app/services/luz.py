"""Quanto cada item gasta de luz por mês, pelo medidor dele no Home Assistant.

Só vale para o que tem medidor: uma tomada que mede, um aparelho que diz o próprio consumo ou um medidor escolhido no Editar do item. O app não
estima o resto.

Aqui ficam as contas, sem rede: quais são os medidores, o pedido das estatísticas dos últimos 30 dias inteiros e o gasto por mês. O server.py lê o
Home Assistant e o preço do kWh do GerencIA."""
import re
from datetime import datetime, timedelta

from integrations.aparelhos import fold

DIAS = 30  # os dias inteiros que contam: até ontem
MINIMO = 7  # com menos dias do que isso, o mês seria um chute
MEDIDOR_RE = re.compile(r"sensor\.[a-z0-9_]{1,150}")
# o medidor do que a casa produz ou devolve à rede (a placa solar) não é um gasto
PRODUZ = re.compile(r"solar|return|devolv|export|injet|produc|produz|gerad|geracao|generat|feed.?in")


def clean_medidor(v) -> str:
    """O medidor escolhido num item (o id do sensor); vazio, o do aparelho associado."""
    v = v.strip() if isinstance(v, str) else ""
    return v if MEDIDOR_RE.fullmatch(v) else ""


def medidores(devs, ents, areas, estados) -> list[dict]:
    """Os medidores de energia que somam o consumo: [{id, nome, aparelho, produz}], pelo nome. O nome leva o do aparelho e o do cômodo
    («Consumo total · Tomada da geladeira · Cozinha»): muitos se chamam só «Energia»."""
    dic = lambda xs: [x for x in (xs if isinstance(xs, list) else []) if isinstance(x, dict)]  # noqa: E731
    limpo = lambda t: " ".join(str(t or "").split())  # noqa: E731
    sala, dev, ent = {a.get("area_id"): limpo(a.get("name")) for a in dic(areas)}, {d.get("id"): d for d in dic(devs)}, {e.get("entity_id"): e for e in dic(ents)}
    out = []
    for s in dic(estados):
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") if isinstance(s.get("attributes"), dict) else {}
        if not MEDIDOR_RE.fullmatch(eid) or a.get("device_class") != "energy" or a.get("state_class") not in ("total", "total_increasing"):
            continue
        e = ent.get(eid) or {}
        d = dev.get(e.get("device_id")) or {}
        partes = [limpo(a.get("friendly_name")) or eid]
        for p in (limpo(d.get("name_by_user") or d.get("name")), sala.get(e.get("area_id")) or sala.get(d.get("area_id")) or ""):
            if p and all(fold(p) not in fold(x) for x in partes):
                partes.append(p)
        out.append({"id": eid, "nome": " · ".join(partes)[:120], "aparelho": d.get("id") or "", "produz": bool(PRODUZ.search(fold(f"{eid} {partes[0]}")))})
    vezes = [fold(x["nome"]) for x in out]
    for x in [x for x in out if vezes.count(fold(x["nome"])) > 1]:  # dois iguais: o id diz qual é
        x["nome"] = f"{x['nome']} ({x['id'].split('.', 1)[1]})"
    return sorted(out, key=lambda x: fold(x["nome"]))


def dos_itens(itens, lidos) -> dict:
    """{id do item: [medidores]}. O escolhido no Editar vale sozinho, e deixa de contar no aparelho associado a outro item (a tomada que
    também está no inventário). Sem escolher, os do aparelho associado."""
    escolhido = {it["id"]: clean_medidor(it.get("medidor")) for it in itens}
    donos, existe = {m for m in escolhido.values() if m}, {x["id"] for x in lidos}
    out = {}
    for it in itens:
        if escolhido[it["id"]]:
            ms = [escolhido[it["id"]]] if escolhido[it["id"]] in existe else []
        else:
            ha = set(it.get("ha") or [])
            ms = [x["id"] for x in lidos if x["aparelho"] in ha and not x["produz"] and x["id"] not in donos]
        if ms:
            out[it["id"]] = ms
    return out


def pedido(ids, agora: datetime) -> dict:
    """O comando das estatísticas do Home Assistant: quanto cada medidor andou em cada um dos últimos DIAS dias inteiros, em kWh."""
    fim = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    ini = (fim - timedelta(days=DIAS)).replace(hour=0)
    return {"type": "recorder/statistics_during_period", "start_time": ini.isoformat(), "end_time": fim.isoformat(), "statistic_ids": sorted(ids),
            "period": "day", "types": ["change"], "units": {"energy": "kWh"}}


def _dia(v, tz):
    try:
        return (datetime.fromtimestamp(v / 1000, tz) if isinstance(v, (int, float)) and not isinstance(v, bool) else datetime.fromisoformat(str(v)).astimezone(tz)).date()
    except (ValueError, OverflowError, OSError):
        return None


def consumo(r, mid, agora: datetime) -> dict | None:
    """{kwh: por mês de 30 dias, dias: quantos dias medidos}; kwh None com menos de MINIMO dias. Conta do primeiro dia com medida até
    ontem: um aparelho que ficou dias parado gasta isso mesmo por mês. None sem nenhuma medida."""
    linhas = [(d, float(x["change"])) for x in (r.get(mid) if isinstance(r, dict) else None) or [] if isinstance(x, dict)
              and isinstance(x.get("change"), (int, float)) and not isinstance(x["change"], bool) for d in [_dia(x.get("start"), agora.tzinfo)] if d and d < agora.date()]
    if not linhas:
        return None
    dias = min((agora.date() - min(d for d, _n in linhas)).days, DIAS)
    soma = sum(n for _d, n in linhas if n > 0)
    return {"kwh": round(soma / dias * 30, 2) if dias >= MINIMO else None, "dias": dias}


def gastos(de_item: dict, r, preco, agora: datetime) -> list[dict]:
    """[{id, kwh, reais, dias}], do que mais gasta para o que menos. Um item com vários medidores (o do dia, o do mês e o total da mesma
    tomada) conta o maior: somar contaria a mesma luz duas vezes. reais: None sem o preço do kWh."""
    out = []
    for iid, ms in de_item.items():
        cs = [c for c in (consumo(r, m, agora) for m in ms) if c]
        if cs:
            c = max(cs, key=lambda c: (c["kwh"] is not None, c["kwh"] or 0, c["dias"]))
            out.append({"id": iid, "kwh": c["kwh"], "reais": round(c["kwh"] * preco, 2) if preco and c["kwh"] is not None else None, "dias": c["dias"]})
    return sorted(out, key=lambda x: (x["kwh"] is None, -(x["kwh"] or 0)))


def _br(n, casas) -> str:
    return f"{n:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def reais(v) -> str:
    """Sem os centavos a partir de R$ 10: é a média de um mês (o luzReais do state.js)."""
    return f"R$\u00a0{_br(v, 0 if v >= 10 else 2)}"


def kwh_txt(n) -> str:
    return f"{_br(n, 0 if n >= 10 else 1)}\u00a0kWh"


def txt(g) -> str:
    """«R$ 62 por mês», «58 kWh por mês» (sem o preço) ou «medindo há 3 dias»."""
    if g["kwh"] is None:
        return f"medindo há {g['dias']} dia{'s' if g['dias'] > 1 else ''}"
    return f"{reais(g['reais']) if g['reais'] is not None else kwh_txt(g['kwh'])} por mês"
