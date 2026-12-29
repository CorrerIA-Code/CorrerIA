"""Investimentos, cofrinhos, financiamentos, a reserva e as oportunidades."""

import math
from datetime import datetime
from services import calc
from integrations import stock_quotes, cvm, fund_quotas
from services import house_goods as bens_mod
from services import piggy_bank
from services import financing
from services import investment_tax
from integrations import shared_data
from services import emergency_fund
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values


def _investimentos(d, hoje, bens=None):
    ind, corrigir = d.get("indices", {}), calc.corrige_valores(d)
    bancos = {b.get("id"): b.get("nome", "") for b in d.get("bancos", [])}
    out = []
    for i in d.get("investimentos", []):
        it = {"id": i.get("id"), "nome": i.get("nome", ""), "banco": bancos.get(i.get("banco"), ""), "tipo": i.get("tipo", ""),
              "de_quem": "meu" if i.get("titular") != "terceiros" else (i.get("terceiro") or "terceiros"),
              "valor_hoje": round(calc.valor_hoje(i, ind, corrigir, hoje), 2), "valor_informado": round(calc.num(i.get("valor")), 2),
              "informado_em": i.get("data_valor") or "", "rendimento": calc.rotulo_taxa(i),
              "liquidez": "diária" if i.get("liquidez") == "diaria" else "no vencimento",
              "imposto_de_renda": investment_tax.brief(investment_tax.tax_bands(i, hoje)) + (" (informado pela pessoa)" if investment_tax.own_rate(i) is not None else "")}
        if i.get("vencimento"):
            it["vencimento"] = i["vencimento"]
        if i.get("obs"):
            it["obs"] = i["obs"]
        if stock_quotes.limpar_ticker(i.get("ticker")):  # Um papel da bolsa
            it.update(codigo=i["ticker"], quantidade=stock_quotes.quantidade(i.get("qtd")))
            if isinstance(i.get("cotacao"), dict) and i["cotacao"].get("preco"):
                it["cotacao"] = i["cotacao"]["preco"]
        elif i.get("tipo") == "fundo" and cvm.clean_cnpj(i.get("cnpj")):
            it.update(cnpj=i["cnpj"], quantidade=fund_quotas.quantity(i.get("qtd")))
            if isinstance(i.get("cotacao"), dict) and i["cotacao"].get("preco"):
                it.update(cota=i["cotacao"]["preco"], cota_do_dia=i["cotacao"].get("em") or "")
        out.append(it)
    # O patrimônio da tela (o placar do Agora): o seu, investido mais os bens (os do InventarIA, com o valor de hoje)
    casa = bens.get("hoje") or 0 if isinstance(bens, dict) and bens.get("ok") and bens.get("n") and d.get("ajustes", {}).get("bens") is not False else 0
    p = calc.patrimonio(d, hoje, casa)
    pat = {"patrimonio": p["patrimonio"], "investido": p["investido"], "bens": p["bens"], "de_outras_pessoas": p["de_outras_pessoas"],
           "rende_por_mes": p["rende_mes"], "como": "o da tela: só o seu, investido mais os bens; o rende por mês é antes do IR"}
    if p["falta_pagar"]:
        pat.update(falta_dos_financiamentos=p["falta_pagar"], como="o da tela: só o seu, investido mais os bens, menos o que falta dos financiamentos; o rende por mês é antes do IR")
    if casa:
        pat["bens_da_casa"] = {"valor_hoje": p["bens_da_casa"], "itens": bens.get("n"), "de_onde": "InventarIA, com a depreciação de cada categoria"}
    if d.get("ajustes", {}).get("bens") is not False and bens_mod.frase_aviso(bens):
        pat["aviso"] = bens_mod.frase_aviso(bens)
    return values._json({"patrimonio": pat, "investimentos": out, "imposto_de_renda": investment_tax.describe_table()})


def _mudar_cofrinho(d, a, hoje):
    """O Pôr dinheiro, o Gastou e o O que quer comprar do cofrinho."""
    acao, nome = values._norm(a.get("acao")), values._texto(a.get("nome"), 60)
    if acao not in ("por", "gastar", "quer"):
        raise definitions.ErroFerramenta("acao: pôr, gastar ou quer.")
    valor = values._valor(a.get("valor"), zero=acao == "quer")
    c = piggy_bank.achar(d, a.get("pessoa"))
    if not c and acao != "por":
        raise definitions.ErroFerramenta(f"{values._texto(a.get('pessoa'), 60) or 'Essa pessoa'} não tem cofrinho.")
    if acao == "quer":
        if valor and not nome:
            raise definitions.ErroFerramenta("Diga o que quer comprar (nome).")
        c.pop("quer", None)
        if valor:
            c["quer"] = {"nome": nome, "valor": valor}
    else:
        dia = values._data(a.get("data"), hoje)
        if dia > hoje:
            raise definitions.ErroFerramenta("A data não pode ser depois de hoje.")
        try:
            c = c or piggy_bank.abrir(d, a.get("pessoa"), shared_data.uid)
        except ValueError as e:
            raise definitions.ErroFerramenta(str(e)) from None
        piggy_bank.mexer(c, valor if acao == "por" else -valor, nome, dia.isoformat(), shared_data.uid)
    x = piggy_bank.resumo({"cofrinhos": [c]})[0]
    return f"{x['nome']} tem {values._brl(x['saldo'])}." + (f" Faltam {values._brl(x['falta'])} para {x['quer']}." if x.get("falta") else f" Já dá para {x['quer']}." if x.get("quer") else "")


def _achar_fin(d, v):
    k, fs = values._norm(v), d.get("financiamentos") or []
    x = next((f for f in fs if f["id"] == str(v or "")), None) or next((f for f in fs if k and values._norm(f["nome"]) == k), None)
    if not x and not k and len(fs) == 1:
        x = fs[0]
    if not x:
        raise definitions.ErroFerramenta((f"Não achei o financiamento {values._texto(v, 60)}." if k else "Diga qual financiamento.")
                             + (" Os daqui: " + ", ".join(f["nome"] for f in fs) + "." if fs else " Nenhum cadastrado."))
    return x


def _financiamentos(d, a, hoje):
    """O que falta de cada um e, com antecipar, a conta da janela."""
    if not financing.ligado(d):
        raise definitions.ErroFerramenta("Os Financiamentos estão desligados em Mais › Configurações › Opções › Investimentos.")
    fs = [_achar_fin(d, a["financiamento"])] if values._texto(a.get("financiamento")) else d.get("financiamentos") or []
    quanto = values._valor(a["antecipar"], "antecipar") if a.get("antecipar") is not None else 0
    if quanto and len(fs) != 1:
        fs = [_achar_fin(d, "")]
    out = []
    for f in fs:
        r = financing.resumo(f, hoje)
        x = {"id": f["id"], "nome": f["nome"], "tipo": f["tipo"], "falta_para_quitar_hoje": r["falta"], "parcelas_que_faltam": r["faltam"], "parcelas_pagas": r["pagas"],
             "proxima": r["proxima"], "acaba_em": r["fim"], "juros_ate_o_fim": r["juros"], "parcelas": "vão diminuindo" if f["sac"] else "iguais",
             "contrato": {"valor": f["valor"], "juros": f["juros"], "juros_em": f["juros_em"], "parcelas": f["vezes"], "primeira_parcela": f["primeira"]},
             "antecipacoes": f["extras"], **({"pelo_banco": f["banco"]} if f.get("banco") else {})}
        if quanto:
            s = financing.simular(d, f, quanto, "valor" if a.get("corta") == "valor" else "parcelas", hoje)
            x["antecipar"] = {"valor": s["valor"], "parcelas_a_menos": s["menos"], "economiza": s["economia"], "investido_renderia": s["renderia"], "quita": s["quita"],
                              "vale_mais": s["melhor"], "parcela_de": s["de"], "parcela_para": s["para"]} if s else "Já está tudo pago."
        out.append(x)
    return values._json({"financiamentos": out, "nota": "O número oficial é o do banco: seguros, taxas e correção ficam fora desta conta."})


def _mudar_fin(d, a, hoje):
    """O Novo e o Editar financiamento, o Já antecipei, o Acertar pelo banco e as lixeiras."""
    if not financing.ligado(d):
        raise definitions.ErroFerramenta("Os Financiamentos estão desligados em Mais › Configurações › Opções › Investimentos.")
    acao = a.get("acao")
    if acao not in ("novo", "editar", "antecipei", "banco", "tirar_antecipacao", "apagar"):
        raise definitions.ErroFerramenta("acao: novo, editar, antecipei, banco, tirar_antecipacao ou apagar.")
    fs = d.setdefault("financiamentos", [])
    f = {"id": "fi-" + shared_data.uid(), "tipo": "outro", "juros_em": "ano", "sac": False, "extras": []} if acao == "novo" else _achar_fin(d, a.get("financiamento"))
    if acao == "apagar":
        d["financiamentos"] = [x for x in fs if x is not f]
        return f"Financiamento apagado: {f['nome']}."
    if acao == "tirar_antecipacao":
        e = next((e for e in f["extras"] if e["id"] == str(a.get("antecipacao") or "")), None)
        if not e:
            raise definitions.ErroFerramenta("Não achei essa antecipação: use o id que gerencia_financiamentos mostra.")
        f["extras"].remove(e)
    elif acao in ("antecipei", "banco"):
        valor, dia = values._valor(a.get("valor")), values._data(a.get("data"), hoje)
        if dia > hoje:
            raise definitions.ErroFerramenta("A data não pode ser depois de hoje.")
        if acao == "banco":
            faltam = int(calc.num(a.get("parcelas")))
            if not 1 <= faltam <= financing.VEZES_MAX:
                raise definitions.ErroFerramenta("Diga quantas parcelas faltam (parcelas).")
            f["banco"] = {"valor": valor, "faltam": faltam, "data": dia.isoformat()}
        else:
            if valor > financing.resumo(f, dia)["falta"]:
                raise definitions.ErroFerramenta(f"É mais do que falta: {values._brl(financing.resumo(f, dia)['falta'])}.")
            f["extras"].append({"id": "fx-" + shared_data.uid(), "data": dia.isoformat(), "valor": valor, "corta": "valor" if a.get("corta") == "valor" else "parcelas"})
    else:
        novo = dict(f)
        for de, para in (("nome", "nome"), ("tipo", "tipo"), ("valor", "valor"), ("juros", "juros"), ("juros_em", "juros_em"), ("parcelas", "vezes"), ("primeira_parcela", "primeira"), ("diminuem", "sac")):
            if a.get(de) is not None:
                novo[para] = a[de]
        if acao == "editar" and novo == f:
            raise definitions.ErroFerramenta("Diga o que muda: nome, tipo, valor, juros, juros_em, parcelas, primeira_parcela ou diminuem.")
        if a.get("primeira_parcela") is not None:
            novo["primeira"] = values._data(a["primeira_parcela"], hoje, "primeira parcela", False).isoformat()
        certo = financing.limpar([novo])
        if not certo:
            raise definitions.ErroFerramenta("Falta algum dado do contrato, ou está fora da faixa: nome, valor, juros (de 0 a 100%), parcelas (de 1 a 600) e primeira_parcela.")
        if acao == "novo":
            fs.append(certo[0])
            f = certo[0]
        else:
            f.clear()
            f.update(certo[0])
    r = financing.resumo(f, hoje)
    return f"{f['nome']}: " + (f"faltam {values._brl(r['falta'])}, em {r['faltam']} {'parcela' if r['faltam'] == 1 else 'parcelas'}." if r["faltam"] else "tudo pago.")


def _set_details(inv, a, hoje):
    """O tipo, a data da aplicação e a outra alíquota, como na ficha: o que mudou, em palavras."""
    if a.get("tipo"):
        if a["tipo"] not in definitions.TIPOS_INV or "dinheiro" in (a["tipo"], inv.get("tipo")) or inv.get("tipo") == "bens":
            raise definitions.ErroFerramenta("Esse tipo não dá para trocar por aqui: abra o investimento no GerencIA.")
        inv["tipo"] = a["tipo"]
        if a["tipo"] not in stock_quotes.KINDS:
            for k in ("ticker", "qtd", "cotacao"):
                inv.pop(k, None)
    if a.get("aplicado_em"):
        day = values._data(a["aplicado_em"], hoje, "aplicado_em")
        if day > hoje:
            raise definitions.ErroFerramenta("aplicado_em: um dia até hoje.")
        inv["aplicado_em"] = day.isoformat()
    if a.get("aliquota_da_tabela") is True:
        inv.pop("aliquota", None)
    elif a.get("aliquota") is not None:
        if investment_tax.own_rate(a) is None:
            raise definitions.ErroFerramenta(f"aliquota: de 0 a {investment_tax.MAX_RATE}, em %.")
        inv["aliquota"] = a["aliquota"]
    changed = any(a.get(k) is not None for k in ("tipo", "aplicado_em", "aliquota", "aliquota_da_tabela"))
    return f"{definitions.TIPOS_INV.get(inv.get('tipo'), ('',))[0]}, imposto de renda: {investment_tax.brief(investment_tax.tax_bands(inv, hoje))}" if changed else ""


def _atualizar_inv(d, a, hoje):
    iid = str(a.get("id") or "").strip()
    inv = next((i for i in d.get("investimentos", []) if i.get("id") == iid), None)
    if not inv:
        raise definitions.ErroFerramenta(f"Investimento não encontrado: {iid}. Veja os ids em gerencia_investimentos.")
    details, name = _set_details(inv, a, hoje), f"Atualizado: {inv.get('nome', '')}: "
    if details and all(a.get(k) is None for k in ("saldo", "aporte", "resgate", "quantidade")):
        return f"{name}{details}."
    return name + _set_value(d, inv, a, hoje) + (f" {details[0].upper()}{details[1:]}." if details else "")


def _set_value(d, inv, a, hoje):
    dados = [k for k in ("saldo", "aporte", "resgate", "quantidade") if a.get(k) is not None]
    if len(dados) != 1:
        raise definitions.ErroFerramenta("Mande um só: saldo (o de agora), aporte, resgate ou, num papel da bolsa, quantidade.")
    ind, corrigir = d.get("indices", {}), calc.corrige_valores(d)
    antes = round(calc.valor_hoje(inv, ind, corrigir, hoje), 2)
    if dados[0] == "quantidade":  # Um papel da bolsa: a quantidade de agora; o valor é ela vezes a última cotação
        fundo = inv.get("tipo") == "fundo" and cvm.clean_cnpj(inv.get("cnpj"))
        q = fund_quotas.quantity(a["quantidade"]) if fundo else stock_quotes.quantidade(a["quantidade"])
        if not fundo and not stock_quotes.limpar_ticker(inv.get("ticker")):
            raise definitions.ErroFerramenta("Esse investimento não tem código da bolsa nem CNPJ de fundo: mande saldo, aporte ou resgate.")
        if not q:
            raise definitions.ErroFerramenta("quantidade: quantas ações ou cotas, um número maior que zero.")
        inv["qtd"] = q
        cota = inv.get("cotacao") or {}
        preco = cota.get("preco")
        if fundo and preco:  # o valor é do dia da cota
            inv.update(valor=round(q * preco, 2), data_valor=cota["em"])
            return f"{_cotas(q)} a {values._brl(preco)} = {values._brl(inv['valor'])}, com a cota de {values._dm(cota['em'])} (antes {values._brl(antes)})."
        if fundo:
            return f"{_cotas(q)}. O valor entra quando a cota da CVM chegar."
        if preco:
            calc.definir_valor(inv, round(q * preco, 2), hoje, ind, corrigir, hoje)
            return f"{q:g} de {inv['ticker']} a {values._brl(preco)} = {values._brl(round(q * preco, 2))} (antes {values._brl(antes)})."
        return f"{q:g} de {inv['ticker']}. O valor entra na próxima atualização das cotações."
    k = dados[0]
    v = values._valor(a[k], k, zero=k == "saldo")
    novo = v if k == "saldo" else antes + v if k == "aporte" else antes - v
    if novo < 0:
        raise definitions.ErroFerramenta(f"O resgate é maior que o valor de hoje ({values._brl(antes)}).")
    calc.definir_valor(inv, novo, hoje, ind, corrigir, hoje)
    dif = round(novo - antes, 2)
    obs = "sem mudança" if abs(dif) < 0.005 else f"{'aporte' if dif > 0 else 'resgate'} de {values._brl(abs(dif))}"
    return f"{values._brl(antes)} → {values._brl(novo)} ({obs})."


def _inv(d, v, campo="id"):
    iid = str(v or "").strip()
    inv = next((i for i in d.get("investimentos", []) if i.get("id") == iid), None)
    if not inv:
        raise definitions.ErroFerramenta(f"Investimento não encontrado ({campo}): {iid}. Veja os ids em gerencia_investimentos.")
    return inv


def _transferir_inv(d, a, hoje):
    """O confirmarTransferir da tela: o valor sai de um e entra no outro, pelo valor de hoje; passando tudo, a origem pode sair."""
    de, para = _inv(d, a.get("de"), "de"), _inv(d, a.get("para"), "para")
    if de is para:
        raise definitions.ErroFerramenta("A origem e o destino são o mesmo investimento.")
    ind, corrigir = d.get("indices", {}), calc.corrige_valores(d)
    atual = round(calc.valor_hoje(de, ind, corrigir, hoje), 2)
    if a.get("tudo") is True and a.get("valor") is None:
        v = atual
    elif a.get("valor") is None:
        raise definitions.ErroFerramenta("Diga o valor, ou tudo true.")
    else:
        v = values._valor(a.get("valor"))
    if not v > 0 or v > atual + 0.005:
        raise definitions.ErroFerramenta(f"O valor passa do que há em {de.get('nome', '')} hoje ({values._brl(atual)}).")
    tudo = abs(v - atual) < 0.005
    if a.get("apagar_origem") is True and not tudo:
        raise definitions.ErroFerramenta("apagar_origem só vale passando tudo.")
    calc.definir_valor(para, round(calc.valor_hoje(para, ind, corrigir, hoje) + v, 2), hoje, ind, corrigir, hoje)
    if tudo and a.get("apagar_origem") is True:
        d["investimentos"] = [i for i in d["investimentos"] if i is not de]
        fim = f"; {de.get('nome', '')} saiu da lista"
    else:
        calc.definir_valor(de, 0 if tudo else round(atual - v, 2), hoje, ind, corrigir, hoje)
        fim = ""
    return f"Transferido {values._brl(v)} de {de.get('nome', '')} para {para.get('nome', '')}{fim}."


def _apagar_inv(d, a, hoje):
    inv = _inv(d, a.get("id"))
    valor = round(calc.valor_hoje(inv, d.get("indices", {}), calc.corrige_valores(d), hoje), 2)
    d["investimentos"] = [i for i in d["investimentos"] if i is not inv]
    return f"Investimento apagado: {inv.get('nome', '')} ({values._brl(valor)})."


def _ajustar_saldo(d, a, hoje):
    """O Ajustar saldo da tela (confirmarAjuste na tela): a diferença para o saldo dito vira um lançamento de ajuste, pago hoje."""
    v = a.get("saldo")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or math.isnan(v) or abs(v) > 1e11:
        raise definitions.ErroFerramenta("saldo precisa ser um número, em reais (o saldo certo de agora).")
    antes = round(calc.caixa(d, hoje)["saldo"], 2)
    dif = round(float(v) - antes, 2)
    if abs(dif) < 0.01:
        return f"O saldo já está certo: {values._brl(antes)}."
    d["lancamentos"].append({"id": shared_data.uid(), "tipo": "receita" if dif > 0 else "despesa", "descricao": "Ajuste de saldo", "valor": abs(dif),
                             "categoria": "", "conta": "", "cartao": False, "data": hoje.isoformat(), "pago": True, "ajuste": True, "obs": ""})
    return f"Saldo ajustado: {values._brl(antes)} → {values._brl(round(float(v), 2))} (ajuste de {'+' if dif > 0 else '-'}{values._brl(abs(dif))})."


def _cotas(n):
    return (f"{n:.8f}".rstrip("0").rstrip(".").replace(".", ",")) + (" cota" if n == 1 else " cotas")


def _fundo(a, tipo):
    """Os campos de um fundo com a cota da CVM ({} sem o cnpj)."""
    if not a.get("cnpj"):
        return {}
    cnpj, qtd = cvm.clean_cnpj(a["cnpj"]), fund_quotas.quantity(a.get("quantidade"))
    if tipo != "fundo" or not cnpj:
        raise definitions.ErroFerramenta("cnpj: só no tipo fundo, com os 14 números. Procure em gerencia_procurar_fundo.")
    if not fund_quotas.is_on():
        raise definitions.ErroFerramenta(fund_quotas.OFF)
    if not qtd:
        raise definitions.ErroFerramenta("Num fundo com CNPJ, mande também a quantidade de cotas.")
    return {"cnpj": cnpj, "subclasse": cvm.clean_subclass(a.get("subclasse")), "qtd": qtd}


def _novo_inv(d, a, hoje):
    nome = values._texto(a.get("nome"), 80)
    if not nome:
        raise definitions.ErroFerramenta("Falta o nome.")
    tipo = a.get("tipo")
    if tipo not in definitions.TIPOS_INV:
        raise definitions.ErroFerramenta("Tipo inválido. Use: " + ", ".join(definitions.TIPOS_INV) + ".")
    _, idx_p, taxa_p, liq_p = definitions.TIPOS_INV[tipo]
    idx = a.get("indexador") or idx_p
    if idx not in definitions.INDEXADORES:
        raise definitions.ErroFerramenta("Rendimento inválido. Use: " + ", ".join(definitions.INDEXADORES) + ".")
    taxa = 0 if idx in ("poupanca", "parado") else (calc.num(a.get("taxa")) if a.get("taxa") is not None else (taxa_p if idx == idx_p else 0))
    liq = a.get("liquidez") if a.get("liquidez") in ("diaria", "vencimento") else liq_p
    venc = values._data(a.get("vencimento"), hoje, "vencimento").isoformat() if a.get("vencimento") else None
    # Um papel da bolsa: o código e a quantidade (o valor vem da cotação; sem ela ainda, o que a pessoa disse ou zero)
    ticker = stock_quotes.limpar_ticker(a.get("codigo")) if a.get("codigo") else ""
    qtd = stock_quotes.quantidade(a.get("quantidade")) if a.get("quantidade") is not None else 0
    fundo = _fundo(a, tipo)
    if a.get("codigo") and not ticker:
        raise definitions.ErroFerramenta("codigo: o código na bolsa, como PETR4 ou MXRF11.")
    if not fundo and bool(ticker) != bool(qtd):
        raise definitions.ErroFerramenta("Num papel da bolsa, mande o codigo e a quantidade juntos.")
    if a.get("valor") is None and not ticker and not fundo:
        raise definitions.ErroFerramenta("Falta o valor de hoje.")
    valor = values._valor(a.get("valor"), zero=True) if a.get("valor") is not None else 0
    banco_nome = values._texto(a.get("banco"), 60)
    b = None
    if banco_nome:
        n = values._norm(banco_nome)
        b = next((x for x in d["bancos"] if values._norm(x.get("nome")) == n), None) or \
            next((x for x in d["bancos"] if values._norm(x.get("nome")) and (values._norm(x.get("nome")) in n or n in values._norm(x.get("nome")))), None)
        if not b:
            usadas = {x.get("cor") for x in d["bancos"]}
            b = {"id": "b-" + shared_data.uid(), "nome": banco_nome, "cor": next((c for c in definitions.CORES_BANCO if c not in usadas), definitions.CORES_BANCO[0]),
                 "obs": "", "contas": []}
            d["bancos"].append(b)
    dono = values._texto(a.get("de_quem"), 60)
    if values._norm(dono) in ("meu", "minha", "eu", "proprio", "propria"):
        dono = ""
    agora = datetime.now().isoformat(timespec="seconds")
    inv = {"id": shared_data.uid(), "nome": nome, "banco": b["id"] if b else "", "tipo": tipo, "valor": valor, "data_valor": hoje.isoformat(),
           "indexador": idx, "taxa": taxa, "liquidez": liq, "vencimento": venc, "titular": "terceiros" if dono else "meu", "terceiro": dono,
           "obs": "", "fotos": [], "criado_em": agora, "atualizado_em": agora}
    if ticker:
        inv.update(ticker=ticker, qtd=qtd)
    tax = _set_details(inv, {k: a.get(k) for k in ("aplicado_em", "aliquota")}, hoje)
    inv.update(fundo)
    d["investimentos"].append(inv)
    return (f"Cadastrado: {nome}{' · ' + b['nome'] if b else ''} · {definitions.TIPOS_INV[tipo][0]} · {calc.rotulo_taxa(inv)} · {values._brl(valor)}"
            + (f" · {qtd:g} de {ticker} (o valor acompanha a cotação, com a chave da brapi posta no GerencIA)" if ticker else "")
            + (f" · {_cotas(fundo['qtd'])} (o valor acompanha a cota da CVM, que chega com uns dias de atraso)" if fundo else "")
            + (f" · vence {values._dm(venc)}" if venc else "") + (f" · de {dono}" if dono else "") + (f" · {tax}" if tax else "") + f". id: {inv['id']}")


def _meta_reserva(d, a, hoje):
    """A meta da Reserva (o abrirReserva da tela)."""
    n = a.get("meses")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= emergency_fund.META_ATE:
        raise definitions.ErroFerramenta(f"meses: de 1 a {emergency_fund.META_ATE}.")
    d.setdefault("ajustes", {})["reserva_meta"] = n
    r = emergency_fund.resumo(d, hoje)
    return f"Meta da reserva: {emergency_fund.cobre(n)}." + (f" Hoje ela cobre {emergency_fund.cobre(r['meses'])}" + (f"; faltam {values._brl(r['falta'])}." if r["falta"] else ".") if r else "")


def _depreciacao(d, a, hoje, bens=None):
    """O salvarTaxaBem da tela: a % por ano de um tipo de bem, também dos criados no InventarIA (bens, o bens_estado), que vale também nos
    bens cadastrados aqui."""
    aj = d.setdefault("ajustes", {})
    taxas = dict({x["id"]: x["taxa"] for x in (bens or {}).get("todas") or []}, **bens_mod.taxas(aj))
    nomes = dict(bens_mod.NOMES_PADRAO, **{x["id"]: x["nome"] for x in (bens or {}).get("todas") or []})
    for i in d.get("investimentos", []):
        if i.get("tipo") == "bens":
            for k in [i.get("categoria_bem")] + [p.get("categoria") for p in i.get("partes") or [] if isinstance(p, dict)]:
                if isinstance(k, str) and k and k != "varias":
                    nomes.setdefault(k, k)
    for k in taxas:
        nomes.setdefault(k, k)
    v = str(a.get("categoria") or "").strip()
    k = v if v in nomes else next((x for x, n in nomes.items() if values._norm(n) == values._norm(v)), None) \
        or next((x for x, n in nomes.items() if values._norm(v) and values._norm(v) in values._norm(n)), None)
    if not k:
        raise definitions.ErroFerramenta(f"Tipo de bem não encontrado: {v or '(vazio)'}. Os de agora: " + "; ".join(f"{n} ({calc.fmt_num(taxas.get(x, 0), 2).rstrip('0').rstrip(',')}% ao ano)" for x, n in nomes.items()) + ".")
    t = a.get("taxa")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not -50 <= t <= 100:
        raise definitions.ErroFerramenta("taxa: a % ao ano, de -50 a 100 (negativa valoriza).")
    t = round(float(t), 2)
    aj["bens_taxas"] = dict(aj.get("bens_taxas") or {}, **{k: t})
    for i in d.get("investimentos", []):
        if i.get("tipo") != "bens":
            continue
        partes = [p for p in i.get("partes") or [] if isinstance(p, dict)]
        if partes:
            if any(p.get("categoria") == k for p in partes):
                for p in partes:
                    if p.get("categoria") == k:
                        p["taxa"] = t
                tot = sum(calc.num(p.get("valor")) for p in partes)
                i["taxa"] = round(sum(calc.num(p.get("valor")) * calc.num(p.get("taxa")) for p in partes) / tot, 2) if tot else 0
        elif (i.get("categoria_bem") or "outros") == k:
            i["taxa"] = t
    pct = calc.fmt_num(abs(t), 2).rstrip("0").rstrip(",")
    return f"{nomes[k]}: " + (f"valoriza {pct}% por ano." if t < 0 else f"perde {pct}% por ano." if t > 0 else "mantém o valor.")


def texto_oportunidades(avaliadas, promos, so_passam=False, ia=True, avisos=""):
    """A ferramenta oportunidades (o server.py junta o que foi lido): os investimentos que passam do que a casa quer
    primeiro, as três melhores de cada família que não passam (sem so_passam) e as assinaturas em promoção."""
    from services import rate_opportunities as op
    from services import promotion_search
    passam = [x for x in avaliadas if x.get("passa")]
    outras, vistos = [], {}
    if not so_passam:
        for x in avaliadas:
            if not x.get("passa") and vistos.get(x["eq"]["grupo"], 0) < 3:
                vistos[x["eq"]["grupo"]] = vistos.get(x["eq"]["grupo"], 0) + 1
                outras.append(x)

    def linha(x):
        t = f"- {op.linha_aviso(x)} · {x.get('fonte') or ''}"
        if x.get("vencimento"):
            t += f" · vence em {values._dm(x['vencimento'])}"
        if x.get("minimo"):
            t += f" · mínimo {values._brl(x['minimo'])}"
        return t

    L = ["Investimentos que passam do que a casa quer:" if passam else "Nenhum investimento passa do que a casa quer agora."]
    L += [linha(x) for x in passam]
    if outras:
        L.append("Outros, os melhores de cada tipo:")
        L += [linha(x) for x in outras]
    if not ia:
        L.append("As ofertas dos bancos e as assinaturas em promoção pedem o Usar IA ligado no GerencIA.")
    elif promos:
        L.append("Assinaturas em promoção:")
        L += [f"- {promotion_search.linha(x['nome'], x)}" + (f", até {values._dm(x['ate'])}" if x.get("ate") else "") for x in promos]
    else:
        L.append("Nenhuma assinatura em promoção.")
    if avisos:
        L.append(avisos)
    return "\n".join(L)
