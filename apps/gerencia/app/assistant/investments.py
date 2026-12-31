"""Investimentos, cofrinhos, financiamentos, a reserva e as oportunidades."""

import math
from datetime import datetime
from services import calc
from integrations import stock_quotes, cvm, fund_quotas
from services import house_goods as bens_mod
from services import piggy_bank
from services import financing
from services import investment_quantity
from services import investment_tax
from integrations import shared_data
from services import emergency_fund
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from shared.text_sizes import NAME


def _investments(d, today, assets=None):
    ind, fix_up = d.get("indices", {}), calc.fix_values(d)
    banks = {b.get("id"): b.get("nome", "") for b in d.get("bancos", [])}
    out = []
    for i in d.get("investimentos", []):
        it = {"id": i.get("id"), "nome": i.get("nome", ""), "banco": banks.get(i.get("banco"), ""), "tipo": i.get("tipo", ""),
              "de_quem": "meu" if i.get("titular") != "terceiros" else (i.get("terceiro") or "terceiros"),
              "valor_hoje": round(calc.today_value(i, ind, fix_up, today), 2), "valor_informado": round(calc.num(i.get("valor")), 2),
              "informado_em": i.get("data_valor") or "", "rendimento": calc.rate_label(i),
              "liquidez": "diária" if i.get("liquidez") == "diaria" else "no vencimento",
              "imposto_de_renda": investment_tax.brief(investment_tax.tax_bands(i, today)) + (" (informado pela pessoa)" if investment_tax.own_rate(i) is not None else "")}
        if i.get("vencimento"):
            it["vencimento"] = i["vencimento"]
        if i.get("obs"):
            it["obs"] = i["obs"]
        if stock_quotes.clean_ticker(i.get("ticker")):  # Um papel da bolsa
            it.update(codigo=i["ticker"], quantidade=stock_quotes.quantity(i.get("qtd")))
            if isinstance(i.get("cotacao"), dict) and i["cotacao"].get("preco"):
                it["cotacao"] = i["cotacao"]["preco"]
        elif i.get("tipo") == "fundo" and cvm.clean_cnpj(i.get("cnpj")):
            it.update(cnpj=i["cnpj"], quantidade=fund_quotas.quantity(i.get("qtd")))
            if isinstance(i.get("cotacao"), dict) and i["cotacao"].get("preco"):
                it.update(cota=i["cotacao"]["preco"], cota_do_dia=i["cotacao"].get("em") or "")
        out.append(it)
    # O patrimônio da tela (o placar do Agora): o seu, investido mais os bens (os do InventarIA, com o valor de hoje)
    home = assets.get("hoje") or 0 if isinstance(assets, dict) and assets.get("ok") and assets.get("n") and d.get("ajustes", {}).get("bens") is not False else 0
    p = calc.wealth(d, today, home)
    pat = {"patrimonio": p["patrimonio"], "investido": p["investido"], "bens": p["bens"], "de_outras_pessoas": p["de_outras_pessoas"],
           "rende_por_mes": p["rende_mes"], "como": "o da tela: só o seu, investido mais os bens; o rende por mês é antes do IR"}
    if p["falta_pagar"]:
        pat.update(falta_dos_financiamentos=p["falta_pagar"], como="o da tela: só o seu, investido mais os bens, menos o que falta dos financiamentos; o rende por mês é antes do IR")
    if home:
        pat["bens_da_casa"] = {"valor_hoje": p["bens_da_casa"], "itens": assets.get("n"), "de_onde": "InventarIA, com a depreciação de cada categoria"}
    if d.get("ajustes", {}).get("bens") is not False and bens_mod.notice_sentence(assets):
        pat["aviso"] = bens_mod.notice_sentence(assets)
    return values._json({"patrimonio": pat, "investimentos": out, "imposto_de_renda": investment_tax.describe_table()})


def _change_piggy_bank(d, a, today):
    """O Pôr dinheiro, o Gastou e o O que quer comprar do cofrinho."""
    action, name = values._norm(a.get("acao")), values._text(a.get("nome"), NAME)
    if action not in ("por", "gastar", "quer"):
        raise definitions.ToolError("acao: pôr, gastar ou quer.")
    value = values._value(a.get("valor"), zero=action == "quer")
    c = piggy_bank.find(d, a.get("pessoa"))
    if not c and action != "por":
        raise definitions.ToolError(f"{values._text(a.get('pessoa'), NAME) or 'Essa pessoa'} não tem cofrinho.")
    if action == "quer":
        if value and not name:
            raise definitions.ToolError("Diga o que quer comprar (nome).")
        c.pop("quer", None)
        if value:
            c["quer"] = {"nome": name, "valor": value}
    else:
        day = values._data(a.get("data"), today)
        if day > today:
            raise definitions.ToolError("A data não pode ser depois de hoje.")
        try:
            c = c or piggy_bank.open_(d, a.get("pessoa"), shared_data.uid)
        except ValueError as e:
            raise definitions.ToolError(str(e)) from None
        piggy_bank.touch(c, value if action == "por" else -value, name, day.isoformat(), shared_data.uid)
    x = piggy_bank.summary({"cofrinhos": [c]})[0]
    return f"{x['nome']} tem {values._brl(x['saldo'])}." + (f" Faltam {values._brl(x['falta'])} para {x['quer']}." if x.get("falta") else f" Já dá para {x['quer']}." if x.get("quer") else "")


def _find_fin(d, v):
    k, fs = values._norm(v), d.get("financiamentos") or []
    x = next((f for f in fs if f["id"] == str(v or "")), None) or next((f for f in fs if k and values._norm(f["nome"]) == k), None)
    if not x and not k and len(fs) == 1:
        x = fs[0]
    if not x:
        raise definitions.ToolError((f"Não achei o financiamento {values._text(v, NAME)}." if k else "Diga qual financiamento.")
                             + (" Os daqui: " + ", ".join(f["nome"] for f in fs) + "." if fs else " Nenhum cadastrado."))
    return x


def _financing(d, a, today):
    """O que falta de cada um e, com antecipar, a conta da janela."""
    if not financing.is_enabled(d):
        raise definitions.ToolError("Os Financiamentos estão desligados em Mais › Configurações › Opções › Investimentos.")
    fs = [_find_fin(d, a["financiamento"])] if values._text(a.get("financiamento")) else d.get("financiamentos") or []
    how_much = values._value(a["antecipar"], "antecipar") if a.get("antecipar") is not None else 0
    if how_much and len(fs) != 1:
        fs = [_find_fin(d, "")]
    out = []
    for f in fs:
        r = financing.summary(f, today)
        x = {"id": f["id"], "nome": f["nome"], "tipo": f["tipo"], "falta_para_quitar_hoje": r["falta"], "parcelas_que_faltam": r["faltam"], "parcelas_pagas": r["pagas"],
             "proxima": r["proxima"], "acaba_em": r["fim"], "juros_ate_o_fim": r["juros"], "parcelas": "vão diminuindo" if f["sac"] else "iguais",
             "contrato": {"valor": f["valor"], "juros": f["juros"], "juros_em": f["juros_em"], "parcelas": f["vezes"], "primeira_parcela": f["primeira"]},
             "antecipacoes": f["extras"], **({"pelo_banco": f["banco"]} if f.get("banco") else {})}
        if how_much:
            s = financing.simulate(d, f, how_much, "valor" if a.get("corta") == "valor" else "parcelas", today)
            x["antecipar"] = {"valor": s["valor"], "parcelas_a_menos": s["menos"], "economiza": s["economia"], "investido_renderia": s["renderia"], "quita": s["quita"],
                              "vale_mais": s["melhor"], "parcela_de": s["de"], "parcela_para": s["para"]} if s else "Já está tudo pago."
        out.append(x)
    return values._json({"financiamentos": out, "nota": "O número oficial é o do banco: seguros, taxas e correção ficam fora desta conta."})


def _change_fin(d, a, today):
    """O Novo e o Editar financiamento, o Já antecipei, o Acertar pelo banco e as lixeiras."""
    if not financing.is_enabled(d):
        raise definitions.ToolError("Os Financiamentos estão desligados em Mais › Configurações › Opções › Investimentos.")
    action = a.get("acao")
    if action not in ("novo", "editar", "antecipei", "banco", "tirar_antecipacao", "apagar"):
        raise definitions.ToolError("acao: novo, editar, antecipei, banco, tirar_antecipacao ou apagar.")
    fs = d.setdefault("financiamentos", [])
    f = {"id": "fi-" + shared_data.uid(), "tipo": "outro", "juros_em": "ano", "sac": False, "extras": []} if action == "novo" else _find_fin(d, a.get("financiamento"))
    if action == "apagar":
        d["financiamentos"] = [x for x in fs if x is not f]
        return f"Financiamento apagado: {f['nome']}."
    if action == "tirar_antecipacao":
        e = next((e for e in f["extras"] if e["id"] == str(a.get("antecipacao") or "")), None)
        if not e:
            raise definitions.ToolError("Não achei essa antecipação: use o id que gerencia_financiamentos mostra.")
        f["extras"].remove(e)
    elif action in ("antecipei", "banco"):
        value, day = values._value(a.get("valor")), values._data(a.get("data"), today)
        if day > today:
            raise definitions.ToolError("A data não pode ser depois de hoje.")
        if action == "banco":
            still_missing = int(calc.num(a.get("parcelas")))
            if not 1 <= still_missing <= financing.TIMES_MAX:
                raise definitions.ToolError("Diga quantas parcelas faltam (parcelas).")
            f["banco"] = {"valor": value, "faltam": still_missing, "data": day.isoformat()}
        else:
            if value > financing.summary(f, day)["falta"]:
                raise definitions.ToolError(f"É mais do que falta: {values._brl(financing.summary(f, day)['falta'])}.")
            f["extras"].append({"id": "fx-" + shared_data.uid(), "data": day.isoformat(), "valor": value, "corta": "valor" if a.get("corta") == "valor" else "parcelas"})
    else:
        new_item = dict(f)
        for src, to in (("nome", "nome"), ("tipo", "tipo"), ("valor", "valor"), ("juros", "juros"), ("juros_em", "juros_em"), ("parcelas", "vezes"), ("primeira_parcela", "primeira"), ("diminuem", "sac")):
            if a.get(src) is not None:
                new_item[to] = a[src]
        if action == "editar" and new_item == f:
            raise definitions.ToolError("Diga o que muda: nome, tipo, valor, juros, juros_em, parcelas, primeira_parcela ou diminuem.")
        if a.get("primeira_parcela") is not None:
            new_item["primeira"] = values._data(a["primeira_parcela"], today, "primeira parcela", False).isoformat()
        correct = financing.clear([new_item])
        if not correct:
            raise definitions.ToolError("Falta algum dado do contrato, ou está fora da faixa: nome, valor, juros (de 0 a 100%), parcelas (de 1 a 600) e primeira_parcela.")
        if action == "novo":
            fs.append(correct[0])
            f = correct[0]
        else:
            f.clear()
            f.update(correct[0])
    r = financing.summary(f, today)
    return f"{f['nome']}: " + (f"faltam {values._brl(r['falta'])}, em {r['faltam']} {'parcela' if r['faltam'] == 1 else 'parcelas'}." if r["faltam"] else "tudo pago.")


def _set_details(inv, a, today):
    """O tipo, a data da aplicação e a outra alíquota, como na ficha: o que mudou, em palavras."""
    if a.get("tipo"):
        if a["tipo"] not in definitions.INV_KINDS or "dinheiro" in (a["tipo"], inv.get("tipo")) or inv.get("tipo") == "bens":
            raise definitions.ToolError("Esse tipo não dá para trocar por aqui: abra o investimento no GerencIA.")
        inv["tipo"] = a["tipo"]
        if a["tipo"] not in stock_quotes.KINDS:
            for k in ("ticker", "qtd", "cotacao"):
                inv.pop(k, None)
    if a.get("aplicado_em"):
        day = values._data(a["aplicado_em"], today, "aplicado_em")
        if day > today:
            raise definitions.ToolError("aplicado_em: um dia até hoje.")
        inv["aplicado_em"] = day.isoformat()
    if a.get("aliquota_da_tabela") is True:
        inv.pop("aliquota", None)
    elif a.get("aliquota") is not None:
        if investment_tax.own_rate(a) is None:
            raise definitions.ToolError(f"aliquota: de 0 a {investment_tax.MAX_RATE}, em %.")
        inv["aliquota"] = a["aliquota"]
    changed = any(a.get(k) is not None for k in ("tipo", "aplicado_em", "aliquota", "aliquota_da_tabela"))
    return f"{definitions.INV_KINDS.get(inv.get('tipo'), ('',))[0]}, imposto de renda: {investment_tax.brief(investment_tax.tax_bands(inv, today))}" if changed else ""


def _refresh_inv(d, a, today):
    iid = str(a.get("id") or "").strip()
    inv = next((i for i in d.get("investimentos", []) if i.get("id") == iid), None)
    if not inv:
        raise definitions.ToolError(f"Investimento não encontrado: {iid}. Veja os ids em gerencia_investimentos.")
    details, name = _set_details(inv, a, today), f"Atualizado: {inv.get('nome', '')}: "
    if details and all(a.get(k) is None for k in ("saldo", "aporte", "resgate", "quantidade")):
        return f"{name}{details}."
    return name + _set_value(d, inv, a, today) + (f" {details[0].upper()}{details[1:]}." if details else "")


def _set_value(d, inv, a, today):
    data = [k for k in ("saldo", "aporte", "resgate", "quantidade") if a.get(k) is not None]
    if len(data) != 1:
        raise definitions.ToolError("Mande um só: saldo (o de agora), aporte, resgate ou, num papel da bolsa, quantidade.")
    ind, fix_up = d.get("indices", {}), calc.fix_values(d)
    before = round(calc.today_value(inv, ind, fix_up, today), 2)
    if data[0] == "quantidade":  # Um papel da bolsa: a quantidade de agora; o valor é ela vezes a última cotação
        background = inv.get("tipo") == "fundo" and cvm.clean_cnpj(inv.get("cnpj"))
        q = fund_quotas.quantity(a["quantidade"]) if background else stock_quotes.quantity(a["quantidade"])
        if not background and not stock_quotes.clean_ticker(inv.get("ticker")):
            raise definitions.ToolError("Esse investimento não tem código da bolsa nem CNPJ de fundo: mande saldo, aporte ou resgate.")
        if not q:
            raise definitions.ToolError("quantidade: quantas ações ou cotas, um número maior que zero.")
        inv["qtd"] = q
        quota = inv.get("cotacao") or {}
        price = quota.get("preco")
        if background and price:  # o valor é do dia da cota
            inv.update(valor=round(q * price, 2), data_valor=quota["em"])
            return f"{_quotas(q)} a {values._brl(price)} = {values._brl(inv['valor'])}, com a cota de {values._dm(quota['em'])} (antes {values._brl(before)})."
        if background:
            return f"{_quotas(q)}. O valor entra quando a cota da CVM chegar."
        if price:
            calc.set_value(inv, round(q * price, 2), today, ind, fix_up, today)
            return f"{q:g} de {inv['ticker']} a {values._brl(price)} = {values._brl(round(q * price, 2))} (antes {values._brl(before)})."
        return f"{q:g} de {inv['ticker']}. O valor entra na próxima atualização das cotações."
    k = data[0]
    v = values._value(a[k], k, zero=k == "saldo")
    new_item = v if k == "saldo" else before + v if k == "aporte" else before - v
    if new_item < 0:
        raise definitions.ToolError(f"O resgate é maior que o valor de hoje ({values._brl(before)}).")
    calc.set_value(inv, new_item, today, ind, fix_up, today)
    diff, had = round(new_item - before, 2), calc.num(inv.get("qtd"))
    if k != "saldo":  # o saldo é o preço de hoje; o aporte e o resgate mudam quanto se tem
        investment_quantity.move(inv, diff, 0 if new_item == 0 else None)
    obs = "sem mudança" if abs(diff) < 0.005 else f"{'aporte' if diff > 0 else 'resgate'} de {values._brl(abs(diff))}"
    return f"{values._brl(before)} → {values._brl(new_item)} ({obs})." + investment_quantity.moved_text(inv, had)


def _inv(d, v, field="id"):
    iid = str(v or "").strip()
    inv = next((i for i in d.get("investimentos", []) if i.get("id") == iid), None)
    if not inv:
        raise definitions.ToolError(f"Investimento não encontrado ({field}): {iid}. Veja os ids em gerencia_investimentos.")
    return inv


def _transfer_inv(d, a, today):
    """O confirm_transfer da tela: o valor sai de um e entra no outro, pelo valor de hoje; passando tudo, a origem pode sair."""
    src, to = _inv(d, a.get("de"), "de"), _inv(d, a.get("para"), "para")
    if src is to:
        raise definitions.ToolError("A origem e o destino são o mesmo investimento.")
    ind, fix_up = d.get("indices", {}), calc.fix_values(d)
    current = round(calc.today_value(src, ind, fix_up, today), 2)
    if a.get("tudo") is True and a.get("valor") is None:
        v = current
    elif a.get("valor") is None:
        raise definitions.ToolError("Diga o valor, ou tudo true.")
    else:
        v = values._value(a.get("valor"))
    if not v > 0 or v > current + 0.005:
        raise definitions.ToolError(f"O valor passa do que há em {src.get('nome', '')} hoje ({values._brl(current)}).")
    everything, had = abs(v - current) < 0.005, [(i, calc.num(i.get("qtd"))) for i in (src, to)]
    if a.get("apagar_origem") is True and not everything:
        raise definitions.ToolError("apagar_origem só vale passando tudo.")
    calc.set_value(to, round(calc.today_value(to, ind, fix_up, today) + v, 2), today, ind, fix_up, today)
    investment_quantity.move(to, v)
    if everything and a.get("apagar_origem") is True:
        d["investimentos"] = [i for i in d["investimentos"] if i is not src]
        end = f"; {src.get('nome', '')} saiu da lista"
    else:
        calc.set_value(src, 0 if everything else round(current - v, 2), today, ind, fix_up, today)
        investment_quantity.move(src, -v, 0 if everything else None)
        end = ""
    return f"Transferido {values._brl(v)} de {src.get('nome', '')} para {to.get('nome', '')}{end}." + "".join(investment_quantity.moved_text(i, n) for i, n in had if calc.num(i.get("qtd")))


def _delete_inv(d, a, today):
    inv = _inv(d, a.get("id"))
    value = round(calc.today_value(inv, d.get("indices", {}), calc.fix_values(d), today), 2)
    d["investimentos"] = [i for i in d["investimentos"] if i is not inv]
    return f"Investimento apagado: {inv.get('nome', '')} ({values._brl(value)})."


def _adjust_balance(d, a, today):
    """O Ajustar saldo da tela (confirm_setting na tela): a diferença para o saldo dito vira um lançamento de ajuste, pago hoje."""
    v = a.get("saldo")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or math.isnan(v) or abs(v) > 1e11:
        raise definitions.ToolError("saldo precisa ser um número, em reais (o saldo certo de agora).")
    before = round(calc.box(d, today)["saldo"], 2)
    diff = round(float(v) - before, 2)
    if abs(diff) < 0.01:
        return f"O saldo já está certo: {values._brl(before)}."
    d["lancamentos"].append({"id": shared_data.uid(), "tipo": "receita" if diff > 0 else "despesa", "descricao": "Ajuste de saldo", "valor": abs(diff),
                             "categoria": "", "conta": "", "cartao": False, "data": today.isoformat(), "pago": True, "ajuste": True, "obs": ""})
    return f"Saldo ajustado: {values._brl(before)} → {values._brl(round(float(v), 2))} (ajuste de {'+' if diff > 0 else '-'}{values._brl(abs(diff))})."


def _quotas(n):
    return (f"{n:.8f}".rstrip("0").rstrip(".").replace(".", ",")) + (" cota" if n == 1 else " cotas")


def _fundo(a, kind):
    """Os campos de um fundo com a cota da CVM ({} sem o cnpj)."""
    if not a.get("cnpj"):
        return {}
    cnpj, qty_count = cvm.clean_cnpj(a["cnpj"]), fund_quotas.quantity(a.get("quantidade"))
    if kind != "fundo" or not cnpj:
        raise definitions.ToolError("cnpj: só no tipo fundo, com os 14 números. Procure em gerencia_procurar_fundo.")
    if not fund_quotas.is_on():
        raise definitions.ToolError(fund_quotas.OFF)
    if not qty_count:
        raise definitions.ToolError("Num fundo com CNPJ, mande também a quantidade de cotas.")
    return {"cnpj": cnpj, "subclasse": cvm.clean_subclass(a.get("subclasse")), "qtd": qty_count}


def _new_inv(d, a, today):
    name = values._text(a.get("nome"), NAME)
    if not name:
        raise definitions.ToolError("Falta o nome.")
    kind = a.get("tipo")
    if kind not in definitions.INV_KINDS:
        raise definitions.ToolError("Tipo inválido. Use: " + ", ".join(definitions.INV_KINDS) + ".")
    _, idx_p, rate_p, liq_p = definitions.INV_KINDS[kind]
    idx = a.get("indexador") or idx_p
    if idx not in definitions.INDEXERS:
        raise definitions.ToolError("Rendimento inválido. Use: " + ", ".join(definitions.INDEXERS) + ".")
    rate = 0 if idx in ("poupanca", "parado") else (calc.num(a.get("taxa")) if a.get("taxa") is not None else (rate_p if idx == idx_p else 0))
    liq = a.get("liquidez") if a.get("liquidez") in ("diaria", "vencimento") else liq_p
    due_d = values._data(a.get("vencimento"), today, "vencimento").isoformat() if a.get("vencimento") else None
    # Um papel da bolsa: o código e a quantidade (o valor vem da cotação; sem ela ainda, o que a pessoa disse ou zero)
    ticker = stock_quotes.clean_ticker(a.get("codigo")) if a.get("codigo") else ""
    qty_count = stock_quotes.quantity(a.get("quantidade")) if a.get("quantidade") is not None else 0
    background = _fundo(a, kind)
    if a.get("codigo") and not ticker:
        raise definitions.ToolError("codigo: o código na bolsa, como PETR4 ou MXRF11.")
    if not background and bool(ticker) != bool(qty_count):
        raise definitions.ToolError("Num papel da bolsa, mande o codigo e a quantidade juntos.")
    if a.get("valor") is None and not ticker and not background:
        raise definitions.ToolError("Falta o valor de hoje.")
    value = values._value(a.get("valor"), zero=True) if a.get("valor") is not None else 0
    bank_name = values._text(a.get("banco"), NAME)
    b = None
    if bank_name:
        n = values._norm(bank_name)
        b = next((x for x in d["bancos"] if values._norm(x.get("nome")) == n), None) or \
            next((x for x in d["bancos"] if values._norm(x.get("nome")) and (values._norm(x.get("nome")) in n or n in values._norm(x.get("nome")))), None)
        if not b:
            used = {x.get("cor") for x in d["bancos"]}
            b = {"id": "b-" + shared_data.uid(), "nome": bank_name, "cor": next((c for c in definitions.BANK_COLORS if c not in used), definitions.BANK_COLORS[0]),
                 "obs": "", "contas": []}
            d["bancos"].append(b)
    owner = values._text(a.get("de_quem"), NAME)
    if values._norm(owner) in ("meu", "minha", "eu", "proprio", "propria"):
        owner = ""
    now = datetime.now().isoformat(timespec="seconds")
    inv = {"id": shared_data.uid(), "nome": name, "banco": b["id"] if b else "", "tipo": kind, "valor": value, "data_valor": today.isoformat(),
           "indexador": idx, "taxa": rate, "liquidez": liq, "vencimento": due_d, "titular": "terceiros" if owner else "meu", "terceiro": owner,
           "obs": "", "fotos": [], "criado_em": now, "atualizado_em": now}
    if ticker:
        inv.update(ticker=ticker, qtd=qty_count)
    tax = _set_details(inv, {k: a.get(k) for k in ("aplicado_em", "aliquota")}, today)
    inv.update(background)
    d["investimentos"].append(inv)
    return (f"Cadastrado: {name}{' · ' + b['nome'] if b else ''} · {definitions.INV_KINDS[kind][0]} · {calc.rate_label(inv)} · {values._brl(value)}"
            + (f" · {qty_count:g} de {ticker} (o valor acompanha a cotação, com a chave da brapi posta no GerencIA)" if ticker else "")
            + (f" · {_quotas(background['qtd'])} (o valor acompanha a cota da CVM, que chega com uns dias de atraso)" if background else "")
            + (f" · vence {values._dm(due_d)}" if due_d else "") + (f" · de {owner}" if owner else "") + (f" · {tax}" if tax else "") + f". id: {inv['id']}")


def _reserve_goal(d, a, today):
    """A meta da Reserva (o open_reserve da tela)."""
    n = a.get("meses")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= emergency_fund.GOAL_UNTIL:
        raise definitions.ToolError(f"meses: de 1 a {emergency_fund.GOAL_UNTIL}.")
    d.setdefault("ajustes", {})["reserva_meta"] = n
    r = emergency_fund.summary(d, today)
    return f"Meta da reserva: {emergency_fund.covers(n)}." + (f" Hoje ela cobre {emergency_fund.covers(r['meses'])}" + (f"; faltam {values._brl(r['falta'])}." if r["falta"] else ".") if r else "")


def _depreciation(d, a, today, assets=None):
    """O save_asset_rate da tela: a % por ano de um tipo de bem, também dos criados no InventarIA (bens, o assets_state), que vale também nos
    bens cadastrados aqui."""
    aj = d.setdefault("ajustes", {})
    rates = dict({x["id"]: x["taxa"] for x in (assets or {}).get("todas") or []}, **bens_mod.rates(aj))
    names = dict(bens_mod.DEFAULT_NAMES, **{x["id"]: x["nome"] for x in (assets or {}).get("todas") or []})
    for i in d.get("investimentos", []):
        if i.get("tipo") == "bens":
            for k in [i.get("categoria_bem")] + [p.get("categoria") for p in i.get("partes") or [] if isinstance(p, dict)]:
                if isinstance(k, str) and k and k != "varias":
                    names.setdefault(k, k)
    for k in rates:
        names.setdefault(k, k)
    v = str(a.get("categoria") or "").strip()
    k = v if v in names else next((x for x, n in names.items() if values._norm(n) == values._norm(v)), None) \
        or next((x for x, n in names.items() if values._norm(v) and values._norm(v) in values._norm(n)), None)
    if not k:
        raise definitions.ToolError(f"Tipo de bem não encontrado: {v or '(vazio)'}. Os de agora: " + "; ".join(f"{n} ({calc.fmt_num(rates.get(x, 0), 2).rstrip('0').rstrip(',')}% ao ano)" for x, n in names.items()) + ".")
    t = a.get("taxa")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not -50 <= t <= 100:
        raise definitions.ToolError("taxa: a % ao ano, de -50 a 100 (negativa valoriza).")
    t = round(float(t), 2)
    aj["bens_taxas"] = dict(aj.get("bens_taxas") or {}, **{k: t})
    for i in d.get("investimentos", []):
        if i.get("tipo") != "bens":
            continue
        parts = [p for p in i.get("partes") or [] if isinstance(p, dict)]
        if parts:
            if any(p.get("categoria") == k for p in parts):
                for p in parts:
                    if p.get("categoria") == k:
                        p["taxa"] = t
                tot = sum(calc.num(p.get("valor")) for p in parts)
                i["taxa"] = round(sum(calc.num(p.get("valor")) * calc.num(p.get("taxa")) for p in parts) / tot, 2) if tot else 0
        elif (i.get("categoria_bem") or "outros") == k:
            i["taxa"] = t
    pct = calc.fmt_num(abs(t), 2).rstrip("0").rstrip(",")
    return f"{names[k]}: " + (f"valoriza {pct}% por ano." if t < 0 else f"perde {pct}% por ano." if t > 0 else "mantém o valor.")


def opportunities_text(rated, promos, only_pass=False, ia=True, notices=""):
    """A ferramenta oportunidades (o server.py junta o que foi lido): os investimentos que passam do que a casa quer
    primeiro, as três melhores de cada família que não passam (sem only_pass) e as assinaturas em promoção."""
    from services import rate_opportunities as op
    from services import promotion_search
    they_pass = [x for x in rated if x.get("passa")]
    other_ones, seen_items = [], {}
    if not only_pass:
        for x in rated:
            if not x.get("passa") and seen_items.get(x["eq"]["grupo"], 0) < 3:
                seen_items[x["eq"]["grupo"]] = seen_items.get(x["eq"]["grupo"], 0) + 1
                other_ones.append(x)

    def row(x):
        t = f"- {op.notice_row(x)} · {x.get('fonte') or ''}"
        if x.get("vencimento"):
            t += f" · vence em {values._dm(x['vencimento'])}"
        if x.get("minimo"):
            t += f" · mínimo {values._brl(x['minimo'])}"
        return t

    L = ["Investimentos que passam do que a casa quer:" if they_pass else "Nenhum investimento passa do que a casa quer agora."]
    L += [row(x) for x in they_pass]
    if other_ones:
        L.append("Outros, os melhores de cada tipo:")
        L += [row(x) for x in other_ones]
    if not ia:
        L.append("As ofertas dos bancos e as assinaturas em promoção pedem o Usar IA ligado no GerencIA.")
    elif promos:
        L.append("Assinaturas em promoção:")
        L += [f"- {promotion_search.row(x['nome'], x)}" + (f", até {values._dm(x['ate'])}" if x.get("ate") else "") for x in promos]
    else:
        L.append("Nenhuma assinatura em promoção.")
    if notices:
        L.append(notices)
    return "\n".join(L)
