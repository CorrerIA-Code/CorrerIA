"""As faturas que chegam por e-mail: conferir, reconhecer o que já foi lançado e lançar."""

import re
from datetime import date
from datetime import timedelta
from services import accounts as card_accounts
from services import calc
from services import notice_sensors
from services import purchase_notices
from services import yearly_bills
from integrations import card_purchases
from integrations import emails
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries
from assistant import fixed
from assistant import statement_rows
from shared.text_sizes import NAME, TEXT


def _bank_notice_sensors(d, a, _today):
    """Quais sensores da casa trazem o aviso do banco (o cartão Compras do cartão). Sem o sensor, só lista."""
    house, chosen = card_purchases.notice_sensors_of_house() or [], dict(card_purchases.chosen_sensors(d))

    def show(x):
        return f"{x['nome']} ({x['ent']})" + (f", de {chosen.get(x['ent']) or x['pessoa']}" if chosen.get(x["ent"]) or x["pessoa"] else "")
    if not a.get("sensor"):
        used, others = [show(x) for x in house if x["ent"] in chosen], [show(x) for x in house if x["ent"] not in chosen]
        return (("Trazem as compras: " + "; ".join(used) if used else "Nenhum sensor traz as compras") + (". Outros que podem trazer: " + "; ".join(others) if others else "") + ".")
    asked = values._text(a["sensor"], TEXT)
    found = next((x for x in house if x["ent"] == asked.lower() or calc._strip_accent(x["nome"]).lower() == calc._strip_accent(asked).lower()), None)
    if a.get("usar") is False:
        ent = found["ent"] if found else asked.lower()
        if ent not in chosen:
            raise definitions.ToolError(f"«{asked}» não está entre os sensores que trazem as compras.")
        chosen.pop(ent)
    elif not found:
        raise definitions.ToolError(f"Não achei o sensor «{asked}». Sem o sensor, esta ferramenta lista os que servem.")
    else:
        chosen[found["ent"]] = values._text(a.get("de_quem"), NAME) or chosen.get(found["ent"], "")
    d["ajustes"]["compras_sensores"] = notice_sensors.clean_choices(chosen)
    return f"{found['nome'] if found else asked}: {'não traz mais' if a.get('usar') is False else 'traz'} as compras do aviso do banco."


def _sender_rule(d, a, today):
    """As regras por remetente das Faturas por e-mail (o save_sender e o Tirar da tela): Sempre é um fixo ou Nunca considerar."""
    aj = d.setdefault("ajustes", {})
    rule_list = [r for r in aj.get("email_remetentes") or [] if isinstance(r, dict) and r.get("de")]
    recurrings = {r.get("id"): r.get("descricao", "") for r in d.get("recorrencias", []) if isinstance(r, dict)}

    def item_list():
        if not rule_list:
            return "Nenhuma regra de remetente."
        return "As regras: " + "; ".join(f"{r['de']}: " + (f"sempre no fixo {recurrings.get(r.get('fixo')) or r.get('fixo')}" if r.get("acao") == "fixo" else "nunca entra") for r in rule_list) + "."
    action = a.get("acao")
    if action is None and not a.get("de"):
        return item_list()
    src = emails.clean_sender(a.get("de"))
    if not src or "." not in src:
        raise definitions.ToolError("de: o endereço do remetente ou a parte depois do @ (como loja.com.br).")
    if action not in ("fixo", "nunca", "tirar"):
        raise definitions.ToolError("acao: fixo, nunca ou tirar.")
    dom = src.split("@", 1)[1] if "@" in src else ""
    if action == "tirar":
        same = (lambda d_: d_ in (src, dom)) if dom else (lambda d_: d_ == src or d_.endswith("@" + src))
        removed = [r["de"] for r in rule_list if same(r["de"])]
        if not removed:
            raise definitions.ToolError(f"Não há regra para {src}. " + item_list())
        aj["email_remetentes"] = [r for r in rule_list if not same(r["de"])]
        return f"Regra tirada: {', '.join(removed)}."
    rule_list = [r for r in rule_list if r["de"] != src]
    if len(rule_list) >= 50:
        raise definitions.ToolError("Já há 50 regras de remetente.")
    if action == "fixo":
        fx = fixed._recurring(d, a.get("fixo"))
        rule_list.append({"de": src, "acao": "fixo", "fixo": fx["id"]})
        txt = f"Os e-mails de {src} vão para {fx.get('descricao', '')}."
    else:
        rule_list.append({"de": src, "acao": "nunca"})
        txt = f"Os e-mails de {src} não entram mais."
    aj["email_remetentes"] = rule_list
    return txt


# As linhas das faturas do e-mail como o Conferir lançamentos da tela as mostra (prepare_cash_review, ai_paid e apply_cash_ai): a conta
# pelo banco que a IA viu, o cartão, a categoria, o que parece já lançado, o pagamento da própria fatura e o fixo do remetente.
EMAIL_STATE = {"conferir": "para conferir", "lendo": "a IA ainda está lendo",
                "senha": "o PDF tem senha (cadastre em Mais › Configurações › Integrações › Senhas dos PDFs)", "erro": "não consegui ler"}
RE_STATEMENT_PAY = re.compile(r"^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)")


def _bank_by_name(d, name):
    n = values._norm(name)
    if not n:
        return None
    bs = [b for b in d.get("bancos", []) if isinstance(b, dict) and values._norm(b.get("nome"))]
    return next((b for b in bs if values._norm(b.get("nome")) == n), None) or next((b for b in bs if values._norm(b["nome"]) in n or n in values._norm(b["nome"])), None)


def _bank_account(accounts, b, card, person=""):
    """pessoa: de quem é o celular do aviso; a conta dela primeiro. O account_of_bank da tela."""
    cs = [k for k, c in accounts.items() if c.get("banco") == b.get("id")]
    if person:
        cs.sort(key=lambda k: values._norm(accounts[k].get("pessoa")).split(" ")[0] != values._norm(person).split(" ")[0])
    return (card and next((k for k in cs if accounts[k].get("cartao")), None)) or (cs[0] if cs else "")


def installment_dates(its, card=None):
    """Na fatura, a parcela 3/10 vem com o dia da compra, dois meses antes: a data dela é a da vez. O fim é a compra mais nova das outras
    linhas; com o cartão (card), o dia em que ele fecha diz se a data da compra é de uma fatura antes desta. Igual ao installment_dates da tela."""
    end = max((i["data"] for i in its if i["parcela_atual"] <= 1), default="")
    if not end:
        return
    end = date.fromisoformat(end)
    this_one = card_accounts.statement_of(card, end) if card else None
    for i in its:
        day = date.fromisoformat(i["data"])
        if i["parcela_atual"] > 1 and ((end - day).days > 31 or card and card_accounts.statement_of(card, day) < this_one):
            occasion = calc._month_date(day.year, day.month + i["parcela_atual"] - 1, day.day)
            if (occasion - end).days <= 31:
                i["data"] = occasion.isoformat()


def looks_entered(ls, it, today):
    """A linha lida é igual a um destes lançamentos: o valor, o começo do nome e até 2 dias de diferença; na mesma parcela da mesma
    compra, até 20 dias e uns centavos (a primeira vem com os que sobram). O looks_entered da tela."""
    installment = f"{it['parcela_atual']}/{it['parcelas_total']}" if it.get("parcelas_total") else ""
    di = date.fromisoformat(it["data"])
    for l in ls:
        occasion, far = bool(installment) and l.get("parcela") == installment, abs(((calc.parse_data(l.get("data")) or today) - di).days)
        missing, my_one, dele = abs(calc.num(l.get("valor")) - it["valor"]), it.get("id_banco") or "", str(l.get("id_banco") or "")
        if l.get("tipo") != it["tipo"]:
            continue
        if my_one and my_one == dele:  # o número do banco (igual ao same_entry da tela)
            if missing < 0.01 or far <= 5:
                return True
        elif (missing < (0.105 if occasion else 0.01) and far <= (20 if occasion else 2) and values._norm(l.get("descricao"))[:4] == values._norm(it["descricao"])[:4]
              and not (my_one and dele and _drawing(my_one) == _drawing(dele))):
            return True
    return False


def _drawing(number):
    """O jeito do número que o banco dá: dois com o mesmo jeito e diferentes são dois lançamentos (o drawing_id da tela)."""
    return re.sub(r"[0-9a-f]", "0", number, flags=re.I)


def same_row(a, b):
    """Duas linhas para conferir, de lugares diferentes, são a mesma compra: o valor, o começo do nome e até 2 dias."""
    return looks_entered([a], b, date.today())


def already_posted(ls, it, accounts=()):
    """O lançamento daqui que já é esta linha do extrato, com certeza: pago ou no cartão, na conta daquele banco e com o mesmo nome e
    valor. O que está a pagar não entra: ele ainda precisa da baixa, que a pessoa confirma. Numa compra separada, ela inteira (`_partes`)."""
    for l in calc.merge_purchase(ls):
        if ((l.get("pago") or l.get("cartao")) and not l.get("pulado") and bool(l.get("cartao")) == bool(it.get("cartao"))
                and not (accounts and l.get("conta") and l["conta"] not in accounts) and looks_entered([l], it, date.today())):
            return l
    return None


def to_download(d, it, today):
    """A conta a pagar (ou a receber) que esta linha do extrato parece quitar, ou None: o mesmo valor, até 10 dias, também nos fixos do mês."""
    di = date.fromisoformat(it["data"])
    near = [l for l in calc.merge_purchase(calc.period_instances(d, di - timedelta(days=10), di + timedelta(days=10)))
             if l.get("tipo") == it["tipo"] and not l.get("pago") and not l.get("cartao") and abs(yearly_bills._net_pay(l) - it["valor"]) < 0.01]
    return min(near, key=lambda l: abs(((calc.parse_data(l.get("data")) or today) - di).days), default=None)


def email_rows(d, result, recurring="", today=None, statement=False):
    """As linhas lidas de uma fatura, prontas para lançar como na tela (cada uma com o número na leitura, _k). statement: é o extrato de um banco."""
    today = today or date.today()
    accounts, its, from_here = calc.accounts_map(d), [], calc.merge_purchase(d.get("lancamentos", []))
    for k, x in enumerate((result or {}).get("lancamentos") or []):
        if not isinstance(x, dict) or calc.num(x.get("valor"), 0) <= 0:
            continue
        kind = "receita" if x.get("tipo") == "receita" else "despesa"
        its.append({"_k": k, "tipo": kind, "descricao": values._text(x.get("descricao")) or ("Recebimento" if kind == "receita" else "Despesa"),
                    "valor": round(calc.num(x.get("valor"), 0), 2), "data": (calc.parse_data(x.get("data")) or today).isoformat(),
                    "categoria": str(x.get("categoria") or ""), "cartao": x.get("cartao"), "banco": str(x.get("banco") or ""),
                    "situacao": x.get("situacao") or "", "pessoa": str(x.get("pessoa") or ""), "parcela_atual": int(calc.num(x.get("parcela_atual"), 0) or 0),
                    "parcelas_total": int(calc.num(x.get("parcelas_total"), 0) or 0), "pagamento_fatura": x.get("pagamento_fatura") is True, "valor_total": calc.num(x.get("valor_total")),
                    "id_banco": str(x.get("id_banco") or "")})
    majority = sum(1 for i in its if i["cartao"]) > len(its) / 2
    bank_name = next((i["banco"] for i in its if i["banco"]), "")
    b, item_list = _bank_by_name(d, bank_name), list(accounts)
    if b:
        account = _bank_account(accounts, b, majority, its[0]["pessoa"] if statement else "")  # o extrato é de uma pessoa só
    elif bank_name:  # um banco que não está cadastrado: sem conta, em vez de cair noutro banco
        account = ""
    else:
        account = (next((k for k in item_list if accounts[k].get("cartao")), "") if majority else "") or (item_list[0] if item_list else "")
    on_card_all = majority and bool((accounts.get(account) or {}).get("cartao"))
    installment_dates(its, accounts[account] if on_card_all else None)
    cats = {c.get("id"): c for c in d.get("categorias", [])}
    paid_here = statement_rows.paid_statements(d, its, accounts) if statement and not majority else set()
    for it in its:
        bi = _bank_by_name(d, it["banco"])
        ci = _bank_account(accounts, bi, it["cartao"], it["pessoa"]) if bi else ""
        it["conta"] = ci or ("" if it["banco"] and not bi else account) or ""
        has = bool((accounts.get(it["conta"]) or {}).get("cartao"))
        it["desconsiderado"] = it["pagamento_fatura"] or (it["tipo"] == "receita" and (bool(it["cartao"]) or majority)
                                                          and bool(RE_STATEMENT_PAY.search(values._norm(it["descricao"])))) or it["_k"] in paid_here
        # A receita no cartão é o estorno (desconta da fatura); o pagamento da própria fatura, não
        it["no_cartao"] = not it["desconsiderado"] and has and (it["cartao"] is True if ci else on_card_all and it["cartao"] is not False)
        if not it["categoria"] or it["categoria"] in ("c-outros-receb", "c-outros-gastos"):  # A IA não soube: o costume da casa
            it["categoria"] = calc.learned_category(d, it["tipo"], it.get("descricao")) or it["categoria"]
        if not it["categoria"]:
            it["categoria"] = "c-outros-receb" if it["tipo"] == "receita" else "c-outros-gastos"
        if it["categoria"] not in cats:
            it["categoria"] = next((c.get("id") for c in d.get("categorias", []) if c.get("tipo", "despesa") == it["tipo"]), "")
        it["dup"] = not statement and looks_entered(from_here, it, today)
        lowers = to_download(d, it, today) if it["id_banco"] and not statement and not it["dup"] and not it["no_cartao"] else None
        it["baixa"] = str(lowers.get("descricao") or "") if lowers else ""
        it["fixo"] = ""
    if statement:
        found = statement_rows.find_here(d, [i for i in its if not i["desconsiderado"]], majority, account if b else "")
        for it in its:
            l, waits = found.get(it["_k"]) or ({}, False)
            it["dup"], it["baixa"] = bool(l) and not waits, str(l.get("descricao") or "") if waits else ""
    r = next((x for x in d.get("recorrencias", []) if recurring and x.get("id") == recurring), None)
    target = r and next((i for i in its if i["tipo"] == "despesa"), None)
    if target:  # o remetente é um fixo (Sempre é um fixo): a primeira despesa vai para o fixo do mês, na conta e na categoria dele
        ym = target["data"][:7]
        m = next((l for l in d.get("lancamentos", []) if l.get("recorrencia") == r["id"] and l.get("competencia") == ym and not l.get("pulado")), None)
        target.update(fixo=r["id"], fixo_nome=r.get("descricao", ""), fixo_mes=ym,
                    dup=bool(m and m.get("pago") and abs(calc.num(m.get("valor")) - target["valor"]) < 0.01))
        if r.get("categoria") in cats:
            target["categoria"] = r["categoria"]
        if r.get("conta") in accounts:
            target["conta"], target["no_cartao"] = r["conta"], bool(r.get("cartao")) and bool(accounts[r["conta"]].get("cartao"))
    return its


def _paid_email(d, it, data, today, accounts, paid=None):
    if isinstance(paid, bool):
        return paid
    if not it["no_cartao"] and it["situacao"] in ("feito", "pendente"):
        return it["situacao"] == "feito"
    dc = calc.cash_date({"data": data, "conta": it["conta"], "cartao": it["no_cartao"]}, accounts, d)
    return bool(dc and dc <= today)


def _unread_text(unread):
    """Quantos avisos do banco esperam a pessoa. O texto deles não sai do GerencIA: nem para a IA."""
    if not unread:
        return ""
    return (f"\n\n{unread} {'aviso do banco com valor que o GerencIA não entendeu' if unread == 1 else 'avisos do banco com valor que o GerencIA não entendeu'}: "
            "só a pessoa vê o texto e diz se é compra, em Agora › Avisos.")


def email_statements_text(d, items, recurring_rules, today=None, unread=0):
    """A lista das faturas do e-mail que esperam a conferência. itens: as do public_email do bill_emails.py; recurring_rules: o
    fixo de cada uma (id do e-mail -> id do fixo, ou ""); unread: quantos avisos do banco não foram entendidos."""
    today = today or date.today()
    if not items:
        return "Nenhuma fatura do e-mail (nem foto ou PDF do WhatsApp) esperando a conferência." + _unread_text(unread)
    accounts = calc.accounts_map(d)
    L = [f"{len(items)} {'fatura' if len(items) == 1 else 'faturas'} esperando a conferência:"]
    for it in items:
        src = it.get("de") or it.get("endereco") or ("WhatsApp" if it.get("origem") == "whatsapp" else "e-mail")
        when = values._dm(str(it.get("recebido_em") or it.get("data") or "")[:10])
        L.append(f"\n- id {it['id']}: {src}{' (pelo WhatsApp)' if it.get('origem') == 'whatsapp' else ' (pelo aviso do banco)' if it.get('origem') == 'celular' else ' (o extrato, pelo Open Finance)' if it.get('origem') == 'banco' else ''}"
                 + (f", «{it['assunto']}»" if it.get("assunto") else "") + (f", chegou em {when}" if when else "")
                 + f" · {EMAIL_STATE.get(it.get('estado'), it.get('estado'))}" + (f" ({it['erro']})" if it.get("estado") == "erro" and it.get("erro") else ""))
        if it.get("estado") != "conferir":
            continue
        res = it.get("resultado") or {}
        rows = email_rows(d, res, "" if res.get("sem_fixo") else recurring_rules.get(it["id"], ""), today, it.get("origem") == "banco")
        for i in rows:
            c = accounts.get(i["conta"])
            extra = [values._cat_name(d, i["categoria"]), (calc.account_name(c) + (" (cartão de crédito)" if i["no_cartao"] else "")) if c else "sem conta"]
            if i["parcelas_total"]:
                extra.append(f"parcela {i['parcela_atual']}/{i['parcelas_total']}")
            if i["fixo"]:
                extra.append(f"vai para o fixo {i['fixo_nome']} de {i['fixo_mes'][5:]}/{i['fixo_mes'][:4]}")
            if i["dup"]:
                extra.append("parece já lançado")
            if i["baixa"]:
                extra.append(f"parece a conta «{i['baixa']}», que está em aberto: em vez de lançar, marque como paga com gerencia_marcar_pago")
            if i["desconsiderado"]:
                extra.append("é o pagamento da fatura do cartão, e as compras já contam (não se lança)" if it.get("origem") == "banco" and i["tipo"] == "despesa"
                             else "é o pagamento da própria fatura (não se lança)")
            L.append(f"  {i['_k'] + 1}. {'+' if i['tipo'] == 'receita' else '−'} {i['descricao']} · {values._brl(i['valor'])} · {values._dm(i['data'])} · "
                     + " · ".join(x for x in extra if x))
        invs = [x for x in res.get("investimentos") or [] if isinstance(x, dict)]
        if invs:
            L.append(f"  E {len(invs)} {'investimento' if len(invs) == 1 else 'investimentos'} (esses se conferem na tela).")
    L.append("\nPara lançar: gerencia_lancar_fatura_do_email (com os números das linhas, ou sem eles para as que valem); para tirar "
             "da conferência sem lançar: gerencia_ignorar_fatura_do_email.")
    return "\n".join(L) + _unread_text(unread)


def post_email(d, it, a, recurring="", today=None):
    """Lança as linhas de uma fatura do e-mail (it: a do public_email, em conferir). Devolve (texto, as linhas que ficam
    para conferir, sem_fixo)."""
    today = today or date.today()
    res = it.get("resultado") or {}
    rows = email_rows(d, res, "" if res.get("sem_fixo") else recurring, today, it.get("origem") == "banco")
    requested = a.get("linhas")
    if requested is not None:
        if not isinstance(requested, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in requested):
            raise definitions.ToolError("linhas: uma lista com os números das linhas (1, 2, …).")
        valid_items = {i["_k"] + 1 for i in rows}
        outside = [n for n in requested if n not in valid_items]
        if outside:
            raise definitions.ToolError(f"Essa fatura não tem a linha {outside[0]}. As linhas: {', '.join(str(n) for n in sorted(valid_items))}.")
        chosen_list = [i for i in rows if i["_k"] + 1 in requested]
    else:
        chosen_list = [i for i in rows if not i["dup"] and not i["desconsiderado"] and not i["baixa"]]
    if not chosen_list:
        raise definitions.ToolError("Nenhuma linha para lançar: as que a IA leu parecem já lançadas ou são o pagamento da fatura. "
                             "Diga os números das linhas, se quiser lançar mesmo assim, ou ignore a fatura.")
    accounts = calc.accounts_map(d)
    if a.get("conta") not in (None, ""):
        account = values._account(d, a.get("conta"))
        for i in chosen_list:
            i["conta"], i["no_cartao"] = account, i["no_cartao"] and bool(accounts[account].get("cartao"))
    paid = a.get("pago") if isinstance(a.get("pago"), bool) else None
    done = []
    for i in chosen_list:
        base = {"tipo": i["tipo"], "descricao": i["descricao"], "valor": i["valor"], "categoria": i["categoria"], "conta": i["conta"],
                "cartao": i["no_cartao"], "obs": "", **({"id_banco": i["id_banco"]} if i["id_banco"] else {})}
        if i["tipo"] == "despesa" and i["categoria"] == "c-investimentos":
            base.update(aporte=True, cartao=False)
        if i["fixo"]:
            r = next(x for x in d["recorrencias"] if x["id"] == i["fixo"])
            ym, pg = i["fixo_mes"], _paid_email(d, i, i["data"], today, accounts, paid)
            if not calc.num(r.get("valor")) > 0:
                r["valor"] = i["valor"]
            if not r.get("conta") and i["conta"]:
                r.update(conta=i["conta"], cartao=base["cartao"])
            m = next((l for l in d["lancamentos"] if l.get("recorrencia") == r["id"] and l.get("competencia") == ym), None)
            if m:
                m.update(valor=i["valor"], conta=i["conta"] or m.get("conta", ""), cartao=base["cartao"], categoria=i["categoria"] or m.get("categoria", ""))
                if not m.get("pago"):
                    m.update(pago=pg, data=i["data"])
                m.pop("pulado", None)
            else:
                m = {"id": shared_data.uid(), "tipo": r.get("tipo", "despesa"), "descricao": r.get("descricao", i["descricao"]), "valor": i["valor"],
                     "categoria": i["categoria"] or r.get("categoria", ""), "conta": i["conta"], "cartao": base["cartao"], "data": i["data"],
                     "pago": pg, "obs": r.get("obs", ""), "recorrencia": r["id"], "competencia": ym}
                d["lancamentos"].append(m)
            done.append(m)
            continue
        if i["parcelas_total"] and i["parcela_atual"]:
            g = "g-" + shared_data.uid()
            d0 = date.fromisoformat(i["data"])
            for p in range(i["parcela_atual"], i["parcelas_total"] + 1):  # as próximas parcelas também (o padrão da tela)
                dt = calc._month_date(d0.year, d0.month + (p - i["parcela_atual"]), d0.day).isoformat()
                if p > i["parcela_atual"]:
                    base.pop("id_banco", None)  # o número do banco é só o desta parcela
                if p == i["parcelas_total"]:
                    base["valor"] = purchase_notices.last_installment(i["valor"], p, i["valor_total"])
                l = dict(base, id=shared_data.uid(), data=dt, parcela=f"{p}/{i['parcelas_total']}", grupo=g,
                         pago=_paid_email(d, i, dt, today, accounts, paid) if p == i["parcela_atual"] else False)
                d["lancamentos"].append(l)
                if p == i["parcela_atual"]:
                    done.append(l)
        else:
            l = dict(base, id=shared_data.uid(), data=i["data"], pago=_paid_email(d, i, i["data"], today, accounts, paid))
            d["lancamentos"].append(l)
            done.append(l)
    posted_list = {i["_k"] for i in chosen_list}
    rest = [i["_k"] for i in rows if i["_k"] not in posted_list and not i["dup"] and not i["desconsiderado"]]
    invs = [k for k, x in enumerate(res.get("investimentos") or []) if isinstance(x, dict)]
    txt = f"Lançado {'das compras do cartão' if it.get('origem') == 'celular' else ('do extrato de ' if it.get('origem') == 'banco' else 'da fatura de ') + (it.get('de') or 'e-mail')}:\n" + "\n".join("- " + entries._describe(d, l, accounts) for l in done)
    txt += (f"\nFicam para conferir {len(rest)} {'linha' if len(rest) == 1 else 'linhas'}." if rest
            else ("" if it.get("origem") in ("celular", "banco") else "\nA fatura saiu da conferência.") if not invs else "")
    if invs:
        txt += f"\nOs {len(invs)} investimentos lidos continuam para conferir na tela."
    return txt, {"lancamentos": rest, "investimentos": invs}, any(i["fixo"] for i in chosen_list)
