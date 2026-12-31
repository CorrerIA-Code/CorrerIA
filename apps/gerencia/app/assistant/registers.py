"""Os cadastros que a IA lê e muda: bancos, cartões, categorias, metas e assinaturas."""

import re
from services import subscription_tips
from integrations import brasilapi
from services import calc
from services import free_trials
from integrations import shared_data
from services import promotion_search
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import benefits
from assistant import email_bills
from services.number_options import NUMBERS
from shared import house_numbers
from shared.text_sizes import NAME, TEXT


def _number_option(d, a, today):
    """Muda um número das Opções, com a faixa que o campo da tela aceita."""
    try:
        return house_numbers.change(NUMBERS, d.setdefault("ajustes", {}), str(a.get("qual") or ""), a.get("valor"))
    except ValueError as e:
        raise definitions.ToolError(str(e)) from None


def _registrations(d):
    accounts = []
    # A cor do banco em cada conta, a da categoria e a do banco, para quem escolhe por aqui (o InventarIA pelo CorrerIA) mostrar o pontinho na cor
    bank_color = {b.get("id"): b.get("cor") for b in d.get("bancos", []) if isinstance(b, dict) and b.get("cor")}
    for k, c in calc.accounts_map(d).items():
        it = {"id": k, "nome": calc.account_name(c), "banco": c.get("banco_nome", "")}
        if bank_color.get(c.get("banco")):
            it["cor"] = bank_color[c.get("banco")]
        if c.get("pessoa"):
            it["pessoa"] = c["pessoa"]
        it["cartao_de_debito"] = c.get("debito") is not False
        if c.get("cartao"):
            it["cartao_de_credito"] = {"fecha_dia": c.get("fechamento"), "vence_dia": c.get("vencimento")}
            if calc.num(c.get("limite"), 0) > 0:
                it["cartao_de_credito"]["limite"] = round(calc.num(c.get("limite")), 2)
            addl = [{"pessoa": a.get("pessoa"), **({"limite": "o mesmo do cartão principal"} if a.get("mesmo_limite") is True else
                                                   {"limite": round(calc.num(a.get("limite")), 2)} if calc.num(a.get("limite"), 0) > 0 else {})}
                    for a in (c.get("adicionais") or []) if isinstance(a, dict) and a.get("pessoa")]
            if addl:
                it["cartao_de_credito"]["adicionais"] = addl
        if c.get("debito_global"):
            it["cartao_de_debito_global"] = {"moeda": c["debito_global"], "adicional": c.get("debito_global_adicional") is True}
            if c.get("debito_global_adicional") is True and c.get("debito_global_para"):
                it["cartao_de_debito_global"]["adicional_para"] = str(c["debito_global_para"])
        if c.get("credito_global"):
            it["cartao_de_credito_global"] = {"moeda": c["credito_global"], "adicional": c.get("credito_global_adicional") is True}
            if c.get("credito_global_adicional") is True and c.get("credito_global_para"):
                it["cartao_de_credito_global"]["adicional_para"] = str(c["credito_global_para"])
        accounts.append(it)
    recurrings = []
    for r in d.get("recorrencias", []):
        it = {"id": r.get("id"), "descricao": r.get("descricao", ""), "tipo": r.get("tipo", "despesa"), "valor": round(calc.num(r.get("valor")), 2),
              "dia": r.get("dia"), "repete": {1: "mensal", 12: "anual"}.get(calc.months_recurring(r), "meses"), "desde": r.get("inicio")}
        if it["repete"] == "meses":
            it["cada"] = calc.months_recurring(r)
        if calc.weekend_of(r):
            it["fim_de_semana"] = {"seg": "seguinte", "sex": "anterior"}[calc.weekend_of(r)]
        if r.get("fim"):
            it["ate"] = r["fim"]
        if r.get("gratis") and free_trials.runs_out(r):
            it["teste_gratis_ate"] = free_trials.runs_out(r).isoformat()
        if r.get("categoria"):
            it["categoria"] = values._cat_name(d, r["categoria"])
        recurrings.append(it)
    third_parties = sorted({i.get("terceiro") for i in d.get("investimentos", []) if i.get("titular") == "terceiros" and i.get("terceiro")})
    return values._json({"contas": accounts, "categorias": [{"id": c.get("id"), "nome": c.get("nome", ""), "tipo": c.get("tipo", "despesa"), **({"cor": c["cor"]} if c.get("cor") else {}),
                                                  **({"limite": calc.cat_limit(c)} if calc.cat_limit(c) else {})}
                                                 for c in d.get("categorias", [])],
                  "bancos": [{"id": b.get("id"), "nome": b.get("nome", ""), **({"codigo": b["codigo"]} if b.get("codigo") else {}),
                              **({"cor": b["cor"]} if b.get("cor") else {})} for b in d.get("bancos", [])], "fixos": recurrings,
                  "pessoas_terceiros": third_parties, "tipos_investimento": {k: v[0] for k, v in definitions.INV_KINDS.items()}, "rendimentos": definitions.INDEXERS})


NO_HOW = {"origem": "a conta ou o fixo de onde vem saiu", "cartao": "a conta não tem esse cartão", "faturas": "ainda sem gastos nos últimos 3 meses"}


def _goals(d, today):
    """As oportunidades de Mais › Benefícios (as cadastradas, o próximo nível das contas e o das milhas) com o andamento de cada uma, pelo
    calc.progresso_meta: {metas: [{id, ganha, tipo, pede, tem, falta, pct, ja, periodo?, plano?, programa?, sem_como_saber?}]}; o gasto e
    o plano por ano (ou a cada 3 meses) viram por mês, como na tela."""
    ms = [m for m in d.get("metas", []) if isinstance(m, dict)] + calc.goals_account(d) + calc.miles_goals(d, today)
    thousand = {b.get("id"): b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("id")}
    out = []
    for m in ms:
        pr = calc.goal_progress(m, d, today)
        it = {"id": m.get("id"), "ganha": str(m.get("ganha") or ""), "tipo": m.get("tipo"), "pede": pr["pede"], "tem": pr["tem"], "falta": pr["falta"],
              "pct": pr["pct"], "ja": pr["ja"]}
        if m.get("tipo") == "milhas":
            it["programa"] = str(thousand.get(m.get("milhas"), {}).get("nome") or "")
        elif m.get("tipo") in ("gasto", "plano"):
            it["por"] = "mês"
        if m.get("plano"):
            it["plano"] = m["plano"]
        if pr["sem"]:
            it["sem_como_saber"] = NO_HOW.get(pr["sem"], pr["sem"])
        out.append(it)
    return values._json({"metas": out})


_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _expenses_month(d, a, today):
    """Os gastos de um mês do caixa por categoria, como o gráfico Por categoria (o cash_categories da tela): só as despesas da competência
    (a compra no cartão pela data dela, os fixos que faltam lançar e os descontos dos recebimentos), sem os ajustes de saldo. {mes,
    total, categorias: [{nome, cor, valor, limite?}]}: da maior para a menor, até 12 (o total é o do mês todo). A categoria que não
    existe mais conta como Sem categoria, com a cor ""."""
    ym = str(a.get("mes") or "").strip() or calc.comp_ym(d, today)
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", ym):
        raise definitions.ToolError("mes: um mês, AAAA-MM.")
    cats = {c.get("id"): c for c in d.get("categorias", []) if isinstance(c, dict) and c.get("id")}
    total = {}
    for k, v in calc.expenses_comp(d, ym).items():
        k = k if k in cats else ""
        total[k] = total.get(k, 0.0) + v
    out = []
    for k, v in sorted(total.items(), key=lambda kv: -kv[1])[:12]:
        c = cats.get(k) or {}
        color = str(c.get("cor") or "")
        out.append({"nome": str(c.get("nome") or "").strip() or "Sem categoria", "cor": color if _COLOR.match(color) else "", "valor": round(v, 2),
                    **({"limite": calc.cat_limit(c)} if calc.cat_limit(c) else {})})
    return values._json({"mes": ym, "total": round(sum(total.values()), 2), "categorias": out})


def _is_subscription(d, r):
    """O fixo é uma assinatura? A da categoria Assinaturas (c-assinaturas, a que o app usa ao cadastrar uma promoção como
    fixo) ou o nome que o app reconhece: o catálogo das dicas (assinaturas.CATALOGO) e o das promoções (promocoes.CATALOGO,
    o promocoes.de_quem_paga)."""
    cat = next((c for c in d.get("categorias", []) if isinstance(c, dict) and c.get("id") == r.get("categoria")), None)
    if r.get("categoria") == "c-assinaturas" or (cat and values._norm(cat.get("nome")) == "assinaturas"):
        return True
    if subscription_tips.identify(r.get("descricao")):
        return True
    n = subscription_tips.normal(r.get("descricao"))
    return bool(n) and any(re.search(c["padrao"], n) for c in promotion_search.CATALOG)


def current_subscriptions(d, today):
    """Os fixos de despesa que são assinaturas e valem agora (começou e não acabou, como o promocoes.de_quem_paga; sem os aportes)."""
    ym = today.isoformat()[:7]
    return [r for r in d.get("recorrencias", []) if isinstance(r, dict) and r.get("tipo") != "receita" and not r.get("aporte")
            and calc.active_in(dict(r, freq="mensal"), ym) and _is_subscription(d, r)]


_VALUE_IN_NAME = re.compile(r"(?:R\$|US\$|€)\s*\d[\d.,]*|\b\d[\d.]*,\d{2}\b")


def subscription_names(d, today):
    """Só os nomes das assinaturas de agora, para o OdisseIA saber quais streamings a casa paga (/api/integracao/assinaturas).
    Nunca o valor (nem o que a pessoa escreveu no nome), a data, a conta, o cartão ou quem paga."""
    names = {}
    for r in current_subscriptions(d, today):
        n = re.sub(r"\s+", " ", _VALUE_IN_NAME.sub(" ", str(r.get("descricao") or ""))).strip(" -·,;:()")[:80]
        if n:
            names.setdefault(values._norm(n), n)
    return [names[k] for k in sorted(names)]


def subscriptions_text(d, today, plans=None):
    """As assinaturas nos fixos de despesa que valem agora (sem os aportes), em JSON: {total_mes, assinaturas: [{nome, valor_mes, dia?,
    plano?}]}, da mais cara para a mais barata. valor_mes: a anual dividida por 12; dia: o da cobrança, só nas de todo mês; plano: o que
    as dicas acharam na página oficial (planos: {id do fixo: plano})."""
    plans = plans or {}
    out = []
    for r in current_subscriptions(d, today):
        it = {"nome": str(r.get("descricao") or "").strip() or "Assinatura", "valor_mes": round(calc.recurrence_monthly(r), 2)}
        day = int(calc.num(r.get("dia")))
        if calc.months_recurring(r) == 1 and 1 <= day <= 31:
            it["dia"] = day
        if plans.get(r.get("id")):
            it["plano"] = str(plans[r["id"]])
        out.append(it)
    out.sort(key=lambda x: (-x["valor_mes"], values._norm(x["nome"])))
    return values._json({"total_mes": round(sum(x["valor_mes"] for x in out), 2), "assinaturas": out})


def _meta(d, v):
    v = str(v or "").strip()
    ms = [m for m in d.get("metas", []) if isinstance(m, dict)]
    m = next((x for x in ms if x.get("id") == v), None)
    if not m:
        found = [x for x in ms if values._norm(v) and values._norm(x.get("ganha")) == values._norm(v)] or [x for x in ms if values._norm(v) and values._norm(v) in values._norm(x.get("ganha"))]
        m = found[0] if len(found) == 1 else None
    if not m:
        names = ", ".join(f"{x.get('ganha')} ({x.get('id')})" for x in ms) or "nenhuma cadastrada"
        raise definitions.ToolError(f"Oportunidade não encontrada: {v}. As de Mais › Benefícios: {names}.")
    return m


def _cards(a, account):
    """Os cartões de uma oportunidade (o débito e o crédito da conta); Vazio ou sem mandar, nenhum (no gasto,
    todo gasto da conta), como a tela de início."""
    has = calc.account_cards(account)
    q = a.get("cartoes")
    if q is None:
        return []
    if not isinstance(q, list) or any(x not in calc.GOAL_CARDS for x in q):
        raise definitions.ToolError("cartoes: uma lista com debito, credito, os dois ou vazia (nenhum).")
    outside = [x for x in q if x not in has]
    if outside:
        raise definitions.ToolError(f"Essa conta não tem {'cartão de crédito' if 'credito' in outside else 'débito'}.")
    return [x for x in calc.GOAL_CARDS if x in q]


def _date_range(a, m):
    """O período de um gasto ou de um plano, conferido: por mês, por ano ou (o Outro) de tantos meses, com o cada."""
    p = a.get("periodo") or m.get("periodo") or "mes"
    if p not in ("mes", "ano", "meses"):
        raise definitions.ToolError("periodo: mes, ano ou meses (com o cada).")
    if a.get("cada") is not None and p != "meses":
        raise definitions.ToolError("cada: só com periodo meses.")
    try:
        new_item = calc.goal_date_range(p, a["cada"] if a.get("cada") is not None else m.get("cada"))
    except ValueError:
        raise definitions.ToolError("cada: de 2 a 600 meses.") from None
    m.pop("cada", None)
    m.update(new_item)


def _goal_text(m):
    cart = calc.card_names(m.get("cartoes")) if m["tipo"] == "investido" else ""
    how_much = values._brl(m["valor"]) + {"investido": " investidos" + (f" ({cart})" if cart else ""), "gasto": " gastos " + calc.on_cards(m.get("cartoes")), "plano": " no plano" + (f" {m['plano']}" if m.get("plano") else "")}[m["tipo"]]
    by = f" {calc.by_time(calc.every_months(calc.months_goal(m)))}" if m.get("periodo") else ""
    return f"{m['ganha']}: com {how_much}{by}"


def _new_goal(d, a, today):
    """O save_goal da tela: o que se ganha chegando a um valor (investido na conta, gasto na conta, o plano acima do fixo)."""
    kind = a.get("tipo")
    if kind not in ("investido", "gasto", "plano"):
        raise definitions.ToolError("tipo: investido, gasto ou plano.")
    wins = values._text(a.get("ganha"), NAME)
    if not wins:
        raise definitions.ToolError("Diga o que ganha.")
    value = values._value(a.get("valor"))
    origin = benefits._benefit_source(d, a.get("origem"))
    wants = "fixo:" if kind == "plano" else "conta:"
    if not origin.startswith(wants):
        raise definitions.ToolError("origem: o nome de um fixo cadastrado (a assinatura)." if kind == "plano" else "origem: o nome de um banco cadastrado em Bancos.")
    # O investido vale em toda conta; o gasto, nos cartões que a conta tem
    card_list = _cards(a, calc.accounts_map(d).get(origin[6:])) if kind != "plano" else []
    ms = d.setdefault("metas", [])
    m = {"id": "mt-" + shared_data.uid(), "tipo": kind, "origem": origin, "valor": value, "ganha": wins}
    if kind == "gasto" or card_list:
        m["cartoes"] = card_list
    if kind != "investido":
        _date_range(a, m)
    if kind == "plano" and values._text(a.get("plano"), NAME):
        m["plano"] = values._text(a.get("plano"), NAME)
    ms.append(m)
    return f"Oportunidade cadastrada em Mais › Benefícios: {_goal_text(m)}."


def _edit_goal(d, a, today):
    m = _meta(d, a.get("meta"))
    if a.get("apagar") is True:
        d["metas"] = [x for x in d.get("metas", []) if x is not m]
        return f"Oportunidade apagada: {m.get('ganha')}."
    if not any(k in a for k in ("valor", "ganha", "periodo", "cada", "cartoes")):
        raise definitions.ToolError("Nada a mudar: mande valor, ganha, periodo ou cartoes (ou apagar true).")
    if "cartoes" in a:
        if m.get("tipo") not in ("gasto", "investido"):
            raise definitions.ToolError("Os cartões são só de uma oportunidade do tipo gasto ou investido.")
        o = str(m.get("origem") or "")
        q = _cards(a, calc.accounts_map(d).get(o[6:]) if o.startswith("conta:") else None)
        if q or m.get("tipo") == "gasto":
            m["cartoes"] = q
        else:  # o investido sem cartão não guarda a lista, como a tela
            m.pop("cartoes", None)
    if "valor" in a:
        m["valor"] = values._value(a.get("valor"))
    if "ganha" in a:
        wins = values._text(a.get("ganha"), NAME)
        if not wins:
            raise definitions.ToolError("O que ganha não pode ficar vazio.")
        m["ganha"] = wins
    if "periodo" in a or "cada" in a:
        if m.get("tipo") == "investido":
            raise definitions.ToolError("Uma oportunidade do tipo investido não tem período.")
        _date_range(a, m)
    return f"Oportunidade mudada: {_goal_text(m)}."


CATEGORY_COLORS = ["#FF5A4F", "#FF8A65", "#FFA23E", "#F2C14E", "#8BD45F", "#4ED3A6", "#3CCBDA", "#62B5FF", "#8F9BFF", "#B99BFF", "#FF77A9"]


def _new_category(d, a, today):
    kind = a.get("tipo")
    if kind not in ("despesa", "receita"):
        raise definitions.ToolError("tipo: despesa (gasto) ou receita (recebimento).")
    name = values._text(a.get("nome"), NAME)
    if not name:
        raise definitions.ToolError("Falta o nome da categoria.")
    cats = d.setdefault("categorias", [])
    is_equal = next((c for c in cats if values._norm(c.get("nome")) == values._norm(name) and c.get("tipo", "despesa") == kind), None)
    if is_equal:
        raise definitions.ToolError(f"Já existe a categoria {is_equal.get('nome')} ({is_equal.get('id')}).")
    used = [str(c.get("cor") or "").upper() for c in cats]
    color = min(CATEGORY_COLORS, key=lambda x: (used.count(x.upper()), CATEGORY_COLORS.index(x)))
    c = {"id": "c-" + shared_data.uid(), "nome": name, "tipo": kind, "cor": color}
    if a.get("limite") is not None:
        _by_limit(c, a["limite"])
    if a.get("avisar_com") is not None:
        _limit_warns(c, a["avisar_com"])
    cats.append(c)
    return (f"Categoria criada: {name} ({'gasto' if kind == 'despesa' else 'recebimento'}"
            + (f", limite de {values._brl(c['limite'])} por mês" if c.get("limite") else "") + f"). id: {c['id']}")


def _by_limit(c, v):
    """O Limite por mês na categoria (0 tira)."""
    if c.get("tipo", "despesa") != "despesa":
        raise definitions.ToolError("O limite vale só para as categorias de gasto.")
    c["limite"] = values._value(v, "limite", zero=True)
    if not c["limite"]:
        del c["limite"]


def _limit_warns(c, v):
    """O Avisar com do limite: com quantos % dele o Agora avisa."""
    if not calc.cat_limit(c):
        raise definitions.ToolError("avisar_com vale só na categoria com limite: mande o limite junto.")
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 100:
        raise definitions.ToolError("avisar_com: de 1 a 100, em % do limite.")
    c["limite_avisa"] = v


def _color(v):
    c = next((h for n, h, _ in calc.APP_COLORS if values._norm(n) == values._norm(v)), None)
    if not c:
        raise definitions.ToolError("cor: " + ", ".join(c[0] for c in calc.APP_COLORS) + ".")
    return c


def _edit_category(d, a, today):
    """O nome, a cor ou apagar uma categoria (Mais › Categorias): apagada, os lançamentos e os fixos dela ficam sem."""
    cats = d.setdefault("categorias", [])
    v, n = str(a.get("categoria") or "").strip(), values._norm(a.get("categoria"))
    kind = a.get("tipo") if a.get("tipo") in ("despesa", "receita") else None
    found = [c for c in cats if c.get("id") == v] or [c for c in cats if values._norm(c.get("nome")) == n and (not kind or c.get("tipo", "despesa") == kind)]
    if not found:
        raise definitions.ToolError(f"Categoria não encontrada: {v or '(vazio)'}. Veja as de agora em gerencia_cadastros.")
    if len(found) > 1:
        raise definitions.ToolError(f"Há duas categorias {found[0].get('nome')}: diga o tipo (despesa ou receita).")
    c = found[0]
    if c.get("id") == calc.SALARY and (a.get("apagar") is True or (a.get("nome") is not None and values._text(a.get("nome"), NAME) != "Salário")):
        raise definitions.ToolError("O Salário é uma categoria fixa: dá para mudar só a cor.")
    if a.get("apagar") is True:
        they_use = 0
        for l in d.get("lancamentos", []) + d.get("recorrencias", []):
            if l.get("categoria") == c.get("id"):
                l["categoria"] = ""
                they_use += 1
        cats.remove(c)
        return f"Categoria apagada: {c.get('nome')}." + (f" {they_use} {'lançamento ficou' if they_use == 1 else 'lançamentos ficaram'} sem categoria." if they_use else "")
    changed = []
    if a.get("nome") is not None:
        name = values._text(a.get("nome"), NAME)
        if not name:
            raise definitions.ToolError("O nome novo está vazio.")
        if any(x is not c and values._norm(x.get("nome")) == values._norm(name) and x.get("tipo", "despesa") == c.get("tipo", "despesa") for x in cats):
            raise definitions.ToolError(f"Já existe a categoria {name}.")
        changed.append(f"{c.get('nome')} → {name}")
        c["nome"] = name
    if a.get("cor") is not None:
        c["cor"] = _color(a["cor"])
        changed.append("cor " + next(n for n, h, _ in calc.APP_COLORS if h == c["cor"]))
    if a.get("limite") is not None:
        _by_limit(c, a["limite"])
        changed.append(f"limite de {values._brl(c['limite'])} por mês" if c.get("limite") else "sem limite")
    if a.get("avisar_com") is not None:
        _limit_warns(c, a["avisar_com"])
        changed.append(f"avisa com {c['limite_avisa']}% do limite")
    if a.get("indicador") is not None:
        if a["indicador"] not in definitions._INDICATOR["enum"]:
            raise definitions.ToolError("indicador: " + ", ".join(definitions._INDICATOR["enum"]) + ".")
        if c.get("tipo", "despesa") != "despesa":
            raise definitions.ToolError("O «No CorrerIA» vale só para as categorias de gasto.")
        if a["indicador"] == "automatico":
            c.pop("indicador", None)
        else:
            c["indicador"] = a["indicador"]
        changed.append("no CorrerIA: " + {"automatico": "pelo nome", "mercado": "mercado", "farmacia": "farmácia",
                                         "combustivel": "combustível", "nenhum": "nenhum"}[a["indicador"]])
    if not changed:
        raise definitions.ToolError("Diga o que muda: nome, cor, limite, indicador ou apagar.")
    return f"Categoria mudada ({c.get('nome')}): " + ", ".join(changed) + "."


ACCOUNT_FIELDS_1105 = ("adicionais", "debito_global", "credito_global", "debito_global_adicional_para", "credito_global_adicional_para")
GLOBAL_CURRENCIES = {"USD": "dólar", "EUR": "euro", "GBP": "libra"}


def _account_cards_of(c, a):
    """Os cartões adicionais e o cartão global de uma conta, como o save_bank da tela."""
    changed = []
    if a.get("adicionais") is not None:
        if not isinstance(a["adicionais"], list):
            raise definitions.ToolError("adicionais: uma lista de {pessoa, limite ou mesmo_limite}; vazia tira todos.")
        if a["adicionais"] and not c.get("cartao"):
            raise definitions.ToolError("Essa conta não tem cartão de crédito: mande cartao_de_credito true junto.")
        before = {values._norm(x.get("pessoa")): x.get("id") for x in c.get("adicionais") or [] if isinstance(x, dict)}
        new_ones = []
        for x in a["adicionais"][:8]:
            person = values._text((x or {}).get("pessoa"), NAME) if isinstance(x, dict) else ""
            if not person:
                raise definitions.ToolError("adicionais: cada um com a pessoa.")
            if any(values._norm(n["pessoa"]) == values._norm(person) for n in new_ones):
                raise definitions.ToolError(f"adicionais: {person} aparece duas vezes.")
            n = {"id": before.get(values._norm(person)) or "a-" + shared_data.uid(), "pessoa": person}
            if x.get("mesmo_limite") is True:
                n["mesmo_limite"] = True
            elif x.get("limite") is not None:
                n["limite"] = values._value(x.get("limite"), "limite")
            new_ones.append(n)
        if new_ones:
            c["adicionais"] = new_ones
            changed.append("adicionais: " + ", ".join(n["pessoa"] + (" com o mesmo limite" if n.get("mesmo_limite") else f" ({values._brl(n['limite'])})" if n.get("limite") else "") for n in new_ones))
        else:
            c.pop("adicionais", None)
            changed.append("sem cartões adicionais")
    for g, label_text in (("debito_global", "débito global"), ("credito_global", "crédito global")):
        if a.get(g) is not None:
            if a[g] == "nenhum":
                for k in (g, g + "_adicional", g + "_para"):
                    c.pop(k, None)
                changed.append(f"sem cartão de {label_text}")
            elif a[g] in GLOBAL_CURRENCIES:
                c[g] = a[g]
                changed.append(f"cartão de {label_text} em {GLOBAL_CURRENCIES[a[g]]}")
            else:
                raise definitions.ToolError(f"{g}: USD, EUR, GBP ou nenhum.")
        k = g + "_adicional_para"
        if a.get(k) is not None:
            to = values._text(a.get(k), NAME)
            if to and not c.get(g):
                raise definitions.ToolError(f"Essa conta não tem cartão de {label_text}: mande {g} com a moeda junto.")
            if to:
                c[g + "_adicional"], c[g + "_para"] = True, to
                changed.append(f"adicional do {label_text} para {to}")
            elif c.get(g + "_adicional"):
                c.pop(g + "_adicional", None)
                c.pop(g + "_para", None)
                changed.append(f"sem adicional do {label_text}")
    return changed


def _edit_bank(d, a, today):
    """O banco (nome, cor, observação) e uma conta dele (de quem é, o cartão e os dias da fatura, o limite), como Mais › Bancos."""
    b = next((x for x in d.get("bancos", []) if x.get("id") == a.get("banco")), None) or email_bills._bank_by_name(d, a.get("banco"))
    if not b:
        raise definitions.ToolError(f"Banco não encontrado: {a.get('banco') or '(vazio)'}. Veja os de agora em gerencia_cadastros.")
    changed = []
    if a.get("nome") is not None:
        name = values._text(a.get("nome"), NAME)
        if not name:
            raise definitions.ToolError("O nome novo está vazio.")
        if any(x is not b and values._norm(x.get("nome")) == values._norm(name) for x in d.get("bancos", [])):
            raise definitions.ToolError(f"Já existe o banco {name}.")
        changed.append(f"nome {name}")
        b["nome"] = name
    if a.get("codigo") is not None:  # O código oficial
        if str(a["codigo"]).strip():
            official = _bank_code(a["codigo"])
            b.update(codigo=official["codigo"], ispb=official.get("ispb") or "")
            changed.append(f"código {official['codigo']}")
        else:
            b.pop("codigo", None)
            b.pop("ispb", None)
            changed.append("sem código")
    if a.get("cor") is not None:
        b["cor"] = _color(a["cor"])
        changed.append("cor " + next(n for n, h, _ in calc.APP_COLORS if h == b["cor"]))
    if a.get("obs") is not None:
        b["obs"] = values._text(a.get("obs"), TEXT)
        changed.append("observação")
    of_account = [k for k in ("pessoa", "cartao_de_credito", "fecha_dia", "vence_dia", "limite", *ACCOUNT_FIELDS_1105) if a.get(k) is not None]
    if of_account or a.get("conta"):
        accounts = [c for c in b.get("contas") or [] if isinstance(c, dict)]
        v = str(a.get("conta") or "").strip()
        c = next((x for x in accounts if x.get("id") == v), None) or next((x for x in accounts if v and values._norm(x.get("pessoa")) == values._norm(v)), None) \
            or (accounts[0] if len(accounts) == 1 and not v else None)
        if not c:
            raise definitions.ToolError(f"Diga a conta de {b.get('nome')}: " + "; ".join(f"{x.get('pessoa') or 'sem pessoa'} ({x.get('id')})" for x in accounts) + ".")
        if not of_account:
            raise definitions.ToolError("Diga o que muda na conta: pessoa, cartao_de_credito, fecha_dia, vence_dia, limite, adicionais ou o cartão global.")
        if a.get("pessoa") is not None:
            person = values._text(a.get("pessoa"), NAME)
            if any(x is not c and values._norm(x.get("pessoa")) == values._norm(person) for x in accounts):
                raise definitions.ToolError(f"{b.get('nome')} já tem a conta {'de ' + person if person else 'sem pessoa'}.")
            c["pessoa"] = person
            changed.append(f"a conta é de {person}" if person else "a conta fica sem pessoa")
        if a.get("cartao_de_credito") is not None:
            c["cartao"] = a["cartao_de_credito"] is True
            changed.append("com cartão de crédito" if c["cartao"] else "sem cartão de crédito")
        for k, field, label_text in (("fecha_dia", "fechamento", "fecha dia"), ("vence_dia", "vencimento", "vence dia")):
            if a.get(k) is not None:
                c[field] = min(31, max(1, int(calc.num(a.get(k), 1) or 1)))
                changed.append(f"{label_text} {c[field]}")
        if a.get("limite") is not None:
            c["limite"] = values._value(a.get("limite"), "limite")
            changed.append(f"limite {values._brl(c['limite'])}")
        if any(a.get(k) is not None for k in ("fecha_dia", "vence_dia", "limite")) and not c.get("cartao"):
            raise definitions.ToolError("Essa conta não tem cartão de crédito: mande cartao_de_credito true junto.")
        changed += _account_cards_of(c, a)
    if not changed:
        raise definitions.ToolError("Diga o que muda: nome, cor, obs ou, na conta, pessoa, cartao_de_credito, fecha_dia, vence_dia ou limite.")
    return f"{b.get('nome')}: " + ", ".join(changed) + "."


def _bank_code(v):
    """O banco da lista oficial pelo código ou pelo ISPB de um argumento; erro se não há."""
    b = brasilapi.by_code(v)
    if not b:
        raise definitions.ToolError(f"Código de banco desconhecido: {v}. Procure em gerencia_bancos_do_brasil.")
    return b


def _brazil_banks(d, a, today):
    """A lista oficial dos bancos, pelo nome, pelo código ou pelo ISPB."""
    findings = brasilapi.search_for(a.get("busca"))
    if not findings:
        return f"Nenhum banco na lista oficial com «{values._text(a.get('busca'), NAME)}»."
    return "\n".join(brasilapi.row(b, d.get("bancos")) for b in findings)


def _new_bank(d, a, today):
    name = values._text(a.get("banco"), NAME)
    if not name:
        raise definitions.ToolError("Falta o nome do banco.")
    person = values._text(a.get("pessoa"), NAME)
    card = a.get("cartao_de_credito") is True
    day = lambda v, p: min(31, max(1, int(calc.num(v, p) or p)))  # noqa: E731
    if card and (a.get("fecha_dia") is None or a.get("vence_dia") is None):
        raise definitions.ToolError("Com cartão de crédito, diga fecha_dia e vence_dia (os dias da fatura).")
    account = {"id": "k-" + shared_data.uid(), "pessoa": person, "cartao": card, "fechamento": day(a.get("fecha_dia"), 1), "vencimento": day(a.get("vence_dia"), 10)}
    if a.get("cartao_de_debito") is False:
        account["debito"] = False
    if card and a.get("limite") is not None:
        account["limite"] = values._value(a.get("limite"), "limite")
    banks = d.setdefault("bancos", [])
    b = next((x for x in banks if values._norm(x.get("nome")) == values._norm(name)), None)
    if b:
        if any(values._norm(c.get("pessoa")) == values._norm(person) for c in b.get("contas") or []):
            raise definitions.ToolError(f"{b.get('nome')} já tem a conta {'de ' + person if person else 'sem pessoa'}. Para mudar o cartão, use a tela (Mais › Bancos).")
        b.setdefault("contas", []).append(account)
        txt = f"Conta acrescentada em {b.get('nome')}"
    else:
        used = [str(x.get("cor") or "").upper() for x in banks]
        color = min(definitions.BANK_COLORS, key=lambda x: (used.count(x.upper()), definitions.BANK_COLORS.index(x)))
        new_item = {"id": "b-" + shared_data.uid(), "nome": name, "cor": color, "obs": "", "contas": [account]}
        official = _bank_code(a.get("codigo")) if a.get("codigo") else brasilapi.per_name(name)
        if official:  # O código oficial, para reconhecer o banco num extrato ou num PIX
            new_item.update(codigo=official["codigo"], ispb=official.get("ispb") or "")
        banks.append(new_item)
        txt = f"Banco cadastrado: {name}" + (f" (código {official['codigo']})" if official else "")
    return (txt + (f", de {person}" if person else "") + (f", com cartão de crédito (fecha dia {account['fechamento']}, vence dia {account['vencimento']})" if card else "")
            + f". id da conta: {account['id']}")
