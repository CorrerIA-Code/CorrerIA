"""Os fixos: criar, editar, encerrar e reabrir."""

from services import calc
from services import hourly_salary
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries
from shared.text_sizes import NAME


FDS_ARG = {"mantem": "", "seguinte": "seg", "anterior": "sex", "segunda": "seg", "sexta": "sex"}  # segunda e sexta: as de antes


def _fds(v):
    """O fim_de_semana das ferramentas virando o fds do fixo («» o dia mesmo, «seg» ou «sex»); O dia útil
    seguinte ou o anterior (o feriado também)."""
    v = str(v or "").strip().lower()
    if v not in FDS_ARG:
        raise definitions.ToolError("fim_de_semana: mantem, seguinte (o dia útil seguinte) ou anterior (o dia útil anterior).")
    return FDS_ARG[v]


def _when_recurring(r):
    """Todo dia 10 (no fim de semana ou feriado, no dia útil seguinte); todo ano em 10/03; a cada 3 meses, dia 10."""
    base = (f"todo ano em {int(calc.num(r.get('dia'), 1)):02d}/{str(r.get('inicio') or '')[5:7]}" if calc.months_recurring(r) == 12
            else calc.recurring_when(r))
    f = calc.weekend_of(r)
    return base + (f" ({calc.FDS_TXT[f]})" if f else "")


def _new_recurring(d, a, today):
    kind = a.get("tipo")
    if kind not in ("despesa", "receita"):
        raise definitions.ToolError("tipo: despesa (gasto) ou receita (recebimento).")
    desc = values._text(a.get("descricao"))
    if not desc:
        raise definitions.ToolError("Falta a descrição.")
    value = values._value(a.get("valor"))
    data = values._data(a.get("data"), today, default_value=False)
    cat = values._category(d, a.get("categoria"), kind)
    account = values._account(d, a.get("conta"))
    card = kind == "despesa" and a.get("cartao") is True
    if card and not (calc.accounts_map(d).get(account) or {}).get("cartao"):
        raise definitions.ToolError("Essa conta não tem cartão de crédito." if account else "Diga a conta do cartão de crédito.")
    repeats, each = a.get("repete") or "mensal", a.get("cada")
    if repeats not in ("mensal", "anual", "meses"):
        raise definitions.ToolError("repete: mensal, anual ou meses (de tantos em tantos meses, com o cada).")
    if repeats == "mensal" and each not in (None, "", 1):  # o cada sem o meses: sem este erro, o fixo ficaria de todo mês, calado
        repeats = "meses"
    if repeats == "anual" and each not in (None, "", 1, 12):
        raise definitions.ToolError("repete anual é todo ano, sem o cada: a cada 2 anos é repete meses com cada 24.")
    try:
        freq = calc.repetition(repeats, each)
    except ValueError:
        raise definitions.ToolError("cada: de 2 a 600 meses (24 = a cada 2 anos).") from None
    r = {"id": "r-" + shared_data.uid(), "tipo": kind, "descricao": desc, "valor": value, "categoria": cat, "conta": account, "cartao": card,
         "obs": "", "dia": data.day, "inicio": data.isoformat()[:7], "fim": None, **freq}
    if a.get("fim_de_semana") is not None and _fds(a["fim_de_semana"]):
        r["fds"] = _fds(a["fim_de_semana"])
    if kind == "despesa" and cat == "c-investimentos":
        r.update(aporte=True, cartao=False)
    entries._write_off(d, a, r, {})
    entries._divide(d, a, r, {}, data.isoformat()[:7])
    entries._free(d, a, r, today)
    d["recorrencias"].append(r)
    if r.get("gratis"):
        return f"Teste grátis cadastrado: {desc}, até {values._dm(data.isoformat())}. Depois, {values._brl(value)} {calc.every_months(calc.months_recurring(r))}. O Agora avisa 3 dias antes. Id do fixo: {r['id']}."
    return (f"Fixo cadastrado: {desc} · {values._brl(value)} · {_when_recurring(r)}, a partir de {values._dm(data.isoformat())}"
            + (f" · {values._cat_name(d, cat)}" if cat else "") + f". O deste mês: id v:{r['id']}:{data.isoformat()[:7]}.")


def _recurring(d, v):
    v = str(v or "").strip()
    rid = v.split(":")[1] if v.startswith("v:") and v.count(":") == 2 else v
    r = next((x for x in d.get("recorrencias", []) if x.get("id") == rid), None)
    if not r:
        n = values._norm(v)
        findings = [x for x in d.get("recorrencias", []) if n and values._norm(x.get("descricao")) == n]
        r = findings[0] if len(findings) == 1 else None
    if not r:
        recurrings = ", ".join(f"{x.get('descricao')} ({x.get('id')})" for x in d.get("recorrencias", [])) or "nenhum"
        raise definitions.ToolError(f"Fixo não encontrado: {v}. Os fixos: {recurrings}.")
    return r


def _edit_recurring(d, a, today):
    r = _recurring(d, a.get("id"))
    before = dict(r)
    mud = []
    if a.get("descricao") not in (None, ""):
        r["descricao"] = values._text(a["descricao"], NAME)
        mud.append("descrição")
    if a.get("valor") is not None:
        c = hourly_salary.config(d)
        if c["ligado"] and c["fixo"] == r.get("id"):
            raise definitions.ToolError("O valor desse fixo vem das horas: mude o valor da hora ou a estimativa do mês em gerencia_salario_por_hora.")
        r["valor"] = values._value(a["valor"])
        mud.append("valor")
    if a.get("dia") is not None:
        day = int(calc.num(a["dia"], 0))
        if not 1 <= day <= 31:
            raise definitions.ToolError("dia: de 1 a 31.")
        r["dia"] = day
        mud.append("dia")
    if a.get("fim_de_semana") is not None:
        f = _fds(a["fim_de_semana"])
        if f:
            r["fds"] = f
        else:
            r.pop("fds", None)
        mud.append("fim de semana")
    if a.get("categoria") is not None:
        r["categoria"] = values._category(d, a["categoria"], r.get("tipo", "despesa"))
        mud.append("categoria")
    if a.get("conta") is not None:
        r["conta"] = values._account(d, a["conta"])
        if not (calc.accounts_map(d).get(r["conta"]) or {}).get("cartao"):  # foi para uma conta sem cartão: não é mais compra no crédito
            r["cartao"] = False
        mud.append("conta")
    if isinstance(a.get("cartao"), bool):
        if a["cartao"] and not (calc.accounts_map(d).get(r.get("conta")) or {}).get("cartao"):
            raise definitions.ToolError("A conta desse fixo não tem cartão de crédito.")
        r["cartao"] = a["cartao"] and r.get("tipo") == "despesa"
        mud.append("cartão")
    if "abate_no_imposto" in a or "gasto_de" in a:
        entries._write_off(d, a, r, {})
        mud.append("abate no imposto")
    if any(k in a for k in definitions._DIVIDE):
        entries._divide(d, a, r, {}, today.isoformat()[:7])
        mud.append("divisão")
    if any(k in a for k in definitions._FREE):
        entries._free(d, a, r, today)
        mud.append("teste grátis" if r.get("gratis") else "não é mais teste grátis")
    if not mud:
        raise definitions.ToolError("Diga o que muda: descricao, valor, dia, fim_de_semana, categoria, conta, cartao, abate_no_imposto, gasto_de, dividir_com ou teste_gratis.")
    if (before.get("dia"), calc.weekend_of(before)) != (r.get("dia"), calc.weekend_of(r)):
        calc.realign(d, before, r, today.isoformat()[:7])  # Os meses já lançados e não pagos vão para o dia novo
    when = "todo ano" if calc.months_recurring(r) == 12 else calc.recurring_when(r)
    if calc.weekend_of(r):
        when += f" ({calc.FDS_TXT[calc.weekend_of(r)]})"
    return (f"Fixo mudado ({', '.join(mud)}): {r.get('descricao')} · {values._brl(calc.num(r.get('valor')))} · {when}"
            + (f" · {values._cat_name(d, r.get('categoria'))}" if r.get("categoria") else "") + ". Os meses já lançados ficam como foram.")


def _end_recurring(d, a, today):
    r = _recurring(d, a.get("id"))
    rid, back = r["id"], ""
    if a.get("apagar_tudo") is True:
        n = len([x for x in d["lancamentos"] if x.get("recorrencia") == rid and not x.get("pulado")])
        d["recorrencias"] = [x for x in d["recorrencias"] if x.get("id") != rid]
        d["lancamentos"] = [x for x in d["lancamentos"] if x.get("recorrencia") != rid]
        for x in d["recorrencias"] + d["lancamentos"]:  # as despesas descontadas deste recebimento ficam por conta própria
            if x.get("vinculo") == rid:
                x.pop("vinculo", None)
        return f"Fixo apagado: {r.get('descricao')}" + (f", com os {n} meses que ele já tinha lançado." if n else ".")
    ym = values._ym_from(a.get("a_partir"), today)
    if r.get("fim") and r["fim"] < ym:
        raise definitions.ToolError(f"{r.get('descricao')} já acaba em {r['fim'][5:]}/{r['fim'][:4]}: não aparece a partir de {ym[5:]}/{ym[:4]}.")
    if ym <= (r.get("inicio") or ""):
        d["recorrencias"] = [x for x in d["recorrencias"] if x.get("id") != rid]
    else:
        y, m = int(ym[:4]), int(ym[5:7]) - 1
        r.pop("fim_antes", None)
        if r.get("fim"):  # o que já tinha um fim volta a ele no reabrir
            r["fim_antes"] = r["fim"]
        r["fim"] = f"{y - (m == 0):04d}-{(m - 1) % 12 + 1 if m else 12:02d}"
        back = f" Para desfazer: gerencia_reabrir_fixo, id {rid}."
    d["lancamentos"] = [x for x in d["lancamentos"] if not (x.get("recorrencia") == rid and (x.get("competencia") or "") >= ym and not x.get("pago") and not x.get("pulado"))]
    return f"Fixo encerrado: {r.get('descricao')} não aparece mais a partir de {ym[5:]}/{ym[:4]}. O que já foi lançado antes continua.{back}"


def _reopen_recurring(d, a, today):
    """O Desfazer de encerrar um fixo."""
    r = _recurring(d, a.get("id"))
    if not r.pop("fim", None):
        raise definitions.ToolError(f"{r.get('descricao')} não está encerrado.")
    if r.get("fim_antes"):
        r["fim"] = r.pop("fim_antes")
        return f"Fixo de volta: {r.get('descricao')} vale até {r['fim'][5:]}/{r['fim'][:4]}, como antes. id: {r['id']}"
    return f"Fixo de volta: {r.get('descricao')} vale todo mês de novo. id: {r['id']}"
