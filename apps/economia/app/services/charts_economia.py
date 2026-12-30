"""Os Gráficos e o Relatório do EconomIA. Cada gráfico diz se a notícia é boa ou ruim, numa frase, e leva a uma ação. Tudo sai daqui: a tela
(`/api/graficos`, o SVG pronto), o PDF (`generate_pdf`, com o pdf.py) e a ferramenta `indicadores` do CorrerIA.

As funções recebem os dados já lidos e o dia de hoje (nada é lido aqui); os desenhos são listas de formas na largura do cartão ou da
folha, que o chart_drawing.py escreve na página e no PDF."""
import bisect
import math
import unicodedata
from datetime import date, timedelta

from services import ethanol
from services.chart_drawing import PDF_COLOR, no_pdf, rgb, spoken, svg
from shared import pdf, pdf_parts

MONTHS = 12
SHORT_MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
LONG_MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
                "dezembro")
NEAR_DAYS = 7  # o preço das lojas vale para uma compra de até 7 dias depois
SAME_SIZE = (0.6, 1.6)  # pago ÷ menor fora disso: outro tamanho, ou mais de uma unidade (não se compara)
IN_SMALLER = 1.02  # até 2% acima do menor ainda é o menor
RESTOCK_BEFORE, RESTOCK_AFTER = 0.75, 1.33  # o real ÷ o planejado
RESTOCK_MAX = 8
UNIT_DAYS = {"dia": 1, "semana": 7, "mes": 30.44}
BAD_EXPENSE, GOOD_EXPENSE = 15, -10  # % contra a média dos 3 meses antes
BASKET_ITEMS = 3  # os itens com preço nos dois meses: com menos, a conta de um item só viraria a da casa
BASKET_BAD, BASKET_GOOD = 5, -2  # % no período do cartão
COMB_PRODUCTS = (("gasolina", "Gasolina", "traco"), ("etanol", "Etanol", "etanol"))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def fmt_num(x, homes=2):
    return f"{x:,.{homes}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl(x, homes=2):
    """Com o espaço que não quebra."""
    return ("−" if x < 0 else "") + "R$\u00a0" + fmt_num(abs(x), homes)


def compact(v):
    a = abs(v)
    t = (fmt_num(a / 1000, 1 if a % 1000 else 0) + " mil").replace(",0 mil", " mil") if a >= 1000 else fmt_num(a, 0)
    return ("−" if v < 0 else "") + t


def on_axis(v):
    """O número
    ao lado da linha é o valor dela, com as casas que ele tem."""
    a, thousand = (abs(v) / 1000, " mil") if abs(v) >= 1000 else (abs(v), "")
    homes = next((c for c in (0, 1) if abs(a - round(a, c)) < 1e-6), 2)
    return ("−" if v < 0 else "") + fmt_num(a, homes) + thousand


def short(v):
    """O valor em cima da barra: com centavos abaixo de R$ 10, inteiro até mil, e «1,2 mil» depois."""
    a = abs(v)
    return ("−" if v < 0 else "") + (fmt_num(a, 2) if a < 10 else fmt_num(a, 0) if a < 1000 else compact(a))


def _month(iso):
    return iso[:7]


def months_until(today, n=MONTHS):
    """Os n meses que terminam no de hoje, em ordem: ["2026-01",... "2026-12"]."""
    a, m = int(today[:4]), int(today[5:7])
    out = []
    for _ in range(n):
        out.append(f"{a:04d}-{m:02d}")
        a, m = (a - 1, 12) if m == 1 else (a, m - 1)
    return out[::-1]


def month_label(month):
    return SHORT_MONTHS[int(month[5:7]) - 1]


def month_name(month):
    return LONG_MONTHS[int(month[5:7]) - 1]


def _data_ok(d):
    try:
        date.fromisoformat(str(d))
        return len(str(d)) == 10
    except ValueError:
        return False


def _less(today, days):
    return (date.fromisoformat(today) - timedelta(days=days)).isoformat()


def _merge_all(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


# ---------------------------------------------------------------- os dados de cada gráfico

EXPENSE_KINDS = ("mercado", "farmacia", "petshop")


def expense(expenses, today, store_kind=None):
    """O gasto por mês e por loja, do registro de gastos: {dias: {AAAA-MM-DD: [{loja, total, fonte, produto?}]}}. No mesmo dia e loja, a
    nota lida vale pelo todo, e os itens dela não somam de novo (fonte «nota» × «item»). store_kind(nome) → «mercado», «farmacia»,
    «petshop» ou None; cada mês ganha `tipos` com o gasto de cada tipo (a loja sem tipo fica só no total)."""
    months = months_until(today)
    by_month = {m: {} for m in months}
    by_kind = {m: {} for m in months}
    days = set()
    for d, es in ((expenses or {}).get("dias") or {}).items():
        if not _data_ok(d) or _month(d) not in by_month or not isinstance(es, list):
            continue
        groups = {}
        for e in es:
            t = num(e.get("total")) if isinstance(e, dict) else None
            if t and t > 0:
                g = groups.setdefault(norm(e.get("loja")), {"nome": " ".join(str(e.get("loja") or "").split()), "nota": 0.0, "item": 0.0})
                g["nota" if e.get("fonte") == "nota" else "item"] += t
        for k, g in groups.items():
            v = g["nota"] or g["item"]
            by_month[_month(d)][g["nome"] if k else ""] = by_month[_month(d)].get(g["nome"] if k else "", 0) + v
            t = store_kind(g["nome"]) if store_kind and k else None
            if t in EXPENSE_KINDS:
                by_kind[_month(d)][t] = by_kind[_month(d)].get(t, 0) + v
            days.add(d)
    total = {}
    for m in months:
        for store, v in by_month[m].items():
            if store:
                total[store] = total.get(store, 0) + v
    stores = [x for x, _ in sorted(total.items(), key=lambda kv: (-kv[1], norm(kv[0])))[:3]]
    rows = []
    for m in months:
        pl = {x: round(by_month[m].get(x, 0), 2) for x in stores}
        other_ones = round(sum(v for x, v in by_month[m].items() if x not in stores), 2)
        rows.append({"mes": m, "total": round(sum(by_month[m].values()), 2), "lojas": pl, "outras": other_ones,
                       "tipos": {t: round(v, 2) for t, v in by_kind[m].items() if v}})
    ref, before = rows[-2], [x["total"] for x in rows[-5:-2] if x["total"] > 0]
    media = round(sum(before) / len(before), 2) if before else None
    pct = round((ref["total"] / media - 1) * 100) if media and ref["total"] > 0 else None
    signal = "neutro" if pct is None else "ruim" if pct > BAD_EXPENSE else "bom" if pct < GOOD_EXPENSE else "neutro"
    return {"meses": rows, "lojas": stores, "dias": len(days), "atual": rows[-1]["total"], "ref": ref, "media": media, "pct": pct,
            "sinal": signal}


def expense_text(g):
    current = g["meses"][-1]
    if g["pct"] is not None:
        r = g["ref"]
        rel = f"{abs(g['pct'])}% {'acima' if g['pct'] > 0 else 'abaixo'} da média dos meses antes" if g["pct"] else "na média dos meses antes"
        return f"Em {month_name(r['mes'])}, {brl(r['total'], 0)}: {rel}" + (f". Neste mês, {brl(current['total'], 0)} até agora" if current["total"] else "")
    return f"Neste mês, {brl(current['total'], 0)} até agora" if current["total"] else "Nenhum gasto anotado neste mês"


def comparisons(paid_items, day_prices):
    """O que você pagou × o preço das lojas: para cada preço pago ({item: [[data, preço, loja]]}), o menor (e a média, quando há) do
    histórico de preços no dia ou até 7 dias antes. Só o do mesmo tamanho: o pago entre 0,6 e 1,6 vezes o menor."""
    out = []
    for k, ls in (paid_items or {}).items():
        h = (day_prices or {}).get(k)
        days = h.get("dias") if isinstance(h, dict) and isinstance(h.get("dias"), dict) else {}
        if not days or not isinstance(ls, list):
            continue
        order = sorted(d for d in days if _data_ok(d))
        for x in ls:
            if not (isinstance(x, list) and len(x) >= 2 and _data_ok(x[0]) and num(x[1])):
                continue
            d, paid = x[0], num(x[1])
            i = bisect.bisect_right(order, d)  # o último dia até d, sem passar por todos (400 dias × cada preço pago)
            v = days[order[i - 1]] if i and order[i - 1] >= _less(d, NEAR_DAYS) else None
            smaller = num(v[0]) if isinstance(v, list) and v else None
            if not smaller or not SAME_SIZE[0] <= paid / smaller <= SAME_SIZE[1]:
                continue
            media = num(v[2]) if len(v) > 2 else None
            out.append({"data": d, "mes": _month(d), "item": (h.get("nome") or k), "pago": paid, "menor": smaller,
                        "media": media if media and media >= smaller else None, "loja": str(x[2]) if len(x) > 2 else ""})
    return sorted(out, key=lambda c: (c["data"], norm(c["item"])))


def paid_above(comps, today):
    months = months_until(today)
    rows = []
    for m in months:
        cs = [c for c in comps if c["mes"] == m]
        rows.append({"mes": m, "n": len(cs), "no_menor": sum(1 for c in cs if c["pago"] <= c["menor"] * IN_SMALLER + 0.005),
                       "acima": round(sum(max(0.0, c["pago"] - c["menor"]) for c in cs if c["pago"] > c["menor"] * IN_SMALLER + 0.005), 2)})
    rec = [c for c in comps if c["data"] > _less(today, 90)]
    n, in_smaller = len(rec), sum(1 for c in rec if c["pago"] <= c["menor"] * IN_SMALLER + 0.005)
    above = round(sum(c["pago"] - c["menor"] for c in rec if c["pago"] > c["menor"] * IN_SMALLER + 0.005), 2)
    pct = round(in_smaller / n * 100) if n else None
    expensive = {}
    for c in rec:
        if c["pago"] > c["menor"] * IN_SMALLER + 0.005:
            expensive[c["item"]] = expensive.get(c["item"], 0) + c["pago"] - c["menor"]
    signal = "neutro" if n < 2 else "bom" if pct >= 70 else "ruim" if pct < 50 else "neutro"
    return {"meses": rows, "n": n, "no_menor": in_smaller, "acima": above, "pct": pct, "sinal": signal,
            "caros": [x for x, _ in sorted(expensive.items(), key=lambda kv: -kv[1])[:2]], "total": len(comps)}


def paid_text(p):
    if not p["n"]:
        return "Nenhuma compra com o preço pago nos últimos 3 meses"
    base = f"Nos últimos 3 meses, {p['no_menor']} de {p['n']} {'compra saiu' if p['n'] == 1 else 'compras saíram'} no menor preço achado"
    if p["acima"] > 0:
        base += f"; nas outras, você pagou {brl(p['acima'])} a mais"
        if p["caros"] and p["sinal"] != "bom":
            base += f" (mais em {_merge_all(p['caros'])})"
    return base


def economia(comps, today):
    """A economia de verdade: a média das lojas (do mesmo tamanho) menos o que você pagou, em cada compra com o preço pago."""
    months = months_until(today)
    cs = [c for c in comps if c["media"]]
    rows = [{"mes": m, "valor": round(sum(c["media"] - c["pago"] for c in cs if c["mes"] == m), 2),
               "n": sum(1 for c in cs if c["mes"] == m)} for m in months]
    rec = [c for c in cs if c["data"] > _less(today, 90)]
    v90 = round(sum(c["media"] - c["pago"] for c in rec), 2)
    total = round(sum(x["valor"] for x in rows), 2)
    signal = "neutro" if len(rec) < 2 else "bom" if v90 > 0 else "ruim" if v90 < 0 else "neutro"
    return {"meses": rows, "n": len(cs), "n90": len(rec), "v90": v90, "total": total, "sinal": signal}


def economy_text(e):
    if not e["n90"]:
        return "Nenhuma compra com o preço pago e a média das lojas nos últimos 3 meses"
    if e["v90"] >= 0:
        return f"Nos últimos 3 meses, você economizou {brl(e['v90'])} comprando abaixo da média das lojas" + (
            f"; em 12 meses, {brl(e['total'])}" if e["total"] > e["v90"] else "")
    return f"Nos últimos 3 meses, você pagou {brl(-e['v90'])} acima da média das lojas: compare antes de comprar"


def _purchases_of(name, purchases):
    k = norm(name)
    if k in purchases:
        return purchases[k]
    findings = [v for kk, v in purchases.items() if k and (k in kk or kk in k)]
    return findings[0] if len(findings) == 1 else []


def restock(items, purchases):
    """A Reposição real × a planejada: para cada item da Reposição ({nome, cada, unidade}), o intervalo médio entre as
    últimas compras (até 6) das listas e do histórico (compras: {nome sem acento: [AAAA-MM-DD]})."""
    rows = []
    for r in items or []:
        cs = sorted({c for c in _purchases_of(r.get("nome"), purchases) if _data_ok(c)})[-6:]
        if len(cs) < 2:
            continue
        ds = [date.fromisoformat(c) for c in cs]
        real = sum((ds[i] - ds[i - 1]).days for i in range(1, len(ds))) / (len(ds) - 1)
        plan_data = (num(r.get("cada")) or 30) * UNIT_DAYS.get(r.get("unidade"), 1)
        q = real / plan_data if plan_data else 1
        rows.append({"nome": str(r.get("nome")), "real": round(real), "plano": round(plan_data), "compras": len(cs),
                       "estado": "antes" if q < RESTOCK_BEFORE else "depois" if q > RESTOCK_AFTER else "ok", "q": q})
    order = {"antes": 0, "depois": 1, "ok": 2}
    rows.sort(key=lambda x: (order[x["estado"]], -abs(math.log(max(x["q"], 0.01))), norm(x["nome"])))
    before = [x["nome"] for x in rows if x["estado"] == "antes"]
    after = [x["nome"] for x in rows if x["estado"] == "depois"]
    signal = "neutro" if not rows else "ruim" if before else "neutro" if after else "bom"
    return {"itens": rows[:RESTOCK_MAX], "n": len(rows), "antes": before, "depois": after, "sinal": signal}


def restock_text(r):
    if not r["n"]:
        return ""
    if r["antes"]:
        n = len(r["antes"])
        return (f"{_merge_all(r['antes'][:3])}{' e mais ' + str(n - 3) if n > 3 else ''} {'acaba' if n == 1 else 'acabam'} antes do previsto: "
                "diminua o intervalo na Reposição")
    if r["depois"]:
        n = len(r["depois"])
        return f"{_merge_all(r['depois'][:3])} {'dura' if n == 1 else 'duram'} mais que o previsto: aumente o intervalo na Reposição"
    return "As compras batem com a Reposição"


def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _month_totals(dates, today):
    """Quantas vezes por mês a casa compra, pelas compras do último ano; None com menos de duas. Duas em dias seguidos são uma por
    mês, não trinta."""
    ds = sorted({c for c in dates if _data_ok(c) and _less(today, 365) <= c <= today})
    if len(ds) < 2:
        return None
    return (len(ds) - 1) / max(1.0, (date.fromisoformat(ds[-1]) - date.fromisoformat(ds[0])).days / UNIT_DAYS["mes"])


def basket_br(day_prices, rep_items, purchases, today):
    """O preço da mesma cesta, mês a mês, do mês de um ano atrás ao de hoje, pelo histórico de preços (o do mês é a mediana dos dias).

    Índice encadeado: cada mês compara, com o último mês com preços, só os itens que têm preço nos dois; o que mudou de tamanho no meio
    (fora do SAME_SIZE) fica fora daquela conta. A quantidade de cada item é a que a casa compra num mês (o _month_totals ou, sem as
    compras, o A cada da Reposição); o que não se sabe pesa o mesmo que o do meio dos conhecidos e, sem nenhum conhecido, todos pesam
    igual. None com menos de 2 meses ou de BASKET_ITEMS itens; de trás para a frente, a série para no mês em que eles faltam."""
    months = months_until(today, MONTHS + 1)
    ps = {}
    for k, h in (day_prices or {}).items():
        by = {}
        for d, v in (h["dias"].items() if isinstance(h, dict) and isinstance(h.get("dias"), dict) else ()):
            p = num(v[0]) if isinstance(v, list) and v else None
            if p and p > 0 and _data_ok(d) and _month(d) in months and d <= today:
                by.setdefault(_month(d), []).append(p)
        if len(by) > 1:
            ps[k] = {m: _median(v) for m, v in by.items()}
    with_ = [m for m in months if any(m in by for by in ps.values())]
    links = []  # (o mês de antes, o mês, os itens)
    for a, b in reversed(list(zip(with_, with_[1:]))):
        its = sorted(k for k, by in ps.items() if a in by and b in by and SAME_SIZE[0] <= by[b] / by[a] <= SAME_SIZE[1])
        if len(its) < BASKET_ITEMS:
            break
        links.insert(0, (a, b, its))
    if not links:
        return None
    in_account = {k for _, _, its in links for k in its}
    plans = {norm(r.get("nome")): (num(r.get("cada")) or 30) * UNIT_DAYS.get(r.get("unidade"), 1) for r in rep_items or []}
    normal, qty_count = {k: _median(ps[k].values()) for k in in_account}, {}
    for k in in_account:
        q, plan_data = _month_totals(_purchases_of(k, purchases or {}), today), _purchases_of(k, plans)
        if q or plan_data:
            qty_count[k] = q or UNIT_DAYS["mes"] / plan_data
    known_items = [q * normal[k] for k, q in qty_count.items()]
    weight = _median(known_items) if known_items else 1
    qty_count = {k: qty_count.get(k) or weight / normal[k] for k in in_account}
    index, pulled, pct = 1.0, {}, {links[0][0]: 0.0}
    for a, b, its in links:  # o quanto cada item levou o índice para cima ou para baixo soma o total
        base = sum(qty_count[k] * ps[k][a] for k in its)
        of_each = {k: index * qty_count[k] * (ps[k][b] - ps[k][a]) / base for k in its}
        for k, v in of_each.items():
            pulled[k] = pulled.get(k, 0) + v
        index += sum(of_each.values())
        pct[b] = round((index - 1) * 100, 1)
    src, until, total = links[0][0], links[-1][1], round((index - 1) * 100)
    side = 1 if total > 0 else -1
    who = sorted((k for k in pulled if pulled[k] * side > 0.001), key=lambda k: (-pulled[k] * side, k))[:2] if total else []
    return {"meses": [{"mes": m, "pct": pct.get(m)} for m in months], "de": src, "ate": until, "n_meses": months.index(until) - months.index(src), "pct": total,
            "itens": len(in_account), "puxou": [str(day_prices[k].get("nome") or k) for k in who],
            "sinal": "ruim" if total > BASKET_BAD else "bom" if total < BASKET_GOOD else "neutro"}


def _basket_time(c):
    n = c["n_meses"]
    return "um ano" if n == MONTHS else "um mês" if n == 1 else f"{n}\u00a0meses"


def basket_text(c):
    if not c["pct"]:
        return f"A lista de sempre custa o mesmo que há {_basket_time(c)}"
    t = f"A lista de sempre {'subiu' if c['pct'] > 0 else 'baixou'} {abs(c['pct'])}% em {_basket_time(c)}"
    return t + (f". O que mais {'puxou' if c['pct'] > 0 else 'baixou'}: {_merge_all(c['puxou'])}" if c["puxou"] else "")


def fuel(series, today, ethanol_limit=ethanol.ETHANOL_LIMIT):
    """O preço médio da gasolina e do etanol por mês, na cidade da casa (a ANP, guardada a cada leitura em
    `/data/combustivel_mes.json`: {meses: {AAAA-MM: {produto: [média, postos]}}}). abasteca: o que sai mais barato no carro da casa."""
    months = months_until(today)
    ms = (series or {}).get("meses") or {}
    rows = [{"mes": m, **{p: (num((ms.get(m) or {}).get(p, [None])[0]) if isinstance((ms.get(m) or {}).get(p), list) else None)
                            for p, _, _ in COMB_PRODUCTS}} for m in months]
    with_ = [x for x in rows if x["gasolina"]]
    pct, signal, ref = None, "neutro", ""
    if len(with_) >= 2:
        last = with_[-1]
        before = [x for x in with_ if x["mes"] <= months[max(0, months.index(last["mes"]) - 3)]] or with_[:1]
        pct, ref = round((last["gasolina"] / before[-1]["gasolina"] - 1) * 100, 1), before[-1]["mes"]
        signal = "ruim" if pct > 2 else "bom" if pct < -2 else "neutro"
    last = with_[-1] if with_ else {}
    ratio = round(last["etanol"] / last["gasolina"], 2) if last and last.get("etanol") else None
    return {"meses": rows, "n": len(with_), "pct": pct, "ref": ref, "sinal": signal, "gasolina": last.get("gasolina"), "etanol": last.get("etanol"),
            "razao": ratio, "abasteca": ethanol.fuel_to_buy(ratio, ethanol_limit), "cidade": (series or {}).get("cidade") or ""}


def fuel_text(c):
    if not c["gasolina"]:
        return ""
    t = f"A gasolina está {brl(c['gasolina'])}"
    if c["pct"] is not None:
        t += (f", quase o mesmo de {month_name(c['ref'])}" if abs(c["pct"]) <= 2
              else f", {fmt_num(abs(c['pct']), 1).replace(',0', '')}% {'mais cara' if c['pct'] > 0 else 'mais barata'} que em {month_name(c['ref'])}")
    if c["razao"]:
        t += f". O etanol custa {round(c['razao'] * 100)}% dela: abasteça com {c['abasteca']}"
    return t


# O desenho. Cada gráfico vira uma lista de formas; a página as escreve em SVG, e o PDF, com o pdf.py. As cores pelo nome: a (a do app, nas
# barras), traco (a da letra, nas linhas finas), ruim, bom, mut, linha, txt e as fixas das lojas. Na página, o desenho tem a largura do
# cartão, e a letra é sempre de 12 px; no PDF, a largura da folha e as medidas do papel (letra=0). A margem é a do número mais largo da
# escala, e o mês e o número que não cabem são pulados.
W, FONT = 360, 12


def step(x):
    """1, 2, 2,5, 5 ou 10 vezes uma potência de 10."""
    if x <= 0:
        return 1
    p = 10 ** math.floor(math.log10(x))
    f = x / p
    return (1 if f <= 1 else 2 if f <= 2 else 2.5 if f <= 2.5 else 5 if f <= 5 else 10) * p


def _margin(texts, letter):
    """A margem da escala: a do número mais largo, com o espaço até o gráfico."""
    return math.ceil(max(pdf.width(t, letter) for t in texts)) + 8


def _months_that_fit(labels, gap, letter):
    """Os índices dos meses escritos: todos, ou de dois em dois (de três em três…), contando do último."""
    hop = max(1, math.ceil((max(pdf.width(r, letter, True) for r in labels) + 4) / gap)) if labels else 1
    return {i for i in range(len(labels)) if (len(labels) - 1 - i) % hop == 0}


def _numbers_that_fit(texts, xs, ys, speakers, letter):
    """Os índices dos números das barras (o texto, o meio, a linha de base e a caixa de cada barra) que cabem: do último mês, que
    fica sempre, para trás, o que não encosta noutro número nem cai em cima da barra do lado."""
    matches = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]  # noqa: E731
    is_valid, gas_stations = set(), []
    for i in range(len(texts) - 1, -1, -1):
        if not texts[i]:
            continue
        middle = pdf.width(texts[i], letter, True) / 2
        c = (xs[i] - middle - 2, ys[i] - letter, xs[i] + middle + 2, ys[i])
        if not gas_stations or not (any(matches(c, p) for p in gas_stations) or any(matches(c, b) for j, b in enumerate(speakers) if j != i)):
            is_valid.add(i)
            gas_stations.append(c)
    return is_valid


def bars(labels, batteries, H=170, fmt=on_axis, top=None, emphasis=None, wid=W, letter=0):
    """Barras empilhadas por mês. pilhas: [[(valor, cor)],...] de baixo para cima (o valor negativo desce do zero); topo: o texto em cima de cada
    barra (embaixo, na que desce); destaque: o índice do mês de agora; letra: a da tela (0: as do papel)."""
    pr, pt, pb = 6, 16, 20
    l_axis, l_top = letter or 11, letter or 10
    n = max(1, len(labels))
    tops = [sum(v for v, _ in p if v > 0) for p in batteries]
    backgrounds = [sum(v for v, _ in p if v < 0) for p in batteries]
    mx, mn = max([*tops, 1]), min([*backgrounds, 0])
    st = step((mx - mn) / 3)
    top_edge, low = math.ceil(mx / st) * st, math.floor(mn / st) * st
    y = lambda v: pt + (1 - (v - low) / (top_edge - low)) * (H - pt - pb)  # noqa: E731
    brands = [low + k * st for k in range(round((top_edge - low) / st) + 1)]
    pl = _margin([fmt(v) for v in brands], l_axis)
    f = []
    for v in brands:
        f.append(("lin", pl, y(v), wid - pr, y(v), "linha", 1, False))
        f.append(("txt", pl - 6, y(v) + 4, fmt(v), l_axis, "mut", "direita", False))
    strip = (wid - pl - pr) / n
    bw = min(22 * wid / W, strip * 0.62)
    middles = [pl + (i + 0.5) * strip for i in range(n)]
    # o número em cima da barra; na que desce, embaixo (e em cima do zero, se embaixo ficaria por cima do mês)
    bases = [y(t) - 4 if t or not b else y(b) + 2 + l_top for t, b in zip(tops, backgrounds)]
    bases = [v if v <= H - pb else y(0) - 4 for v in bases]
    months = _months_that_fit(labels, strip, l_axis)
    numbers = _numbers_that_fit(top or [], middles, bases, [(m - bw / 2, y(t), m + bw / 2, y(b)) for m, t, b in zip(middles, tops, backgrounds)], l_top)
    for i, p in enumerate(batteries):
        x = middles[i] - bw / 2
        acc = neg = 0
        for val, color in p:
            if val > 0:
                y0, y1 = y(acc + val), y(acc)
                acc += val
            elif val < 0:
                y0, y1 = y(neg), y(neg + val)
                neg += val
            else:
                continue
            f.append(("ret", x, y0, bw, max(0.5, y1 - y0), color, 0, 1))
        if i in numbers:  # o último: com o fundo do cartão atrás, para a linha da escala não cortar o número
            f.append(("txt", middles[i], bases[i], top[i], l_top, "txt", "centro", True, True))
        if i in months:
            f.append(("txt", middles[i], H - 6, labels[i], l_axis, "txt" if i == emphasis else "mut", "centro", i == emphasis))
    return {"w": wid, "h": H, "formas": f}


def rows(labels, series_list, H=170, fmt=lambda v: fmt_num(v, 2), wid=W, letter=0):
    """Uma linha por série ([(valores, cor)]; o mês sem dado (None) fica sem ponto, e a linha liga os vizinhos), com os
    pontos e as marcas do eixo. letra: a da tela (0: a do papel)."""
    pr, pt, pb = 8, 12, 20
    l_axis = letter or 11
    n = max(1, len(labels))
    vs = [v for vals, _ in series_list for v in vals if v is not None]
    lo, hi = (min(vs), max(vs)) if vs else (0, 1)
    st = math.ceil(round(step((hi - lo) / 3 or max(hi, 1) / 10) * 100, 6)) / 100  # Em centavos inteiros, os do número ao lado
    lo, hi = math.floor(lo / st) * st, math.ceil(hi / st) * st
    if hi == lo:
        hi = lo + st
    y = lambda v: pt + (1 - (v - lo) / (hi - lo)) * (H - pt - pb)  # noqa: E731
    brands = [lo + k * st for k in range(round((hi - lo) / st) + 1)]
    pl = _margin([fmt(v) for v in brands], l_axis)
    x = lambda i: pl + (i + 0.5) * (wid - pl - pr) / n  # noqa: E731
    f = []
    for v in brands:
        f.append(("lin", pl, y(v), wid - pr, y(v), "linha", 1, False))
        f.append(("txt", pl - 6, y(v) + 4, fmt(v), l_axis, "mut", "direita", False))
    for vals, color in series_list:
        excerpt = [(x(i), y(val)) for i, val in enumerate(vals) if val is not None]
        if len(excerpt) > 1:
            f.append(("cam", excerpt, color, 2))
        for i, val in enumerate(vals):
            if val is not None:
                f.append(("cir", x(i), y(val), 3.4, color))
    for i in sorted(_months_that_fit(labels, (wid - pl - pr) / n, l_axis)):
        f.append(("txt", x(i), H - 6, labels[i], l_axis, "mut", "centro", False))
    return {"w": wid, "h": H, "formas": f}


def _cut(t, n):
    t = str(t)
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def pairs(items, wid=W, letter=0):
    """A Reposição real × a planejada: uma linha por item, a barra do intervalo real (vermelha quando acaba antes) e a marca do planejado; à
    direita, os dias. A barra ocupa o que o nome e os dias mais largos deixam."""
    lh, pt = 26, 4
    l_name, l_days = letter or 12, letter or 11
    H = pt + lh * max(1, len(items)) + 4
    days = [f"{i['real']} de {i['plano']} d" for i in items]
    x0 = min(max([pdf.width(i["nome"], l_name) for i in items] + [0]), wid * 0.4) + 12
    x1 = wid - max([pdf.width(t, l_days, True) for t in days] + [0]) - 12
    mx = max([max(i["real"], i["plano"]) for i in items] + [1])
    f = []
    for k, i in enumerate(items):
        yc = pt + k * lh + lh / 2
        f.append(("txt", 0, yc + 4, pdf.cut(i["nome"], x0 - 8, l_name), l_name, "txt", "esquerda", False))
        f.append(("ret", x0, yc - 5, x1 - x0, 10, "linha", 3, 1))
        w = (x1 - x0) * i["real"] / mx
        f.append(("ret", x0, yc - 5, max(2, w), 10, "ruim" if i["estado"] == "antes" else "a", 3, 1))
        xp = x0 + (x1 - x0) * i["plano"] / mx
        f.append(("lin", xp, yc - 9, xp, yc + 9, "txt", 2, False))
        f.append(("txt", wid, yc + 4, days[k], l_days, "ruim" if i["estado"] == "antes" else "mut", "direita", True))
    return {"w": wid, "h": H, "formas": f}


# ---------------------------------------------------------------- os blocos (a mesma ordem na tela, no relatório e no PDF)
ICON_SET = {  # os da tela (24 x 24), para o PDF
    "cesta": '<path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    "seta": '<path d="M16 7h6v6"/><path d="m22 7-8.5 8.5-5-5L2 17"/>',
    "porco": '<path d="M19 5c-1.5 0-2.8 1.4-3 2-3.5-1.5-11-.3-11 5 0 1.8 0 3 2 4.5V20h4v-2h3v2h4v-4c1-.5 1.7-1 2-2h2v-4h-2c0-1-.5-1.5-1-2V5z"/><path d="M2 9v1c0 1.1.9 2 2 2h1"/><path d="M16 11h.01"/>',
    "repor": '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
    "subindo": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M19 9l-5 5-4-4-3 3"/>',
    "bomba": '<path d="M3 22h12M4 9h10M14 22V4a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v18"/><path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0V9.83a2 2 0 0 0-.59-1.42L18 5"/>',
    "lista": '<path d="M3 5h.01"/><path d="M3 12h.01"/><path d="M3 19h.01"/><path d="M8 5h13"/><path d="M8 12h13"/><path d="M8 19h13"/>',
}
SIGNAL_TXT = {"ruim": "Atenção", "bom": "Bom"}


def _by_month(months, say):
    """Os números de um gráfico para quem ouve: «ago, R$ 12,30; set, R$ 8,00». Um mês sem nada fica de fora."""
    return "; ".join(f"{month_label(x['mes'])}, {text}" for x in months if (text := say(x)))


def _by_store(x):
    """O total do mês e, entre parênteses, o de cada loja."""
    stores = [f"{k} {brl(v, 0)}" for k, v in [*x["lojas"].items(), ("Outras", x["outras"])] if v]
    return brl(x["total"], 0) + (f" ({', '.join(stores)})" if stores else "") if x["total"] else ""


def blocks(d, wid=W, letter=0):
    """Os gráficos, na ordem da tela: [{id, titulo, ic, pergunta, sinal, texto, vazio, desenho, numbers, legenda, nota}]. vazio: o que
    falta, no lugar do desenho; numbers: os números dele, para o leitor de tela; larg: a largura do desenho (a do cartão; no PDF, a da folha); letra: a da tela
    (0: as medidas do papel)."""
    out = []
    screen = {"wid": wid, "letter": letter}
    p = d["pago"]
    ms = p["meses"]
    out.append({
        "id": "pago_acima", "titulo": "Pago acima do menor preço", "ic": "cesta", "pergunta": "Você está pagando o menor preço que o EconomIA acha?",
        "sinal": p["sinal"], "texto": paid_text(p) if p["total"] >= 2 else "",
        "vazio": "" if p["total"] >= 2 else "O gráfico aparece com 2 compras com o preço pago.",
        "desenho": bars([month_label(x["mes"]) for x in ms], [[(x["acima"], "ruim")] for x in ms],
                          top=[(short(x["acima"]) if x["acima"] >= 0.01 else "") for x in ms], emphasis=len(ms) - 1, **screen),
        "numbers": _by_month(ms, lambda x: brl(x["acima"]) if x["n"] else ""),
        "legenda": [("ruim", "Pago a mais")],
        "nota": "O que você pagou contra o menor preço do mesmo tamanho que o EconomIA achou no dia (ou até 7 dias antes)."})
    e = d["economia"]
    ms = e["meses"]
    out.append({
        "id": "economia", "titulo": "Economia de verdade", "ic": "porco", "pergunta": "Quanto você economizou comprando onde é mais barato?",
        "sinal": e["sinal"], "texto": economy_text(e) if e["n"] >= 2 else "",
        "vazio": "" if e["n"] >= 2 else "O gráfico aparece com 2 compras com o preço pago e o preço de mais de uma loja no dia.",
        "desenho": bars([month_label(x["mes"]) for x in ms], [[(x["valor"], "bom" if x["valor"] >= 0 else "ruim")] for x in ms],
                          top=[(short(x["valor"]) if abs(x["valor"]) >= 0.01 else "") for x in ms],
                          emphasis=len(ms) - 1, **screen),
        "numbers": _by_month(ms, lambda x: brl(x["valor"]) if x["n"] else ""),
        "legenda": [("bom", "Abaixo da média das lojas"), ("ruim", "Acima")],
        "nota": "A média das lojas (do mesmo tamanho, sem os preços à parte) menos o que você pagou, em cada compra."})
    g = d["gasto"]
    ms = g["meses"]
    colors = [f"l{i}" for i in range(len(g["lojas"]))]
    out.append({
        "id": "gasto", "titulo": "Gasto por mês e por loja", "ic": "seta", "pergunta": "Você está gastando mais ou menos que antes?",
        "sinal": g["sinal"], "texto": expense_text(g) if g["dias"] >= 2 else "",
        "vazio": "" if g["dias"] >= 2 else "O gráfico aparece com 2 dias de compras com o preço pago.",
        "desenho": bars([month_label(x["mes"]) for x in ms], [[(x["lojas"][lj], c) for lj, c in zip(g["lojas"], colors)] + [(x["outras"], "outras")] for x in ms],
                          top=[(short(x["total"]) if x["total"] >= 0.01 else "") for x in ms], emphasis=len(ms) - 1, **screen),
        "numbers": _by_month(ms, _by_store),
        "legenda": [(c, _cut(lj, 18)) for lj, c in zip(g["lojas"], colors)] + ([("outras", "Outras")] if any(x["outras"] for x in ms) else []),
        "nota": "As notas lidas e as compras com o preço pago. No mesmo dia e loja, a nota vale pelo todo."})
    x = d.get("cesta")
    if x is not None:
        out.append({
            "id": "inflacao", "titulo": "A inflação da sua casa", "ic": "subindo", "pergunta": "A lista de sempre está mais cara?",
            "sinal": x["sinal"], "texto": basket_text(x), "vazio": "",
            "desenho": rows([month_label(m["mes"]) for m in x["meses"]], [([m["pct"] for m in x["meses"]], "traco")], fmt=lambda v: on_axis(v) + "%", **screen),
            "numbers": _by_month(x["meses"], lambda m: "" if m["pct"] is None else on_axis(round(m["pct"], 1)) + "%"),
            "legenda": [("traco", f"Desde {month_name(x['de'])} de {x['de'][:4]}")],
            "nota": "O preço dos mesmos itens, mês a mês. O que a casa compra mais pesa mais. Num mês sem preço, o item fica fora da conta."})
    r = d["reposicao"]
    out.append({
        "id": "reposicao", "titulo": "Reposição: real × planejada", "ic": "repor", "pergunta": "Os itens duram o que a Reposição diz?",
        "sinal": r["sinal"], "texto": restock_text(r),
        "vazio": "" if r["itens"] else "O gráfico aparece com 2 compras de um item da Reposição.",
        "desenho": pairs(r["itens"], **screen) if r["itens"] else None,
        "numbers": "; ".join(f"{i['nome']}, {i['real']} de {i['plano']} dias" for i in r["itens"]),
        "legenda": [("a", "Intervalo real"), ("ruim", "Acaba antes"), ("txt", "Planejado")],
        "nota": "O intervalo médio entre as últimas compras (até 6) contra o da Reposição. Em vermelho, o que acaba bem antes do que você marcou."})
    c = d.get("combustivel")
    if c is not None:
        ms = c["meses"]
        out.append({
            "id": "combustivel", "titulo": "Combustível", "ic": "bomba", "pergunta": "O combustível está subindo? Etanol ou gasolina?",
            "sinal": c["sinal"], "texto": fuel_text(c) if c["n"] >= 2 else "",
            "vazio": "" if c["n"] >= 2 else "O gráfico aparece com 2 meses de preços da ANP.",
            "desenho": rows([month_label(x["mes"]) for x in ms], [([x[p] for x in ms], color) for p, _, color in COMB_PRODUCTS], **screen),
            "numbers": _by_month(ms, lambda x: ", ".join(f"{name} {brl(x[p])}" for p, name, _ in COMB_PRODUCTS if x[p])),
            "legenda": [(color, name) for _, name, color in COMB_PRODUCTS],
            "nota": "A média dos postos pesquisados pela ANP" + (f" em {c['cidade']}" if c["cidade"] else "") + ", por mês."})
    return out


def data(paid_items, day_prices, expenses, rep_items, purchases, today, comb=None, item_list=None, restock_time=0, store_kind=None, to_restock=0, ethanol_limit=ethanol.ETHANOL_LIMIT):
    """Tudo o que a tela, o relatório, o PDF e o CorrerIA mostram. comb: None com os Postos desligados (o gráfico some); lista: os itens da
    lista com o mais barato (o Mostrar itens); store_kind: o tipo de cada loja dos gastos; para_repor: quantos o Para repor do Agora
    mostra; hora_de_repor: os que já estão na hora e fora da lista (o sensor e o indicador do CorrerIA)."""
    comps = comparisons(paid_items, day_prices)
    d = {"em": today, "pago": paid_above(comps, today), "economia": economia(comps, today), "gasto": expense(expenses, today, store_kind),
         "cesta": basket_br(day_prices, rep_items, purchases, today),
         "reposicao": restock(rep_items, purchases), "combustivel": fuel(comb, today, ethanol_limit) if comb is not None else None,
         "lista": item_list or [], "hora_de_repor": restock_time, "para_repor": to_restock}
    d["blocos"] = blocks(d)
    d["resumo"] = summary(d)
    return d


def summary(d):
    """Os números do alto: [(nome, valor, sinal, ícone, a linha pequena)]. Cada um com o ícone do assunto (o do gráfico dele), na tela e no
    PDF, e o
     Para repor com o nome e a conta do Agora."""
    g, p, e = d["gasto"], d["pago"], d["economia"]
    out = [("Gasto no mês", brl(g["atual"], 0), "neutro", "seta", ""),
           ("Pago a mais", brl(p["acima"]) if p["n"] else "—", p["sinal"], "cesta", "em 3 meses"),
           ("Economia", brl(e["v90"]) if e["n90"] else "—", e["sinal"], "porco", "em 3 meses"),
           ("Para repor", f"{d['para_repor']} {'item' if d['para_repor'] == 1 else 'itens'}", "neutro", "repor", "")]
    if d.get("combustivel") and d["combustivel"]["gasolina"]:
        out.append(("Gasolina", brl(d["combustivel"]["gasolina"]), d["combustivel"]["sinal"], "bomba", ""))
    return out


def _in_range(wid):
    """A largura pedida pela página, em px, dentro do que faz sentido; sem ela, None."""
    v = num(wid)
    return round(min(max(v, 200), 2400)) if v else None


def to_screen(d, wid=None, full_screen=None):
    """O que a página recebe: os números, os blocos com o SVG pronto e os itens. larg: a largura do desenho no cartão; cheia: a
    do cartão que sobra sozinho na última linha (no computador, em linhas de dois), que vai no svg_cheia."""
    wid, full_screen = _in_range(wid) or W, _in_range(full_screen)
    drawing = lambda b: svg(b["desenho"], spoken(b)) if b["desenho"] and not b["vazio"] else ""  # noqa: E731
    bs = [{k: b[k] for k in ("id", "titulo", "ic", "pergunta", "sinal", "texto", "vazio", "legenda", "nota")} | {"svg": drawing(b)} for b in blocks(d, wid, FONT)]
    if full_screen:
        for b, c in zip(bs, blocks(d, full_screen, FONT)):
            b["svg_cheia"] = drawing(c)
    return {"em": d["em"], "resumo": [{"nome": n, "valor": v, "sinal": s, "ic": ic, "sub": sub} for n, v, s, ic, sub in d["resumo"]],
            "blocos": bs, "itens": d["lista"]}


# ---------------------------------------------------------------- a Ordem dos cartões da tela Gráficos

# Os cartões da tela Gráficos, na ordem de fábrica (a do blocos; o CARTOES da tela). A configuração guarda a ordem da casa (graficos_ordem;
# vazia, esta) e os escondidos (graficos_ocultos), os mesmos em todo aparelho. O Relatório tem a dele (relatorio_ordem e relatorio_ocultos),
# com os números e os itens, e o PDF sai nela. Um cartão novo entra aqui e na tela.
CARD_GRAPHS = ("pago_acima", "economia", "gasto", "inflacao", "reposicao", "combustivel")
REL_CARDS = ("numeros", *CARD_GRAPHS, "itens")
CARDS = {"graficos": CARD_GRAPHS, "relatorio": REL_CARDS}


def chart_cards(item_list, all_items=CARD_GRAPHS):
    """Os ids guardados que existem, sem repetir (um desconhecido sai)."""
    return list(dict.fromkeys(x for x in item_list if isinstance(x, str) and x in all_items)) if isinstance(item_list, list) else []


def charts_order(saves, all_items=CARD_GRAPHS):
    """A ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim. Igual ao cards_order da tela."""
    stays = chart_cards(saves, all_items)
    return stays + [x for x in all_items if x not in stays]


def cards_to_show(cfg, screen="graficos", all_items=None):
    """Os cartões dos Gráficos (ou do Relatório) na ordem da casa, sem os escondidos (um novo entra ligado; o cards_to_show do
    painel)."""
    c, all_items = cfg if isinstance(cfg, dict) else {}, all_items or CARDS[screen]
    hidden_items = set(chart_cards(c.get(f"{screen}_ocultos"), all_items))
    return [x for x in charts_order(c.get(f"{screen}_ordem"), all_items) if x not in hidden_items]


def order_to_store(item_list, all_items=CARD_GRAPHS):
    """O que vai para o graficos_ordem e o relatorio_ordem: só os que existem; a ordem de sempre fica vazia (assim um cartão novo
    vai para o lugar dele na ordem de sempre, não para o fim)."""
    order = chart_cards(item_list, all_items)
    return [] if charts_order(order, all_items) == list(all_items) else order


# ---------------------------------------------------------------- o CorrerIA: a ferramenta indicadores

def indicators(d, with_charts=False):
    """Para a ferramenta `indicadores` (o formato do CorrerIA): {app, em, itens, mensal[, graficos]}."""
    g, p, e, r, c = d["gasto"], d["pago"], d["economia"], d["reposicao"], d.get("combustivel")
    items = [
        {"id": "gasto_mes", "titulo": "Gasto no mês", "valor": round(g["atual"], 2), "unidade": "R$", "sinal": g["sinal"], "detalhe": expense_text(g)},
        {"id": "pago_acima", "titulo": "Pago acima do menor preço (3 meses)", "valor": p["acima"], "unidade": "R$", "sinal": p["sinal"],
         "detalhe": paid_text(p)},
        {"id": "economia", "titulo": "Economia de verdade (3 meses)", "valor": e["v90"], "unidade": "R$", "sinal": e["sinal"], "detalhe": economy_text(e)},
        {"id": "repor_antes", "titulo": "Itens que acabam antes do previsto", "valor": len(r["antes"]), "unidade": "itens",
         "sinal": "ruim" if r["antes"] else "bom" if r["n"] else "neutro", "detalhe": restock_text(r) or "Sem itens da Reposição com 2 compras"},
        {"id": "hora_de_repor", "titulo": "Hora de repor", "valor": d["hora_de_repor"], "unidade": "itens", "sinal": "neutro",
         "detalhe": "Itens da Reposição que já estão na hora e não estão na lista"},
    ]
    x = d.get("cesta")
    if x is not None:
        items.append({"id": "inflacao_casa_pct", "titulo": f"A inflação da sua casa (em {_basket_time(x)})", "valor": x["pct"], "unidade": "%",
                      "sinal": x["sinal"], "detalhe": basket_text(x)})
    if c is not None and c["gasolina"]:
        items.append({"id": "gasolina", "titulo": "Gasolina", "valor": round(c["gasolina"], 2), "unidade": "R$/L", "sinal": c["sinal"],
                      "detalhe": fuel_text(c)})
    monthly = []
    for k, m in enumerate(g["meses"]):
        x = {"mes": m["mes"]}
        if m["total"]:
            x["gasto_mes"] = m["total"]
        for t in EXPENSE_KINDS:  # O mercado e a farmácia do Orçamento × realizado do CorrerIA (e o pet shop)
            if (m.get("tipos") or {}).get(t):
                x[t] = m["tipos"][t]
        if p["meses"][k]["n"]:
            x["pago_acima"] = p["meses"][k]["acima"]
        if e["meses"][k]["n"]:
            x["economia"] = e["meses"][k]["valor"]
        if c is not None and c["meses"][k]["gasolina"]:
            x["gasolina"] = round(c["meses"][k]["gasolina"], 2)
        if len(x) > 1:
            monthly.append(x)
    out = {"app": "economia", "em": d["em"], "itens": items, "mensal": monthly}
    if with_charts:
        out["graficos"] = compact_charts(d)
    return out


def compact_charts(d):
    """Os números de cada gráfico, curtos (até 24 pontos por série), para as análises da conversa."""
    g, p, e, r, c = d["gasto"], d["pago"], d["economia"], d["reposicao"], d.get("combustivel")
    out = [
        {"id": "pago_acima", "titulo": "Pago acima do menor preço", "pergunta": "Você está pagando o menor preço?", "sinal": p["sinal"],
         "serie": [{"mes": x["mes"], "compras": x["n"], "no_menor": x["no_menor"], "acima": x["acima"]} for x in p["meses"] if x["n"]][-24:]},
        {"id": "economia", "titulo": "Economia de verdade", "pergunta": "Quanto economizou contra a média das lojas?", "sinal": e["sinal"],
         "serie": [{"mes": x["mes"], "valor": x["valor"]} for x in e["meses"] if x["n"]][-24:]},
        {"id": "gasto", "titulo": "Gasto por mês e por loja", "pergunta": "Está gastando mais ou menos?", "sinal": g["sinal"],
         "serie": [{"mes": x["mes"], "total": x["total"], **({"lojas": {k: v for k, v in x["lojas"].items() if v}} if any(x["lojas"].values()) else {}),
                    **({"outras": x["outras"]} if x["outras"] else {})} for x in g["meses"] if x["total"]][-24:]},
        {"id": "reposicao", "titulo": "Reposição: real × planejada", "pergunta": "Os itens duram o previsto?", "sinal": r["sinal"],
         "serie": [{"item": x["nome"], "real_dias": x["real"], "planejado_dias": x["plano"]} for x in r["itens"]][:24]},
    ]
    if d.get("cesta") is not None:
        x = d["cesta"]
        out.append({"id": "inflacao", "titulo": "A inflação da sua casa", "pergunta": "A lista de sempre está mais cara?", "sinal": x["sinal"],
                    "serie": [{"mes": m["mes"], "desde_o_comeco_pct": m["pct"]} for m in x["meses"] if m["pct"] is not None]})
    if c is not None:
        out.append({"id": "combustivel", "titulo": "Combustível", "pergunta": "O combustível está subindo?", "sinal": c["sinal"],
                    "serie": [{"mes": x["mes"], **{k: round(x[k], 2) for k, _, _ in COMB_PRODUCTS if x[k]}} for x in c["meses"] if x["gasolina"] or x["etanol"]][-24:]})
    return out


# ---------------------------------------------------------------- o PDF (sempre claro, A4 em pé)
PDF_TXT, PDF_MUTED, PDF_LIN = (0.08, 0.10, 0.13), (0.36, 0.40, 0.45), (0.85, 0.87, 0.90)
PAY_SLIP = "M6 5h20v22.5l-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2z"  # o ícone do app (32 x 32)


def file_name(d):
    return f"economia-relatorio-{d['em']}.pdf"


def _app_icon(doc, x, y, size, color):
    """O ícone do app (o recibo na cor do app, a barra em cima e o %, em escuro como na tela), numa caixa de 32."""
    s = size / 32
    doc.icon_name(x, y, size * 24 / 32, f'<path d="{PAY_SLIP}" fill="#000"/>', color, 0.01)
    doc.rectangle(x + 3 * s, y + 2.5 * s, 26 * s, 4 * s, background=PDF_TXT, radius=2 * s)
    for (a, b, c) in ((9, 10.5, 16), (9, 13.5, 14), (20.5, 10.5, 23), (19.5, 13.5, 23)):
        doc.row(x + a * s, y + b * s, x + c * s, y + b * s, PDF_TXT, 1.6 * s)
    doc.text(x + 16 * s, y + 24.6 * s, "%", 10.5 * s, True, PDF_TXT, "centro")


def generate_pdf(d, color="#8BD45F", items=False, when="", ink=None, card_list=REL_CARDS):
    """O Relatório em PDF (A4 em pé, sempre claro): o cartão do alto e, na ordem de cartoes (o cards_to_show), os números, os gráficos
    e, com o Mostrar itens, a lista com o mais barato. cor: a cheia, das faixas e das barras; tinta: a da letra, que se lê no branco (sem
    ela, a cheia escurecida)."""
    doc = pdf.Document("Relatório · EconomIA", author="EconomIA")
    COLOR = pdf.rgb_color(color)
    INK = pdf.rgb_color(ink) if ink else tuple(c * 0.55 for c in COLOR)

    def hue(a, c=COLOR):
        return tuple(1 - a * (1 - x) for x in c)

    def straight(t):  # numa linha só, o espaço comum (a largura do que não quebra é outra no pdf.py)
        return str(t).replace("\u00a0", " ")

    M = 36
    W_ = doc.page_width - 2 * M
    DIR, END = M + W_, doc.page_height - 62
    n_items = len(d["lista"])
    row = f"{n_items} {'item' if n_items == 1 else 'itens'} na lista" + (f" · {when}" if when else "")

    def sheet():  # a outra folha: de que relatório é e onde o resto começa
        doc.add_new_page()
        with doc.artifact():
            doc.text(M, 42, "Relatório · EconomIA", 9, False, PDF_MUTED)
        return 72

    def numbers(y):
        if y + 64 > END:
            y = sheet()
        rs = d["resumo"]
        by = min(len(rs), 5)
        wid = (W_ - 8 * (by - 1)) / by
        for k, (n, v, s, ic, sub) in enumerate(rs[:5]):
            x = M + k * (wid + 8)
            doc.rectangle(x, y, wid, 64, border=PDF_LIN, radius=8)
            bad = pdf.rgb_color(PDF_COLOR["ruim"])
            doc.board_icon(x + 9, y + 8, 17, ICON_SET[ic], bad if s == "ruim" else INK, hue(0.14, bad if s == "ruim" else COLOR))
            with doc.tag("P"):
                doc.text(x + 31, y + 20, pdf.cut(n, wid - 36, 8), 8, False, PDF_TXT)
                doc.text(x + 10, y + 43, pdf.cut(straight(v), wid - 20, 14, True), 14, True,
                          bad if s == "ruim" else pdf.rgb_color(PDF_COLOR["bom"]) if s == "bom" else PDF_TXT)
                if sub:
                    doc.text(x + 10, y + 55, sub, 7.5, False, PDF_MUTED)
        return y + 64 + 22

    def empty(b):  # A frase inteira, em até três linhas (acabava em «…»)
        return pdf.break_text(b["vazio"], W_, 9.5)[:3]

    def top_edge(b):
        body = 3 + 13 * len(empty(b)) if b["vazio"] or not b["desenho"] else b["desenho"]["h"] + (16 if b["legenda"] else 0)
        return 30 + (13 * len(pdf.break_text(b["texto"], W_, 9.5)[:3]) if b["texto"] else 0) + body + 28

    def chart(b, y):
        if y + top_edge(b) > END:
            y = sheet()
        doc.board_icon(M, y - 13, 18, ICON_SET.get(b["ic"], ICON_SET["lista"]), INK, hue(0.14))
        doc.text(M + 25, y, b["titulo"], 12.5, True, PDF_TXT, tag="H2")
        if b["sinal"] in SIGNAL_TXT and not b["vazio"]:
            doc.text(DIR, y, SIGNAL_TXT[b["sinal"]], 9.5, True, pdf.rgb_color(PDF_COLOR[b["sinal"]]), "direita")
        doc.row(M, y + 6, DIR, y + 6, COLOR, 1.4)
        y += 22
        if b["texto"]:
            with doc.tag("P"):
                for t in pdf.break_text(b["texto"], W_, 9.5)[:3]:
                    doc.text(M, y, t, 9.5, False, PDF_TXT)
                    y += 13
            y += 2
        if b["vazio"] or not b["desenho"]:
            with doc.tag("P"):
                for t in empty(b):
                    doc.text(M, y + 6, t, 9.5, False, PDF_MUTED)
                    y += 13
            y += 3
        else:
            no_pdf(doc, b, M, y, COLOR, INK)
            y += b["desenho"]["h"]
            lx = M
            for c, t in b["legenda"]:
                doc.rectangle(lx, y + 4, 8, 8, background=rgb(c, COLOR, INK), radius=2)
                with doc.artifact():  # a legenda das cores
                    doc.text(lx + 12, y + 11, t, 8.5, False, PDF_MUTED)
                lx += 24 + pdf.width(t, 8.5)
            y += 16
        with doc.tag("P"):
            for t in pdf.break_text(b["nota"], W_, 7.5)[:2]:
                doc.text(M, y + 8, t, 7.5, False, PDF_MUTED)
                y += 10
        return y + 22

    def item_list(y):
        if y + 60 > END:
            y = sheet()
        doc.board_icon(M, y - 13, 18, ICON_SET["lista"], INK, hue(0.14))
        doc.text(M + 25, y, "Itens", 12.5, True, PDF_TXT, tag="H2")
        doc.row(M, y + 6, DIR, y + 6, COLOR, 1.4)
        y += 24
        cols = [(M + 4, "Item", "esquerda"), (M + W_ * 0.55, "Mais barato", "esquerda"), (DIR - 4, "Preço", "direita")]
        doc.begin("Table")
        with doc.tag("TR", cell="TH"):
            for cx, t, al in cols:
                doc.text(cx, y, t.upper(), 7.5, True, PDF_MUTED, al)
        for i in d["lista"]:
            y += 16
            if y > END:
                y = sheet()
            doc.begin("TR")
            doc.text(M + 4, y, pdf.cut(i.get("produto", ""), W_ * 0.5, 9), 9, False, PDF_TXT)
            v = str(i.get("visto") or "")  # O dia do preço que não veio na última busca
            v = f" · visto em {v[8:10]}/{v[5:7]}" if v else ""
            doc.text(M + W_ * 0.55, y, pdf.cut(i.get("loja") or "—", W_ * 0.34 - pdf.width(v, 9), 9) + v, 9, False, PDF_MUTED)
            doc.text(DIR - 4, y, straight(brl(i["preco"])) if num(i.get("preco")) else "sem preço", 9, False, PDF_TXT, "direita")
            doc.end()
        doc.end()
        return y + 35  # o próximo cartão, a 22 do fim da última linha (a letra dele fica 13 embaixo do alto)

    y, start = [pdf_parts.top_edge(doc, M, W_, COLOR, INK, "Econom", "compras", "Relatório", [row], _app_icon) + 14] * 2

    def title(y):  # logo embaixo do cartão do alto: o quadro do ícone sobe 13 acima da letra (os números começam no y)
        return y + 13 if y == start else y
    bs = {b["id"]: b for b in blocks(d, W_)}
    for c in card_list:
        if c == "numeros":
            y = numbers(y)
        elif c in bs:
            y = chart(bs[c], title(y))
        elif c == "itens" and items and d["lista"]:
            y = item_list(title(y))
    if y == start:
        doc.text(M, y + 12, "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", 9.5, False, PDF_MUTED)
    pdf_parts.foot(doc, M, DIR, COLOR, INK, 30)
    return doc.bytes()
