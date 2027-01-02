"""O Combustível dos Gráficos, do Relatório e do sensor: a gasolina e o etanol de cada mês, e a frase."""
from services import charts_economia as charts, ethanol


def by_month(series, today, ethanol_limit=ethanol.ETHANOL_LIMIT, now=None):
    """O preço médio da gasolina e do etanol por mês, na cidade da casa (a ANP, guardada a cada leitura em
    `/data/combustivel_mes.json`: {meses: {AAAA-MM: {produto: [média, postos]}}}). now: a resposta do fuel_choice, com os preços de agora e com
    o que abastecer; sem ela, vale o último mês guardado. mes: de quando é o preço; atual: se é deste mês."""
    months = charts.months_until(today)
    ms = (series or {}).get("meses") or {}
    rows = [{"mes": m, **{p: (charts.num((ms.get(m) or {}).get(p, [None])[0]) if isinstance((ms.get(m) or {}).get(p), list) else None)
                            for p, _, _ in charts.COMB_PRODUCTS}} for m in months]
    with_ = [x for x in rows if x["gasolina"]]
    pct, signal, ref = None, "neutro", ""
    if len(with_) >= 2:
        last = with_[-1]
        before = [x for x in with_ if x["mes"] <= months[max(0, months.index(last["mes"]) - 3)]] or with_[:1]
        pct, ref = round((last["gasolina"] / before[-1]["gasolina"] - 1) * 100, 1), before[-1]["mes"]
        signal = "ruim" if pct > 2 else "bom" if pct < -2 else "neutro"
    last = with_[-1] if with_ else {"mes": ""}
    if now and now["gasolina"] and now["data"][:7] >= last["mes"]:
        last = {"mes": now["data"][:7], "gasolina": now["gasolina"], "etanol": now["etanol"]}
    else:
        now = None
    share, is_current = ethanol.ethanol_share(last.get("etanol"), last.get("gasolina")), last["mes"] == months[-1]
    pick = now["abasteca"] if now else ethanol.fuel_to_buy(share, ethanol_limit) if is_current else None
    return {"meses": rows, "n": len(with_), "pct": pct, "ref": ref, "sinal": signal, "gasolina": last.get("gasolina"), "etanol": last.get("etanol"),
            "mes": last["mes"], "atual": is_current, "onde": now["onde"] if now else "", "perto": bool(now and now["perto"]),
            "etanol_pct": share, "abasteca": pick, "cidade": (series or {}).get("cidade") or ""}


def phrase(c):
    if not c["gasolina"]:
        return ""
    where = f" {c['onde']}" if c["onde"] else ""
    t = f"A gasolina está {charts.brl(c['gasolina'])}{where}" if c["atual"] else f"Em {charts.month_name(c['mes'])}, a gasolina estava {charts.brl(c['gasolina'])}{where}"
    if c["pct"] is not None:
        change = (f"quase o mesmo de {charts.month_name(c['ref'])}" if abs(c["pct"]) <= 2
                  else f"{charts.fmt_num(abs(c['pct']), 1).replace(',0', '')}% {'mais cara' if c['pct'] > 0 else 'mais barata'} que em {charts.month_name(c['ref'])}")
        t += f". Na cidade toda, {'está' if c['atual'] else 'estava'} {change}" if c["perto"] else f", {change}"  # os meses guardados são os da cidade
    if c["abasteca"]:
        t += f". O etanol custa {ethanol.share_txt(c['etanol_pct'])} da gasolina: abasteça com {c['abasteca']}"
    return t
