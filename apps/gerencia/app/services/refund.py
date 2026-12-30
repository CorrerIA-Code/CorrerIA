"""O reembolso que falta cair. A despesa guarda o `reembolso`: {"a": quem devolve (plano, empresa, pessoa ou outro), "nome": de quem, na
pessoa e no outro, "espera": quanto deve voltar, quando não é tudo, "prazo": em quantos dias (0: sem prazo; no plano, só o do contrato), "pedido": o dia do Já pedi,
"entrada": o id do recebimento que fechou, "voltou": quanto dele, quando não é todo, "ok": o dia em que fechou, "desistiu": o dia do Não
vai voltar}.

No fixo, só o começo (a, nome, espera, prazo) e o "desde" (AAAA-MM): cada mês pago, ou comprado no cartão, é um reembolso; o mês que tem
o seu (ou None, que é não pedir) vale por si. Nas parcelas de uma compra, o mesmo em todas: o reembolso é do gasto inteiro. As mesmas
contas da tela (refund_of, reembolsos, entradasReembolso e refund_notices).

O prazo do plano de saúde é o da ANS, contado do pedido: vem da tabela de app/tables ou da mais nova que o data/tables.py baixou, e a pessoa pode pôr o do
contrato dela."""
import json
import math
import os
import re

from services import calc

TO_WHOM = {"plano": "Plano de saúde", "empresa": "Empresa", "pessoa": "Uma pessoa", "outro": "Outro"}
DUE_DATE = 30  # o que a tela propõe para quem não é o plano
DUE_DATE_MAX = 365
DAYS_LEFT = 7  # sem pedir há tantos dias, entra nos Avisos
CATEGORY = "c-reembolso"
NO_CATEGORY = ("", None, "c-outros-receb")
OF_RECURRING = ("a", "nome", "espera", "prazo")


def check_table(data):
    """Confere a tabela do plano de saúde ({"reembolso": em quantos dias}); levanta ValueError."""
    days = data.get("reembolso") if isinstance(data, dict) else None
    if type(days) is not int or not 1 <= days <= DUE_DATE_MAX:
        raise ValueError("plano de saúde: o prazo do reembolso")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "health-plan.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    global _table
    _table = data


def plan_days():
    return _table["reembolso"]


def _name(x):
    return " ".join(str(x or "").split())[:60]


def _day(x):
    return x if isinstance(x, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) and calc.parse_data(x) else ""


def _value(x):
    v = calc.num(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0
    return round(v, 2) if 0 < v < 1e9 else 0


def virtual(l):
    """O mês de um fixo ainda não lançado."""
    return bool(l.get("virtual")) or bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))


def clear_one(x, recurring=False):
    """O reembolso com os campos certos, ou None."""
    if not isinstance(x, dict) or x.get("a") not in TO_WHOM:
        return None
    o = {"a": x["a"]}
    if x["a"] in ("pessoa", "outro") and _name(x.get("nome")):
        o["nome"] = _name(x["nome"])
    if _value(x.get("espera")):
        o["espera"] = _value(x["espera"])
    p, plan_data = x.get("prazo"), x["a"] == "plano"
    if isinstance(p, (int, float)) and not isinstance(p, bool) and plan_data <= p <= DUE_DATE_MAX:
        o["prazo"] = int(p)
    elif not plan_data:
        o["prazo"] = DUE_DATE
    if recurring:
        if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(x.get("desde") or "")):
            o["desde"] = x["desde"]
        return o
    if _day(x.get("pedido")):
        o["pedido"] = x["pedido"]
    if _day(x.get("desistiu")):
        o["desistiu"] = x["desistiu"]
    elif isinstance(x.get("entrada"), str) and x["entrada"] and _day(x.get("ok")):
        o.update(entrada=x["entrada"][:60], ok=x["ok"])
        if _value(x.get("voltou")):
            o["voltou"] = _value(x["voltou"])
    return o


def _is_valid(l):
    return l.get("tipo") != "receita" and not l.get("aporte") and not l.get("ajuste")


def clear(d):
    """Os reembolsos dos dados que chegam: os campos certos, só em despesa, e o que perdeu a entrada volta a esperar."""
    enter_all = {l.get("id") for l in d.get("lancamentos", []) if isinstance(l, dict) and l.get("tipo") == "receita" and not l.get("pulado")}
    for recurring, ls in ((False, d.get("lancamentos", [])), (True, d.get("recorrencias", []))):
        for l in ls:
            if not isinstance(l, dict) or "reembolso" not in l:
                continue
            x = clear_one(l["reembolso"], recurring) if _is_valid(l) else None
            if x and x.get("entrada") and x["entrada"] not in enter_all:
                x = {k: v for k, v in x.items() if k not in ("entrada", "voltou", "ok")}
            if x or not recurring and l["reembolso"] is None and l.get("recorrencia"):
                l["reembolso"] = x
            else:
                del l["reembolso"]


def clean_settings(aj):
    aj["reembolsos"] = aj.get("reembolsos") is True


def is_enabled(d):
    return (d.get("ajustes") or {}).get("reembolsos") is True


def refund_of(l, recs):
    """O que vale para o lançamento: o dele ou, do mês em que começou para a frente, o do fixo."""
    if "reembolso" in l and not virtual(l):
        return l["reembolso"] if isinstance(l["reembolso"], dict) else None
    x = (recs.get(l.get("recorrencia")) or {}).get("reembolso")
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    return {k: x[k] for k in OF_RECURRING if k in x} if isinstance(x, dict) and ym >= str(x.get("desde") or "") else None


def who(x):
    return x.get("nome") or TO_WHOM.get(x.get("a"), "Outro")


def due_date(x):
    return int(calc.num(x.get("prazo"), _table["reembolso"] if x.get("a") == "plano" else DUE_DATE))


def _candidates(d, today):
    recs, day = {r.get("id"): r for r in d.get("recorrencias", [])}, today.isoformat()
    ls = [l for l in d.get("lancamentos", []) if not l.get("pulado") and _is_valid(l)]
    done = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    for r in d.get("recorrencias", []):  # o fixo no cartão não é lançado mês a mês
        ym = str((r.get("reembolso") or {}).get("desde") or "")
        if not (r.get("cartao") and _is_valid(r) and re.fullmatch(r"\d{4}-\d{2}", ym)):
            continue
        while ym <= calc._ym_plus(day[:7], 1):
            if calc.active_in(r, ym) and (r.get("id"), ym) not in done:
                l = {**r, "data": calc.recurring_date_ym(r, ym).isoformat(), "pago": False, "recorrencia": r.get("id"), "competencia": ym,
                     "id": f"v:{r.get('id')}:{ym}", "virtual": True}
                if l["data"] <= day:
                    ls.append(l)
            ym = calc._ym_plus(ym, 1)
    return recs, ls


def items(d, today):
    """[{id, ids, data, nome, valor, espera, quem, estado, dias, prazo, passou, ...}], um por gasto (as parcelas juntas). estado: pagar (o
    gasto ainda vai ser pago), pedir, pedido, caiu ou desistiu. Primeiro o que passou do prazo, depois o que falta pedir, o pedido e o
    que falta pagar, do mais antigo ao mais novo; no fim os fechados, do mais novo ao mais antigo."""
    recs, ls = _candidates(d, today)
    enter_all, day, together_list = {l.get("id"): l for l in d.get("lancamentos", []) if l.get("tipo") == "receita"}, today.isoformat(), {}
    for l in ls:
        x = refund_of(l, recs)
        data = str(l.get("data") or "")[:10]
        done = bool(l.get("pago") or l.get("cartao") and data <= day)
        if not x or not calc.parse_data(data) or not (done or l.get("reembolso") and not l.get("virtual")):
            continue
        together_list.setdefault(l.get("grupo") or l.get("id"), []).append((data, str(l.get("id")), done, l, x))
    out = []
    for g in together_list.values():
        g.sort(key=lambda t: t[:2])
        data, lid, _f, l, x = g[0]
        value = round(sum(calc.num(t[3].get("valor")) for t in g), 2)
        i = {"id": lid, "ids": [t[1] for t in g], "data": data, "nome": str(l.get("descricao") or "").strip(), "valor": value,
             "espera": x.get("espera") or value, "quem": who(x), "x": x, "prazo": due_date(x), "dias": 0, "passou": False, "voltou": 0, "dia": data}
        if x.get("desistiu"):
            i.update(estado="desistiu", dia=x["desistiu"])
        elif x.get("entrada") in enter_all and x.get("ok"):
            e = calc.num(enter_all[x["entrada"]].get("valor"))
            i.update(estado="caiu", dia=x["ok"], voltou=round(min(x.get("voltou") or e, e), 2))
        elif x.get("pedido"):
            i.update(estado="pedido", dia=x["pedido"], dias=max(0, (today - calc.parse_data(x["pedido"])).days))
            i["passou"] = 0 < i["prazo"] < i["dias"]
        elif any(t[2] for t in g):
            i.update(estado="pedir", dias=max(0, (today - calc.parse_data(data)).days))
        else:
            i["estado"] = "pagar"
        out.append(i)
    order = {"pedir": 1, "pedido": 2, "pagar": 3, "caiu": 4, "desistiu": 4}
    out.sort(key=lambda i: (i["dia"], i["id"]))
    closed = [i for i in out if order[i["estado"]] == 4]
    return sorted((i for i in out if order[i["estado"]] < 4), key=lambda i: 0 if i["passou"] else order[i["estado"]]) + closed[::-1]


def open_items(d, today):
    return [i for i in items(d, today) if i["estado"] not in ("caiu", "desistiu")]


def used(item_list, outside=None):
    """{id da entrada: quanto dela já fechou reembolsos}, sem o reembolso `fora`."""
    u = {}
    for i in item_list:
        if i["estado"] == "caiu" and i["id"] != outside:
            u[i["x"]["entrada"]] = round(u.get(i["x"]["entrada"], 0) + i["voltou"], 2)
    return u


def _words(t):
    return [p for p in re.split(r"[^a-z0-9]+", calc._strip_accent(t)) if len(p) > 3]


def inputs(d, i, today):
    """[{id, data, nome, valor, livre, sugere}]: os recebimentos que podem ser o reembolso, do mais parecido ao menos. O valor quase nunca
    é igual ao pago: a pessoa escolhe, e nada fecha sozinho."""
    already, day, names, out = used(items(d, today), i["id"]), today.isoformat(), set(_words(i["quem"])), []
    for l in d.get("lancamentos", []):
        data = str(l.get("data") or "")[:10]
        if (l.get("tipo") != "receita" or l.get("pulado") or l.get("ajuste") or l.get("dif_fatura") or not (l.get("pago") or l.get("cartao"))
                or not i["data"] <= data <= day):
            continue
        value = round(calc.num(l.get("valor")), 2)
        free = round(value - already.get(l.get("id"), 0), 2)
        if free <= 0:
            continue
        ps = _words(l.get("descricao"))
        p = abs(free - i["espera"]) / max(free, i["espera"])
        p -= 0.5 if l.get("categoria") == CATEGORY else 0
        p -= 0.3 if any(t.startswith("reembols") or t in names for t in ps) else 0
        out.append({"id": l.get("id"), "data": data, "nome": str(l.get("descricao") or "").strip(), "valor": value, "livre": free,
                    "sugere": min(free, i["valor"]), "pontos": math.floor(p * 10000 + 0.5)})
    out.sort(key=lambda e: str(e["id"]))
    out.sort(key=lambda e: e["data"], reverse=True)
    return sorted(out, key=lambda e: e["pontos"])


def ha(days):
    return "hoje" if days <= 0 else "ontem" if days == 1 else f"há {days} dias"


def written_state(i):
    """A linha de estado da tela."""
    if i["estado"] == "pagar":
        return "Falta pagar o gasto"
    if i["estado"] == "pedir":
        return "Falta pedir"
    if i["estado"] == "pedido":
        return f"Pedido {ha(i['dias'])}"
    return "Não vai voltar" if i["estado"] == "desistiu" else f"Voltou {calc.fmt_brl(i['voltou'])}"


def notices(d, today):
    """[{id, titulo, texto, n, valor}]: o que pede ação, uma linha para cada coisa: o prazo que passou e o que falta pedir."""
    if not is_enabled(d):
        return []
    ls, out = open_items(d, today), []
    passed = [i for i in ls if i["passou"]]
    missing = [i for i in ls if i["estado"] == "pedir" and i["dias"] >= DAYS_LEFT]
    if passed:
        i = passed[0]
        out.append({"id": "reembolso:prazo", "n": len(passed), "valor": round(sum(x["espera"] for x in passed), 2),
                    "titulo": "Um reembolso passou do prazo" if len(passed) == 1 else f"{len(passed)} reembolsos passaram do prazo",
                    "texto": f"{i['nome']} · {i['quem']} · pedido {ha(i['dias'])}" if len(passed) == 1 else ", ".join(x["nome"] for x in passed)})
    if missing:
        i = missing[0]
        out.append({"id": "reembolso:pedir", "n": len(missing), "valor": round(sum(x["espera"] for x in missing), 2),
                    "titulo": "Falta pedir um reembolso" if len(missing) == 1 else f"Falta pedir {len(missing)} reembolsos",
                    "texto": f"{i['nome']} · {i['quem']} · gasto {ha(i['dias'])}" if len(missing) == 1 else ", ".join(x["nome"] for x in missing)})
    return out


def laps(d, today):
    """{id do lançamento: quanto voltou dele}: numa compra em parcelas, cada uma com a parte dela, e a soma é o que voltou."""
    out, by_id = {}, {l.get("id"): calc.num(l.get("valor")) for l in d.get("lancamentos", [])}
    for i in items(d, today):
        if i["estado"] != "caiu":
            continue
        cents, total, before = round(min(i["voltou"], i["valor"]) * 100), 0, 0
        for k in i["ids"]:
            total += by_id.get(k, 0)
            until = math.floor(cents * total / i["valor"] + 0.5) if i["valor"] else 0
            out[k], before = (until - before) / 100, until
    return out


def outward(i, d=None, today=None):
    """Um reembolso para o CorrerIA (com d, as entradas que podem ser ele)."""
    o = {"id": i["id"], "gasto": i["nome"], "data": i["data"], "valor": i["valor"], "de_quem": i["quem"], "situacao": written_state(i)}
    if i["estado"] in ("caiu", "desistiu"):
        return {**o, "fechado_em": i["dia"], **({"voltou": i["voltou"], "entrada": i["x"]["entrada"]} if i["estado"] == "caiu" else {})}
    o["espera"] = i["espera"]
    if i["estado"] == "pedir":
        o["dias_desde_o_gasto"] = i["dias"]
    if i["estado"] == "pedido":
        o.update(pedido_em=i["dia"], passou_do_prazo=i["passou"])
    if i["prazo"]:
        o["prazo_dias"] = i["prazo"]
    if d is not None and i["estado"] != "pagar":
        es = inputs(d, i, today)[:5]
        if es:
            o["entradas_que_podem_ser"] = [{k: e[k] for k in ("id", "data", "nome", "valor", "livre")} for e in es]
    return o


def text(d, today, closed=False):
    if not is_enabled(d):
        return {"reembolsos": [], "aviso": "Reembolsos está desligado em Mais › Configurações › Opções › Fluxo de caixa."}
    ls = items(d, today)
    alive_items = [i for i in ls if i["estado"] not in ("caiu", "desistiu")]
    o = {"falta_cair": round(sum(i["espera"] for i in alive_items), 2), "reembolsos": [outward(i, d, today) for i in alive_items[:40]]}
    if closed:
        o["fechados"] = [outward(i) for i in ls if i not in alive_items][:40]
    return {**o, **({} if alive_items else {"aviso": "Nenhum reembolso falta cair."})}
