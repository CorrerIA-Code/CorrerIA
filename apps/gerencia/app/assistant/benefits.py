"""Benefícios e milhas."""

import re
from datetime import date
from services import benefit_reading
from services import calc
from ai import chat
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import registers
from assistant import email_bills
from shared.text_sizes import NAME, TEXT


def _auto_asset(d, a, today):
    """A chave, o A cada e o Horário do Procurar sozinho dos benefícios (o benefit_options da tela)."""
    aj = d.setdefault("ajustes", {})
    mud = []
    if a.get("a_cada") is not None:
        try:
            aj["ben_dias"] = calc.other_number("dias", a["a_cada"])
        except ValueError:
            raise definitions.ToolError("a_cada: de 1 a 3650 dias.") from None
        mud.append(f"a cada {aj['ben_dias']} dias")
    if a.get("horario") is not None:
        h = str(a["horario"]).strip()
        if not re.fullmatch(r"([01]\d|2[0-3]):(00|30)", h):
            raise definitions.ToolError("horario: HH:MM, de meia em meia hora (10:00, 10:30).")
        aj["ben_hora"] = h
        mud.append(f"às {h}")
    if isinstance(a.get("ligado"), bool):
        aj["ben_auto"] = a["ligado"]
        mud.append("ligado" if a["ligado"] else "desligado")
    how = (f"ligado, a cada {aj.get('ben_dias') or 30} dias, às {aj.get('ben_hora') or '10:00'}" if aj.get("ben_auto") is True
            else "desligado")
    ia = "" if aj.get("ia") is not False else " A IA está desligada: ligue o Usar IA em Configurações › Integrações."
    if not mud:
        return f"O Procurar sozinho dos benefícios está {how}." + ia
    return f"Procurar sozinho dos benefícios: {', '.join(mud)}. Agora está {how}." + ia


def _benefit(d, v):
    v = str(v or "").strip()
    bs = [b for b in d.get("beneficios", []) if isinstance(b, dict)]
    b = next((x for x in bs if x.get("id") == v), None)
    if not b:
        n = values._norm(v)
        findings = [x for x in bs if n and (values._norm(x.get("nome")) == n or values._norm(f"{x.get('nome')} {x.get('pessoa') or ''}") == n)] or \
                  [x for x in bs if n and n in values._norm(f"{x.get('nome')} {x.get('pessoa') or ''}")]
        b = findings[0] if len(findings) == 1 else None
    if not b:
        of = {id(x): calc.source_of_benefit(x, d)["nome"] for x in bs}  # dois cartões podem ter o mesmo benefício
        names = ", ".join(f"{x.get('nome')}{' · ' + x['pessoa'] if x.get('pessoa') else ''} ({x.get('id')}{', de ' + of[id(x)] if of[id(x)] else ''})" for x in bs) or "nenhum cadastrado"
        raise definitions.ToolError(f"Benefício não encontrado: {v}. Os de Mais › Benefícios: {names}.")
    return b


def _use_benefit(d, a, today):
    b = _benefit(d, a.get("beneficio"))
    data = values._data(a.get("data"), today)
    if b.get("tipo") == "vantagem":
        raise definitions.ToolError(f"{b.get('nome')} é uma vantagem: não tem o que descontar.")
    miles = b.get("tipo") == "milhas"
    if b.get("tipo") == "contagem" and a.get("quantidade") is None:
        qty_count = 1.0
    elif a.get("quantidade") is None:
        raise definitions.ToolError("Diga a quantidade: " + ("as milhas resgatadas." if miles else "o valor usado."))
    else:
        qty_count = values._value(a.get("quantidade"), "quantidade")
    if miles:
        qty_count = float(round(qty_count))
    b["usos"] = (b.get("usos") or []) + [{"id": "u-" + shared_data.uid(), "data": data.isoformat(), "qtd": qty_count}]
    if not miles and not calc.renewal_txt(b) and data.isoformat() < str(b.get("desde") or ""):  # já valia antes do dia em que foi cadastrado aqui
        b["desde"] = data.isoformat()
    if miles:
        m = calc.miles_of(b, today)
        return f"Resgate anotado em {b.get('nome')}{' · ' + b['pessoa'] if b.get('pessoa') else ''}: {calc.fmt_num(qty_count, 0)} milhas. Ficam {calc.fmt_num(m['saldo'], 0)}."
    cb = calc.benefit_cycle(b, today)
    rest = values._brl(cb["restante"] or 0) if b.get("tipo") == "saldo" else calc.fmt_num(cb["restante"] or 0, 0)
    return f"Uso anotado em {b.get('nome')} ({values._dm(data.isoformat())}). Restam {rest} neste período."


# Cadastrar, mudar e apagar um benefício, com as regras do save_benefit da tela


def _benefit_source(d, v):
    """«fixo:<id>» ou «conta:<id>» pelo nome de um fixo, de uma conta (Banco · Pessoa) ou de um banco com uma conta só; vazio, ou o que não se acha, fica sem origem.
    O banco com a conta de mais de uma pessoa é um erro que diz as contas: na primeira, o benefício do Beto iria para a Ana."""
    v = values._text(v, NAME)
    if not v:
        return ""
    if re.fullmatch(r"(fixo|conta):[A-Za-z0-9_-]+", v):
        return v
    n = values._norm(v)
    recurrings = [r for r in d.get("recorrencias", []) if isinstance(r, dict) and values._norm(r.get("descricao")) == n]
    if len(recurrings) == 1:
        return "fixo:" + recurrings[0]["id"]
    bank, names = email_bills._bank_by_name(d, v), {k: calc.account_name(c) for k, c in calc.accounts_map(d).items()}
    in_it = [c for c in (bank.get("contas") or []) if isinstance(c, dict) and c.get("id") in names] if bank else []
    accounts = ([k for k, name in names.items() if values._norm(name) == n]
                or [c["id"] for c in in_it if values._norm(c.get("pessoa")) and values._norm(c["pessoa"]) in n] or [c["id"] for c in in_it])
    if len(accounts) == 1:
        return "conta:" + accounts[0]
    if accounts:
        said = [names[k] for k in accounts]  # duas da mesma pessoa têm o mesmo nome: aí vale o id
        raise definitions.ToolError(f"origem: {names[accounts[0]].split(' · ')[0]} tem mais de uma conta. Diga qual: "
                                    f"{', '.join(name if said.count(name) == 1 else f'{name} (conta:{k})' for k, name in zip(accounts, said, strict=True))}.")
    return ""


def _benefit_fields(b, a, today, d=None):
    account = b["tipo"] != "vantagem"
    if "cartoes" in a:
        o = str(b.get("origem") or "")
        if a.get("cartoes") and not o.startswith("conta:"):
            raise definitions.ToolError("Os cartões são só de um benefício que vem de um banco (origem).")
        q = registers._cards(a, calc.accounts_map(d or {}).get(o[6:])) if o.startswith("conta:") else []
        if q:
            b["cartoes"] = q
        else:
            b.pop("cartoes", None)
    if a.get("garantia_meses") is not None:
        n = a["garantia_meses"]
        if not calc.warranty_months(b):
            raise definitions.ToolError("garantia_meses: só num benefício de garantia estendida (o nome diz).")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 600:
            raise definitions.ToolError("garantia_meses: um número de 1 a 600.")
        b["garantia_meses"] = n
    if "total" in a and account:
        b["total"] = values._value(a.get("total"), "total")
    if account and not (b.get("total") or 0) > 0:
        raise definitions.ToolError("Falta o total: " + ("o valor do saldo." if b["tipo"] == "saldo" else "quantos usos."))
    if not account:
        b.pop("total", None)
    if b["tipo"] == "saldo":
        if "moeda" in a and a.get("moeda") not in ("BRL", "USD"):
            raise definitions.ToolError("moeda: BRL ou USD.")
        b["moeda"] = a.get("moeda") or b.get("moeda") or "BRL"
    else:
        b.pop("moeda", None)
    if "renova" in a and a.get("renova") not in ("mes", "ano", "dias", "meses", "nunca"):
        raise definitions.ToolError("renova: mes, ano, dias ou meses (com o cada) ou nunca.")
    renews = (a.get("renova") or b.get("renova") or "nunca") if account else "nunca"
    if a.get("cada") is not None and renews not in calc.OTHER_UNTIL:
        raise definitions.ToolError("cada: só com renova dias ou meses.")
    try:
        new_one = calc.renewal(renews, a["cada"] if a.get("cada") is not None else b.get("cada") if renews == b.get("renova") else None)
    except ValueError as e:
        raise definitions.ToolError(f"cada: {str(e)[0].lower()}{str(e)[1:]}") from None
    b.pop("cada", None)
    b.update(new_one)
    if "validade" in a:
        if values._text(a.get("validade")):
            b["validade"] = values._data(a.get("validade"), today, "validade", default_value=False).isoformat()
        else:
            b.pop("validade", None)
    if "observacao" in a:
        if values._text(a.get("observacao"), NAME):
            b["obs"] = values._text(a.get("observacao"), NAME)
        else:
            b.pop("obs", None)
    if "descricao" in a:
        if values._text(a.get("descricao"), TEXT):
            b["descricao"] = values._text(a.get("descricao"), TEXT)
        else:
            b.pop("descricao", None)
    if "site" in a:
        site = str(a.get("site") or "").strip()
        if not site:
            b.pop("url", None)
        elif benefit_reading.SITE_RE.fullmatch(site) and len(site) <= 300:
            b["url"] = site
        else:
            raise definitions.ToolError("site: o endereço do site, começando com https://")


def _benefit_text(b):
    if b["tipo"] == "vantagem":
        how_much = "vantagem"
    elif b["tipo"] == "saldo":
        how_much = ("US$ " + calc.fmt_num(b["total"], 2)) if b.get("moeda") == "USD" else values._brl(b["total"])
    else:
        how_much = calc.fmt_num(b["total"], 0) + (" uso" if b["total"] == 1 else " usos")
    renews = f", renova {calc.renewal_txt(b)}" if calc.renewal_txt(b) else ""
    cart = calc.card_names(b.get("cartoes"))
    war = calc.warranty_months(b) if str(b.get("origem") or "").startswith("conta:") else 0
    if war:
        how_much += f", até {war} {'mês' if war == 1 else 'meses'} a mais que a do fabricante"
    return (f"{b['nome']}: {how_much}{renews}{', no ' + cart if cart else ''}{', vale até ' + values._dm(b['validade']) if b.get('validade') else ''}"
            + (f". O que é: {b['descricao'].rstrip('.')}" if b.get("descricao") else ""))


def _new_benefit(d, a, today):
    name = values._text(a.get("nome"), NAME)
    if not name:
        raise definitions.ToolError("Falta o nome do benefício.")
    if a.get("tipo") not in ("saldo", "contagem", "vantagem"):
        raise definitions.ToolError("tipo: saldo (um valor para gastar), contagem (uma quantidade de usos) ou vantagem.")
    if not values._text(a.get("descricao"), TEXT):
        raise definitions.ToolError("Falta a descricao: o que é, para que serve e como usar, pelo que a pessoa mandou e pelo que você sabe.")
    bs, origin = d.setdefault("beneficios", []), _benefit_source(d, a.get("origem"))
    # Dois cartões podem ter o mesmo benefício, cada um com o seu
    if any(isinstance(x, dict) and x.get("tipo") != "milhas" and values._norm(x.get("nome")) == values._norm(name) and str(x.get("origem") or "") == origin for x in bs):
        raise definitions.ToolError(f"Já há um benefício «{name}»{' de lá' if origin else ''}. Para mudar, use gerencia_editar_beneficio.")
    b = {"id": "bn-" + shared_data.uid(), "nome": name, "origem": origin, "tipo": a["tipo"],
         "renova": "nunca", "desde": today.isoformat(), "usos": []}
    _benefit_fields(b, a, today, d)
    bs.append(b)
    without = f" Ficou sem o De onde vem: não há banco nem fixo cadastrado com o nome {values._text(a['origem'], NAME)}." if values._text(a.get("origem")) and not origin else ""
    return f"Benefício cadastrado em Mais › Benefícios: {_benefit_text(b)}.{without}"


def _edit_benefit(d, a, today):
    b = _benefit(d, a.get("beneficio"))
    if a.get("apagar") is True:
        d["beneficios"] = [x for x in d.get("beneficios", []) if x is not b]
        return f"Benefício apagado: {b.get('nome')}."
    if b.get("tipo") == "milhas":
        raise definitions.ToolError(f"{b.get('nome')} é um programa de milhas: o saldo muda pelo gerencia_atualizar_milhas.")
    if not any(k in a for k in ("nome", "total", "moeda", "renova", "cada", "validade", "observacao", "descricao", "site", "cartoes", "garantia_meses")):
        raise definitions.ToolError("Nada a mudar: mande nome, total, moeda, renova, validade, observacao, descricao, site, cartoes ou garantia_meses (ou apagar true).")
    if "nome" in a:
        name = values._text(a.get("nome"), NAME)
        if not name:
            raise definitions.ToolError("O nome não pode ficar vazio.")
        b["nome"] = name
    b.setdefault("tipo", "contagem")
    _benefit_fields(b, a, today, d)
    return f"Benefício mudado: {_benefit_text(b)}."


def read_file_text(the_what, r):
    """O que a IA daqui leu do arquivo, em texto, para a IA do CorrerIA propor a mudança (nada foi gravado)."""
    if the_what == "beneficios":
        out = []
        for b in r.get("beneficios") or []:
            if b.get("tipo") == "vantagem":
                how_much = "vantagem"
            elif b.get("tipo") == "saldo":
                how_much = ("US$ " + calc.fmt_num(b.get("total") or 0, 2)) if b.get("moeda") == "USD" else values._brl(b.get("total") or 0)
            else:
                how_much = calc.fmt_num(b.get("total") or 0, 0) + " (contagem)"
            renews = f", renova {calc.renewal_txt(b)}" if calc.renewal_txt(b) else ""
            cards = calc.card_names(b.get("cartoes"))
            out.append(f"- {b.get('nome')}: {how_much}{renews} [tipo {b.get('tipo')}]"
                       + (f"; cartões: {cards}" if cards else "")
                       + (f"; vale até {b['validade']}" if b.get("validade") else "")
                       + (f"; observação: {b['obs']}" if b.get("obs") else "")
                       + (f"; o que é: {b['descricao']}" if b.get("descricao") else "")
                       + (f"; site: {b['url']}" if b.get("url") else "")
                       # De onde vem (a conta ou o fixo), com o código para a origem do gerencia_novo_beneficio
                       + (f"; origem: {b['origem']} ({b.get('de') or ''})" if b.get("origem") else ""))
        if not out:
            return "A IA não achou benefícios no arquivo."
        return ("Benefícios lidos do arquivo (nada foi cadastrado; para cadastrar, gerencia_novo_beneficio, um para cada, com o que é "
                "em descricao e, quando houver, a origem):\n" + "\n".join(out))
    entry, invs = r.get("lancamentos") or [], r.get("investimentos") or []
    out = [f"- {x.get('descricao') or 'Sem descrição'}: {values._brl(float(x.get('valor') or 0))} ({'recebimento' if x.get('tipo') == 'receita' else 'gasto'}"
           + (f", {values._dm(x['data'])}" if x.get("data") else "") + (f", parcela {x['parcela_atual']}/{x['parcelas_total']}" if x.get("parcelas_total") else "") + ")"
           for x in entry]
    out += [f"- investimento {x.get('nome') or ''}: {values._brl(float(x.get('valor') or x.get('aporte') or 0))}" for x in invs]
    if not out:
        return ("Não há gastos, recebimentos nem investimentos no arquivo. Se for um saldo, um crédito, um vale ou um benefício, leia de novo "
                "com o_que beneficios ou cadastre com gerencia_novo_beneficio pelo que a pessoa disse.")
    return "Lido do arquivo (nada foi lançado; para lançar, gerencia_lancar):\n" + "\n".join(out)


def _new_miles_program(d, a, today):
    """O save_miles da tela, num programa novo: o nome, de quem é, o saldo de hoje, o nível e o que vence."""
    name = values._text(a.get("nome"), NAME)
    if not name:
        raise definitions.ToolError("Diga o programa.")
    balance = calc.num(a.get("saldo"), -1)
    if isinstance(a.get("saldo"), bool) or balance < 0:
        raise definitions.ToolError("saldo: as milhas de hoje, 0 ou mais.")
    person = values._text(a.get("pessoa"), NAME)
    bs = d.setdefault("beneficios", [])
    if any(isinstance(x, dict) and x.get("tipo") == "milhas" and values._norm(x.get("nome")) == values._norm(name) and values._norm(x.get("pessoa")) == values._norm(person) for x in bs):
        raise definitions.ToolError(f"Já há o programa «{name}»{' de ' + person if person else ''}. Para o saldo, use gerencia_atualizar_milhas.")
    b = {"id": "bn-" + shared_data.uid(), "tipo": "milhas", "nome": name, "origem": "", "saldo": int(round(balance)), "saldo_em": today.isoformat(), "usos": []}
    if person:
        b["pessoa"] = person
    if values._text(a.get("nivel"), NAME):
        b["nivel"] = values._text(a.get("nivel"), NAME)
    if values._text(a.get("observacao"), NAME):
        b["obs"] = values._text(a.get("observacao"), NAME)
    batches = []
    for l in a.get("vencem") if isinstance(a.get("vencem"), list) else []:
        q = calc.num((l or {}).get("quantidade"), 0) if isinstance(l, dict) else 0
        if not q > 0:
            raise definitions.ToolError("vencem: cada um com quantidade (maior que zero) e data.")
        batches.append({"qtd": int(round(q)), "data": values._data(l.get("data"), today, "data", default_value=False).isoformat()})
    if batches:
        b["vencem"] = sorted(batches, key=lambda x: x["data"])
    bs.append(b)
    return (f"Programa de milhas cadastrado: {name}{' · ' + person if person else ''}, {calc.fmt_num(b['saldo'], 0)} milhas"
            + (f"; {len(b.get('vencem', []))} lote(s) com data para vencer" if batches else "") + ".")


def _refresh_miles(d, a, today):
    b = _benefit(d, a.get("beneficio"))
    if b.get("tipo") != "milhas":
        raise definitions.ToolError(f"{b.get('nome')} não é um programa de milhas.")
    balance = calc.num(a.get("saldo"), -1)
    if balance < 0:
        raise definitions.ToolError("saldo: as milhas de hoje, 0 ou mais.")
    before = calc.miles_of(b, today)["saldo"]
    # o saldo dito já tem os resgates de hoje: eles não descontam de novo (o miles_of tira os de saldo_em em diante)
    today_already = sum(calc.num(u.get("qtd")) for u in b.get("usos") or [] if isinstance(u, dict) and (calc.parse_data(u.get("data")) or date.min) >= today)
    b.update(saldo=int(round(balance + today_already)), saldo_em=today.isoformat())
    return f"Saldo de {b.get('nome')}{' · ' + b['pessoa'] if b.get('pessoa') else ''}: {calc.fmt_num(balance, 0)} milhas (antes, {calc.fmt_num(before, 0)})."


def benefits_text(d, today):
    """A ferramenta beneficios: o mesmo texto do resumo."""
    L = chat.benefit_rows(d, today)
    return "\n".join(L).strip() if L else "Nenhum benefício em Mais › Benefícios."
