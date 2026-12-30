"""Guardar para as contas do ano: quanto separar por mês para o que não vence todo mês (IPVA, IPTU, seguro). Entram os fixos de despesa de
Todo ano ou de tantos em tantos meses, sem os aportes e o que já sai descontado de um recebimento. O que entra uma vez por ano (o 13º)
desconta da conta quando a pessoa marca, em ajustes.ano_conta; onde o dinheiro fica guardado é um investimento, em ajustes.ano_inv. As
mesmas contas do year_bills da tela."""
import math
from datetime import date

from services import calc

INPUTS_MAX = 20


def clean_settings(aj):
    aj["ano_inv"] = aj["ano_inv"][:40] if isinstance(aj.get("ano_inv"), str) else ""
    ids = aj.get("ano_conta") if isinstance(aj.get("ano_conta"), list) else []
    aj["ano_conta"] = list(dict.fromkeys(x for x in ids if isinstance(x, str) and 0 < len(x) <= 40))[:INPUTS_MAX]


def _net_pay(l):
    return round(calc.num(l.get("valor")) - sum(calc.num(x.get("valor")) for x in calc.discounts_of(l)), 2)


def next_one(r, done, today):
    """A próxima vez do fixo que falta pagar (ou receber), deste mês em diante; None quando ele já acabou."""
    ym = max(today.isoformat()[:7], str(r.get("inicio") or "9999-99")[:7])
    if ym > "9000":
        return None
    for k in range(max(12, calc.months_recurring(r)) + 1):
        m = calc._ym_plus(ym, k)
        if not calc.active_in(r, m):
            continue
        l = done.get((r.get("id"), m))
        if l and (l.get("pago") or l.get("pulado")):
            continue
        return {"fixo": r.get("id"), "id": l.get("id") if l else f"v:{r.get('id')}:{m}", "descricao": r.get("descricao") or "",
                "data": str(l.get("data") or "")[:10] if l else calc.recurring_date_ym(r, m).isoformat(),
                "valor": _net_pay(l or r), "meses": calc.months_recurring(r), "entra": r.get("tipo") == "receita"}
    return None


def _now_and_then(d, today, kind):
    done = {(l.get("recorrencia"), l.get("competencia")): l for l in d.get("lancamentos", []) if l.get("recorrencia")}
    out = [next_one(r, done, today) for r in d.get("recorrencias", [])
           if (r.get("tipo") == "receita") == (kind == "receita") and calc.months_recurring(r) > 1 and not r.get("aporte") and not r.get("vinculo")]
    return [x for x in out if x and x["valor"] > 0]


def inputs(d, today):
    """O que entra uma vez por ano (ou de tantos em tantos meses): o que pode ajudar nas contas."""
    return sorted(_now_and_then(d, today, "receita"), key=lambda x: (x["data"], x["descricao"]))


def where(d):
    aj = d.get("ajustes") or {}
    return next((i for i in d.get("investimentos", []) if aj.get("ano_inv") and i.get("id") == aj["ano_inv"] and i.get("titular") != "terceiros"), None)


def is_saving(d):
    """A casa já guarda para as contas do ano: escolheu onde o dinheiro fica."""
    return where(d) is not None


def summary(d, today=None):
    """None sem nenhuma conta do ano. mes: quanto guardar por mês; falta_mes: tirando o que os aportes para esse investimento
    já guardam, em reais inteiros."""
    today = today or date.today()
    accounts = _now_and_then(d, today, "despesa")
    if not accounts:
        return None
    marked_list = set((d.get("ajustes") or {}).get("ano_conta") or [])
    ents = [x for x in inputs(d, today) if x["fixo"] in marked_list]
    items = sorted(accounts + ents, key=lambda x: (x["data"], not x["entra"], x["descricao"]))
    by_month = lambda l: sum(x["valor"] / x["meses"] for x in l)  # noqa: E731
    month = round(max(0.0, by_month(accounts) - by_month(ents)), 2)
    inv, kept, stashes = where(d), 0.0, 0.0
    if inv:
        kept = round(calc.today_value(inv, d.get("indices", {}), calc.fix_values(d), today), 2)
        ym = today.isoformat()[:7]
        stashes = round(sum(calc.num(r.get("valor")) / calc.months_recurring(r) for r in d.get("recorrencias", [])
                           if r.get("aporte") and r.get("investimento") == inv.get("id") and (not r.get("fim") or r["fim"] >= ym)), 2)
        has = kept
        for x in items:
            if x["entra"]:
                has += x["valor"]
            else:
                x["falta"] = round(max(0.0, x["valor"] - has), 2)
                has = max(0.0, has - x["valor"])
    return {"mes": month, "ano": round(by_month(accounts) * 12, 2), "entra": round(by_month(ents) * 12, 2), "inv": inv, "guardado": kept,
            "guarda": stashes, "falta_mes": math.ceil(round(max(0.0, month - stashes), 2)), "itens": items}


def text(d, today):
    """Para a IA (a ferramenta contas_do_ano)."""
    r = summary(d, today)
    if not r:
        return {"aviso": "Nenhuma conta de Todo ano ou de tantos em tantos meses cadastrada. Cadastre o IPVA, o IPTU ou o seguro como fixo, com o Repetir em Todo ano."}
    return {"guardar_por_mes": r["mes"], "contas_por_ano": r["ano"], "entradas_por_ano": r["entra"],
            "onde_guarda": {"id": r["inv"].get("id"), "nome": r["inv"].get("nome"), "guardado": r["guardado"]} if r["inv"] else "não escolhido",
            "ja_guarda_por_mes": r["guarda"], "falta_guardar_por_mes": r["falta_mes"],
            "proximas": [{"fixo": x["fixo"], "descricao": x["descricao"], "data": x["data"], "valor": x["valor"], "repete": calc.every_months(x["meses"]),
                          **({"entra": True} if x["entra"] else {"falta": x["falta"]} if "falta" in x else {})} for x in r["itens"]],
            "entradas_que_podem_ajudar": [{"fixo": x["fixo"], "descricao": x["descricao"], "data": x["data"], "valor": x["valor"],
                                           "conta": x["fixo"] in ((d.get("ajustes") or {}).get("ano_conta") or [])} for x in inputs(d, today)]}
