"""O que entrou no inventário e o que foi vendido num ano, para a página do CorrerIA. O valor das vendas só vai quando ela pede
(`dinheiro`): lá, a chave começa desligada. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas:
{nome: n}, meses: {"2026-07": n}, mais: [frase] [, dinheiro: [frase]]}."""
from reports.report_inventaria import brl

plural = lambda n, one, many: f"{n} {one if n == 1 else many}"  # noqa: E731


def of_home(rooms, items, sold_items, year, today, money=False):
    """comodos e itens: os que aparecem (visible_data); vendidos: os da mesma casa, com o soldAt."""
    a, living_rooms = str(year), {r["id"]: r.get("name") or "" for r in rooms}
    day = lambda i: str(i.get("createdAt") or "")[:10]  # noqa: E731
    all_items = [i for i in list(items) + list(sold_items) if day(i)]
    new_ones = [i for i in all_items if day(i)[:4] == a]
    months, by_theater = {}, {}
    for i in new_ones:
        m = day(i)[:7]
        months[m] = months.get(m, 0) + 1
        s = living_rooms.get(i.get("room")) or ""
        if s:
            by_theater[s] = by_theater.get(s, 0) + 1
    v = [i for i in sold_items if str(i.get("soldAt") or "")[:4] == a]
    more = []
    if len(by_theater) > 1:
        s = min(by_theater, key=lambda x: (-by_theater[x], x))
        more.append(f"Onde mais entrou coisa foi {s}: {plural(by_theater[s], 'item', 'itens')}.")
    if v:
        more.append(f"{plural(len(v), 'item vendido', 'itens vendidos')}.")
    out = {"app": "inventario", "ano": year, "desde": max(min((day(i) for i in all_items), default=today.isoformat()), f"{a}-01-01"),
           "ate": today.isoformat() if today.year == year else f"{a}-12-31",
           "feito": {"n": len(new_ones), "um": "item cadastrado", "muitos": "itens cadastrados"}, "pessoas": {}, "meses": months, "mais": more}
    if money:
        total = sum(float(i.get("soldValue") or 0) for i in v)
        out["dinheiro"] = [f"As vendas renderam {brl(total)}."] if total else []
    return out
