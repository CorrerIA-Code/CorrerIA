"""O que se pede à IA em cada leitura, e a limpeza do que ela respondeu."""
import json
import re
from datetime import date

from integrations import brasilapi
from services import calc
from helpers import locked_pdf
from shared.text_sizes import NAME

AI_RULES = """Para cada investimento, devolva:
- "nome": nome curto e claro (ex.: "CDB Banco Sol 2028", "Tesouro IPCA+ 2035", "LCI Banco Lua").
- "banco": instituição ou corretora (ex.: "Inter", "XP"); "" se não aparecer.
- "tipo": uma destas chaves: cdb, lci (LCI, LCA, CRI, CRA), tesouro, poupanca, caixinha (conta remunerada, cofrinho, caixinha), fundo, acoes (ações, ETF, BDR), fii (fundo imobiliário, FII), ouro (ouro físico, barra, ouro ativo financeiro, ETF de ouro), dinheiro (dinheiro guardado em espécie, em casa, no cofre), bens (carro, moto, móveis e outros bens de uma pessoa, pelo valor total; indexador "deprecia"), previdencia, outro.
- "valor": saldo atual bruto em reais, número sem símbolo. Se só aparecer o valor aplicado, use ele.
- "aplicado": valor aplicado originalmente, número; 0 se não aparecer.
- "data_valor": data do saldo em AAAA-MM-DD, se aparecer; senão "".
- "aplicado_em": data da aplicação ou da emissão do título em AAAA-MM-DD, se aparecer; senão "".
- "indexador": cdi_pct (ex.: 110% do CDI), cdi_mais (CDI + 1,5% a.a.), pre (prefixado 13% a.a.), ipca_mais (IPCA + 6% a.a.), selic_mais (Tesouro Selic, Selic + 0,1%), poupanca, estimado (renda variável e ouro), parado (sem rendimento).
- "taxa": 110 para 110% do CDI; 1.5 para CDI + 1,5%; 13 para 13% a.a.; 6.5 para IPCA + 6,5%; 0.1 para Selic + 0,1%; 0 para poupança e sem rendimento; 10 para renda variável.
- "vencimento": AAAA-MM-DD, se aparecer; senão "".
- "liquidez": "diaria" se der para resgatar a qualquer momento; senão "vencimento".
- "existente": se for o mesmo investimento de um já cadastrado (lista abaixo), o id dele; senão "".
- "confianca": "alta", "media" ou "baixa".
Ignore saldo parado em conta corrente, cartões, limites e empréstimos. Não invente números: se não der para ler, use 0 ou "".
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{"itens":[{"nome":"","banco":"","tipo":"cdb","valor":0,"aplicado":0,"data_valor":"","aplicado_em":"","indexador":"cdi_pct","taxa":100,"vencimento":"","liquidez":"vencimento","existente":"","confianca":"media"}]}"""


AI_RULES_CASH = """Para cada gasto ou recebimento, devolva:
- "tipo": "despesa" (gasto, compra, conta paga, débito) ou "receita" (salário, pix recebido, venda, reembolso).
- "descricao": curta e limpa, como a pessoa escreveria (ex.: "iFood", "Posto Shell", "Aluguel", "Salário").
- "valor": valor em reais, número positivo sem símbolo. Em parcelas, o valor da parcela.
- "data": AAAA-MM-DD. Em fatura de cartão, a data da compra. Se só houver dia e mês, use o ano mais provável. Se não houver data, use a de hoje. "ontem" e "hoje" valem pela data de hoje.
- "categoria": uma destas chaves: {cats}.
- "parcela_atual" e "parcelas_total": números, quando aparecer "parcela 3/10", "PARC 03/10" ou "3 de 10"; senão 0 e 0.
- "cartao": true se for compra (ou o estorno de uma compra) no cartão de crédito (fatura); senão false.
- "banco": banco ou cartão citado; "" se não aparecer.
- "banco_codigo": o código do banco da conta (3 dígitos, como 001, 077, 341) ou o ISPB (8 dígitos), se aparecer no extrato, na fatura ou no comprovante (no PIX, o da instituição da pessoa: a de quem pagou, se ela pagou; a de quem recebeu, se ela recebeu); "" se não aparecer.
- "situacao": "feito" se já foi pago ou recebido; "pendente" se é conta, boleto ou parcela a pagar, ou valor que ainda vai receber; "" se não der para saber.
- "confianca": "alta", "media" ou "baixa".
Em fatura, o pagamento da própria fatura ("pagamento recebido", "pagamento online", "pagamento da fatura", "pagto", débito automático) entra como receita com "pagamento_fatura": true (só nele); o estorno (o crédito de uma compra devolvida ou cancelada) entra como receita com "cartao": true; ignore "saldo anterior" e totais. Juros, IOF, anuidade e multa entram como despesa na categoria de impostos e taxas.
Em conversas (WhatsApp, anotações), cada valor citado como gasto ou ganho vira um item. Não invente números.
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"itens":[{{"tipo":"despesa","descricao":"","valor":0,"data":"","categoria":"","parcela_atual":0,"parcelas_total":0,"cartao":false,"banco":"","banco_codigo":"","situacao":"","confianca":"media"}}]}}"""


# Ler com IA sem escolher antes: a IA separa o que é lançamento (gasto, recebimento, a pagar, a receber) e o que é investimento
AI_RULES_AUTO = """Separe tudo em dois grupos. Um mesmo conteúdo pode ter os dois, só um ou nenhum.

"lancamentos": dinheiro que entrou ou saiu do caixa da pessoa, ou que vai entrar ou sair: gastos, compras, contas, boletos, faturas, parcelas, salário, pix recebido ou enviado, vendas e reembolsos. Para cada um:
- "tipo": "despesa" (gasto, compra, conta, débito) ou "receita" (salário, pix recebido, venda, reembolso).
- "descricao": curta e limpa, como a pessoa escreveria (ex.: "iFood", "Posto Shell", "Aluguel", "Salário").
- "valor": valor em reais, número positivo sem símbolo. Em parcelas, o valor da parcela.
- "data": AAAA-MM-DD. Em fatura de cartão, a data da compra; em conta ou boleto a pagar, o vencimento. Se só houver dia e mês, use o ano mais provável. Se não houver data, use a de hoje. "ontem", "hoje" e "amanhã" valem pela data de hoje.
- "categoria": uma destas chaves: {cats}.
- "parcela_atual" e "parcelas_total": números, quando aparecer "parcela 3/10", "PARC 03/10" ou "3 de 10"; senão 0 e 0.
- "cartao": true se for compra (ou o estorno de uma compra) no cartão de crédito (fatura); senão false.
- "banco": banco ou cartão citado; "" se não aparecer.
- "banco_codigo": o código do banco da conta (3 dígitos, como 001, 077, 341) ou o ISPB (8 dígitos), se aparecer no extrato, na fatura ou no comprovante (no PIX, o da instituição da pessoa: a de quem pagou, se ela pagou; a de quem recebeu, se ela recebeu); "" se não aparecer.
- "situacao": "feito" se já foi pago ou recebido; "pendente" se é conta, boleto ou parcela a pagar, ou valor que ainda vai receber; "" se não der para saber.
- "confianca": "alta", "media" ou "baixa".
Em fatura, o pagamento da própria fatura ("pagamento recebido", "pagamento online", "pagamento da fatura", "pagto", débito automático) entra como receita com "pagamento_fatura": true (só nele); o estorno (o crédito de uma compra devolvida ou cancelada) entra como receita com "cartao": true; ignore "saldo anterior" e totais. Juros, IOF, anuidade e multa entram como despesa na categoria de impostos e taxas. Em conversas, cada valor citado como gasto, conta ou ganho vira um item.
Uma aplicação nova ("apliquei 3 mil no CDB", "investi", "guardei 500 na caixinha") entra nos dois grupos: aqui, como despesa na categoria de investimentos, já feita; e em "investimentos", com o "aporte".

"investimentos": aplicações e saldos em investimentos (CDB, LCI, LCA, Tesouro, poupança, caixinha, fundo, ações, FII, previdência), como num print de app de banco ou corretora, extrato, nota de aplicação ou mensagem do gerente. Para cada um:
- "nome": nome curto e claro (ex.: "CDB Banco Sol 2028", "Tesouro IPCA+ 2035", "LCI Banco Lua").
- "banco": instituição ou corretora (ex.: "Inter", "XP"); "" se não aparecer.
- "tipo": uma destas chaves: cdb, lci (LCI, LCA, CRI, CRA), tesouro, poupanca, caixinha (conta remunerada, cofrinho, caixinha), fundo, acoes (ações, ETF, BDR), fii (fundo imobiliário, FII), ouro (ouro físico, barra, ouro ativo financeiro, ETF de ouro), dinheiro (dinheiro guardado em espécie, em casa, no cofre), bens (carro, moto, móveis e outros bens de uma pessoa, pelo valor total; indexador "deprecia"), previdencia, outro.
- "valor": saldo atual bruto em reais, número sem símbolo. Se só aparecer o valor aplicado, use ele.
- "aplicado": valor aplicado originalmente, número; 0 se não aparecer.
- "data_valor": data do saldo em AAAA-MM-DD, se aparecer; senão "".
- "aplicado_em": data da aplicação ou da emissão do título em AAAA-MM-DD, se aparecer; senão "".
- "indexador": cdi_pct (ex.: 110% do CDI), cdi_mais (CDI + 1,5% a.a.), pre (prefixado 13% a.a.), ipca_mais (IPCA + 6% a.a.), selic_mais (Tesouro Selic, Selic + 0,1%), poupanca, estimado (renda variável e ouro), parado (sem rendimento).
- "taxa": 110 para 110% do CDI; 1.5 para CDI + 1,5%; 13 para 13% a.a.; 6.5 para IPCA + 6,5%; 0.1 para Selic + 0,1%; 0 para poupança e sem rendimento; 10 para renda variável.
- "vencimento": AAAA-MM-DD, se aparecer; senão "".
- "liquidez": "diaria" se der para resgatar a qualquer momento; senão "vencimento".
- "existente": se for o mesmo investimento de um já cadastrado (lista abaixo), o id dele; senão "".
- "dono": "" se for da própria pessoa; se o conteúdo disser de quem é (ex.: "dinheiro da Carla", "do Pedro"), o nome, de preferência como aparece no dono da lista abaixo.
- "aporte": valor aplicado agora, quando o conteúdo fala de uma aplicação nova; 0 se não. Se só falar da aplicação, sem o saldo, deixe "valor" em 0: o GerencIA soma o aporte ao que já tinha.
- "confianca": "alta", "media" ou "baixa".
Ignore saldo parado em conta corrente, cartões, limites e empréstimos.

Não invente números: se não der para ler, use 0 ou "".
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"lancamentos":[{{"tipo":"despesa","descricao":"","valor":0,"data":"","categoria":"","parcela_atual":0,"parcelas_total":0,"cartao":false,"banco":"","banco_codigo":"","situacao":"","confianca":"media"}}],"investimentos":[{{"nome":"","banco":"","tipo":"cdb","valor":0,"aplicado":0,"data_valor":"","aplicado_em":"","indexador":"cdi_pct","taxa":100,"vencimento":"","liquidez":"vencimento","existente":"","aporte":0,"confianca":"media"}}]}}"""


AI_RULES_PAYSLIP = """Devolva:
- "data": data do pagamento em AAAA-MM-DD, se aparecer; senão "".
- "creditos": cada linha de crédito (proventos, vencimentos, produção, ajuda de custo, transporte), com "descricao" como está no recibo e "valor" (número).
- "debitos": cada linha de débito (descontos), com "descricao" como está, "valor" (número) e "tipo": "imposto" (INSS, IRRF, imposto de renda, taxa administrativa, contribuição sindical, ISS), "saude" (plano de saúde, assistência médica, odontológico, coparticipação) ou "outro" (vale-transporte, refeição, empréstimo consignado, adiantamento e o resto).
- "total_creditos", "total_debitos" e "liquido": números como aparecem no recibo; 0 se não aparecerem.
Ignore bases de cálculo, FGTS e linhas só informativas, que não entram no líquido. Não invente números.
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{"data":"","creditos":[{"descricao":"","valor":0}],"debitos":[{"descricao":"","valor":0,"tipo":"imposto"}],"total_creditos":0,"total_debitos":0,"liquido":0}"""


def _owner(inv):
    return (inv.get("terceiro") or "terceiros") if inv.get("titular") == "terceiros" else "meu"


# Atualizar saldos: uma listinha com o saldo de agora de cada investimento (às vezes de um terceiro, num print ou no WhatsApp)
# aberto do Novo investimento: só investimentos, e um valor com um banco ou nome é o saldo de agora
AI_RULES_INVEST_ONLY = """Este conteúdo veio da tela de investimentos: devolva só "investimentos" e deixe "lancamentos" vazio. Um valor citado com um banco, uma corretora ou o nome de um investimento (ex.: "1.500 banco lua", "Banco Lua, valor atualizado, R$ 500") é o saldo de agora desse investimento: "valor" com o saldo e "existente" com o id do correspondente na lista abaixo, pelo banco, pelo nome e pelo dono. "Dinheiro" guardado (em espécie, em casa) também conta: tipo "dinheiro", indexador "parado", banco "". Uma aplicação nova ("apliquei 2 mil no CDB") vai em "aporte"."""


AI_RULES_BALANCES = """Este conteúdo é uma lista de saldos atualizados{de_quem}: cada linha (ou cada bloco) traz um investimento, pelo banco ou pelo nome, e quanto ele tem agora (ex.: "Banco Lua, valor atualizado, R$ 500"). Devolva só "investimentos" e deixe "lancamentos" vazio. Um item por investimento citado, com:
- "valor": o saldo de agora; "aporte": 0.
- "existente": o id do investimento já cadastrado que corresponde a essa linha, pelo banco, pelo nome e pelo dono{pref}; "" se nenhum corresponder.
- "nome" e "banco" como aparecem na linha; os outros campos, do jeito de sempre (se não aparecer, use os do investimento correspondente).
"Dinheiro" guardado (em espécie, em casa) também conta: tipo "dinheiro", indexador "parado", banco ""."""


ALL_OF_THEM = ('Todos, do primeiro ao último. Se a resposta for ficar comprida demais, pare num item inteiro e ponha "continua": true no fim do objeto; '
               'com tudo listado, "continua": false.')


def ia_prompt(d, mode, with_attachment, text, balances=False, person=None, investments_only=False):
    today_txt = f"{date.today():%d/%m/%Y}"
    if mode == "holerite":
        parts = [f"Você lê recibos de pagamento de uma pessoa no Brasil (holerite, contracheque, recibo de produção de cooperativa ou pró-labore). Hoje é {today_txt}.",
                  "Leia o anexo." if with_attachment else "Leia o texto abaixo.", AI_RULES_PAYSLIP]
        if text:
            parts.append("Texto:\n<<<\n" + text + "\n>>>")
        return "\n".join(parts)
    if mode == "auto":
        cats = ", ".join(f"{c.get('id')} ({c.get('nome')}, {c.get('tipo')})" for c in d["categorias"])
        banks = {b.get("id"): b.get("nome", "") for b in d["bancos"]}
        parts = [f"Você ajuda uma pessoa no Brasil a organizar o dinheiro: o caixa do dia a dia e os investimentos. Hoje é {today_txt}.",
                  "Leia o anexo (fatura de cartão em PDF, foto de nota, cupom ou boleto, print de app de banco ou corretora, print de conversa do WhatsApp, extrato ou comprovante)."
                  if with_attachment else
                  "Leia o texto abaixo (mensagens do WhatsApp, anotações, fala transcrita, extrato, fatura ou e-mail colado).",
                  "Liste os lançamentos e os investimentos. " + ALL_OF_THEM, AI_RULES_AUTO.format(cats=cats)]
        if balances:
            whose = "" if not person else " dos investimentos da própria pessoa (dono \"meu\")" if person == "meu" else f" dos investimentos de {person} (dono \"{person}\")"
            pref = "" if not person else f"; prefira os do dono \"{'meu' if person == 'meu' else person}\""
            parts.append(AI_RULES_BALANCES.format(de_quem=whose, pref=pref))
        elif investments_only:
            parts.append(AI_RULES_INVEST_ONLY)
        if d["investimentos"]:
            parts.append("Investimentos já cadastrados (id | nome | banco | dono | valor):")
            for inv in d["investimentos"]:
                parts.append(f"{inv.get('id')} | {inv.get('nome', '')} | {banks.get(inv.get('banco'), '')} | {_owner(inv)} | {calc.num(inv.get('valor')):.2f}")
    elif mode == "caixa":
        cats = ", ".join(f"{c.get('id')} ({c.get('nome')}, {c.get('tipo')})" for c in d["categorias"])
        parts = [f"Você ajuda uma pessoa no Brasil a registrar recebimentos e despesas. Hoje é {today_txt}.",
                  "Leia o anexo (fatura de cartão em PDF, foto de nota ou cupom, print de app de banco ou de conversa do WhatsApp) "
                  "e liste cada lançamento. " + ALL_OF_THEM if with_attachment else
                  "Leia o texto abaixo (mensagens do WhatsApp, anotações, extrato ou fatura colada) e liste cada lançamento. " + ALL_OF_THEM,
                  AI_RULES_CASH.format(cats=cats)]
    else:
        banks = {b.get("id"): b.get("nome", "") for b in d["bancos"]}
        parts = [f"Você ajuda a organizar os investimentos de uma pessoa no Brasil. Hoje é {today_txt}.",
                  "Leia o anexo (print de app de banco ou corretora, extrato em PDF, nota de aplicação ou comprovante) "
                  "e liste cada investimento que aparecer. " + ALL_OF_THEM if with_attachment else
                  "Leia o texto colado abaixo (extrato, e-mail de aplicação ou comprovante) e liste cada investimento. " + ALL_OF_THEM,
                  AI_RULES]
        if d["investimentos"]:
            parts.append("Investimentos já cadastrados (id | nome | banco | valor):")
            for inv in d["investimentos"]:
                parts.append(f"{inv.get('id')} | {inv.get('nome', '')} | {banks.get(inv.get('banco'), '')} | {calc.num(inv.get('valor')):.2f}")
    if text:
        parts.append("Texto:\n<<<\n" + text + "\n>>>")
    return "\n".join(parts)


def extract_json(raw):
    if isinstance(raw, (dict, list)):
        return raw
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(raw or "").strip(), flags=re.I | re.S).strip()
    try:
        return json.loads(t)
    except ValueError:
        pass
    ini = min([p for p in (t.find("{"), t.find("[")) if p >= 0] or [-1])
    if ini >= 0:
        for end in range(len(t), ini, -1):
            if t[end - 1] in "}]":
                try:
                    return json.loads(t[ini:end])
                except ValueError:
                    continue
    raise ValueError("Não consegui entender a resposta da IA. Tente de novo.")


def _date_or_empty(v):
    v = str(v or "").strip()[:10]
    return v if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and calc.parse_data(v) else ""


def _item_list(parsed):
    if isinstance(parsed, dict):
        return parsed.get("itens") or parsed.get("items") or []
    return parsed if isinstance(parsed, list) else []


def seen_bank(it, d):
    """O banco que a IA viu. Pelo código ou ISPB (o
    banco_codigo) ou pelo nome oficial (BANCO INTER), o nome do banco cadastrado; sem cadastro, o nome da lista
    oficial (Inter), para o + Banco sugerir; senão, o nome como a IA escreveu."""
    name, code_id = str(it.get("banco") or "").strip()[:NAME], str(it.get("banco_codigo") or "").strip()[:12]
    b = brasilapi.registered(d.get("bancos"), name, code_id)
    if b:
        return str(b.get("nome") or "")[:NAME]
    official = brasilapi.by_code(code_id) if code_id else None
    official = official or brasilapi.per_name(name)
    return official["nome"] if official and (code_id or not name or brasilapi._norm(name) == brasilapi._norm(official.get("oficial"))) else name


def ai_clean(parsed, d):
    ids = {i.get("id") for i in d["investimentos"]}
    exit_ = []
    for it in _item_list(parsed):
        if not isinstance(it, dict):
            continue
        kind = str(it.get("tipo") or "outro").lower()
        idx = str(it.get("indexador") or "cdi_pct").lower()
        exit_.append({
            "nome": str(it.get("nome") or "").strip()[:NAME] or "Investimento",
            "banco": seen_bank(it, d),
            "tipo": kind if kind in calc.KINDS else "outro",
            "valor": round(max(0.0, calc.num_br(it.get("valor"))), 2),
            "aplicado": round(max(0.0, calc.num_br(it.get("aplicado"))), 2),
            "data_valor": _date_or_empty(it.get("data_valor")),
            "aplicado_em": _date_or_empty(it.get("aplicado_em")),
            "indexador": idx if idx in calc.INDEXERS else "cdi_pct",
            "taxa": round(calc.rate_br(it.get("taxa")), 4),
            "vencimento": _date_or_empty(it.get("vencimento")),
            # "diária" com acento (como a IA costuma escrever) também é diária
            "liquidez": "diaria" if str(it.get("liquidez")).lower().replace("á", "a").startswith("diar") else "vencimento",
            "existente": it.get("existente") if it.get("existente") in ids else "",
            "aporte": round(max(0.0, calc.num_br(it.get("aporte"))), 2),
            "dono": "" if str(it.get("dono") or "").strip().lower() in ("", "meu", "minha", "eu", "próprio", "proprio") else str(it.get("dono")).strip()[:NAME],
            "confianca": it.get("confianca") if it.get("confianca") in ("alta", "media", "baixa") else "media",
        })
    return exit_


def _contribution_without_balance(item_list):
    # investimento novo que só veio com o aporte: o aporte é o valor
    for it in item_list:
        if not it["existente"] and not it["valor"] and it.get("aporte"):
            it["valor"] = it["aporte"]
    return item_list


def ai_clean_cash(parsed, d):
    cats = {c.get("id"): c.get("tipo") for c in d["categorias"]}
    exit_ = []
    for it in _item_list(parsed):
        if not isinstance(it, dict):
            continue
        value = round(abs(calc.num_br(it.get("valor"))), 2)
        if value <= 0:
            continue
        kind = "receita" if str(it.get("tipo")).lower().startswith("rec") else "despesa"
        cat = it.get("categoria") if cats.get(it.get("categoria")) == kind else ""
        pa, pt = int(calc.num(it.get("parcela_atual"))), int(calc.num(it.get("parcelas_total")))
        exit_.append({
            "tipo": kind, "descricao": str(it.get("descricao") or "").strip()[:NAME] or ("Recebimento" if kind == "receita" else "Gasto"),
            "valor": value, "data": _date_or_empty(it.get("data")) or date.today().isoformat(), "categoria": cat,
            "parcela_atual": pa if 0 < pa <= pt <= 600 else 0, "parcelas_total": pt if 0 < pa <= pt <= 600 else 0,
            "cartao": bool(it.get("cartao")), "banco": seen_bank(it, d),
            "situacao": it.get("situacao") if it.get("situacao") in ("feito", "pendente") else "",
            "confianca": it.get("confianca") if it.get("confianca") in ("alta", "media", "baixa") else "media",
        })
        if it.get("pagamento_fatura") is True and kind == "receita":
            exit_[-1]["pagamento_fatura"] = True  # o pagamento da própria fatura: a tela deixa desmarcado, no fim
    return exit_


def ai_clean_auto(parsed, d):
    """{"lancamentos": [...], "investimentos": [...]}; aceita também só uma lista (vira lançamentos ou investimentos pelo jeito)."""
    p = parsed if isinstance(parsed, dict) else {"itens": parsed if isinstance(parsed, list) else []}
    entry = p.get("lancamentos")
    inv = p.get("investimentos")
    if entry is None and inv is None:
        item_list = _item_list(p)
        is_inv = [x for x in item_list if isinstance(x, dict) and ("indexador" in x or "nome" in x and "descricao" not in x)]
        inv, entry = is_inv, [x for x in item_list if x not in is_inv]
    return {"lancamentos": ai_clean_cash({"itens": entry or []}, d), "investimentos": _contribution_without_balance(ai_clean({"itens": inv or []}, d))}


def _balances_only(r, balances):
    # no Atualizar saldos só interessam os investimentos; um saldo nunca é aporte somado
    if balances:
        r["lancamentos"] = []
        for it in r["investimentos"]:
            if it.get("aporte") and not it.get("valor"):
                it["valor"] = it["aporte"]
            it["aporte"] = 0
    return r


def ai_clean_payslip(parsed, d=None):
    p = parsed if isinstance(parsed, dict) else {}
    def rows(k, with_kind):
        out = []
        for it in p.get(k) or []:
            if not isinstance(it, dict):
                continue
            v = round(abs(calc.num_br(it.get("valor"))), 2)
            if v <= 0:
                continue
            o = {"descricao": str(it.get("descricao") or "").strip()[:NAME] or ("Crédito" if k == "creditos" else "Desconto"), "valor": v}
            if with_kind:
                t = str(it.get("tipo") or "outro").lower()
                o["tipo"] = t if t in ("imposto", "saude", "outro") else "outro"
            out.append(o)
        return out
    return {"data": _date_or_empty(p.get("data")), "creditos": rows("creditos", False), "debitos": rows("debitos", True),
            "total_creditos": round(abs(calc.num_br(p.get("total_creditos"))), 2), "total_debitos": round(abs(calc.num_br(p.get("total_debitos"))), 2),
            "liquido": round(abs(calc.num_br(p.get("liquido"))), 2)}


# recibo inventado para testes (nenhum dado real)
AI_SIMULATED_PAYSLIP = {"data": "", "creditos": [
    {"descricao": "Salário base", "valor": 5000.00}, {"descricao": "Horas extras", "valor": 400.00}, {"descricao": "Adicional", "valor": 600.00}],
    "debitos": [{"descricao": "INSS", "valor": 480.00, "tipo": "imposto"}, {"descricao": "Imposto de renda", "valor": 270.00, "tipo": "imposto"},
                {"descricao": "Plano de saúde", "valor": 300.00, "tipo": "saude"}, {"descricao": "Plano odontológico", "valor": 50.00, "tipo": "saude"}],
    "total_creditos": 6000.00, "total_debitos": 1100.00, "liquido": 4900.00}

AI_SIMULATED = {"itens": [
    {"nome": "CDB Banco Sol 2028", "banco": "Banco Sol", "tipo": "cdb", "valor": 15412.37, "aplicado": 15000,
     "data_valor": "", "indexador": "cdi_pct", "taxa": 112, "vencimento": "2028-03-13", "liquidez": "vencimento", "confianca": "alta"},
    {"nome": "Tesouro Selic 2029", "banco": "Corretora Norte", "tipo": "tesouro", "valor": 8350.10, "aplicado": 8000,
     "data_valor": "", "indexador": "selic_mais", "taxa": 0.05, "vencimento": "2029-03-01", "liquidez": "diaria", "confianca": "media"},
]}
def simulated_ai_balances(text, d, person=None):
    """Simulação do Atualizar saldos (testes e prévia): cada linha com um valor acha o investimento pelo banco ou pelo nome."""
    banks = {b.get("id"): b.get("nome", "") for b in d.get("bancos", [])}
    rows = [x.strip() for x in re.split(r"[\n;]+", text or "") if x.strip()]
    owner = person
    for row in rows:  # "Tudo dinheiro da Carla": a pessoa que vale para todos
        m = re.search(r"\b(?:da|do|de)\s+([a-zà-ú]+)\s*$", row, re.I)
        if m and not re.search(r"\d", row):
            owner = owner or m.group(1).capitalize()
    people_list = {_owner(i).lower(): _owner(i) for i in d.get("investimentos", [])}
    owner = people_list.get((owner or "").lower(), owner)
    invs = [i for i in d.get("investimentos", []) if not owner or _owner(i) == owner] or ([] if owner else d.get("investimentos", []))
    out = []
    for row in rows:
        m = re.search(r"(?:r\$\s*)?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)\s*(mil\b)?", row, re.I)
        if not m:
            continue
        value = calc.num_br(m.group(1)) * (1000 if m.group(2) else 1)
        name = re.sub(r"valor atualizado|saldo|atualizado|r\$", "", row[:m.start()] + " " + row[m.end():], flags=re.I)
        name = re.sub(r"\s+", " ", re.sub(r"[,:;–-]", " ", name)).strip()
        if not name:
            continue
        n = name.lower()
        ex = next((i for i in invs if n in (banks.get(i.get("banco"), "") or "").lower() or n in (i.get("nome") or "").lower()), None)
        stopped = n in ("dinheiro", "em casa", "em espécie", "cofre")
        out.append({"nome": ex.get("nome") if ex else name[:1].upper() + name[1:], "banco": "" if stopped else name, "tipo": ex.get("tipo") if ex else ("dinheiro" if stopped else "outro"),
                    "valor": value, "aporte": 0, "existente": ex.get("id") if ex else "", "dono": "" if owner in (None, "meu") else owner,
                    "indexador": ex.get("indexador") if ex else ("parado" if stopped else "cdi_pct"), "taxa": ex.get("taxa") if ex else (0 if stopped else 100),
                    "liquidez": ex.get("liquidez") if ex else "diaria", "confianca": "alta" if ex else "media"})
    return {"lancamentos": [], "investimentos": out}


def simulated_ai_auto(text, hint, d=None):
    t = (text or "").lower()
    m = re.search(r"apliquei (\d+(?:[.,]\d+)?)( mil)?", t)
    cdb = next((i for i in (d or {}).get("investimentos", []) if i.get("tipo") == "cdb"), None)
    if m and cdb:  # "apliquei 3000 no cdb": aporte num investimento que já existe
        v = calc.num_br(m.group(1)) * (1000 if m.group(2) else 1)
        return {"lancamentos": [{"tipo": "despesa", "descricao": "Aporte no CDB", "valor": v, "data": "", "categoria": "c-investimentos", "situacao": "feito"}],
                "investimentos": [{"nome": cdb.get("nome"), "banco": "", "tipo": "cdb", "valor": 0, "aporte": v, "existente": cdb.get("id"),
                                   "indexador": cdb.get("indexador"), "taxa": cdb.get("taxa"), "liquidez": cdb.get("liquidez"), "confianca": "alta"}]}
    inv = re.search(r"cdb|tesouro|\blc[ia]\b|invest|apliquei|aplica[çc]|% do cdi|caixinha|rende", t)
    cx = re.search(r"gast|receb|pagu|pagar|compr|fatura|pix|mercado|boleto|conta de|sal[áa]rio", t)
    if not inv and not cx:
        inv, cx = hint == "invest", hint != "invest"
    return {"lancamentos": AI_SIMULATED_CASH["itens"] if cx else [], "investimentos": AI_SIMULATED["itens"] if inv else []}


AI_SIMULATED_CASH = {"itens": [
    {"tipo": "despesa", "descricao": "iFood", "valor": 64.90, "data": "", "categoria": "c-restaurantes", "cartao": True, "banco": "Banco Lua"},
    {"tipo": "despesa", "descricao": "Posto Shell", "valor": 210.00, "data": "", "categoria": "c-transporte", "cartao": True, "banco": "Banco Lua"},
    {"tipo": "despesa", "descricao": "Magazine Luiza", "valor": 189.90, "data": "", "categoria": "c-compras", "parcela_atual": 2, "parcelas_total": 6, "cartao": True},
    {"tipo": "receita", "descricao": "Pix do João", "valor": 150.00, "data": "", "categoria": "c-reembolso"},
]}


def pdf_text(raw):
    """Texto de um PDF simples (fluxos FlateDecode com Tj/TJ). Serve de reserva quando a IA não aceita PDF."""
    txt = re.sub(r"[ \t]+", " ", locked_pdf.text(raw))
    return txt.strip() if len(re.findall(r"[A-Za-z0-9]", txt)) > 60 else ""
