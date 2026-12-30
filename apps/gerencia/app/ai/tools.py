"""As ferramentas que a Conversa e o CorrerIA usam."""
import json
import threading
from datetime import date

from services import year_gerencia as ano_da_casa
from services import benefit_reading
from services import calc
from integrations import exchange_rates
from ai import chat
from integrations import stock_quotes, cvm
from integrations import emails
from ai import tools_gerencia as ferramentas
from services import charts_gerencia as graficos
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


def conferir_agora(o_que):
    """Os botões Conferir e Atualizar da tela, pelo CorrerIA: começa em segundo plano e diz o que começou."""
    d = store.ler()
    if o_que == "cotacoes":
        if not quotes._brapi_ler().get("token"):
            raise ValueError("As cotações da bolsa não estão ligadas: ponha a chave em Mais › Configurações › Integrações › Cotações da B3.")
        if not stock_quotes.papeis(d):
            raise ValueError("Nenhum investimento tem código da bolsa.")
        threading.Thread(target=quotes.cotacoes_sem_erro, daemon=True).start()
        return "Buscando as cotações agora. Em instantes, veja em gerencia_investimentos."
    if o_que == "fundos":
        if not fund_quotas.is_on():
            raise ValueError(fund_quotas.OFF)
        if not fund_quotas.funds(d):
            raise ValueError("Nenhum investimento tem o CNPJ do fundo e a quantidade de cotas.")
        threading.Thread(target=fund_quotas.quietly, daemon=True).start()
        return "Buscando a cota dos fundos agora. Em instantes, veja em gerencia_investimentos."
    if o_que == "bancos":
        if d["ajustes"].get("openfinance") is not True or not open_finance.BANCOS.estado()["bancos"]:
            raise ValueError("Nenhum banco ligado: ponha as chaves em Mais › Configurações › Integrações › Bancos pelo Open Finance.")
        threading.Thread(target=open_finance.bancos_sem_erro, daemon=True).start()
        return "Buscando o extrato dos bancos agora. Em instantes, veja em gerencia_faturas_do_email."
    if o_que == "faturas":
        bill_emails.email_procurar()
        return "Procurando faturas no e-mail agora. Em instantes, veja em gerencia_faturas_do_email."
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada no GerencIA (Mais › Configurações › Integrações): sem ela, o GerencIA não confere.")
    if o_que == "dicas":
        ok = savings_tips.iniciar_conferencia(forcar=True, manual=True)
        return ("Conferindo os preços das assinaturas agora." if ok is not False else "Já está conferindo as dicas.") + " Depois, veja em gerencia_dicas."
    if o_que == "oportunidades":
        if not investment_offers.oport_on(d):
            raise ValueError(promotions.OPORT_DESLIGADAS)
        ok = investment_offers.iniciar_oport(forcar=True, manual=True)
        return ("Conferindo as taxas e as ofertas agora." if ok is not False else "Já está conferindo as oportunidades.") + " Depois, veja em gerencia_oportunidades."
    if o_que == "promocoes":
        if not promotions.promos_on(d):
            raise ValueError("As assinaturas em promoção estão desligadas no GerencIA.")
        ok = promotions.iniciar_promos(forcar=True)
        return ("Conferindo as promoções das assinaturas agora." if ok is not False else "Já está conferindo as promoções.") + " Depois, veja em gerencia_oportunidades."
    raise ValueError("o_que: dicas, oportunidades, promocoes, cotacoes, fundos, bancos ou faturas.")


def usar_ferramenta(corpo):
    """Uma ferramenta chamada pelo CorrerIA: as de leitura só leem; as de gravar mudam os dados."""
    nome = str(corpo.get("nome") or "")
    pessoa = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), dict) else {}
    cliente = str(corpo.get("cliente") or "CorrerIA")[:40]
    store.ler()
    if store._ARQ_RUIM["erro"]:  # A casa vazia responderia «nenhuma conta»
        raise definitions.ErroFerramenta(store.NAO_ABRIU_FORA)
    ferramentas.conferir_argumentos(nome, corpo.get("argumentos"))
    if nome == "agora":  # O Agora do CorrerIA pede a cada minuto: não conta como uso
        d, hoje = store.ler(), date.today()
        return {"texto": analysis.texto_agora(d, hoje, shared_data.avisos(d, bill_emails.emails_pendentes(d), hoje, promotions.promos_recentes(d, hoje), len(unread_purchases.waiting(d))),
                                                 conversation.sinais_graficos(d, hoje))}
    if nome == "indicadores":  # Os números dos gráficos para o CorrerIA; com graficos, para a Conversa analisar (conta como uso)
        d, hoje = store.ler(), date.today()
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        if a.get("ano") is not None:  # O ano da casa do CorrerIA
            if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
                raise definitions.ErroFerramenta("ano: use 4 números, como 2026.")
            return {"texto": json.dumps(ano_da_casa.da_casa(d, a["ano"], a.get("dinheiro") is True, hoje), ensure_ascii=False, separators=(",", ":"))}
        if a.get("graficos") is True:
            apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": json.dumps(graficos.indicadores(d, hoje, card_limit.uso_ler(), a.get("graficos") is True), ensure_ascii=False, separators=(",", ":"))}
    if nome == "cotas":
        apis = []
        est = quotes.cotacoes_estado()
        if est.get("tem"):
            c = est.get("cota") or quotes._brapi_cota(quotes._brapi_ler())
            if c["limite"]:  # até a brapi dizer o limite, não há cota para mostrar
                apis.append({"nome": "Cotações da B3 (brapi.dev)", "periodo": "mes", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": c["real"]})
        return {"texto": json.dumps({"app": "GerencIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))}
    if nome == "procurar_fundo":
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        try:
            r = fund_quotas.search(a.get("nome"))
        except (ValueError, cvm.Erro) as e:
            raise definitions.ErroFerramenta(str(e)) from None
        return {"texto": json.dumps(r, ensure_ascii=False, separators=(",", ":"))}
    if nome == "como_usar":  # O que o manual diz, com o que está ligado
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        pergunta = str(a.get("pergunta") or "").strip()[:500]
        if not pergunta:
            raise definitions.ErroFerramenta("pergunta: o que a pessoa quer saber fazer no GerencIA.")
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": chat.MANUAL.resposta(pergunta, apps.o_que_esta_ligado(store.ler()), tables.numbers_for_ai)}
    if nome == "oportunidades":
        d = store.ler()
        if not investment_offers.oport_on(d):
            raise definitions.ErroFerramenta(promotions.OPORT_DESLIGADAS)
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        c = investment_offers.oport_ler()
        av = rate_opportunities.avaliar(investment_offers.oport_todas(d, c), d)
        t = c.get("tesouro") or {}
        aviso = "" if av else ("O Tesouro Direto ainda não foi lido: abra Mais › Oportunidades no GerencIA." if not t.get("titulos") else "")
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": investments.texto_oportunidades(av, promotions.promos_estado(d, disparar=False).get("promocoes") or [] if promotions.promos_on(d) else [],
                                                         a.get("so_as_que_passam") is True, usage.ia_ligada(d), aviso)}
    if nome == "ler_arquivo":  # A foto ou o PDF da conversa, lido pela IA daqui, sem gravar
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        lista = whatsapp.arquivos_correria(corpo)  # Todas as fotos e os PDFs da mensagem
        if not lista:
            raise ValueError("Não veio arquivo nenhum: peça para a pessoa mandar a foto ou o PDF de novo.")
        o_que = a.get("o_que") or "lancamentos"
        if o_que not in ("lancamentos", "beneficios"):
            raise ValueError("o_que: lancamentos ou beneficios.")
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        try:
            r = whatsapp.ler_arquivos_correria(lista, o_que)
        except pdf_passwords.ErroSenhaPdf:
            raise ValueError("Esse PDF tem senha, e nenhuma das senhas cadastradas abre. Cadastre a senha no GerencIA (Mais › Configurações › "
                             "Integrações › Senhas dos PDFs).") from None
        return {"texto": assistant_benefits.texto_arquivo_lido(o_que, r)}
    if nome == "identificar_beneficios":  # O Identificar benefícios dos cartões, pela conta (sem gravar)
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        d = store.ler()
        if not usage.ia_ligada(d):
            raise ValueError("A IA está desligada no GerencIA. Para usar, ligue em Mais › Configurações › Integrações.")
        cs = [(c, n) for c, n in benefit_reading.origens(d) if c.startswith("conta:")]
        quer = values._norm(a.get("conta"))
        achadas = [x for x in cs if quer and values._norm(x[1]) == quer] or [x for x in cs if quer and quer in values._norm(x[1])]
        if len(achadas) != 1:
            erro = "Diga a conta" if not quer else f"Conta não encontrada: {a.get('conta')}" if not achadas else f"Mais de uma conta com «{a.get('conta')}»"
            raise ValueError(erro + ". As contas: " + (", ".join(n for _, n in cs) or "nenhuma") + ".")
        origem, de = achadas[0]
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        r = benefits.beneficios_ler({"origem": origem})
        for b in r.get("beneficios") or []:
            b.setdefault("origem", origem)
            b.setdefault("de", de)
        return {"texto": assistant_benefits.texto_arquivo_lido("beneficios", r).replace("Benefícios lidos do arquivo", f"Benefícios de {de}, pelo que a IA sabe (confira)", 1)}
    if nome == "dispensar_dica":  # O Dispensar de cada dica e o Trazer de volta da tela
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        with store.TRAVA:
            d = store.ler()
            fora = [x for x in d["ajustes"].get("dicas_fora") or [] if isinstance(x, str)]
            if a.get("voltar_todas") is True:
                if not fora:
                    raise ValueError("Nenhuma dica foi dispensada.")
                d["ajustes"]["dicas_fora"] = []
                texto = f"{len(fora)} {'dica voltou' if len(fora) == 1 else 'dicas voltaram'}."
            else:
                quer = values._norm(a.get("assinatura"))
                valem = savings_tips.dicas_que_valem(d)
                achadas = [x for x in valem if quer and values._norm(x.get("nome")) == quer] or \
                          [x for x in valem if quer and quer in values._norm(x.get("nome"))]
                if len(achadas) != 1:
                    nomes = ", ".join(x["nome"] for x in valem) or "nenhuma agora"
                    raise ValueError(("Diga a assinatura da dica" if not quer else f"Dica não encontrada: {a.get('assinatura')}") + f". As dicas: {nomes}.")
                d["ajustes"]["dicas_fora"] = list(dict.fromkeys([*fora, achadas[0]["id"]]))[-200:]
                texto = f"Dica dispensada: {achadas[0]['nome']}."
            d["rev"] = d["rev"] + 1
            store.salvar(d)
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        settings.log("CorrerIA:", cliente, nome, "→", texto)
        return {"texto": texto}
    if nome == "conferir_agora":
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        texto = conferir_agora(a.get("o_que"))
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        settings.log("CorrerIA:", cliente, nome, a.get("o_que"))
        return {"texto": texto}
    if nome == "procurar_beneficios":  # O Procurar de todos de Mais › Benefícios, em segundo plano
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        d = store.ler()
        if not usage.ia_ligada(d):
            raise ValueError("A IA está desligada no GerencIA. Para usar, ligue em Mais › Configurações › Integrações.")
        grupo = a.get("grupo")
        if grupo not in benefits.LOTE_BEN_GRUPOS:
            raise ValueError("grupo: cartoes ou gerais.")
        pedido = {"grupo": grupo}
        if a.get("quais"):
            todas = benefits.origens_lote(d, grupo)
            quais = a["quais"] if isinstance(a["quais"], list) else [a["quais"]]
            pedido["origens"] = []
            for q in quais:
                n = values._norm(q)
                achou = [c for c, x in todas if n and values._norm(x) == n] or [c for c, x in todas if n and n in values._norm(x)]
                if len(achou) != 1:
                    raise ValueError(("Não achei" if not achou else "Mais de um com") + f" «{q}». Os que valem: " + (", ".join(x for _, x in todas) or "nenhum") + ".")
                pedido["origens"].append(achou[0])
        with benefits._trava_lote_ben:
            ja = bool(benefits.LOTE_BEN.get("andando"))
        lote = benefits.lote_ben_comecar(pedido)["lote"]
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        if ja:
            return {"texto": f"Já tem uma procura andando: {lote['feitos']} de {lote['total']}. O que a IA achar fica em Mais › Benefícios para conferir."}
        return {"texto": f"Procurando os benefícios de {lote['total']} em segundo plano. O que a IA achar fica em Mais › Benefícios para conferir e cadastrar."}
    if nome == "fazer_backup":
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        if isinstance(a.get("sozinho"), bool):  # Só a chave Criar backup sozinho
            apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
            settings.log("CorrerIA:", cliente, nome, "sozinho", a["sozinho"])
            return {"texto": backup.ligar_backup_sozinho(a["sozinho"])}
        r = backup.fazer_backup()
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        settings.log("CorrerIA:", cliente, nome, r["arquivo"])
        return {"texto": f"Backup salvo em {r['pasta']}/{r['arquivo']}."}
    if nome == "dicas":  # O que a tela das Dicas mostra, sem conferir nada agora
        d = store.ler()
        est = savings_tips.dicas_estado(d, disparar=False)
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": entries.texto_dicas(savings_tips.dicas_que_valem(d, est) if not est.get("desligadas") else [], est.get("assinaturas") or [], bool(est.get("desligadas")))}
    if nome == "assinaturas":  # As dos fixos; o plano, o que as dicas acharam na página oficial (sem conferir nada agora)
        d = store.ler()
        planos = {x["rid"]: x["plano"] for x in savings_tips.dicas_estado(d, disparar=False).get("assinaturas") or [] if x.get("rid") and x.get("plano")}
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": registers.texto_assinaturas(d, date.today(), planos)}
    if nome == "conta_de_luz":  # O consumo de energia do mês em reais (o atual e o projetado)
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        e = energy.atualizar_energia() if energy._energia_ler().get("ligado") is True else energy.energia_estado(medidores=False)
        return {"texto": assistant_energy.texto_conta_de_luz(e, store.ler())}
    if nome == "cambio":  # A PTAX do Banco Central (e a conversão)
        a = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        return {"texto": assistant_energy.texto_cambio(quotes.cambio_estado()["moedas"], a)}
    if nome in EMAIL_FERRAMENTAS:
        texto, mudou = ferramenta_email(nome, corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {})
        apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
        if mudou:
            settings.log("CorrerIA:", cliente, nome, "→", texto.split("\n")[0][:160])
        return {"texto": texto}
    args = corpo.get("argumentos")
    em_moeda = nome == "lancar" and isinstance(args, dict) and exchange_rates.moeda(args.get("moeda")) in exchange_rates.MOEDAS
    # o que pode demorar (a PTAX com o Banco Central fora: 3 × 15 s; o InventarIA) vem antes da trava: a tela não espera
    moedas = quotes.cambio_estado()["moedas"] if em_moeda else None
    bens_, extras = None, ""
    if nome in ("resumo", "investimentos", "depreciacao"):  # A depreciacao, pelos tipos que a casa criou no InventarIA
        d0 = store.ler()
        bens_, extras = apps.bens_estado(d0), conversation.chat_extras(d0) if nome == "resumo" else ""
    with store.TRAVA:
        d = store.ler()
        antes = apps.publicado(d)
        texto, mudou = ferramentas.chamar(nome, args, d, bens=bens_, extras=extras, moedas=moedas,
                                          luz=energy.energia_auto() if nome == "editar_lancamento" else "")
        if mudou:
            d["rev"] = d["rev"] + 1
            store.salvar(d)
    apps.CORRERIA_USO["ultimo"] = {"app": cliente, "em": settings.agora_iso(), "nome": nome}
    if mudou:  # O Salário por hora ligado pela conversa põe as Horas no Adicionar do CorrerIA; A taxa de um bem, no InventarIA
        apps.publicar_se_mudou(antes, d)
    if mudou and nome in ("novo_investimento", "atualizar_investimento") and quotes._brapi_ler().get("token") and stock_quotes.papeis(d):
        threading.Thread(target=quotes.cotacoes_sem_erro, daemon=True).start()  # O papel novo já fica com o valor do dia
    if mudou and nome in ("novo_investimento", "atualizar_investimento") and fund_quotas.is_due():
        threading.Thread(target=fund_quotas.quietly, daemon=True).start()
    if mudou:
        quem = str(pessoa.get("nome") or "")[:40]
        settings.log("CorrerIA:", cliente + (f" ({quem})" if quem else ""), nome, "→", texto.split("\n")[0][:160])
    return {"texto": texto}


# As faturas do e-mail (e as fotos e PDFs pelo WhatsApp) que esperam a conferência. Lançar segue o Conferir lançamentos da tela, e a fatura
# fica para conferir só com o que sobrou, ou sai; ignorar é o Ignorar da tela
EMAIL_FERRAMENTAS = ("faturas_do_email", "lancar_fatura_do_email", "ignorar_fatura_do_email")


def _fixo_do_email(it, d):
    """O fixo do remetente (Sempre é um fixo), se ele ainda acontece (o fixoDoEmail da tela), ou ""."""
    rg = emails.regra(it.get("endereco"), d["ajustes"].get("email_remetentes")) if it.get("endereco") else None
    if not rg or rg.get("acao") != "fixo":
        return ""
    r = next((x for x in d.get("recorrencias", []) if x.get("id") == rg.get("fixo")), None)
    return r["id"] if r and calc.ainda_vale(r, date.today().isoformat()[:7]) else ""


def ferramenta_email(nome, a):
    with store.TRAVA:
        d = store.ler()
        itens = bill_emails.emails_pendentes(d)
        if nome == "faturas_do_email":
            return email_bills.texto_faturas_email(d, itens, {it["id"]: _fixo_do_email(it, d) for it in itens}, unread=len(unread_purchases.waiting(d))), False
        eid = str(a.get("id") or "")
        it = next((x for x in itens if x["id"] == eid), None)
        if not it:
            raise definitions.ErroFerramenta("Essa fatura não está mais para conferir: veja gerencia_faturas_do_email.")
        if nome == "ignorar_fatura_do_email":
            bill_emails.email_fecha(eid, "ignorado", len((it.get("resultado") or {}).get("lancamentos") or []))
            return (f"Ignoradas: as {it['de'].lower()} saíram da conferência, sem lançar nada." if it["origem"] == "celular" else
                    f"Ignorado: o extrato de {it['de']} saiu da conferência, sem lançar nada." if it["origem"] == "banco" else
                    f"Ignorada: a fatura de {it.get('de') or 'e-mail'} saiu da conferência, sem lançar nada."), True
        if it["estado"] != "conferir":
            raise definitions.ErroFerramenta(f"Essa fatura ainda não dá para lançar: {email_bills.EMAIL_ESTADO.get(it['estado'], it['estado'])}.")
        texto, resto, sem_fixo = email_bills.lancar_email(d, it, a, _fixo_do_email(it, d))
        vistas = len((it.get("resultado") or {}).get("lancamentos") or [])
        d["rev"] = d["rev"] + 1
        store.salvar(d)
        if resto["lancamentos"] or resto["investimentos"]:
            bill_emails.email_resto(eid, resto["lancamentos"], resto["investimentos"], sem_fixo, vistas)
        else:
            bill_emails.email_fecha(eid, "feito", vistas)
    return texto, True
