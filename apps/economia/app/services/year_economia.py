"""As compras da casa num ano, para a página do CorrerIA: uma compra é uma loja num dia. Os valores só vão quando ela pede (`dinheiro`): lá,
a chave começa desligada. O registro de gastos guarda o prazo da casa: com o de início (400 dias), o ano passado só aparece inteiro até o começo do ano. O formato é o mesmo
nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase] [, dinheiro:
[frase]]}."""
from services import charts_economia as G


def of_home(expenses, paid_items, price_values, year, today, money=False):
    """gastos: o gastos.json; pagos e precos: o pagos.json e o precos_dia.json; hoje: AAAA-MM-DD."""
    a = str(year)
    days = {d: es for d, es in ((expenses or {}).get("dias") or {}).items() if G._data_ok(d) and isinstance(es, list) and es}
    months, stores, by_month, spelled, n = {}, {}, {}, {}, 0
    for d in sorted(x for x in days if x[:4] == a):
        groups = {}
        for e in days[d]:
            t = G.num(e.get("total")) if isinstance(e, dict) else None
            if t and t > 0:
                g = groups.setdefault(G.norm(e.get("loja")), {"nome": " ".join(str(e.get("loja") or "").split()), "nota": 0.0, "item": 0.0})
                g["nota" if e.get("fonte") == "nota" else "item"] += t
        for k, g in groups.items():  # a nota lida vale pelo todo, como nos Gráficos
            n += 1
            months[d[:7]] = months.get(d[:7], 0) + 1
            by_month[d[:7]] = by_month.get(d[:7], 0) + (g["nota"] or g["item"])
            if g["nome"]:
                name = spelled.setdefault(k, g["nome"])  # a mesma loja escrita de dois jeitos é uma só
                stores[name] = stores.get(name, 0) + 1
    more, items = [], {}
    if len(stores) > 1:
        x = min(stores, key=lambda k: (-stores[k], G.norm(k)))
        more.append(f"A loja mais visitada foi {x}: {stores[x]} {'compra' if stores[x] == 1 else 'compras'}.")
    for k, ls in (paid_items or {}).items():
        v = sum(1 for x in ls if isinstance(x, list) and x and str(x[0])[:4] == a) if isinstance(ls, list) else 0
        if v > 1:
            h = (price_values or {}).get(k)
            items[(h.get("nome") if isinstance(h, dict) else "") or k] = v
    if items:
        x = min(items, key=lambda k: (-items[k], G.norm(k)))
        more.append(f"O que mais veio para casa foi {x}: {items[x]} vezes.")
    out = {"app": "economia", "ano": year, "desde": max(min(days, default=today), f"{a}-01-01"), "ate": today if today[:4] == a else f"{a}-12-31",
           "feito": {"n": n, "um": "compra", "muitos": "compras"}, "pessoas": {}, "meses": months, "mais": more}
    if money:
        total = sum(by_month.values())
        out["dinheiro"] = [f"As compras somaram {G.brl(total, 0)}."] if total else []
        less = sum((c["media"] - c["pago"]) * c["n"] for c in G.comparisons(paid_items, price_values) if c["media"] and c["data"][:4] == a)
        if less >= 1:
            out["dinheiro"].append(f"Você pagou {G.brl(less, 0)} a menos que a média das lojas.")
    return out
