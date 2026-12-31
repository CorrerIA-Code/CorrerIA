"""As contas dos benefícios: a renovação, o que resta no período, as milhas, a garantia do cartão e de onde vem o benefício."""
import math
import re
from datetime import date, timedelta

from services.accounts import account_name, accounts_map
from services.month_dates import add_months
from services.number_text import _strip_accent, num, parse_data
from services.recurring import every_months, other_number, OTHER_UNTIL, still_valid
from shared import suggested_names
from shared.live_tables import bundled


def renewal(renews, each=None):
    """O que o benefício guarda do Renova: {"renova": "mes" | "ano" | "nunca"} ou, no Outro, {"renova": "dias" | "meses", "cada": N}. De 1 em 1 e de
    12 em 12 meses são o mes e o ano; fora da faixa, um ValueError que diz qual é."""
    if renews not in OTHER_UNTIL:
        return {"renova": renews if renews in ("mes", "ano") else "nunca"}
    n = other_number(renews, each)
    return {"renova": {1: "mes", 12: "ano"}[n]} if renews == "meses" and n in (1, 12) else {"renova": renews, "cada": n}


def benefit_step(b):
    """De quanto em quanto tempo o benefício renova: ("meses", 1), ("dias", 15)… ou None, no que não renova."""
    r = b.get("renova")
    if r in ("mes", "ano"):
        return "meses", 1 if r == "mes" else 12
    try:
        return (r, other_number(r, b.get("cada"))) if r in OTHER_UNTIL else None
    except ValueError:
        return None


def renewal_txt(b):
    """todo mês, todo ano, a cada 6 meses, a cada 15 dias; vazio no que não renova. O renewal_txt da tela."""
    unit, n = benefit_step(b) or ("", 0)
    return every_months(n) if unit == "meses" else "todo dia" if n == 1 else f"a cada {n} dias" if n else ""


def benefit_cycle(b, today=None):
    """O período de agora de um benefício: começa em "desde" e renova todo mês, todo ano, de tantos em tantos dias ou meses, ou nunca.
    {"inicio", "fim" (a próxima renovação, ou None), "usado", "restante" (contagem e saldo; vantagem: None), "ate" (o último dia para
    usar o que sobrou: antes de renovar ou da validade), "vencido"}. Igual ao benefit_cycle da tela."""
    today = today or date.today()
    anchor = parse_data(b.get("desde")) or today
    unit, step = benefit_step(b) or ("", 0)
    if unit == "dias":
        start = anchor + timedelta(days=max(0, (today - anchor).days // step) * step)
        end = start + timedelta(days=step)
    elif step:
        k = 0
        while add_months(anchor, (k + 1) * step) <= today:
            k += 1
        start, end = add_months(anchor, k * step), add_months(anchor, (k + 1) * step)
    else:
        start, end = anchor, None
    used = 0.0
    for u in b.get("usos") or []:
        d = parse_data((u or {}).get("data")) if isinstance(u, dict) else None
        if d and d >= start and (end is None or d < end):
            used += num(u.get("qtd"))
    validity = parse_data(b.get("validade"))
    untils = [x for x in (end - timedelta(days=1) if end else None, validity) if x]
    until = min(untils) if untils else None
    account = b.get("tipo") in ("contagem", "saldo")
    return {"inicio": start.isoformat(), "fim": end.isoformat() if end else None, "usado": round(used, 2),
            "restante": round(max(0.0, num(b.get("total")) - used), 2) if account else None,
            "ate": until.isoformat() if until else None, "vencido": bool(validity and validity < today)}


def miles_of(b, today=None):
    """Milhas (miles_of na tela): o saldo de hoje (o do print ou digitado em "saldo_em", menos os resgates depois dele), o próximo lote que vence,
    o próximo nível ({nivel, pede, tem, falta, pct, ja, unidade}) e as trocas da tabela que já dão (da) e a primeira que ainda não dá (falta)."""
    today = today or date.today()
    since = parse_data(b.get("saldo_em"))
    redeemed = 0.0
    for u in b.get("usos") or []:
        d = parse_data(u.get("data")) if isinstance(u, dict) else None
        if d and (since is None or d >= since):
            redeemed += num(u.get("qtd"))
    balance = max(0, round(num(b.get("saldo")) - redeemed))
    batches = []
    for v in b.get("vencem") or []:
        d = parse_data(v.get("data")) if isinstance(v, dict) else None
        q = round(num(v.get("qtd"))) if isinstance(v, dict) else 0
        if d and q > 0 and d >= today:
            batches.append({"qtd": q, "data": d.isoformat()})
    batches.sort(key=lambda x: x["data"])
    p = b.get("proximo") if isinstance(b.get("proximo"), dict) else {}
    asks, has = round(num(p.get("pede"))), round(num(p.get("tem")))
    next_item = None
    if p.get("nivel") and asks > 0:
        next_item = {"nivel": str(p["nivel"]), "pede": asks, "tem": has, "falta": max(0, asks - has),
                   "pct": math.floor(min(100.0, max(0.0, has) / asks * 100) * 10 + 0.5) / 10, "ja": has >= asks,
                   "unidade": "trechos" if p.get("unidade") == "trechos" else "milhas"}
    swaps = sorted(({"nome": str(r["nome"]), "milhas": round(num(r.get("milhas"))), "trecho": str(r.get("trecho") or "")}
                     for r in b.get("resgates") or [] if isinstance(r, dict) and r.get("nome") and num(r.get("milhas")) > 0),
                    key=lambda r: r["milhas"])
    return {"saldo": balance, "vence": batches[0] if batches else None, "proximo": next_item,
            "da": [r for r in swaps if r["milhas"] <= balance], "falta": next((r for r in swaps if r["milhas"] > balance), None)}


def miles_goals(data, today=None):
    """O próximo nível de cada programa de milhas (miles_goals na tela) vira uma oportunidade nos Benefícios."""
    out = []
    for b in data.get("beneficios") or []:
        if isinstance(b, dict) and b.get("tipo") == "milhas" and b.get("id"):
            p = miles_of(b, today)["proximo"]
            if p:
                out.append({"id": "milhas:" + b["id"], "origem": str(b.get("origem") or ""), "tipo": "milhas", "valor": p["pede"],
                            "ganha": p["nivel"], "nivel": True, "milhas": b["id"]})
    return out


# A garantia que o cartão dá a mais (o benefício «Garantia estendida» de uma conta com cartão de crédito), para o InventarIA
WARRANTY_RE = re.compile(r"\b(?:estend|extend|extens|prolong|ampli|dobr)\w*\W+(?:\w+\W+){0,2}garantias?\b"
                         r"|\bgarantias?\W+(?:\w+\W+){0,2}(?:estend|extend|extens|prolong|ampli|dobr|adiciona|a mais\b)")
_common = bundled(suggested_names.TABLE)  # o comum dos cartões, até a pessoa escrever o do dela


def use_names(data):
    global _common
    _common = data


def warranty_months(b):
    """Até quantos meses o benefício soma à garantia do fabricante (warranty_months na tela); 0 quando ele não é de garantia."""
    if not isinstance(b, dict) or b.get("tipo") == "milhas" or not WARRANTY_RE.search(_strip_accent(b.get("nome"))):
        return 0
    n = b.get("garantia_meses")
    return n if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 600 else _common["garantia_meses"]


def warranty_cards(data, today=None):
    """[{id (a conta), nome, nivel, meses}] dos cartões de crédito com um benefício de garantia que vale hoje, pela ordem do nome."""
    accounts, out = accounts_map(data), {}
    for b in data.get("beneficios") or []:
        months = warranty_months(b)
        cid = str(b.get("origem") or "")[6:] if months and str(b.get("origem") or "").startswith("conta:") else ""
        c = accounts.get(cid)
        if not c or not c.get("cartao") or b.get("cartoes") == ["debito"] or benefit_cycle(b, today)["vencido"]:
            continue
        before = out.get(cid)
        out[cid] = {"id": cid, "nome": account_name(c), "nivel": str(c.get("cartao_nivel") or ""), "meses": max(months, before["meses"] if before else 0)}
    return sorted(out.values(), key=lambda x: (_strip_accent(x["nome"]), x["id"]))


def source_of_benefit(b, data, today=None):
    """De onde vem o benefício (benefit_source na tela): {"tipo": "fixo" | "conta" | "", "nome", "ativa"}. Um fixo
    que não acontece mais (still_valid), ou uma conta que saiu de Bancos, não está mais ativa."""
    today = today or date.today()
    o = str(b.get("origem") or "")
    if o.startswith("fixo:"):
        r = next((x for x in data.get("recorrencias") or [] if x.get("id") == o[5:]), None)
        if not r:
            return {"tipo": "fixo", "nome": "Fixo apagado", "ativa": False}
        return {"tipo": "fixo", "nome": r.get("descricao") or "Fixo", "ativa": still_valid(r, today.isoformat()[:7])}
    if o.startswith("conta:"):
        for bc in data.get("bancos") or []:
            for c in bc.get("contas") or []:
                if c.get("id") == o[6:]:
                    name = bc.get("nome") or "Banco"
                    name += f" · {c['pessoa']}" if c.get("pessoa") else ""
                    name += f" · {c['cartao_nivel']}" if c.get("cartao") and c.get("cartao_nivel") else f" · {c['nivel']}" if c.get("nivel") else ""
                    return {"tipo": "conta", "nome": name, "ativa": True}
        return {"tipo": "conta", "nome": "Conta apagada", "ativa": False}
    return {"tipo": "", "nome": "", "ativa": True}
