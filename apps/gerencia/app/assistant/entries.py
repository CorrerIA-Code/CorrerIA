"""Lançamentos: listar, lançar, editar, dividir, marcar como pago e os reembolsos."""

from services import calc
from services import free_trials
from services import hourly_salary
from services import investment_quantity
from services import who_owes
from services import income_tax
from integrations import shared_data
from services import refund
from services import split_purchase
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from shared import paging
from shared.text_sizes import NAME, TEXT


def _describe(d, l, accounts=None):
    """Uma linha para a resposta: Mercado · R$ 45,90 · 08/11/2026 · Mercado · Banco Lua · Ana (cartão, fatura de 10/12) · pago."""
    accounts = accounts if accounts is not None else calc.accounts_map(d)
    parts = [l.get("descricao") or "Sem descrição", values._brl(calc.num(l.get("valor"))), values._dm(l.get("data"))]
    if l.get("parcela"):
        parts[0] += f" ({l['parcela']})"
    cat = values._cat_name(d, l.get("categoria"))
    if cat:
        parts.append(cat)
    merged_list = calc.parts_of_purchase(d, l)
    if len(merged_list) > 1:
        parts.append(f"parte de uma compra de {values._brl(sum(calc.num(x.get('valor')) for x in merged_list))}")
    c = accounts.get(l.get("conta"))
    if c:
        name = calc.account_name(c)
        if l.get("cartao") and c.get("cartao"):
            dc = calc.cash_date(l, accounts, d)
            name += f" (cartão de crédito, fatura de {values._dm(dc.isoformat())})" if dc else " (cartão de crédito)"
        parts.append(name)
    parts.append(values._status(l))
    return " · ".join(parts)


def _paid_by_date(d, l, today):
    dc = calc.cash_date(l, calc.accounts_map(d), d)
    return bool(dc and dc <= today)


def _entries(d, a, today):
    src = values._data(a.get("de"), today.replace(day=1), "de") if a.get("de") else today.replace(day=1)
    until = values._data(a.get("ate"), today, "ate") if a.get("ate") else calc._month_date(today.year, today.month, 31)
    if until < src:
        raise definitions.ToolError("O fim do período vem antes do começo.")
    if (until - src).days > definitions.MAX_PERIOD:
        raise definitions.ToolError(f"Período grande demais (até {definitions.MAX_PERIOD} dias).")
    kind = a.get("tipo") if a.get("tipo") in ("despesa", "receita") else None
    cat = values._category(d, a["categoria"], kind or "despesa") if a.get("categoria") and kind else None
    if a.get("categoria") and not kind:  # sem tipo: a categoria pode ser dos dois
        n = values._norm(a["categoria"])
        found = [c.get("id") for c in d.get("categorias", []) if c.get("id") == a["categoria"] or values._norm(c.get("nome")) == n]
        if not found:
            found = [c.get("id") for c in d.get("categorias", []) if n in values._norm(c.get("nome"))]
        if not found:
            raise definitions.ToolError(f"Categoria não encontrada: {a['categoria']}.")
        cat = set(found)
    account = values._account(d, a.get("conta")) if a.get("conta") else None
    search = values._norm(a.get("busca"))
    limit = max(1, min(int(calc.num(a.get("limite"), 200) or 200), definitions.MAX_LIST))
    accounts = calc.accounts_map(d)
    findings = []
    for l in calc.period_instances(d, src, until):  # Com o fixo que a regra do dia útil traz do mês vizinho, como o gastos_mes
        if kind and l.get("tipo", "despesa") != kind:
            continue
        if cat and l.get("categoria") not in (cat if isinstance(cat, set) else {cat}):
            continue
        if account and l.get("conta") != account:
            continue
        if search and search not in values._norm(l.get("descricao")) and search not in values._norm(l.get("obs")):
            continue
        findings.append(l)
    findings.sort(key=lambda l: (str(l.get("data") or ""), str(l.get("descricao") or "")), reverse=True)
    inputs = exits = 0.0
    by_cat = {}
    for l in findings:
        if l.get("ajuste"):
            continue
        v = calc.num(l.get("valor"))
        if calc.reversal(l):
            exits -= v
        elif l.get("tipo") == "receita":
            inputs += v
        else:
            exits += v
            name = values._cat_name(d, l.get("categoria")) or "Sem categoria"
            by_cat[name] = by_cat.get(name, 0) + v
    inputs, exits = calc.without_negative(inputs, exits)
    items = []
    try:
        show, more = paging.page(a, findings, limit)
    except ValueError as e:
        raise definitions.ToolError(str(e)) from None
    for l in show:
        virtual = bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))  # o fixo ainda não lançado
        it = {"id": f"v:{l['recorrencia']}:{l['competencia']}" if virtual else (l.get("id") or ""),
              "data": l.get("data"), "tipo": "ajuste de saldo" if l.get("ajuste") else "desconto" if l.get("desconto") else
              "aporte" if l.get("aporte") else "estorno" if calc.reversal(l) else "recebimento" if l.get("tipo") == "receita" else "gasto",
              "descricao": l.get("descricao") or "", "valor": round(calc.num(l.get("valor")), 2),
              "categoria": values._cat_name(d, l.get("categoria")), "situacao": values._status(l)}
        c = accounts.get(l.get("conta"))
        if c:
            it["conta"] = calc.account_name(c) + (" · cartão de crédito" if l.get("cartao") and c.get("cartao") else "")
            dc = calc.cash_date(l, accounts, d)
            if dc and dc.isoformat() != it["data"]:
                it["data_caixa"] = dc.isoformat()
        for k in ("parcela", "obs"):
            if l.get(k):
                it[k] = l[k]
        if l.get("recorrencia"):
            it["fixo"] = "ainda não lançado" if virtual else True
        if l.get("desconto"):
            it["de"] = l.get("pai") or ""
            it.pop("id")
        items.append(it)
    return values._json({"periodo": {"de": src.isoformat(), "ate": until.isoformat()}, "encontrados": len(findings), "mostrando": len(items),
                  "entradas": round(inputs, 2), "saidas": round(exits, 2),
                  "gastos_por_categoria": {k: round(v, 2) for k, v in sorted(by_cat.items(), key=lambda x: -x[1])},
                  "lancamentos": items, **more})


def _post(d, a, today):
    kind = a.get("tipo")
    if kind not in ("despesa", "receita"):
        raise definitions.ToolError("tipo: despesa (gasto) ou receita (recebimento).")
    desc = values._text(a.get("descricao"))
    if not desc:
        raise definitions.ToolError("Falta a descrição.")
    value = values._value(a.get("valor"))
    data = values._data(a.get("data"), today)
    # Sem categoria no pedido, a que a casa costuma dar a essa descrição (aprendida do que já foi lançado e corrigido)
    no_cat = a.get("categoria") is None or str(a.get("categoria")).strip() == ""
    cat = (calc.learned_category(d, kind, desc) if no_cat else "") or values._category(d, a.get("categoria"), kind)
    account = values._account(d, a.get("conta"))
    accounts = calc.accounts_map(d)
    card = a.get("cartao") is True  # numa receita, o estorno
    if card and not (accounts.get(account) or {}).get("cartao"):
        raise definitions.ToolError("Essa conta não tem cartão de crédito." if account else "Diga a conta do cartão de crédito.")
    base = {"tipo": kind, "descricao": desc, "valor": value, "categoria": cat, "conta": account, "cartao": card, "obs": values._text(a.get("obs"), TEXT)}
    if kind == "despesa" and cat == "c-investimentos":  # aplicação nos investimentos: uma saída do tipo Aporte
        base.update(aporte=True, cartao=False)
    _write_off(d, a, base, {})
    total = int(calc.num(a.get("parcelas"), 0) or 0)
    current = int(calc.num(a.get("parcela_atual"), 1) or 1)
    if total and not 2 <= total <= 600:
        raise definitions.ToolError("parcelas: de 2 a 600.")
    if total and not 1 <= current <= total:
        raise definitions.ToolError("parcela_atual: de 1 até o total de parcelas.")
    # Com o total da compra (a nota do InventarIA manda), as parcelas somam o total, como na tela: os centavos da diferença ficam na última
    last = value
    if a.get("valor_total") is not None:
        if not total:
            raise definitions.ToolError("valor_total: só em parcelas. Sem parcelas, use valor.")
        cents = round(values._value(a.get("valor_total"), "valor_total") * 100)
        if cents < total:
            raise definitions.ToolError("valor_total: pequeno demais para tantas parcelas.")
        value = base["valor"] = cents // total / 100
        last = round((cents - cents // total * (total - 1)) / 100, 2)
    equal = [x for x in calc.merge_purchase(d.get("lancamentos", [])) if not x.get("pulado") and x.get("data") == data.isoformat()
              and abs(calc.num(x.get("valor")) - value) < 0.005 and values._norm(x.get("descricao")) == values._norm(desc)]
    new_ones = []
    if total:
        group = "g-" + shared_data.uid()
        for p in range(current, total + 1):
            dt = calc._month_date(data.year, data.month + (p - current), data.day).isoformat()
            new_ones.append(dict(base, id=shared_data.uid(), data=dt, parcela=f"{p}/{total}", grupo=group, pago=False))
        new_ones[-1]["valor"] = last
        new_ones[0]["pago"] = a["pago"] if isinstance(a.get("pago"), bool) else _paid_by_date(d, new_ones[0], today)
    else:
        l = dict(base, id=shared_data.uid(), data=data.isoformat())
        l["pago"] = a["pago"] if isinstance(a.get("pago"), bool) else _paid_by_date(d, l, today)
        new_ones.append(l)
    purchase = dict(base, valor=round(value * (total - 1) + last, 2) if total else value)
    _divide(d, a, purchase, {})
    if purchase.get("racha"):
        for x in new_ones:
            x["racha"] = dict(purchase["racha"])
        if total and purchase["racha"]["quanto"] == "valor":  # o valor é o da compra toda: um pedaço em cada parcela
            cents = round(purchase["racha"]["valor"] * 100)
            for x in new_ones:
                x["racha"]["valor"] = cents // total / 100
            new_ones[-1]["racha"]["valor"] = round((cents - cents // total * (total - 1)) / 100, 2)
    inv = _investment(d, base, a.get("investimento"))
    d["lancamentos"].extend(new_ones)
    in_investment = ""
    if base.get("aporte") and new_ones[0]["pago"]:  # como na tela: o que já foi aplicado soma no investimento
        if inv:
            new_ones[0]["investimento"] = inv
        shared_data.add_contribution(d, new_ones[0], False, 0.0, today)
        in_investment = _contribution_text(d, new_ones[0], False, 0.0, today)
    if len(new_ones) == 1:
        txt = "Lançado: " + _describe(d, new_ones[0], accounts) + f".{in_investment} id: {new_ones[0]['id']}"
    else:
        txt = (f"Lançadas {len(new_ones)} parcelas de {values._brl(value)}{'' if last == value else f', a última de {values._brl(last)}'} "
               f"({new_ones[0]['parcela']} a {new_ones[-1]['parcela']}), de "
               f"{values._dm(new_ones[0]['data'])} a {values._dm(new_ones[-1]['data'])}. A primeira: " + _describe(d, new_ones[0], accounts)
               + f".{in_investment} ids: " + ", ".join(x["id"] for x in new_ones))
    if equal:
        txt += f"\nAtenção: já havia um lançamento igual (id {equal[0].get('id')}). Se foi engano, apague um deles."
    return txt


def _investment(d, l, iid):
    """O investimento em que a pessoa disse que o aporte entrou ("" sem dizer)."""
    iid = str(iid or "").strip()
    if not iid:
        return ""
    if not shared_data.is_contribution(d, l):
        raise definitions.ToolError("investimento: só num aporte.")
    if not any(i.get("id") == iid and i.get("titular") != "terceiros" for i in d.get("investimentos", [])):
        raise definitions.ToolError(f"Investimento não encontrado: {iid}. Veja os ids em gerencia_investimentos.")
    return iid


def _find_entry(d, lid):
    lid = str(lid or "").strip()
    if not lid:
        raise definitions.ToolError("Falta o id.")
    if lid.startswith("f:"):
        raise definitions.ToolError("Isso é uma fatura de cartão: mude as compras dela, uma a uma.")
    try:
        return shared_data._find(d, lid)
    except LookupError:
        raise definitions.ToolError(f"Não encontrei o lançamento {lid}. Busque o id com gerencia_lancamentos.") from None
    except ValueError:
        raise definitions.ToolError(f"Id inválido: {lid}.") from None


def _electricity_lock(d, a, light_power, today):
    """Com a Conta de luz ligada, o valor deste mês do fixo dela vem do consumo e muda sozinho até ser pago; como na tela, o valor só muda junto com
    o pago."""
    if "valor" not in a:
        return
    l = _find_entry(d, a.get("id"))
    paid = a["pago"] is True if "pago" in a else bool(l.get("pago"))
    # Todo mês ainda não pago do fixo, também os próximos (o valor entra pelo consumo quando o mês começa)
    if l.get("recorrencia") == light_power and l.get("tipo") != "receita" and not paid:
        raise definitions.ToolError("O valor da conta de luz vem do consumo de energia e muda sozinho até ser pago. Para pôr "
                             "o valor da conta, mande pago: true junto (ou use marcar_pago com o valor).")


def _hours_lock(d, a, today):
    """O salário por hora, como a luz: o valor de um mês ainda não recebido vem das horas; só muda junto com o pago."""
    if "valor" not in a:
        return
    l = _find_entry(d, a.get("id"))
    if hourly_salary.stuck(d, l, today) and a.get("pago") is not True:
        raise definitions.ToolError("O valor desse salário vem das horas lançadas e muda sozinho até ser recebido. Para pôr o valor "
                             "que entrou, mande pago: true junto (ou use marcar_pago com o valor).")


def _write_off(d, a, l, recurring):
    """O Abate no imposto pelo CorrerIA, no lançamento l (o fixo: o dele). O CPF ou CNPJ que ele já tem fica."""
    if "abate_no_imposto" not in a and "gasto_de" not in a:
        return
    go_to = income_tax.go_from(l, {l.get("recorrencia"): recurring})
    if a.get("abate_no_imposto", bool(go_to) or "gasto_de" in a) is not True:
        l["ir"] = None
        if not recurring.get("ir"):
            l.pop("ir")
        return
    if l.get("tipo") == "receita" or not income_tax.kind(next((c for c in d.get("categorias", []) if c.get("id") == l.get("categoria")), None)):
        raise definitions.ToolError("abate_no_imposto: só numa despesa da categoria Saúde ou Educação.")
    l["ir"] = {"quem": "", "doc": "", **(go_to or {}), **({"quem": values._text(a["gasto_de"], NAME)} if "gasto_de" in a else {})}


def _free(d, a, r, today):
    """O teste grátis pelo CorrerIA, no fixo r."""
    if not any(k in a for k in definitions._FREE):
        return
    if a.get("teste_gratis", True) is not True:
        r.pop("gratis", None)
        return
    if r.get("tipo") == "receita" or r.get("aporte") or r.get("vinculo"):
        raise definitions.ToolError("teste_gratis: só num gasto fixo.")
    day, page = free_trials.runs_out(r), free_trials.link(a.get("link_para_cancelar"))
    if not day or day < today:
        raise definitions.ToolError("teste_gratis: a data é o dia em que o teste acaba, de hoje em diante.")
    if a.get("link_para_cancelar") and not page:
        raise definitions.ToolError("link_para_cancelar: use o endereço da página, começando com https://.")
    r["gratis"] = {"link": page or (r.get("gratis") or {}).get("link") or ""}


def _divide(d, a, l, recurring, ym=""):
    """O Dividir com pelo CorrerIA, no lançamento l (o fixo: do mês ym em diante, o ym vazio não muda o começo)."""
    if not any(k in a for k in definitions._DIVIDE):
        return
    if not who_owes.is_enabled(d):
        raise definitions.ToolError("Dividir gastos está desligado. A pessoa liga em Mais › Configurações › Opções › Fluxo de caixa.")
    before = l.get("racha") if ym else who_owes.split_of(l, {l.get("recorrencia"): recurring})
    with_ = values._text(a["dividir_com"], NAME) if "dividir_com" in a else (before or {}).get("com") or ""
    if not with_:
        if "dividir_com" not in a:
            raise definitions.ToolError("Diga com quem dividir (dividir_com).")
        l.pop("racha", None)
        if not ym and recurring.get("racha"):
            l["racha"] = None
        return
    if l.get("tipo") == "receita" or l.get("aporte") or l.get("vinculo"):
        raise definitions.ToolError("dividir_com: só numa despesa.")
    x = {"com": with_, "quanto": (before or {}).get("quanto") or "metade", **{k: before[k] for k in ("valor", "pagou") if before and k in before}}
    if "parte_de_quem_divide" in a:
        p = values._norm(a["parte_de_quem_divide"])
        x.pop("valor", None)
        if p in ("metade", "tudo"):
            x["quanto"] = p
        else:
            x.update(quanto="valor", valor=values._value(a["parte_de_quem_divide"], "parte_de_quem_divide"))
    if x["quanto"] == "valor" and x["valor"] > calc.num(l.get("valor")):
        raise definitions.ToolError("parte_de_quem_divide: é mais do que o valor do gasto.")
    of_account = (calc.accounts_map(d).get(l.get("conta")) or {}).get("pessoa") or ""
    if "quem_pagou" in a:
        x["pagou"] = values._text(a["quem_pagou"], NAME)
    if not x.get("pagou") or values._norm(x["pagou"]) == values._norm(of_account):
        x.pop("pagou", None)
    did_pay = x.get("pagou") or of_account
    if not did_pay:
        raise definitions.ToolError("Diga quem pagou (quem_pagou): a conta não tem uma pessoa.")
    if values._norm(did_pay) == values._norm(with_):
        raise definitions.ToolError(f"{with_} é quem pagou: diga outra pessoa em dividir_com.")
    if ym:
        x["desde"] = min(ym, str((before or {}).get("desde") or ym))
    l["racha"] = x


def _fix_up(d, a, today):
    """O Acertado do cartão Acerto (o acertar da tela), que só existe com o Dividir gastos ligado."""
    if not who_owes.is_enabled(d):
        raise definitions.ToolError(who_owes.OFF)
    who = {values._norm(a.get("quem_deve")), values._norm(a.get("quem_recebe"))}
    p = next((x for x in who_owes.adjustments(d, today) if {values._norm(x["deve"]), values._norm(x["recebe"])} == who), None)
    if not p:
        raise definitions.ToolError("Nada aberto entre essas duas pessoas. Veja em gerencia_acerto.")
    for i in p["itens"]:
        split_bill, l = {**who_owes.without_since(i["racha"]), "ok": today.isoformat()}, i["l"]
        if l.get("virtual"):  # o mês de um fixo no cartão passa a estar lançado
            d["lancamentos"].append(shared_data._materialize(l, racha=split_bill))
        else:
            l["racha"] = split_bill
    return f"Acertado: {p['deve']} e {p['recebe']}, {values._brl(p['valor'])} de {len(p['itens'])} {'gasto' if len(p['itens']) == 1 else 'gastos'}."


def _mark_refund(d, a, l):
    """O reembolso novo (ou o de antes, mudado) do lançamento l."""
    if l.get("tipo") == "receita" or l.get("aporte") or l.get("ajuste"):
        raise definitions.ToolError("Só uma despesa pode ser pedida de volta.")
    x = dict(refund.refund_of(l, {r.get("id"): r for r in d["recorrencias"]}) or {})
    for src, to in (("a_quem", "a"), ("nome", "nome"), ("espera", "espera"), ("prazo_dias", "prazo")):
        if a.get(src) is not None:
            x[to] = values._value(a[src], src) if src == "espera" else a[src]
    if a.get("a_quem") == "plano" and a.get("prazo_dias") is None:
        x.pop("prazo", None)  # o da ANS, e não o de quem devolvia antes
    x = refund.clear_one(x)
    if not x:
        raise definitions.ToolError("Diga quem devolve (a_quem): plano, empresa, pessoa ou outro.")
    if x["a"] in ("pessoa", "outro") and not x.get("nome"):
        raise definitions.ToolError("Diga o nome de quem devolve (nome).")
    return x


def _refund_inflow(d, a, i, today):
    """(o id da entrada, quanto dela voltou ou None): a que a pessoa confirmou ou, sem ela, uma nova."""
    value = values._value(a["valor"]) if a.get("valor") is not None else None
    if values._text(a.get("entrada"), NAME):
        e = next((e for e in refund.inputs(d, i, today) if e["id"] == a["entrada"].strip()), None)
        if not e:
            raise definitions.ToolError("Essa entrada não serve: use o id de um recebimento de depois do gasto que ainda não fechou outro reembolso.")
        if value and value > e["livre"]:
            raise definitions.ToolError(f"Dessa entrada só sobram {values._brl(e['livre'])}.")
        l, came_back = _find_entry(d, e["id"]), value or e["livre"]
        if l.get("categoria") in refund.NO_CATEGORY:
            l["categoria"] = _refund_cat(d)
        return e["id"], came_back if came_back != e["valor"] else None
    if not value:
        raise definitions.ToolError("Diga qual entrada é o reembolso (entrada) ou quanto entrou (valor).")
    day = values._data(a.get("data"), today).isoformat()
    if not i["data"] <= day <= today.isoformat():
        raise definitions.ToolError("data: do dia do gasto até hoje.")
    l = {"id": shared_data.uid(), "tipo": "receita", "descricao": f"Reembolso: {i['nome']}"[:NAME], "valor": value, "categoria": _refund_cat(d),
         "conta": values._account(d, a.get("conta")), "cartao": False, "data": day, "pago": True, "obs": ""}
    d["lancamentos"].append(l)
    return l["id"], None


def _refund_cat(d):
    return refund.CATEGORY if any(c.get("id") == refund.CATEGORY for c in d["categorias"]) else ""


def _change_refund(d, a, today):
    """A chave Vou pedir de volta, o Já pedi, O dinheiro caiu, o Não vai voltar e o Reabrir."""
    if not refund.is_enabled(d):
        raise definitions.ToolError("Os Reembolsos estão desligados em Mais › Configurações › Opções › Fluxo de caixa.")
    action, day = a.get("acao"), today.isoformat()
    if action not in definitions._REFUND_ACTIONS:
        raise definitions.ToolError(f"acao: {', '.join(definitions._REFUND_ACTIONS[:-1])} ou {definitions._REFUND_ACTIONS[-1]}.")
    l = _find_entry(d, a.get("id"))
    i = next((i for i in refund.items(d, today) if l["id"] in i["ids"]), None)
    if action == "marcar":
        x = _mark_refund(d, a, l)
    elif not i:
        raise definitions.ToolError("Esse gasto não está marcado para pedir de volta: use a acao marcar.")
    else:
        x = {k: v for k, v in i["x"].items() if k not in ("entrada", "voltou", "ok", "desistiu")}
        if action == "pedi":
            request = values._data(a.get("data"), today).isoformat()
            if not i["data"] <= request <= day:
                raise definitions.ToolError("data: do dia do gasto até hoje.")
            x["pedido"] = request
        elif action == "caiu":
            input_data, came_back = _refund_inflow(d, a, i, today)
            x.update({"entrada": input_data, "ok": day}, **({"voltou": came_back} if came_back else {}))
        elif action == "nao_volta":
            x["desistiu"] = day
        elif action == "tirar":
            x = None
    ls = [y for y in d["lancamentos"] if l.get("grupo") and y.get("grupo") == l["grupo"]] or [values._real(d, l)]
    for y in ls:
        if x or y.get("recorrencia"):
            y["reembolso"] = dict(x) if x else None
        else:
            y.pop("reembolso", None)
    if not x:
        return f"Tirado dos reembolsos: {l.get('descricao', '')}."
    i = next(i for i in refund.items(d, today) if ls[0]["id"] in i["ids"])
    return f"{i['nome']}: {refund.written_state(i)}. Quem devolve: {i['quem']}. id: {i['id']}"


def _edit(d, a, today):
    l = _find_entry(d, a.get("id"))
    accounts = calc.accounts_map(d)
    before = _describe(d, l, accounts)
    new_item = {}
    if "descricao" in a:
        new_item["descricao"] = values._text(a["descricao"]) or l.get("descricao", "")
    if "valor" in a:
        new_item["valor"] = values._value(a["valor"])
    if "data" in a:
        new_item["data"] = values._data(a["data"], today).isoformat()
    if "categoria" in a:
        new_item["categoria"] = values._category(d, a["categoria"], l.get("tipo", "despesa"))
    if "conta" in a:
        new_item["conta"] = values._account(d, a["conta"])
    if "obs" in a:
        new_item["obs"] = values._text(a["obs"], TEXT)
    if "pago" in a:
        new_item["pago"] = a["pago"] is True
    if "cartao" in a or "conta" in new_item:
        card = (a.get("cartao") if "cartao" in a else l.get("cartao")) is True
        account = new_item.get("conta", l.get("conta"))
        if card and not (accounts.get(account) or {}).get("cartao"):
            if "cartao" in a:
                raise definitions.ToolError("Essa conta não tem cartão de crédito.")
            card = False
        new_item["cartao"] = card
    if not new_item and not any(k in a for k in (*definitions._WRITE_OFF, *definitions._DIVIDE)):
        raise definitions.ToolError("Diga o que muda (descricao, valor, data, categoria, conta, cartao, pago, abate_no_imposto, gasto_de, dividir_com ou obs).")
    if l.get("pulado"):
        raise definitions.ToolError("Esse lançamento foi apagado deste mês.")
    recurring = next((r for r in d["recorrencias"] if r.get("id") and r["id"] == l.get("recorrencia")), {})
    _write_off(d, a, dict(l, **new_item), recurring)  # o que não vale, antes de mudar
    _divide(d, a, dict(l, **new_item), recurring)
    x = values._real(d, l)
    was_at, had = bool(x.get("pago")), shared_data.applied(x)
    if any(k in new_item and (new_item[k] or "") != (x.get(k) or "") for k in ("data", "conta", "cartao")):
        x.pop("fatura", None)  # A compra paga que mudou de dia ou de cartão vai para a fatura de agora
    x.update(new_item)
    _write_off(d, a, x, recurring)
    _divide(d, a, x, recurring)
    if x.get("aporte"):
        x["cartao"] = False
    if "pago" in new_item and shared_data.is_contribution(d, x):
        shared_data.add_contribution(d, x, was_at, had, today)
    _write_off_linked(d, x)  # como o Salvar da tela: o recebimento fixo leva junto as despesas vinculadas (o plano de saúde)
    calc.match_purchase(d, x)
    return (f"Alterado: {_describe(d, x, accounts)}. Antes: {before}." + _contribution_text(d, x, was_at, had, today)
            + (_left_in_investment(d, had, x.get("investimento"), calc.num(x.get("valor"))) if x.get("pago") and "valor" in new_item and shared_data.applied(x) == had else "")
            + f" id: {x['id']}")


def _contribution_text(d, x, was_at, had, today):
    """O que o aporte marcado (ou desfeito) fez no investimento, para a resposta dizer."""
    if not shared_data.is_contribution(d, x):
        return ""
    inv = next((i for i in d.get("investimentos", []) if i.get("id") and i["id"] == x.get("investimento")), None)
    diff = round(shared_data.applied(x) - had, 2)
    if inv and diff:
        stays = calc.today_value(inv, d.get("indices", {}), calc.fix_values(d), today)
        return f" {'Somou' if diff > 0 else 'Tirou'} {values._brl(abs(diff))} {'em' if diff > 0 else 'de'} {inv.get('nome', '')}, que fica com {values._brl(stays)}." + investment_quantity.moved_text(inv, calc.num(inv.get("qtd")) - calc.num(x.get("aplicado_qtd")))
    if x.get("pago") and not was_at and not inv and any(i.get("titular") != "terceiros" for i in d.get("investimentos", [])):
        return " Não somou em nenhum investimento: pergunte em qual entrou e mande gerencia_marcar_pago com este id e o investimento."
    return ""


def _left_in_investment(d, had, inv_id, now=0.0):
    """O aporte já aplicado que mudou de valor ou saiu: o investimento não muda sozinho, e a resposta diz o que ficou nele e como acertar."""
    inv = next((i for i in d.get("investimentos", []) if i.get("id") and i["id"] == inv_id), None)
    if not inv or not had or abs(had - now) < 0.005:
        return ""
    how = ("mande gerencia_marcar_pago com este id e o investimento " + inv_id if now else
           f"mande gerencia_atualizar_investimento com o id {inv_id} e o resgate {had:.2f}")
    return f" {inv.get('nome', '')} continua com os {values._brl(had)} que este aporte somou: pergunte se é para acertar também e, se for, {how}."


def tips_text(are_valid, subscriptions, disabled_list=False):
    """As dicas de economia para a IA: as que valem (o plano anual, com o que sobra por ano) e as assinaturas achadas."""
    if disabled_list:
        return "As dicas de economia estão desligadas no GerencIA (Mais › Configurações › Opções)."
    if not subscriptions:
        return "O GerencIA não achou assinaturas nos fixos nem nas faturas: sem dicas por enquanto."
    L = []
    if are_valid:
        L.append(f"{len(are_valid)} {'dica' if len(are_valid) == 1 else 'dicas'} de economia (pagar o plano anual; o que sobra por ano, já com o que o dinheiro renderia):")
        L += [f"- {x['nome']}: paga {values._brl(x['valor'])} por mês; o anual custa {values._brl(x['preco_anual'])} e sobram uns {values._brl(x['real'])} por ano"
              + (f" (preço conferido em {values._dm(str(x['conferido'])[:10])})" if x.get("conferido") else "") for x in are_valid[:10]]
    else:
        L.append("Nenhuma dica de economia agora.")
    rest = [a for a in subscriptions if not any(v.get("chave") == a.get("chave") for v in are_valid)]
    if rest:
        L.append("As outras assinaturas que o GerencIA acompanha: " + "; ".join(f"{a['nome']} ({values._brl(a['valor'])})" for a in rest) + ".")
    return "\n".join(L)


def _write_off_linked(d, rec):
    """write_off_linked da tela: a receita fixa recebida (ou desfeita) leva junto as despesas fixas e avulsas vinculadas a ela
    no mesmo mês (o mesmo dia, a mesma conta, fora do cartão)."""
    if not rec or not rec.get("recorrencia") or rec.get("tipo") != "receita":
        return
    ym = rec.get("competencia") or str(rec.get("data") or "")[:7]
    paid = bool(rec.get("pago"))
    for r in d.get("recorrencias", []):
        if r.get("tipo") == "receita" or r.get("vinculo") != rec["recorrencia"] or not calc.active_in(r, ym):
            continue
        x = next((y for y in d["lancamentos"] if y.get("recorrencia") == r.get("id") and y.get("competencia") == ym), None)
        if x:
            if not x.get("pulado"):
                x.update(pago=paid, data=rec.get("data"), conta=rec.get("conta") or x.get("conta", ""), cartao=False)
        elif paid:
            d["lancamentos"].append(shared_data._materialize(dict(r, data=rec.get("data"), recorrencia=r["id"], competencia=ym),
                                                             pago=True, conta=rec.get("conta") or r.get("conta", ""), cartao=False))
    for x in d["lancamentos"]:
        if x.get("tipo") != "receita" and not x.get("recorrencia") and x.get("vinculo") == rec["recorrencia"] and str(x.get("data") or "")[:7] == ym:
            x.update(pago=paid, data=rec.get("data"), conta=rec.get("conta") or x.get("conta", ""), cartao=False)


def _update_batch(d, a, today):
    """O Alterar do Caixa › Selecionar (lsel_edit e mut_batch da tela): a categoria e a situação de vários, de um tipo só."""
    ids = a.get("ids")
    if not isinstance(ids, list) or not ids:
        raise definitions.ToolError("ids: a lista dos ids (de gerencia_lancamentos).")
    if "categoria" not in a and "pago" not in a:
        raise definitions.ToolError("Diga o que muda: categoria e/ou pago.")
    if "pago" in a and not isinstance(a["pago"], bool):
        raise definitions.ToolError("pago é true ou false.")
    ls = [_find_entry(d, i) for i in dict.fromkeys(str(x) for x in ids)]
    no = [l for l in ls if str(l.get("id")).startswith("d:") or l.get("desconto") or (l.get("vinculo") and l.get("tipo") != "receita")
           or l.get("ajuste") or l.get("aporte") or l.get("pulado")]
    if no:
        raise definitions.ToolError("Estes não mudam assim (desconto, despesa vinculada a um recebimento, ajuste, aporte ou apagado do mês): "
                             + "; ".join(_describe(d, l) for l in no) + ".")
    kinds = {l.get("tipo", "despesa") for l in ls}
    if len(kinds) > 1:
        raise definitions.ToolError("Uma seleção é de um tipo só: mande só despesas ou só receitas.")
    kind = kinds.pop()
    if "pago" in a and any(l.get("cartao") for l in ls):
        raise definitions.ToolError("Compras no cartão não mudam a situação (quem paga é a fatura): tire-as do pedido ou mude só a categoria.")
    if a.get("pago") and (without := [l for l in ls if not l.get("pago") and not (l.get("valor") or 0) > 0]):  # Entravam com R$ 0,00
        raise definitions.ToolError("Sem valor: " + "; ".join(_describe(d, l) for l in without) + ". Marque cada um com gerencia_marcar_pago, dizendo o valor.")
    cat = values._category(d, a["categoria"], kind) if "categoria" in a else None
    n = 0
    for l in ls:
        change = {}
        if cat is not None and (l.get("categoria") or "") != cat:
            change["categoria"] = cat
        if "pago" in a and bool(l.get("pago")) != a["pago"]:
            change["pago"] = a["pago"]
        if not change:
            continue
        x = shared_data._materialize(l, **change) if l.get("virtual") else l
        if l.get("virtual"):
            d["lancamentos"].append(x)
        else:
            x.update(change)
        if "pago" in change:
            _write_off_linked(d, x)
            calc.match_purchase(d, x)
        n += 1
    if not n:
        return f"Nada mudou: os {len(ls)} já estavam assim."
    the_what = " e ".join(([f"categoria {next((c.get('nome') for c in d['categorias'] if c.get('id') == cat), cat) or 'sem categoria'}"] if cat is not None else [])
                       + ([("recebido" if a["pago"] else "a receber") if kind == "receita" else ("pago" if a["pago"] else "a pagar")] if "pago" in a else []))
    return f"{n} {'lançamento alterado' if n == 1 else 'lançamentos alterados'} ({the_what})" + (f"; {len(ls) - n} já estavam assim." if n < len(ls) else ".")


def _delete(d, a, today):
    l = _find_entry(d, a.get("id"))
    txt = _describe(d, l) + "." + _left_in_investment(d, shared_data.applied(l), l.get("investimento"))
    if l.get("recorrencia"):  # num fixo, só o daquele mês: a ocorrência fica marcada como pulada (como no app)
        x = shared_data._materialize(l, pulado=True) if l.get("virtual") else l
        if l.get("virtual"):
            d["lancamentos"].append(x)
        x["pulado"] = True
        return f"Apagado só deste mês (o fixo continua nos outros): {txt}"
    merged_list = [x for x in split_purchase.src(d, l.get("compra")) if x.get("id") != l.get("id")]
    if a.get("compra_inteira") is True and merged_list:
        n = split_purchase.remove(d, l["compra"])
        return f"Apagada a compra inteira ({n} lançamentos): {txt}"
    d["lancamentos"] = [x for x in d["lancamentos"] if x.get("id") != l.get("id")]
    return f"Apagado: {txt}" + (" O resto da compra continua; para apagar tudo, use compra_inteira." if merged_list else "")


def _mark_paid(d, a, today):
    cid = str(a.get("id") or "").strip()
    paid = a.get("pago") is not False
    value = values._value(a["valor"]) if a.get("valor") not in (None, "", 0) else None
    bank = values._value(a["total_no_banco"], "total_no_banco") if paid and a.get("total_no_banco") not in (None, "", 0) else None
    if cid.startswith("f:"):
        try:
            f = shared_data._find_statement(d, cid)
        except (LookupError, ValueError):
            raise definitions.ToolError(f"Fatura não encontrada: {cid}. Veja em gerencia_contas_a_pagar.") from None
        if value is not None:
            raise definitions.ToolError("Uma fatura se paga inteira (sem valor). Para mudar um valor, edite a compra. Se o total do banco é outro, mande "
                                 "total_no_banco.")
        if bank and f["pago"]:
            raise definitions.ToolError("Essa fatura já está paga. Para mudar o total, desfaça antes (pago false) e marque de novo.")
        before = len(d["lancamentos"])
        shared_data.pay(d, cid, None, paid=paid, today=today)
        diff = shared_data.statement_diff(d, f, bank, today) if bank else 0
        if len(d["lancamentos"]) < before:  # o desfeito tirou a diferença: a fatura volta ao total das compras
            f = shared_data._find_statement(d, cid)
        return (f"{'Paga' if paid else 'Voltou para a pagar'}: {f['descricao']} · {values._brl(f['valor'] + diff)} · vence {values._dm(f['vencimento'])} ({f['itens']} compras)."
                + (f" {'Faltavam' if diff > 0 else 'Sobravam'} {values._brl(abs(diff))} aqui: entrou na fatura como Diferença da fatura." if diff else ""))
    if bank:
        raise definitions.ToolError("total_no_banco: só numa fatura.")
    l = _find_entry(d, cid)
    if l.get("pulado"):
        raise definitions.ToolError("Esse lançamento foi apagado deste mês.")
    if l.get("ajuste") or l.get("desconto"):
        raise definitions.ToolError("Esse lançamento não se paga.")
    was_at, had, inv = bool(l.get("pago")), shared_data.applied(l), str(a.get("investimento") or "").strip()
    if paid and _investment(d, l, inv) and had and inv != l.get("investimento"):
        raise definitions.ToolError("Esse aporte já somou em outro investimento. Desfaça antes (pago false) e marque de novo.")
    if paid and not (value or l.get("valor") or 0) > 0:  # Entrava com R$ 0,00
        raise definitions.ToolError(f"{l.get('descricao')} está sem valor: mande valor (quanto foi pago).")
    x = shared_data._mark(d, l, paid, value if paid else None, today=today, investment=inv or None)
    if x is None:
        return f"Já estava a pagar: {_describe(d, l)}."
    _write_off_linked(d, x)  # o salário recebido leva junto o plano vinculado (o mut_pay da tela)
    return ("Marcado: " if paid else "Desfeito: ") + _describe(d, x) + "." + _contribution_text(d, x, was_at, had, today) + f" id: {x['id']}"
