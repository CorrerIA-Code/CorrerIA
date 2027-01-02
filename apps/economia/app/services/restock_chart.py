"""O gráfico Reposição: real × planejada, dos Gráficos, do Relatório e da IA: a conta, a frase e o desenho."""
import math
import unicodedata
from datetime import date

from matching import same_item
from shared import pdf, pdf_parts

RESTOCK_BEFORE, RESTOCK_AFTER = 0.75, 1.33  # o real ÷ o planejado
RESTOCK_MAX = 8  # os que batem entram até aqui; os que não batem aparecem todos
UNIT_DAYS = {"dia": 1, "semana": 7, "mes": 30.44}
SHEET_ROWS = 20  # quantos cabem numa folha do PDF


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _data_ok(d):
    try:
        date.fromisoformat(str(d))
        return len(str(d)) == 10
    except ValueError:
        return False


def _merge_all(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


def _purchases_of(name, purchases):
    """O que há deste item, pelo nome: o igual ou o único que é ele. O que só pode ser (o Leite de coco, para o Leite) não entra na conta."""
    names = list(purchases)
    answer, found = same_item.find(name or "", names)
    return purchases[names[found[0]]] if answer == same_item.SAME and len(found) == 1 else []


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
        rows.append({"nome": str(r.get("nome")), "real": int(pdf_parts.half_up(real)), "plano": int(pdf_parts.half_up(plan_data)), "compras": len(cs),
                       "estado": "antes" if q < RESTOCK_BEFORE else "depois" if q > RESTOCK_AFTER else "ok", "q": q})
    order = {"antes": 0, "depois": 1, "ok": 2}
    rows.sort(key=lambda x: (order[x["estado"]], -abs(math.log(max(x["q"], 0.01))), norm(x["nome"])))
    before = [x["nome"] for x in rows if x["estado"] == "antes"]
    after = [x["nome"] for x in rows if x["estado"] == "depois"]
    signal = "neutro" if not rows else "ruim" if before else "neutro" if after else "bom"
    return {"itens": rows[:max(RESTOCK_MAX, len(before) + len(after))], "n": len(rows), "antes": before, "depois": after, "sinal": signal}


def restock_text(r):
    if not r["n"]:
        return ""
    said = []
    for names, one, many, do in ((r["antes"], "acaba antes", "acabam antes", "diminua"), (r["depois"], "dura mais", "duram mais", "aumente")):
        n = len(names)
        if n:
            what = "do previsto" if do == "diminua" else "que o previsto"
            said.append(f"{', '.join(names[:3]) + ' e mais ' + str(n - 3) if n > 3 else _merge_all(names)} {one if n == 1 else many} {what}: {do} o intervalo na Reposição")
    return ". ".join(said) or "As compras batem com a Reposição"


def pairs(items, wid=600, letter=0):
    """A Reposição real × a planejada: uma linha por item, a barra do intervalo real (vermelha quando acaba antes) e a marca do planejado; à
    direita, os dias. A barra ocupa o que o nome e os dias mais largos deixam; o nome comprido vai para mais linhas, inteiro."""
    l_name, l_days, top = letter or 12, letter or 11, 4
    days = [f"{i['real']} de {i['plano']} d" for i in items]
    x0 = min(max([pdf.width(i["nome"], l_name) for i in items] + [0]), wid * 0.4) + 12
    x1 = wid - max([pdf.width(t, l_days, True) for t in days] + [0]) - 12
    mx = max([max(i["real"], i["plano"]) for i in items] + [1])
    f, y = [], top
    for k, i in enumerate(items):
        name = pdf.break_text(i["nome"], x0 - 8, l_name)
        line = l_name * 1.25
        lh = 26 + line * (len(name) - 1)
        yc = y + lh / 2
        y += lh
        for n, t in enumerate(name):
            f.append(("txt", 0, yc + 4 + (n - (len(name) - 1) / 2) * line, t, l_name, "txt", "esquerda", False))
        f.append(("ret", x0, yc - 5, x1 - x0, 10, "linha", 3, 1))
        w = (x1 - x0) * i["real"] / mx
        f.append(("ret", x0, yc - 5, max(2, w), 10, "ruim" if i["estado"] == "antes" else "a", 3, 1))
        xp = x0 + (x1 - x0) * i["plano"] / mx
        f.append(("lin", xp, yc - 9, xp, yc + 9, "txt", 2, False))
        f.append(("txt", wid, yc + 4, days[k], l_days, "ruim" if i["estado"] == "antes" else "mut", "direita", True))
    return {"w": wid, "h": y + 4, "formas": f}


def sheets(block, wid):
    """O gráfico em pedaços que cabem numa folha do PDF, cada um com o nome dele."""
    items = block.get("itens") or []
    n = math.ceil(len(items) / SHEET_ROWS)
    if n < 2:
        return [block]
    return [{**block, "titulo": f"{block['titulo']} ({k + 1} de {n})", "texto": "" if k else block["texto"], "desenho": pairs(items[k * SHEET_ROWS:(k + 1) * SHEET_ROWS], wid)}
            for k in range(n)]
