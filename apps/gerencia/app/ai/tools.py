"""As ferramentas que a Conversa e o CorrerIA usam."""
import json
import threading
from datetime import date

from services import year_gerencia as home_year
from services import benefit_reading
from services import calc
from integrations import exchange_rates
from ai import chat
from integrations import stock_quotes, cvm
from integrations import emails
from ai import tools_gerencia as toolbox
from services import charts_gerencia as charts
from integrations import shared_data
from services import rate_opportunities
from ai import conversation, usage, whatsapp
from data import backup, store, tables
from helpers import pdf_passwords
from integrations import apps, bill_emails, energy, fund_quotas, open_finance, quotes, unread_purchases
from services import benefits, card_limit, investment_offers, promotions, savings_tips
import settings
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries
from assistant import analysis
from assistant import energy as assistant_energy
from assistant import investments
from assistant import registers
from assistant import benefits as assistant_benefits
from assistant import email_bills


def check_now(the_what):
    """Os botões Conferir e Atualizar da tela, pelo CorrerIA: começa em segundo plano e diz o que começou."""
    d = store.load()
    if the_what == "cotacoes":
        if not quotes._brapi_read().get("token"):
            raise ValueError("As cotações da bolsa não estão ligadas: ponha a chave em Mais › Configurações › Integrações › Cotações da B3.")
        if not stock_quotes.papers(d):
            raise ValueError("Nenhum investimento tem código da bolsa.")
        threading.Thread(target=quotes.quotes_without_error, daemon=True).start()
        return "Buscando as cotações agora. Em instantes, veja em gerencia_investimentos."
    if the_what == "fundos":
        if not fund_quotas.is_on():
            raise ValueError(fund_quotas.OFF)
        if not fund_quotas.funds(d):
            raise ValueError("Nenhum investimento tem o CNPJ do fundo e a quantidade de cotas.")
        threading.Thread(target=fund_quotas.quietly, daemon=True).start()
        return "Buscando a cota dos fundos agora. Em instantes, veja em gerencia_investimentos."
    if the_what == "bancos":
        if d["ajustes"].get("openfinance") is not True or not open_finance.BANKS_OPEN_FINANCE.state()["bancos"]:
            raise ValueError("Nenhum banco ligado: ponha as chaves em Mais › Configurações › Integrações › Bancos pelo Open Finance.")
        threading.Thread(target=open_finance.banks_without_error, daemon=True).start()
        return "Buscando o extrato dos bancos agora. Em instantes, veja em gerencia_faturas_do_email."
    if the_what == "faturas":
        bill_emails.email_search()
        return "Procurando faturas no e-mail agora. Em instantes, veja em gerencia_faturas_do_email."
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada no GerencIA (Mais › Configurações › Integrações): sem ela, o GerencIA não confere.")
    if the_what == "dicas":
        if not savings_tips.yearly_tips_on(d):
            raise ValueError("As dicas de economia estão desligadas no GerencIA (Mais › Configurações › Opções).")
        ok = savings_tips.start_check(force=True, manual=True)
        return ("Conferindo os preços das assinaturas agora." if ok is not False else "Já está conferindo as dicas.") + " Depois, veja em gerencia_dicas."
    if the_what == "oportunidades":
        if not investment_offers.oport_on(d):
            raise ValueError(promotions.OPPORT_DISABLED)
        ok = investment_offers.start_opportunities(force=True, manual=True)
        return ("Conferindo as taxas e as ofertas agora." if ok is not False else "Já está conferindo as oportunidades.") + " Depois, veja em gerencia_oportunidades."
    if the_what == "promocoes":
        if not promotions.promos_on(d):
            raise ValueError("As assinaturas em promoção estão desligadas no GerencIA.")
        ok = promotions.start_promos(force=True)
        return ("Conferindo as promoções das assinaturas agora." if ok is not False else "Já está conferindo as promoções.") + " Depois, veja em gerencia_oportunidades."
    raise ValueError("o_que: dicas, oportunidades, promocoes, cotacoes, fundos, bancos ou faturas.")


def use_tool(body):
    """Uma ferramenta chamada pelo CorrerIA: as de leitura só leem; as de gravar mudam os dados."""
    name = str(body.get("nome") or "")
    person = body.get("pessoa") if isinstance(body.get("pessoa"), dict) else {}
    client = str(body.get("cliente") or "CorrerIA")[:40]
    store.load()
    if store._BAD_FILE["erro"]:  # A casa vazia responderia «nenhuma conta»
        raise definitions.ToolError(store.DID_NOT_OPEN_OUTSIDE)
    toolbox.check_arguments(name, body.get("argumentos"))
    if name == "agora":  # O Agora do CorrerIA pede a cada minuto: não conta como uso
        d, today = store.load(), date.today()
        return {"texto": analysis.now_text(d, today, shared_data.notices(d, bill_emails.pending_emails(d), today, promotions.recent_promos(d, today), len(unread_purchases.waiting(d))),
                                                 conversation.chart_signals(d, today))}
    if name == "indicadores":  # Os números dos gráficos para o CorrerIA; com graficos, para a Conversa analisar (conta como uso)
        d, today = store.load(), date.today()
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        if a.get("ano") is not None:  # O ano da casa do CorrerIA
            if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
                raise definitions.ToolError("ano: use 4 números, como 2026.")
            return {"texto": json.dumps(home_year.of_home(d, a["ano"], a.get("dinheiro") is True, today), ensure_ascii=False, separators=(",", ":"))}
        if a.get("graficos") is True:
            apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        return {"texto": json.dumps(charts.indicators(d, today, card_limit.read_usage(), a.get("graficos") is True), ensure_ascii=False, separators=(",", ":"))}
    if name == "cotas":
        apis = []
        est = quotes.quotes_state()
        if est.get("tem"):
            c = est.get("cota") or quotes._brapi_quota(quotes._brapi_read())
            if c["limite"]:  # até a brapi dizer o limite, não há cota para mostrar
                apis.append({"nome": "Cotações da B3 (brapi.dev)", "periodo": "mes", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": c["real"]})
        return {"texto": json.dumps({"app": "GerencIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))}
    if name == "procurar_fundo":
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        try:
            r = fund_quotas.search(a.get("nome"))
        except (ValueError, cvm.Err) as e:
            raise definitions.ToolError(str(e)) from None
        return {"texto": json.dumps(r, ensure_ascii=False, separators=(",", ":"))}
    if name == "como_usar":  # O que o manual diz, com o que está ligado
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        question = str(a.get("pergunta") or "").strip()[:500]
        if not question:
            raise definitions.ToolError("pergunta: o que a pessoa quer saber fazer no GerencIA.")
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        return {"texto": chat.MANUAL.response(question, apps.what_is_enabled(store.load()), tables.numbers_for_ai)}
    if name == "oportunidades":
        d = store.load()
        if not investment_offers.oport_on(d):
            raise definitions.ToolError(promotions.OPPORT_DISABLED)
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        c = investment_offers.oport_read()
        av = rate_opportunities.rate(investment_offers.oport_all(d, c), d)
        t = c.get("tesouro") or {}
        notice = "" if av else ("O Tesouro Direto ainda não foi lido: abra Mais › Oportunidades no GerencIA." if not t.get("titulos") else "")
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        return {"texto": investments.opportunities_text(av, promotions.promos_state(d, fire=False).get("promocoes") or [] if promotions.promos_on(d) else [],
                                                         a.get("so_as_que_passam") is True, usage.is_ai_enabled(d), notice)}
    if name == "ler_arquivo":  # A foto ou o PDF da conversa, lido pela IA daqui, sem gravar
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        item_list = whatsapp.correria_files(body)  # Todas as fotos e os PDFs da mensagem
        if not item_list:
            raise ValueError("Não veio arquivo nenhum: peça para a pessoa mandar a foto ou o PDF de novo.")
        the_what = a.get("o_que") or "lancamentos"
        if the_what not in ("lancamentos", "beneficios"):
            raise ValueError("o_que: lancamentos ou beneficios.")
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        try:
            r = whatsapp.read_correria_files(item_list, the_what)
        except pdf_passwords.PdfPasswordError:
            raise ValueError("Esse PDF tem senha, e nenhuma das senhas cadastradas abre. Cadastre a senha no GerencIA (Mais › Configurações › "
                             "Integrações › Senhas dos PDFs).") from None
        return {"texto": "\n".join(x for x in (assistant_benefits.read_file_text(the_what, r), whatsapp.left_out(r)) if x)}
    if name == "identificar_beneficios":  # O Identificar benefícios dos cartões, pela conta (sem gravar)
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        d = store.load()
        if not usage.is_ai_enabled(d):
            raise ValueError("A IA está desligada no GerencIA. Para usar, ligue em Mais › Configurações › Integrações.")
        cs = [(c, n) for c, n in benefit_reading.origins(d) if c.startswith("conta:")]
        wants = values._norm(a.get("conta"))
        found = [x for x in cs if wants and values._norm(x[1]) == wants] or [x for x in cs if wants and wants in values._norm(x[1])]
        if len(found) != 1:
            error = "Diga a conta" if not wants else f"Conta não encontrada: {a.get('conta')}" if not found else f"Mais de uma conta com «{a.get('conta')}»"
            raise ValueError(error + ". As contas: " + (", ".join(n for _, n in cs) or "nenhuma") + ".")
        origin, src = found[0]
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        r = benefits.benefits_read({"origem": origin})
        for b in r.get("beneficios") or []:
            b.setdefault("origem", origin)
            b.setdefault("de", src)
        return {"texto": assistant_benefits.read_file_text("beneficios", r).replace("Benefícios lidos do arquivo", f"Benefícios de {src}, pelo que a IA sabe (confira)", 1)}
    if name == "dispensar_dica":  # O Dispensar de cada dica e o Trazer de volta da tela
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        with store.LOCK:
            d = store.load()
            outside = [x for x in d["ajustes"].get("dicas_fora") or [] if isinstance(x, str)]
            if a.get("voltar_todas") is True:
                if not outside:
                    raise ValueError("Nenhuma dica foi dispensada.")
                d["ajustes"]["dicas_fora"] = []
                text = f"{len(outside)} {'dica voltou' if len(outside) == 1 else 'dicas voltaram'}."
            else:
                wants = values._norm(a.get("assinatura"))
                are_valid = savings_tips.valid_tips(d)
                found = [x for x in are_valid if wants and values._norm(x.get("nome")) == wants] or \
                          [x for x in are_valid if wants and wants in values._norm(x.get("nome"))]
                if len(found) != 1:
                    names = ", ".join(x["nome"] for x in are_valid) or "nenhuma agora"
                    raise ValueError(("Diga a assinatura da dica" if not wants else f"Dica não encontrada: {a.get('assinatura')}") + f". As dicas: {names}.")
                d["ajustes"]["dicas_fora"] = list(dict.fromkeys([*outside, found[0]["id"]]))
                text = f"Dica dispensada: {found[0]['nome']}."
            d["rev"] = d["rev"] + 1
            store.save(d)
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        settings.log("CorrerIA:", client, name, "→", text)
        return {"texto": text}
    if name == "conferir_agora":
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        text = check_now(a.get("o_que"))
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        settings.log("CorrerIA:", client, name, a.get("o_que"))
        return {"texto": text}
    if name == "procurar_beneficios":  # O Procurar de todos de Mais › Benefícios, em segundo plano
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        d = store.load()
        if not usage.is_ai_enabled(d):
            raise ValueError("A IA está desligada no GerencIA. Para usar, ligue em Mais › Configurações › Integrações.")
        group = a.get("grupo")
        if group not in benefits.BENEFIT_BATCH_GROUPS:
            raise ValueError("grupo: cartoes ou gerais.")
        request = {"grupo": group}
        if a.get("quais"):
            every_one = benefits.batch_sources(d, group)
            which_ones = a["quais"] if isinstance(a["quais"], list) else [a["quais"]]
            request["origens"] = []
            for q in which_ones:
                n = values._norm(q)
                did_find = [c for c, x in every_one if n and values._norm(x) == n] or [c for c, x in every_one if n and n in values._norm(x)]
                if len(did_find) != 1:
                    raise ValueError(("Não achei" if not did_find else "Mais de um com") + f" «{q}». Os que valem: " + (", ".join(x for _, x in every_one) or "nenhum") + ".")
                request["origens"].append(did_find[0])
        with benefits._benefit_batch_lock:
            already = bool(benefits.BENEFIT_BATCH.get("andando"))
        batch = benefits.start_benefit_batch(request)["lote"]
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        if already:
            return {"texto": f"Já tem uma procura andando: {batch['feitos']} de {batch['total']}. O que a IA achar fica em Mais › Benefícios para conferir."}
        return {"texto": f"Procurando os benefícios de {batch['total']} em segundo plano. O que a IA achar fica em Mais › Benefícios para conferir e cadastrar."}
    if name == "fazer_backup":
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        if isinstance(a.get("sozinho"), bool):  # Só a chave Criar backup sozinho
            apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
            settings.log("CorrerIA:", client, name, "sozinho", a["sozinho"])
            return {"texto": backup.enable_auto_backup(a["sozinho"])}
        r = backup.make_backup()
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        settings.log("CorrerIA:", client, name, r["arquivo"])
        return {"texto": f"Backup salvo em {r['pasta']}/{r['arquivo']}."}
    if name == "dicas":  # O que a tela das Dicas mostra, sem conferir nada agora
        d = store.load()
        est = savings_tips.tips_state(d, fire=False)
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        if not est.get("desligadas") and not usage.is_ai_enabled(d):
            return {"texto": "A IA está desligada no GerencIA (Mais › Configurações › Integrações): sem ela, o GerencIA não confere os planos anuais."}
        return {"texto": entries.tips_text(savings_tips.valid_tips(d, est) if not est.get("desligadas") else [], est.get("assinaturas") or [], bool(est.get("desligadas")))}
    if name == "assinaturas":  # As dos fixos; o plano, o que as dicas acharam na página oficial (sem conferir nada agora)
        d = store.load()
        subs = savings_tips.tips_state(d, fire=False).get("assinaturas") or [] if savings_tips.yearly_tips_on(d) else []
        plans = {x["rid"]: x["plano"] for x in subs if x.get("rid") and x.get("plano")}
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        return {"texto": registers.subscriptions_text(d, date.today(), plans)}
    if name == "conta_de_luz":  # O consumo de energia do mês em reais (o atual e o projetado)
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        e = energy.refresh_energy() if energy._energy_read().get("ligado") is True else energy.energy_state(meters=False)
        return {"texto": assistant_energy.electricity_bill_text(e, store.load())}
    if name == "cambio":  # A PTAX do Banco Central (e a conversão)
        a = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        return {"texto": assistant_energy.exchange_text(quotes.exchange_state()["moedas"], a)}
    if name in EMAIL_TOOLS:
        text, changed = email_tool(name, body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {})
        apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
        if changed:
            settings.log("CorrerIA:", client, name, "→", text.split("\n")[0][:160])
        return {"texto": text}
    args = body.get("argumentos")
    in_currency = name == "lancar" and isinstance(args, dict) and exchange_rates.currency(args.get("moeda")) in exchange_rates.CURRENCIES
    # o que pode demorar (a PTAX com o Banco Central fora: 3 × 15 s; o InventarIA) vem antes da trava: a tela não espera
    currencies = quotes.exchange_state()["moedas"] if in_currency else None
    assets_, extras = None, ""
    if name in ("resumo", "investimentos", "depreciacao"):  # A depreciacao, pelos tipos que a casa criou no InventarIA
        d0 = store.load()
        assets_, extras = apps.assets_state(d0), conversation.chat_extras(d0) if name == "resumo" else ""
    with store.LOCK:
        d = store.load()
        before = apps.was_published(d)
        text, changed = toolbox.call_fn(name, args, d, assets=assets_, extras=extras, currencies=currencies,
                                          light_power=energy.energy_auto() if name == "editar_lancamento" else "")
        if changed:
            d["rev"] = d["rev"] + 1
            store.save(d)
    apps.CORRERIA_USAGE["ultimo"] = {"app": client, "em": settings.now_iso(), "nome": name}
    if changed:  # O Salário por hora ligado pela conversa põe as Horas no Adicionar do CorrerIA; A taxa de um bem, no InventarIA
        apps.publish_if_changed(before, d)
    if changed and name in ("novo_investimento", "atualizar_investimento") and quotes._brapi_read().get("token") and stock_quotes.papers(d):
        threading.Thread(target=quotes.quotes_without_error, daemon=True).start()  # O papel novo já fica com o valor do dia
    if changed and name in ("novo_investimento", "atualizar_investimento") and fund_quotas.is_due():
        threading.Thread(target=fund_quotas.quietly, daemon=True).start()
    if changed:
        who = str(person.get("nome") or "")[:40]
        settings.log("CorrerIA:", client + (f" ({who})" if who else ""), name, "→", text.split("\n")[0][:160])
    return {"texto": text}


# As faturas do e-mail (e as fotos e PDFs pelo WhatsApp) que esperam a conferência. Lançar segue o Conferir lançamentos da tela, e a fatura
# fica para conferir só com o que sobrou, ou sai; ignorar é o Ignorar da tela
EMAIL_TOOLS = ("faturas_do_email", "lancar_fatura_do_email", "ignorar_fatura_do_email")


def _email_recurring(it, d):
    """O fixo do remetente (Sempre é um fixo), se ele ainda acontece (o recurring_from_email da tela), ou ""."""
    rg = emails.rule_def(it.get("endereco"), d["ajustes"].get("email_remetentes")) if it.get("endereco") else None
    if not rg or rg.get("acao") != "fixo":
        return ""
    r = next((x for x in d.get("recorrencias", []) if x.get("id") == rg.get("fixo")), None)
    return r["id"] if r and calc.still_valid(r, date.today().isoformat()[:7]) else ""


def email_tool(name, a):
    with store.LOCK:
        d = store.load()
        items = bill_emails.pending_emails(d)
        if name == "faturas_do_email":
            return email_bills.email_statements_text(d, items, {it["id"]: _email_recurring(it, d) for it in items}, unread=len(unread_purchases.waiting(d))), False
        eid = str(a.get("id") or "")
        it = next((x for x in items if x["id"] == eid), None)
        if not it:
            raise definitions.ToolError("Essa fatura não está mais para conferir: veja gerencia_faturas_do_email.")
        if name == "ignorar_fatura_do_email":
            bill_emails.email_close(eid, "ignorado", len((it.get("resultado") or {}).get("lancamentos") or []))
            return (f"Ignoradas: as {it['de'].lower()} saíram da conferência, sem lançar nada." if it["origem"] == "celular" else
                    f"Ignorado: o extrato de {it['de']} saiu da conferência, sem lançar nada." if it["origem"] == "banco" else
                    f"Ignorada: a fatura de {it.get('de') or 'e-mail'} saiu da conferência, sem lançar nada."), True
        if it["estado"] != "conferir":
            raise definitions.ToolError(f"Essa fatura ainda não dá para lançar: {email_bills.EMAIL_STATE.get(it['estado'], it['estado'])}.")
        text, rest, no_recurring = email_bills.post_email(d, it, a, _email_recurring(it, d))
        sights = len((it.get("resultado") or {}).get("lancamentos") or [])
        d["rev"] = d["rev"] + 1
        store.save(d)
        if rest["lancamentos"] or rest["investimentos"]:
            bill_emails.email_rest(eid, rest["lancamentos"], rest["investimentos"], no_recurring, sights)
        else:
            bill_emails.email_close(eid, "feito", sights)
    return text, True
