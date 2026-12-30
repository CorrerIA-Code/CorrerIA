"""As faturas que chegam por e-mail: conferir, reconhecer o que já foi lançado e lançar."""

import re
from datetime import date
from datetime import timedelta
from services import calc
from services import notice_sensors
from services import yearly_bills
from integrations import card_purchases
from integrations import emails
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries
from assistant import fixed


def _bank_notice_sensors(d, a, _hoje):
    """Quais sensores da casa trazem o aviso do banco (o cartão Compras do cartão). Sem o sensor, só lista."""
    house, chosen = card_purchases.notice_sensors_of_house() or [], dict(card_purchases.chosen_sensors(d))

    def show(x):
        return f"{x['nome']} ({x['ent']})" + (f", de {chosen.get(x['ent']) or x['pessoa']}" if chosen.get(x["ent"]) or x["pessoa"] else "")
    if not a.get("sensor"):
        used, others = [show(x) for x in house if x["ent"] in chosen], [show(x) for x in house if x["ent"] not in chosen]
        return (("Trazem as compras: " + "; ".join(used) if used else "Nenhum sensor traz as compras") + (". Outros que podem trazer: " + "; ".join(others[:20]) if others else "") + ".")
    asked = values._texto(a["sensor"], 200)
    found = next((x for x in house if x["ent"] == asked.lower() or calc._sem_acento(x["nome"]).lower() == calc._sem_acento(asked).lower()), None)
    if a.get("usar") is False:
        ent = found["ent"] if found else asked.lower()
        if ent not in chosen:
            raise definitions.ErroFerramenta(f"«{asked}» não está entre os sensores que trazem as compras.")
        chosen.pop(ent)
    elif not found:
        raise definitions.ErroFerramenta(f"Não achei o sensor «{asked}». Sem o sensor, esta ferramenta lista os que servem.")
    else:
        chosen[found["ent"]] = values._texto(a.get("de_quem"), 40) or chosen.get(found["ent"], "")
    d["ajustes"]["compras_sensores"] = notice_sensors.clean_choices(chosen)
    return f"{found['nome'] if found else asked}: {'não traz mais' if a.get('usar') is False else 'traz'} as compras do aviso do banco."


def _regra_remetente(d, a, hoje):
    """As regras por remetente das Faturas por e-mail (o salvarRemetente e o Tirar da tela): Sempre é um fixo ou Nunca considerar."""
    aj = d.setdefault("ajustes", {})
    regras = [r for r in aj.get("email_remetentes") or [] if isinstance(r, dict) and r.get("de")]
    fixos = {r.get("id"): r.get("descricao", "") for r in d.get("recorrencias", []) if isinstance(r, dict)}

    def lista():
        if not regras:
            return "Nenhuma regra de remetente."
        return "As regras: " + "; ".join(f"{r['de']}: " + (f"sempre no fixo {fixos.get(r.get('fixo')) or r.get('fixo')}" if r.get("acao") == "fixo" else "nunca entra") for r in regras) + "."
    acao = a.get("acao")
    if acao is None and not a.get("de"):
        return lista()
    de = emails.limpar_remetente(a.get("de"))
    if not de or "." not in de:
        raise definitions.ErroFerramenta("de: o endereço do remetente ou a parte depois do @ (como loja.com.br).")
    if acao not in ("fixo", "nunca", "tirar"):
        raise definitions.ErroFerramenta("acao: fixo, nunca ou tirar.")
    tinha = any(r["de"] == de for r in regras)
    regras = [r for r in regras if r["de"] != de]
    if acao == "tirar":
        if not tinha:
            raise definitions.ErroFerramenta(f"Não há regra para {de}. " + lista())
        aj["email_remetentes"] = regras
        return f"Regra tirada: {de}."
    if len(regras) >= 50:
        raise definitions.ErroFerramenta("Já há 50 regras de remetente.")
    if acao == "fixo":
        fx = fixed._fixo(d, a.get("fixo"))
        regras.append({"de": de, "acao": "fixo", "fixo": fx["id"]})
        txt = f"Os e-mails de {de} vão para {fx.get('descricao', '')}."
    else:
        regras.append({"de": de, "acao": "nunca"})
        txt = f"Os e-mails de {de} não entram mais."
    aj["email_remetentes"] = regras
    return txt


# As linhas das faturas do e-mail como o Conferir lançamentos da tela as mostra (prepararRevisaoCaixa, iaPago e aplicarIACaixa): a conta
# pelo banco que a IA viu, o cartão, a categoria, o que parece já lançado, o pagamento da própria fatura e o fixo do remetente.
EMAIL_ESTADO = {"conferir": "para conferir", "lendo": "a IA ainda está lendo",
                "senha": "o PDF tem senha (cadastre em Mais › Configurações › Integrações › Senhas dos PDFs)", "erro": "não consegui ler"}
RE_PAG_FATURA = re.compile(r"^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)")


def _banco_por_nome(d, nome):
    n = values._norm(nome)
    if not n:
        return None
    bs = [b for b in d.get("bancos", []) if isinstance(b, dict) and values._norm(b.get("nome"))]
    return next((b for b in bs if values._norm(b.get("nome")) == n), None) or next((b for b in bs if values._norm(b["nome"]) in n or n in values._norm(b["nome"])), None)


def _conta_do_banco(contas, b, cartao, pessoa=""):
    """pessoa: de quem é o celular do aviso; a conta dela primeiro. O contaDoBanco da tela."""
    cs = [k for k, c in contas.items() if c.get("banco") == b.get("id")]
    if pessoa:
        cs.sort(key=lambda k: values._norm(contas[k].get("pessoa")).split(" ")[0] != values._norm(pessoa).split(" ")[0])
    return (cartao and next((k for k in cs if contas[k].get("cartao")), None)) or (cs[0] if cs else "")


def datas_das_parcelas(its):
    """Na fatura, a parcela 3/10 vem com o dia da compra, dois meses antes: a data dela é a da vez. O fim é a compra mais nova das outras
    linhas. Igual ao datasDasParcelas da tela."""
    fim = max((i["data"] for i in its if i["parcela_atual"] <= 1), default="")
    if not fim:
        return
    fim = date.fromisoformat(fim)
    for i in its:
        dia = date.fromisoformat(i["data"])
        if i["parcela_atual"] > 1 and (fim - dia).days > 31:
            vez = calc._data_mes(dia.year, dia.month + i["parcela_atual"] - 1, dia.day)
            if (vez - fim).days <= 31:
                i["data"] = vez.isoformat()


def parece_lancado(ls, it, hoje):
    """A linha lida é igual a um destes lançamentos: o valor, o começo do nome e até 2 dias de diferença; na mesma parcela da mesma
    compra, até 20 dias e uns centavos (a primeira vem com os que sobram). O pareceLancado da tela."""
    parcela = f"{it['parcela_atual']}/{it['parcelas_total']}" if it.get("parcelas_total") else ""
    di = date.fromisoformat(it["data"])
    for l in ls:
        vez, longe = bool(parcela) and l.get("parcela") == parcela, abs(((calc.parse_data(l.get("data")) or hoje) - di).days)
        falta, meu, dele = abs(calc.num(l.get("valor")) - it["valor"]), it.get("id_banco") or "", str(l.get("id_banco") or "")
        if l.get("tipo") != it["tipo"]:
            continue
        if meu and meu == dele:  # o número do banco (igual ao mesmoLancamento da tela)
            if falta < 0.01 or longe <= 5:
                return True
        elif (falta < (0.105 if vez else 0.01) and longe <= (20 if vez else 2) and values._norm(l.get("descricao"))[:4] == values._norm(it["descricao"])[:4]
              and not (meu and dele and _desenho(meu) == _desenho(dele))):
            return True
    return False


def _desenho(numero):
    """O jeito do número que o banco dá: dois com o mesmo jeito e diferentes são dois lançamentos (o desenhoId da tela)."""
    return re.sub(r"[0-9a-f]", "0", numero, flags=re.I)


def mesma_linha(a, b):
    """Duas linhas para conferir, de lugares diferentes, são a mesma compra: o valor, o começo do nome e até 2 dias."""
    return parece_lancado([a], b, date.today())


def ja_lancado(ls, it, contas=()):
    """O lançamento daqui que já é esta linha do extrato, com certeza: pago ou no cartão, na conta daquele banco e com o mesmo nome e
    valor. O que está a pagar não entra: ele ainda precisa da baixa, que a pessoa confirma. Numa compra separada, ela inteira (`_partes`)."""
    for l in calc.juntar_compra(ls):
        if ((l.get("pago") or l.get("cartao")) and not l.get("pulado") and bool(l.get("cartao")) == bool(it.get("cartao"))
                and not (contas and l.get("conta") and l["conta"] not in contas) and parece_lancado([l], it, date.today())):
            return l
    return None


def a_baixar(d, it, hoje):
    """A conta a pagar (ou a receber) que esta linha do extrato parece quitar, ou None: o mesmo valor, até 10 dias, também nos fixos do mês."""
    di = date.fromisoformat(it["data"])
    perto = [l for l in calc.juntar_compra(calc.ocorrencias_periodo(d, di - timedelta(days=10), di + timedelta(days=10)))
             if l.get("tipo") == it["tipo"] and not l.get("pago") and not l.get("cartao") and abs(yearly_bills._liquido(l) - it["valor"]) < 0.01]
    return min(perto, key=lambda l: abs(((calc.parse_data(l.get("data")) or hoje) - di).days), default=None)


def linhas_email(d, resultado, fixo="", hoje=None):
    """As linhas lidas de uma fatura, prontas para lançar como na tela (cada uma com o número na leitura, _k)."""
    hoje = hoje or date.today()
    contas, its, daqui = calc.mapa_contas(d), [], calc.juntar_compra(d.get("lancamentos", []))
    for k, x in enumerate((resultado or {}).get("lancamentos") or []):
        if not isinstance(x, dict) or calc.num(x.get("valor"), 0) <= 0:
            continue
        tipo = "receita" if x.get("tipo") == "receita" else "despesa"
        its.append({"_k": k, "tipo": tipo, "descricao": values._texto(x.get("descricao")) or ("Recebimento" if tipo == "receita" else "Despesa"),
                    "valor": round(calc.num(x.get("valor"), 0), 2), "data": (calc.parse_data(x.get("data")) or hoje).isoformat(),
                    "categoria": str(x.get("categoria") or ""), "cartao": x.get("cartao"), "banco": str(x.get("banco") or ""),
                    "situacao": x.get("situacao") or "", "pessoa": str(x.get("pessoa") or ""), "parcela_atual": int(calc.num(x.get("parcela_atual"), 0) or 0),
                    "parcelas_total": int(calc.num(x.get("parcelas_total"), 0) or 0), "pagamento_fatura": x.get("pagamento_fatura") is True,
                    "id_banco": str(x.get("id_banco") or "")})
    datas_das_parcelas(its)
    maioria = sum(1 for i in its if i["cartao"]) > len(its) / 2
    nome_banco = next((i["banco"] for i in its if i["banco"]), "")
    b, lista = _banco_por_nome(d, nome_banco), list(contas)
    if b:
        conta = _conta_do_banco(contas, b, maioria)
    elif nome_banco:  # um banco que não está cadastrado: sem conta, em vez de cair noutro banco
        conta = ""
    else:
        conta = (next((k for k in lista if contas[k].get("cartao")), "") if maioria else "") or (lista[0] if lista else "")
    no_cartao_todas = maioria and bool((contas.get(conta) or {}).get("cartao"))
    cats = {c.get("id"): c for c in d.get("categorias", [])}
    for it in its:
        bi = _banco_por_nome(d, it["banco"])
        ci = _conta_do_banco(contas, bi, it["cartao"], it["pessoa"]) if bi else ""
        it["conta"] = ci or ("" if it["banco"] and not bi else conta) or ""
        tem = bool((contas.get(it["conta"]) or {}).get("cartao"))
        it["desconsiderado"] = it["pagamento_fatura"] or (it["tipo"] == "receita" and (bool(it["cartao"]) or maioria)
                                                          and bool(RE_PAG_FATURA.search(values._norm(it["descricao"]))))
        # A receita no cartão é o estorno (desconta da fatura); o pagamento da própria fatura, não
        it["no_cartao"] = not it["desconsiderado"] and tem and (it["cartao"] is True if ci else no_cartao_todas and it["cartao"] is not False)
        if not it["categoria"] or it["categoria"] in ("c-outros-receb", "c-outros-gastos"):  # A IA não soube: o costume da casa
            it["categoria"] = calc.categoria_aprendida(d, it["tipo"], it.get("descricao")) or it["categoria"]
        if not it["categoria"]:
            it["categoria"] = "c-outros-receb" if it["tipo"] == "receita" else "c-outros-gastos"
        if it["categoria"] not in cats:
            it["categoria"] = next((c.get("id") for c in d.get("categorias", []) if c.get("tipo", "despesa") == it["tipo"]), "")
        it["dup"] = parece_lancado(daqui, it, hoje)
        baixa = a_baixar(d, it, hoje) if it["id_banco"] and not it["dup"] and not it["no_cartao"] else None
        it["baixa"] = str(baixa.get("descricao") or "") if baixa else ""
        it["fixo"] = ""
    r = next((x for x in d.get("recorrencias", []) if fixo and x.get("id") == fixo), None)
    alvo = r and next((i for i in its if i["tipo"] == "despesa"), None)
    if alvo:  # o remetente é um fixo (Sempre é um fixo): a primeira despesa vai para o fixo do mês, na conta e na categoria dele
        ym = alvo["data"][:7]
        m = next((l for l in d.get("lancamentos", []) if l.get("recorrencia") == r["id"] and l.get("competencia") == ym and not l.get("pulado")), None)
        alvo.update(fixo=r["id"], fixo_nome=r.get("descricao", ""), fixo_mes=ym,
                    dup=bool(m and m.get("pago") and abs(calc.num(m.get("valor")) - alvo["valor"]) < 0.01))
        if r.get("categoria") in cats:
            alvo["categoria"] = r["categoria"]
        if r.get("conta") in contas:
            alvo["conta"], alvo["no_cartao"] = r["conta"], bool(r.get("cartao")) and bool(contas[r["conta"]].get("cartao"))
    return its


def _pago_email(d, it, data, hoje, contas, pago=None):
    if isinstance(pago, bool):
        return pago
    if not it["no_cartao"] and it["situacao"] in ("feito", "pendente"):
        return it["situacao"] == "feito"
    dc = calc.data_caixa({"data": data, "conta": it["conta"], "cartao": it["no_cartao"]}, contas, d)
    return bool(dc and dc <= hoje)


def _unread_text(unread):
    """Quantos avisos do banco esperam a pessoa. O texto deles não sai do GerencIA: nem para a IA."""
    if not unread:
        return ""
    return (f"\n\n{unread} {'aviso do banco com valor que o GerencIA não entendeu' if unread == 1 else 'avisos do banco com valor que o GerencIA não entendeu'}: "
            "só a pessoa vê o texto e diz se é compra, em Agora › Avisos.")


def texto_faturas_email(d, itens, regras_fixo, hoje=None, unread=0):
    """A lista das faturas do e-mail que esperam a conferência. itens: as do email_publico do bill_emails.py; regras_fixo: o
    fixo de cada uma (id do e-mail -> id do fixo, ou ""); unread: quantos avisos do banco não foram entendidos."""
    hoje = hoje or date.today()
    if not itens:
        return "Nenhuma fatura do e-mail (nem foto ou PDF do WhatsApp) esperando a conferência." + _unread_text(unread)
    contas = calc.mapa_contas(d)
    L = [f"{len(itens)} {'fatura' if len(itens) == 1 else 'faturas'} esperando a conferência:"]
    for it in itens:
        de = it.get("de") or it.get("endereco") or ("WhatsApp" if it.get("origem") == "whatsapp" else "e-mail")
        quando = values._dm(str(it.get("recebido_em") or it.get("data") or "")[:10])
        L.append(f"\n- id {it['id']}: {de}{' (pelo WhatsApp)' if it.get('origem') == 'whatsapp' else ' (pelo aviso do banco)' if it.get('origem') == 'celular' else ' (o extrato, pelo Open Finance)' if it.get('origem') == 'banco' else ''}"
                 + (f", «{it['assunto']}»" if it.get("assunto") else "") + (f", chegou em {quando}" if quando else "")
                 + f" · {EMAIL_ESTADO.get(it.get('estado'), it.get('estado'))}" + (f" ({it['erro']})" if it.get("estado") == "erro" and it.get("erro") else ""))
        if it.get("estado") != "conferir":
            continue
        res = it.get("resultado") or {}
        linhas = linhas_email(d, res, "" if res.get("sem_fixo") else regras_fixo.get(it["id"], ""), hoje)
        for i in linhas:
            c = contas.get(i["conta"])
            extra = [values._nome_cat(d, i["categoria"]), (calc.nome_conta(c) + (" (cartão de crédito)" if i["no_cartao"] else "")) if c else "sem conta"]
            if i["parcelas_total"]:
                extra.append(f"parcela {i['parcela_atual']}/{i['parcelas_total']}")
            if i["fixo"]:
                extra.append(f"vai para o fixo {i['fixo_nome']} de {i['fixo_mes'][5:]}/{i['fixo_mes'][:4]}")
            if i["dup"]:
                extra.append("parece já lançado")
            if i["baixa"]:
                extra.append(f"parece a conta «{i['baixa']}», que está em aberto: em vez de lançar, marque como paga com gerencia_marcar_pago")
            if i["desconsiderado"]:
                extra.append("é o pagamento da própria fatura (não se lança)")
            L.append(f"  {i['_k'] + 1}. {'+' if i['tipo'] == 'receita' else '−'} {i['descricao']} · {values._brl(i['valor'])} · {values._dm(i['data'])} · "
                     + " · ".join(x for x in extra if x))
        invs = [x for x in res.get("investimentos") or [] if isinstance(x, dict)]
        if invs:
            L.append(f"  E {len(invs)} {'investimento' if len(invs) == 1 else 'investimentos'} (esses se conferem na tela).")
    L.append("\nPara lançar: gerencia_lancar_fatura_do_email (com os números das linhas, ou sem eles para as que valem); para tirar "
             "da conferência sem lançar: gerencia_ignorar_fatura_do_email.")
    return "\n".join(L) + _unread_text(unread)


def lancar_email(d, it, a, fixo="", hoje=None):
    """Lança as linhas de uma fatura do e-mail (it: a do email_publico, em conferir). Devolve (texto, as linhas que ficam
    para conferir, sem_fixo)."""
    hoje = hoje or date.today()
    res = it.get("resultado") or {}
    linhas = linhas_email(d, res, "" if res.get("sem_fixo") else fixo, hoje)
    pedidas = a.get("linhas")
    if pedidas is not None:
        if not isinstance(pedidas, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in pedidas):
            raise definitions.ErroFerramenta("linhas: uma lista com os números das linhas (1, 2, …).")
        validos = {i["_k"] + 1 for i in linhas}
        fora = [n for n in pedidas if n not in validos]
        if fora:
            raise definitions.ErroFerramenta(f"Essa fatura não tem a linha {fora[0]}. As linhas: {', '.join(str(n) for n in sorted(validos))}.")
        escolhidas = [i for i in linhas if i["_k"] + 1 in pedidas]
    else:
        escolhidas = [i for i in linhas if not i["dup"] and not i["desconsiderado"] and not i["baixa"]]
    if not escolhidas:
        raise definitions.ErroFerramenta("Nenhuma linha para lançar: as que a IA leu parecem já lançadas ou são o pagamento da fatura. "
                             "Diga os números das linhas, se quiser lançar mesmo assim, ou ignore a fatura.")
    contas = calc.mapa_contas(d)
    if a.get("conta") not in (None, ""):
        conta = values._conta(d, a.get("conta"))
        for i in escolhidas:
            i["conta"], i["no_cartao"] = conta, i["no_cartao"] and bool(contas[conta].get("cartao"))
    pago = a.get("pago") if isinstance(a.get("pago"), bool) else None
    feitos = []
    for i in escolhidas:
        base = {"tipo": i["tipo"], "descricao": i["descricao"], "valor": i["valor"], "categoria": i["categoria"], "conta": i["conta"],
                "cartao": i["no_cartao"], "obs": "", **({"id_banco": i["id_banco"]} if i["id_banco"] else {})}
        if i["tipo"] == "despesa" and i["categoria"] == "c-investimentos":
            base.update(aporte=True, cartao=False)
        if i["fixo"]:
            r = next(x for x in d["recorrencias"] if x["id"] == i["fixo"])
            ym, pg = i["fixo_mes"], _pago_email(d, i, i["data"], hoje, contas, pago)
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
            feitos.append(m)
            continue
        if i["parcelas_total"] and i["parcela_atual"]:
            g = "g-" + shared_data.uid()
            d0 = date.fromisoformat(i["data"])
            for p in range(i["parcela_atual"], i["parcelas_total"] + 1):  # as próximas parcelas também (o padrão da tela)
                dt = calc._data_mes(d0.year, d0.month + (p - i["parcela_atual"]), d0.day).isoformat()
                if p > i["parcela_atual"]:
                    base.pop("id_banco", None)  # o número do banco é só o desta parcela
                l = dict(base, id=shared_data.uid(), data=dt, parcela=f"{p}/{i['parcelas_total']}", grupo=g,
                         pago=_pago_email(d, i, dt, hoje, contas, pago) if p == i["parcela_atual"] else False)
                d["lancamentos"].append(l)
                if p == i["parcela_atual"]:
                    feitos.append(l)
        else:
            l = dict(base, id=shared_data.uid(), data=i["data"], pago=_pago_email(d, i, i["data"], hoje, contas, pago))
            d["lancamentos"].append(l)
            feitos.append(l)
    lancadas = {i["_k"] for i in escolhidas}
    resto = [i["_k"] for i in linhas if i["_k"] not in lancadas and not i["dup"] and not i["desconsiderado"]]
    invs = [k for k, x in enumerate(res.get("investimentos") or []) if isinstance(x, dict)]
    txt = f"Lançado {'das compras do cartão' if it.get('origem') == 'celular' else ('do extrato de ' if it.get('origem') == 'banco' else 'da fatura de ') + (it.get('de') or 'e-mail')}:\n" + "\n".join("- " + entries._descrever(d, l, contas) for l in feitos)
    txt += (f"\nFicam para conferir {len(resto)} {'linha' if len(resto) == 1 else 'linhas'}." if resto
            else ("" if it.get("origem") in ("celular", "banco") else "\nA fatura saiu da conferência.") if not invs else "")
    if invs:
        txt += f"\nOs {len(invs)} investimentos lidos continuam para conferir na tela."
    return txt, {"lancamentos": resto, "investimentos": invs}, any(i["fixo"] for i in escolhidas)
