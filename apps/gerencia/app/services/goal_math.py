"""As contas das metas: o período, o que cada uma pede por mês e quanto falta."""
import math

from services.account_spending import account_expense, card_list, GOAL_CARDS, goal_cards, invested_in_account
from services.accounts import accounts_map
from services.benefit_math import miles_of
from services.number_text import _r2, num
from services.recurring import months_recurring, repetition


def recurrence_monthly(r):
    """Quanto um fixo custa por mês (o anual dividido por 12; o de 3 em 3 meses, por 3)."""
    return num(r.get("valor")) / months_recurring(r)


def goals_account(data):
    """O próximo nível de cada conta (Editar banco: Próximo nível e Pede investido) vira uma oportunidade de investir."""
    out = []
    for b in data.get("bancos") or []:
        for c in b.get("contas") or []:
            if isinstance(c, dict) and c.get("id") and c.get("meta_nivel") and num(c.get("meta_valor")) > 0:
                out.append({"id": "nivel:" + c["id"], "origem": "conta:" + c["id"], "tipo": "investido", "valor": num(c["meta_valor"]),
                            "ganha": str(c["meta_nivel"]), "nivel": True})
    return out


def goal_date_range(date_range, each=None):
    """O que a oportunidade guarda do Período: {"periodo": "mes" | "ano"} ou, no Outro, {"periodo": "meses", "cada": N}."""
    r = repetition({"ano": "anual"}.get(date_range, date_range), each)
    return {"periodo": "meses", "cada": r["cada"]} if "cada" in r else {"periodo": "ano" if r else "mes"}


def months_goal(m):
    """De quantos meses é o valor de um gasto ou de um plano: 1 (por mês), 12 (por ano) ou o cada do Outro."""
    return months_recurring({"freq": {"ano": "anual"}.get(m.get("periodo"), m.get("periodo")), "cada": m.get("cada")})


def goal_progress(m, data, today=None):
    """Quanto falta para uma oportunidade. investido: o que a conta tem no banco; gasto: o gasto médio por mês no cartão (o valor por ano,
    ou a cada 3 meses, vira por mês); plano: quanto o plano custa a mais por mês que o fixo de agora. {"tem", "pede", "falta", "pct",
    "ja" (já dá), "sem" (sem como saber: "origem", "cartao", "faturas")}. Igual ao goal_progress da tela."""
    kind, o = m.get("tipo"), str(m.get("origem") or "")
    asks = num(m.get("valor"))
    if kind in ("gasto", "plano"):
        asks /= months_goal(m)
    out = {"tem": None, "pede": _r2(asks), "falta": _r2(asks), "pct": 0.0, "ja": False, "sem": ""}
    if kind in ("investido", "gasto"):
        account = accounts_map(data).get(o[6:]) if o.startswith("conta:") else None
        if not account:
            out["sem"] = "origem"
            return out
        if kind == "investido":
            has = invested_in_account(account, account.get("banco"), data, today)
        else:
            q, all_items = goal_cards(m, account), not card_list(m)
            if not all_items and not q:
                out["sem"] = "cartao"
                return out
            has = account_expense(data, account["id"], list(GOAL_CARDS) if all_items else q, today)
            if has is None:
                out["sem"] = "faturas"
                return out
        out.update(tem=_r2(has), falta=_r2(max(0.0, asks - has)), pct=math.floor(min(100.0, max(0.0, has) / asks * 100) * 10 + 0.5) / 10 if asks > 0 else 0.0, ja=has >= asks)
        return out
    if kind == "milhas":  # o próximo nível de um programa de milhas (miles_goals): as qualificáveis que a pessoa tem
        b = next((x for x in data.get("beneficios") or [] if isinstance(x, dict) and x.get("id") == m.get("milhas")), None)
        p = miles_of(b, today)["proximo"] if b else None
        if not p:
            out["sem"] = "origem"
            return out
        out.update(tem=p["tem"], pede=p["pede"], falta=p["falta"], pct=p["pct"], ja=p["ja"])
        return out
    if kind == "plano":
        r = next((x for x in data.get("recorrencias") or [] if x.get("id") == o[5:]), None) if o.startswith("fixo:") else None
        if not r:
            out["sem"] = "origem"
            return out
        has = recurrence_monthly(r)
        out.update(tem=_r2(has), falta=_r2(max(0.0, asks - has)), ja=asks <= has)
        return out
    out["sem"] = "origem"
    return out
