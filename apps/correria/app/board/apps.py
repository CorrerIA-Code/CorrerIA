"""O que cada app da casa põe no quadro."""

import datetime
import re
from services import indicators
from integrations.house_assist import _br
from integrations.house_assist import _num
from board import catalog
from board import settings
from board import house
from board import lines
from shared.text import fold_keep_spaces


def _do_app(app, apps, filter_sel=None, empty="Tudo em dia", by_total=False):
    """O quadro pronto de um app: as linhas da ferramenta agora dele ({linhas: [{texto, detalhe?, tom?}], total}); nada para agora, «Tudo em
    dia»; o app fora, nenhuma linha. filtro: só as linhas de um tipo (FILTRO), e vazio, o que diz sem nenhuma. by_total: o «E mais»
    conta pelo total do app, menos o que ele diz que não é deste quadro."""
    v = (apps or {}).get(app)
    if not isinstance(v, dict):
        return []
    every_one = [l for l in v.get("linhas") or [] if isinstance(l, dict) and l.get("texto") and (not filter_sel or filter_sel(l))]
    # O tipo da linha (remédio, conta, série…) vira o ícone dela no cartão
    rows = [{"nome": l["texto"], "valor": l.get("detalhe") or "", **({"tom": l["tom"]} if l.get("tom") else {}),
               **({"cartao": {"ic": l["tipo"]}} if l.get("tipo") in catalog.IC_KIND else {})} for l in every_one][:catalog.MAX_SENSORS]
    total = (v.get("total") or 0) - (v.get("outros") or 0 if filter_sel else 0) if by_total or not filter_sel else len(every_one)
    missing = total - len(rows)
    if missing > 0 and len(rows) == catalog.MAX_SENSORS:
        rows[-1] = {"nome": f"E mais {missing + 1}", "valor": ""}
    elif missing > 0 and by_total and rows:  # um recall na frente tirou o lugar da última
        rows.append({"nome": f"E mais {missing}", "valor": ""})
    # «Nenhuma garantia vencendo» só com todas as linhas do app na mão (as atrasadas vêm na frente: sem nenhuma, não há)
    if filter_sel and missing <= 0 and lines._did_cut(v, late=filter_sel({"tom": "atrasado"})):
        where = f"veja no {v.get('nome') or 'módulo'}"
        if rows:  # um app de antes manda 8 de 13: com três manutenções entre elas, o quadro parecia completo
            rows = [*rows[:catalog.MAX_SENSORS - 1], {"nome": f"Pode haver mais: {where}", "valor": ""}]
        empty = f"São muitos itens: {where}"
    return rows or [lines._nothing(empty)]


def _since(s, now=None):
    """Há quanto tempo o estado mudou: «agora», «há 5 min», «há 2 h»."""
    try:
        t = datetime.datetime.fromisoformat(str(s.get("last_changed") or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    now = now or datetime.datetime.now(t.tzinfo)
    m = int((now - t).total_seconds() // 60)
    return "agora" if m < 1 else f"há {m} min" if m < 60 else f"há {m // 60} h"


def _presence(states, map_data):
    """Quem está em casa: cada pessoa (person.*), em casa, fora ou o lugar (a zona) onde está."""
    folks = sorted((s for s in states if str(s.get("entity_id") or "").startswith("person.")), key=lambda s: fold_keep_spaces(settings._name_of(s)))
    if not folks:
        return []
    where = lambda st: "em casa" if st == "home" else "fora" if st == "not_home" else "sem notícia" if st in ("unknown", "unavailable", "", None) else str(st)  # noqa: E731
    at = sum(1 for s in folks if s.get("state") == "home")
    return [{"nome": "Em casa", "valor": f"{at} de {len(folks)}", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": where(s.get("state")), **({"tom": "hoje"} if s.get("state") == "home" else {})} for s in folks[:catalog.MAX_SENSORS - 1]]


def _birthdays(text, today=None):
    """Aniversários: os eventos da agenda da CronologIA dos próximos 7 dias com «aniversário» (o cronologia_agenda, em JSON)."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    evs = [e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo")]
    if not evs:
        return [lines._nothing("Nenhum aniversário nesta semana")]
    return lines._with_more([{"nome": str(e["titulo"]), "valor": lines._short_day(e.get("data"), today), **({"tom": "hoje"} if lines._short_day(e.get("data"), today) == "hoje" else {}),
             "cartao": {"ic": "evento"}} for e in evs])


def _statements(text, today=None):
    """Faturas do cartão: as contas a pagar do GerencIA (o gerencia_contas_a_pagar, em JSON) que são fatura, sem as pagas."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("contas"), list):
        return []
    fs = [c for c in d["contas"] if isinstance(c, dict) and c.get("tipo") == "fatura" and c.get("situacao") != "paga"]
    if not fs:
        return [lines._nothing("Nenhuma fatura a pagar")]
    return lines._with_more([{"nome": str(c.get("descricao") or "Fatura"), "valor": f"{lines._brl(c.get('valor'))} · " + ("atrasada" if c.get("situacao") == "atrasada" else f"vence {lines._short_day(c.get('vencimento'), today)}"),
             **({"tom": "atrasado"} if c.get("situacao") == "atrasada" else {}), "cartao": {"ic": "fatura"}} for c in fs])


def _bills_today(text, today=None):
    """Contas de hoje e amanhã: as contas a pagar do GerencIA (o gerencia_contas_a_pagar, em JSON, a mesma leitura das
    Faturas do cartão) atrasadas ou que vencem até amanhã, sem as pagas: as atrasadas primeiro, depois pelo vencimento."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("contas"), list):
        return []
    if today is None:
        try:
            today = datetime.date.fromisoformat(str(d.get("hoje"))[:10])
        except ValueError:
            today = datetime.date.today()

    def due_d(c):
        try:
            return datetime.date.fromisoformat(str(c.get("vencimento"))[:10])
        except ValueError:
            return None
    cs = [c for c in d["contas"] if isinstance(c, dict) and c.get("situacao") != "paga"
          and (c.get("situacao") == "atrasada" or (due_d(c) is not None and due_d(c) <= today + datetime.timedelta(days=1)))]
    if not cs:
        return [lines._nothing("Nenhuma conta para hoje ou amanhã")]
    cs.sort(key=lambda c: (c.get("situacao") != "atrasada", due_d(c) or today))

    def row(c):
        late = c.get("situacao") == "atrasada" or (due_d(c) or today) < today
        when = "atrasada" if late else "vence hoje" if due_d(c) == today else "vence amanhã"
        hue = {"tom": "atrasado"} if late else {"tom": "hoje"} if due_d(c) == today else {}
        return {"nome": str(c.get("descricao") or "Conta"), "valor": f"{lines._brl(c.get('valor'))} · {when}", **hue,
                "cartao": {"ic": "fatura" if c.get("tipo") == "fatura" else "conta"}}
    return lines._with_more([row(c) for c in cs])


HOURS_RE = re.compile(r"^Horas de [^:]+: ([\d.,]+) h em (\d+) de (\d+) dias úteis(?:, ([\d.,]+) h por dia útil)?\.$")
FORECAST_RE = re.compile(r"^Previsão do mês: ([\d.,]+) h \([^)]*\), (R\$ [\d.,]+) no salário [^(]+?(?: \(entra em (\d{2}/\d{2})/\d{4}\))?\.$")


def _hours(text):
    """Horas do mês: o Salário por hora do GerencIA (o gerencia_horas, em texto): as horas lançadas no mês, os
     dias úteis, a média por dia útil, a previsão do mês e o que vai no salário. Com o Salário por hora desligado lá, sem página."""
    if not isinstance(text, str) or "está desligado" in text:
        return []
    out = []
    for row in text.splitlines():
        m = HOURS_RE.match(row.strip())
        if m:
            out += [{"nome": "Horas lançadas", "valor": f"{m.group(1)} h", "destaque": True},
                    {"nome": "Dias úteis", "valor": f"{m.group(2)} de {m.group(3)}"}]
            out += [{"nome": "Por dia útil", "valor": f"{m.group(4)} h"}] if m.group(4) else []
            continue
        m = FORECAST_RE.match(row.strip())
        if m:
            out += [{"nome": "Previsão do mês", "valor": f"{m.group(1)} h"},
                    {"nome": "No salário", "valor": m.group(2) + (f" · entra {m.group(3)}" if m.group(3) else "")}]
    return out


def _investments(text):
    """Investimentos: o patrimônio e o valor de hoje de cada investimento seu (o gerencia_investimentos, em JSON), do maior."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("investimentos"), list):
        return []
    pat = d.get("patrimonio") if isinstance(d.get("patrimonio"), dict) else {}
    mine_list = sorted((i for i in d["investimentos"] if isinstance(i, dict) and i.get("de_quem", "meu") == "meu" and _num(i.get("valor_hoje")) is not None),
                  key=lambda i: -_num(i["valor_hoje"]))
    rows = [{"nome": "Patrimônio", "valor": lines._brl(pat.get("patrimonio")), "destaque": True}] if _num(pat.get("patrimonio")) is not None else []
    rows += [{"nome": str(i.get("nome") or "Investimento"), "valor": lines._brl(i["valor_hoje"]), "n": round(_num(i["valor_hoje"]), 2)} for i in mine_list]
    return lines._with_more(rows) or [lines._nothing("Nenhum investimento")]


# O nome vai até os dois-pontos de antes da lista ou do preço (pode ter outros no meio: «Pilhas AA: em cartela: sem preço na última busca»);
# o preço, até os centavos (pode vir «, visto em 21/12» depois)
LIST_RE = re.compile(r"^- (?:(\d+) × )?(?:(.+): (?=em |sem lista\b|mais barato no |sem preço|fora do mais barato, )|([^:]+):)(.*)$")
CHEAP_RE = re.compile(r"mais barato no (.+?), (R\$ \d[\d.]*(?:,\d\d)?)")


def cheapest_of(line):
    """(o preço, a loja) de uma linha do economia_lista (o LIST_RE); None sem preço. O EconomIA escreve primeiro o preço de uma unidade, hoje e nas versões
    de antes: com mais de uma na lista, o preço diz «cada», e ninguém toma por um total. Um Parecido não é o produto da lista, e a loja diz isso."""
    found = CHEAP_RE.search(line.group(4))
    if not found:
        return None
    return found.group(2) + (" cada" if line.group(1) else ""), found.group(1).strip() + (" (parecido)" if "; é um parecido" in line.group(4) else "")


def _shopping_list(text):
    """Lista de compras: os itens da lista do EconomIA (o economia_lista, em texto: «- 2 × Arroz: …; mais barato no Loja, R$ 5,49»)."""
    if not isinstance(text, str) or not text.strip():
        return []
    if "está vazia" in text:
        return [lines._nothing("A lista está vazia")]
    out = []
    for row in text.splitlines():
        m = LIST_RE.match(row.strip())
        if not m:
            continue
        b = cheapest_of(m)
        out.append({"nome": (f"{m.group(1)} × " if m.group(1) else "") + (m.group(2) or m.group(3)).strip(), "valor": " · ".join(b or ()),  # O preço primeiro
                    "cartao": {"ic": "compras"}})
    return lines._with_more(out)


def _continue(text):
    """Continuar assistindo: as séries em andamento do OdisseIA (o odisseia_resumo, em texto: depois de «Séries em andamento:»,
    «- id | Nome (ano) · série · … · parou em T1E3 · faltam 5»)."""
    if not isinstance(text, str) or not text.strip():
        return []
    out, inside = [], False
    for row in text.splitlines():
        row = row.strip()
        if row == "Séries em andamento:":
            inside = True
            continue
        if inside and not row.startswith("- "):
            break
        if inside:
            parts = [p.strip() for p in row[2:].split(" · ")]
            name = re.sub(r"\s*\(\d{4}\)$", "", parts[0].split(" | ", 1)[-1])
            where = " · ".join(p for p in parts[1:] if p.startswith(("parou em", "faltam")))
            out.append({"nome": name, "valor": where, "cartao": {"ic": "serie"}})
    return out[:catalog.MAX_SENSORS] or [lines._nothing("Nenhuma série em andamento")]


def _goals(text):
    """Metas: as oportunidades dos benefícios do GerencIA (o gerencia_metas, em JSON), da mais perto de dar
     para a mais longe: o que ganha e quanto falta (as que já dão, em verde), com a barra do quanto já tem. As sem como saber
     (a conta saiu, sem faturas) ficam de fora."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("metas"), list):
        return []
    ms = sorted((m for m in d["metas"] if isinstance(m, dict) and m.get("ganha") and not m.get("sem_como_saber")),
                key=lambda m: (not m.get("ja"), -(_num(m.get("pct")) or 0)))
    if not ms:
        return [lines._nothing("Nenhuma meta")]

    def missing(m):
        if m.get("ja"):
            return "já dá"
        if m.get("tipo") == "milhas":
            return f"faltam {_br(_num(m.get('falta')) or 0, 0)} qualificáveis"
        if m.get("tipo") == "plano":
            return f"{lines._brl(m.get('falta'))} a mais por mês"
        return f"faltam {lines._brl(m.get('falta'))}" + (" por mês" if m.get("por") == "mês" else "")
    return lines._with_more([{"nome": str(m["ganha"]) + (f" · {m['programa']}" if m.get("programa") else ""), "valor": missing(m),
             **({"tom": "hoje"} if m.get("ja") else {}), **({"n": round(_num(m.get("pct")) or 0, 1)} if m.get("tipo") != "plano" else {})} for m in ms])


def _miles(text):
    """Milhas: os programas de milhas do gerencia_beneficios (a parte «Milhas (programa | de quem | saldo | nível | vencem |
    trocas que já dão)»): o saldo e o que vence."""
    if not isinstance(text, str):
        return []
    out, inside = [], False
    for row in text.splitlines():
        row = row.strip()
        if row.startswith("Milhas ("):
            inside = True
            continue
        if inside and (not row or "|" not in row):
            break
        if inside:
            p = [x.strip() for x in row.split("|")]
            if len(p) < 5:
                continue
            due = re.sub(r"(\d{4})-(\d{2})-(\d{2})", lambda m: f"{m.group(3)}/{m.group(2)}", p[4])
            out.append({"nome": p[0] + (f" · {p[1]}" if p[1] not in ("", "-") else ""), "valor": f"{p[2]} milhas" + (f" · vencem {due}" if due not in ("", "-") else "")})
    return lines._with_more(out)


def _on_sale(text):
    """À venda: os itens anunciados do inventario_vendas (em JSON), com o preço pedido."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("a_venda"), list):
        return []
    its = [i for i in d["a_venda"] if isinstance(i, dict) and i.get("nome")]
    if not its:
        return [lines._nothing("Nada à venda agora")]
    rows = [{"nome": "À venda", "valor": f"{d.get('total_a_venda') or len(its)}" + (f" · {lines._brl(d['soma_pedida'])}" if _num(d.get("soma_pedida")) else ""), "destaque": True}]
    rows += [{"nome": str(i["nome"]), "valor": lines._brl(i["preco_pedido"]) if _num(i.get("preco_pedido")) else "sem preço"} for i in its]
    return lines._with_more(rows)


def _want_to_see(text):
    """Quero ver: os filmes e as séries em Quero ver no OdisseIA (o odisseia_buscar, em texto: «- id | Nome (ano) · filme · …»)."""
    if not isinstance(text, str):
        return []
    out = []
    for row in text.splitlines():
        row = row.strip()
        if not row.startswith("- ") or " | " not in row:
            continue
        parts = [p.strip() for p in row[2:].split(" | ", 1)[1].split(" · ")]
        if len(parts) < 2 or parts[1] not in ("filme", "série"):
            continue
        m = re.match(r"^(.*?)\s*\((\d{4})\)$", parts[0])
        out.append({"nome": m.group(1) if m else parts[0], "valor": parts[1] + (f" · {m.group(2)}" if m else ""), "cartao": {"ic": "filme" if parts[1] == "filme" else "serie"}})
    return out[:catalog.MAX_SENSORS] or ([lines._nothing("Nada em Quero ver")] if text.strip() else [])


def _tomorrow(text, today=None):
    """Compromissos de amanhã: os eventos de amanhã da agenda da CronologIA (o cronologia_agenda, em JSON), pela hora."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    tomorrow = ((today or datetime.date.today()) + datetime.timedelta(days=1)).isoformat()
    evs = sorted((e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") == tomorrow),
                 key=lambda e: (not e.get("dia_todo"), str(e.get("inicio") or "")))
    if not evs:
        return [lines._nothing("Nada marcado para amanhã")]
    return lines._with_more([{"nome": str(e["titulo"]), "valor": "dia todo" if e.get("dia_todo") else str(e.get("inicio") or ""), "cartao": {"ic": "evento"}} for e in evs])


def _expenses_month(text):
    """Gastos do mês: as categorias do gerencia_gastos_mes (GerencIA, em JSON), do maior, com a barra; a que tem Limite por mês diz quanto
    dele já foi, em vermelho ao passar."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("categorias"), list):
        return []
    cats = [c for c in d["categorias"] if isinstance(c, dict) and c.get("nome") and _num(c.get("valor")) is not None]
    if not cats:
        return [lines._nothing("Nenhum gasto no mês")]
    rows = [{"nome": "Total", "valor": lines._brl(d.get("total")), "destaque": True}] if _num(d.get("total")) is not None else []

    def row(c):
        spent, limit = round(_num(c["valor"]), 2), _num(c.get("limite")) or 0
        text = f"{indicators._fmt(spent, 'R$')} de {indicators._fmt(limit, 'R$')}" if limit > 0 else lines._brl(spent)
        return {"nome": str(c["nome"]), "valor": text, "n": spent, **({"tom": "atrasado"} if 0 < limit < spent else {})}
    return lines._with_more(rows + [row(c) for c in cats])


def _subscriptions(text):
    """Assinaturas: o gerencia_assinaturas (GerencIA, em JSON): o total por mês e cada serviço, da mais cara."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("assinaturas"), list):
        return []
    its = [a for a in d["assinaturas"] if isinstance(a, dict) and a.get("nome") and _num(a.get("valor_mes")) is not None]
    if not its:
        return [lines._nothing("Nenhuma assinatura")]
    rows = [{"nome": "Por mês", "valor": lines._brl(d.get("total_mes")), "destaque": True}] if _num(d.get("total_mes")) is not None else []
    return lines._with_more(rows + [{"nome": str(a["nome"]) + (f" · {a['plano']}" if a.get("plano") else ""), "valor": lines._brl(a["valor_mes"]) + (f" · dia {a['dia']}" if a.get("dia") else ""),
                       "n": round(_num(a["valor_mes"]), 2)} for a in its])


def _promotions(text):
    """Promoções: o economia_promocoes (EconomIA, em JSON): os itens da lista em oferta agora, o preço e a loja."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("itens"), list):
        return []
    its = [i for i in d["itens"] if isinstance(i, dict) and i.get("produto") and _num(i.get("preco")) is not None]
    if not its:
        return [lines._nothing("Nenhuma promoção agora")]
    def was(i):  # O preço de antes e quanto caiu
        p, a = _num(i.get("preco")), _num(i.get("preco_normal"))
        return f"era {lines._brl(a)}" + (f" (−{round((1 - p / a) * 100)}%)" if a and a > p else "") if a else ""
    return lines._with_more([{"nome": str(i["produto"]), "valor": " · ".join(x for x in (lines._brl(i["preco"]), str(i.get("loja") or "").strip(), was(i)) if x),
             "cartao": {"ic": "compras"}} for i in its])


def _per_person(text):
    """Quem faz o quê: o resolvia_por_pessoa (ResolvIA, em JSON): as tarefas abertas de cada pessoa e as da casa."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("pessoas"), list):
        return []
    def row(name, p):
        at = int(_num(p.get("atrasadas")) or 0)
        n = int(_num(p.get("pendentes")) or 0)
        return {"nome": name, "valor": f"{n} pendente{'s' if n != 1 else ''}" + (f" · {at} atrasada{'s' if at != 1 else ''}" if at else ""), "n": n,
                **({"tom": "atrasado"} if at else {})}
    out = [row(str(p["nome"]), p) for p in d["pessoas"] if isinstance(p, dict) and p.get("nome")]
    if isinstance(d.get("da_casa"), dict) and _num(d["da_casa"].get("pendentes")):
        out.append(row("Da casa", d["da_casa"]))
    return lines._with_more(out) or [lines._nothing("Nenhuma tarefa aberta")]


def _reminders(text):
    """Lembretes de hoje: o memoria_lembretes_hoje (MemorIA, em JSON): o que abre hoje, pela hora; o que já passou, por último."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("hoje"), list):
        return []
    its = sorted((x for x in d["hoje"] if isinstance(x, dict) and x.get("bloco")), key=lambda x: (bool(x.get("passou")), str(x.get("hora") or "")))
    if not its:
        return [lines._nothing("Nada abre hoje")]
    return lines._with_more([{"nome": str(x["bloco"]) + (f" · {x['titulo']}" if x.get("titulo") else ""), "valor": str(x.get("hora") or "") + (" · passou" if x.get("passou") else ""),
             "cartao": {"ic": "bloco"}} for x in its])


def _week_menu(text):
    """Cardápio da semana: o memoria_cardapio (MemorIA, em JSON): a comida de cada um dos próximos 7 dias; com mais de um bloco com cardápio, as de todos
    no mesmo dia."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("blocos"), list):
        return []
    days = {}
    for block in d["blocos"]:
        for x in (block.get("dias") or [] if isinstance(block, dict) else []):
            if isinstance(x, dict) and x.get("dia"):
                name, foods = days.setdefault(str(x["dia"]), (str(x.get("nome") or "").split(",")[0], []))
                if x.get("escolha") and x["escolha"] not in foods:
                    foods.append(str(x["escolha"]))
    if not any(foods for _, foods in days.values()):
        return [lines._nothing("Nenhuma comida escolhida na semana")] if days else []
    return lines._with_more([{"nome": ", ".join(foods) or "Nada escolhido", "valor": name, **({"tom": "hoje"} if name == "Hoje" else {}), "cartao": {"ic": "bloco"}}
                             for _, (name, foods) in sorted(days.items())])


def _rounds(d):
    """Rondas para fazer: as atrasadas ([{ronda, nome, onde, dias, prazo}], as do aviso das rondas); a nunca feita primeiro."""
    if not isinstance(d, list):
        return []
    its = sorted((x for x in d if isinstance(x, dict) and x.get("nome")), key=lambda x: -(x["dias"] if isinstance(x.get("dias"), int) else 10 ** 6))
    if not its:
        return [lines._nothing("Nenhuma ronda atrasada")]

    def when(x):
        n = x.get("dias")
        return "nunca feita" if not isinstance(n, int) else f"há {n} dia{'s' if n != 1 else ''}"
    return lines._with_more([{"nome": str(x["nome"]) + (f" · {x['onde']}" if x.get("onde") else ""), "valor": when(x), "tom": "atrasado", "cartao": {"ic": "tarefa"}}
            for x in its])


def _home_health(d):
    """Saúde da casa: a nota (0 a 100) em destaque e os números ruins de agora (o indicadores.saude do CorrerIA)."""
    if not isinstance(d, dict):
        return []
    notice = lines._without_these(d.get("mudos"))  # quem não respondeu aparece junto da nota, que não conta com ele
    if not isinstance(d.get("nota"), int):
        return notice
    out = [{"nome": "Nota da casa", "valor": f"{d['nota']} de 100", "destaque": True}, *notice]
    out += [{"nome": f"{x.get('titulo')} · {x.get('nome')}", "valor": str(x.get("valor") or ""), "tom": "atrasado", "cartao": {"ic": "aviso"}}
            for x in d.get("linhas") or [] if isinstance(x, dict)][:catalog.MAX_SENSORS - len(out)]
    return out if len(out) > 1 else [*out, lines._nothing("Nada pede atenção agora")]


def _got_worse(t):
    """O que piorou no mês: cada número que piorou do penúltimo para o último mês fechado, antes → agora."""
    aps = lines._home_apps(t)
    if aps is None:
        return []
    g = indicators.got_worse(aps)
    out = [{"nome": f"{x['titulo']} · {x['nome']}", "valor": f"{x['antes']} → {x['agora']}", "tom": "atrasado", "cartao": {"ic": "aviso"}}
           for x in (g or {}).get("linhas") or []]
    return lines._with_more(lines._without_these(indicators.muted_list(t, "o_que_piorou")) + out) or [lines._nothing("Nada piorou no último mês")]


def _runs_out(t):
    """O que acaba em 14 dias: os consumíveis, a reposição, as garantias e o caixa negativo de todos os apps."""
    aps = lines._home_apps(t)
    if aps is None:
        return []
    g = indicators.runs_out(aps)
    out = [{"nome": f"{x['titulo']} · {x['nome']}", "valor": " · ".join(v for v in (x.get("valor"), x.get("detalhe")) if v)[:60],
            **({"tom": "atrasado"} if x.get("sinal") == "ruim" else {}), "cartao": {"ic": "repor"}} for x in (g or {}).get("linhas") or []]
    return lines._with_more(lines._without_these(indicators.muted_list(t, "acaba_14_dias")) + out) or [lines._nothing("Nada acaba nos próximos 14 dias")]


def _budget(t):
    """Orçamento × realizado (GerencIA): o gasto do mês de cada categoria contra a média dos 3 meses fechados (as barras)."""
    aps = lines._home_apps(t)
    if aps is None:
        return []
    g = indicators.budget(aps)
    if not g:
        return lines._without_these(indicators.muted_list(t, "orcamento_realizado")) or [lines._nothing("Sem os gastos dos meses no GerencIA")]
    return lines._with_more([{"nome": x["titulo"], "valor": f"{x['texto_realizado']} de {x['texto_orcamento']}", "n": x["realizado"],
             **({"tom": "atrasado"} if x.get("acima") else {})} for x in g["linhas"]])


def _items(t, app, ids, nothing_val):
    """As linhas dos números de um app (na ordem de ids); o ruim, em vermelho."""
    aps = lines._home_apps(t)
    if aps is None:
        return []
    a = next((x for x in aps if x.get("app") == app), None)
    if not a:
        return []
    by = {x["id"]: x for x in a.get("itens") or [] if isinstance(x, dict) and x.get("id")}
    out = [{"nome": by[i]["titulo"], "valor": indicators._fmt(by[i].get("valor"), by[i].get("unidade") or ""),
            **({"tom": "atrasado"} if by[i].get("sinal") == "ruim" else {})} for i in ids if i in by]
    return out if any(l.get("tom") for l in out) else [*out, lines._nothing(nothing_val)] if out else []


def _pending_issues(t):
    return _items(t, "resolvia", ("atrasados", "vencem_hoje", "paradas_30d", "pendentes"), "Nada atrasado")


def _mem_stops(t):
    return _items(t, "memoria", ("dias_sem_escrever", "blocos_parados_60d", "checklists_abertos_30d", "abrem_sem_escrita"), "As anotações estão em dia")


def _skipped(text):
    """Mais puladas e esquecidas: o cronologia_rotinas_esquecidas (JSON; sem nenhuma, a frase)."""
    if not isinstance(text, str) or not text.strip():
        return []
    d = house._json_of(text)
    if not isinstance(d, dict):
        return [lines._nothing("Nenhuma rotina esquecida")]
    out = [{"nome": str(x.get("nome") or ""), "valor": f"pulada {x.get('puladas')} de {x.get('vezes')}" if x.get("vezes") else str(x.get("taxa") or ""),
            "tom": "atrasado", "cartao": {"ic": "rotina"}} for x in d.get("mais_puladas") or [] if isinstance(x, dict)]
    out += [{"nome": str(x.get("nome") or ""), "valor": str(x.get("atraso") or x.get("ultima_vez") or "")[:40], "cartao": {"ic": "rotina"}}
            for x in d.get("esquecidas") or [] if isinstance(x, dict)]
    return lines._with_more(out) or [lines._nothing("Nenhuma rotina esquecida")]


def _game_news(text):
    """Novidades dos jogos: o odisseia_novidades (em texto): o jogo e a novidade, as novas primeiro."""
    if not isinstance(text, str) or not text.strip():
        return []
    game, new_list, stale_items = "", [], []
    for row in text.splitlines():
        if row.startswith("- "):
            game = row[2:].split(" (")[0].strip()
        elif row.startswith("  · ") and game:
            s = row[4:]
            new_one = s.startswith("[nova] ")
            hdr, _, rest = s.removeprefix("[nova] ").partition(": ")
            title = rest.split(" (fonte:")[0].split(". ")[0].strip()
            (new_list if new_one else stale_items).append({"nome": f"{game} · {title}"[:80], "valor": ("Nova · " if new_one else "") + hdr.strip()[:40],
                                               "cartao": {"ic": "jogo"}})
    return lines._with_more(new_list + stale_items) or [lines._nothing("Nada novo dos jogos")]


MONTH_TOTAL_RE = re.compile(rf"^Gastos de (.+?): ({lines.BRL}); de (.+?): ({lines.BRL})(?:, ([+−])(\d+)%)?\.")
ROSE_RE = re.compile(rf"^- (.+?): ({lines.BRL}) \(antes ({lines.BRL}); \+({lines.BRL})(?:, \+(\d+)%)?\)$")


def _rose_items(text):
    """Gastos que subiram: o gerencia_comparar_meses (GerencIA, em texto; sem argumentos, este mês contra o anterior,
     os dois até o dia de hoje): o total do mês e as categorias que mais subiram, em vermelho, com quanto a mais."""
    if not isinstance(text, str) or not text.strip():
        return []
    ls = text.splitlines()
    m = MONTH_TOTAL_RE.match(ls[0])
    if not m:
        return []
    if "Nenhum gasto nos dois" in ls[0]:
        return [lines._nothing("Nenhum gasto nos dois meses")]
    out = [{"nome": "Este mês" + (" até hoje" if "(até o dia" in m[1] else ""), "valor": m[2] + (f" · {m[5]}{m[6]}%" if m[5] else ""),
            "destaque": True}]
    for s in (ROSE_RE.match(x) for x in ls[1:]):
        if s and len(out) < catalog.MAX_SENSORS:
            out.append({"nome": s[1], "valor": f"+{s[4]}" + (f" · +{s[5]}%" if s[5] else "") + f" · antes {s[3]}", "tom": "atrasado",
                        "n": round(lines._brl_n(s[4]) or 0, 2)})
    return out if len(out) > 1 else [*out, lines._nothing("Nenhuma categoria subiu")]


PRICES_RE = re.compile(r"^(\d+) ite(?:m|ns) da lista com histórico de preços; (\d+) abaixo da média hoje")
PRICE_RE = re.compile(rf"^- (.+?): ({lines.BRL})(?: \((.+?)\))?, (?:na média|(\d+)% (abaixo|acima) da média) de \d+ dias? \(")


def _prices(text):
    """Preço subiu ou caiu: o economia_historico_precos sem produto (EconomIA, em texto): os itens da lista com o preço
     de hoje contra a média dos dias guardados. Os que mais caíram (verde) e os que mais subiram (vermelho), depois os na média."""
    if not isinstance(text, str) or not text.strip():
        return []
    if text.startswith("Ainda não há"):
        return [{"nome": "Ainda juntando os preços", "valor": "o EconomIA guarda o menor preço a cada busca"}]
    fell, rose, is_equal = [], [], []
    for m in (PRICE_RE.match(x) for x in text.splitlines()):
        if not m:
            continue
        store = f" · {m[3]}" if m[3] else ""
        if m[5]:
            (fell if m[5] == "abaixo" else rose).append({"nome": m[1], "valor": f"{m[2]} · {m[4]}% {m[5]} da média{store}",
                                                          "tom": "hoje" if m[5] == "abaixo" else "atrasado", "cartao": {"ic": "compras"}})
        else:
            is_equal.append({"nome": m[1], "valor": f"{m[2]} · na média{store}", "cartao": {"ic": "compras"}})
    if not fell + rose + is_equal:
        return []
    c = PRICES_RE.match(text)
    total, below = (int(c[1]), int(c[2])) if c else (len(fell + rose + is_equal), len(fell))
    body = fell[:4] + rose[::-1][:4]  # a ferramenta vem do que mais caiu ao que mais subiu
    body = (body + is_equal)[:catalog.MAX_SENSORS - 1]
    return [{"nome": "Abaixo da média hoje", "valor": f"{below} de {total}", "destaque": True}, *body]


RESTOCK_RE = re.compile(r"^- (.+?)(?: \((?:remédio do CronologIA|consumível do InventarIA)\))?: [^;]+; "
                      r"(?:(na hora de repor)|volta em (\d{2}/\d{2}/\d{4}))")
STORE_RE = re.compile(rf"^- (.+?): (\d+) ite(?:m|ns), ({lines.BRL})")


def _week_purchases(restock, itinerary, today=None):
    """Compras da semana: a Reposição do EconomIA (o economia_reposicao, em texto), o que está na hora de repor (vermelho) e o
    que volta nos próximos 7 dias; e, em cima, o Roteiro (o economia_roteiro): a loja onde a lista sai mais barata e quanto
    economiza contra a mais cara com os mesmos itens."""
    if not any(isinstance(t, str) and t.strip() for t in (restock, itinerary)):
        return []
    today = today or datetime.date.today()
    out = []
    stores = [m for m in (STORE_RE.match(x) for x in str(itinerary or "").splitlines()) if m]
    if stores:
        best = stores[0]  # o Roteiro vem da que tem mais itens e, entre elas, a de menor total
        most_expensive = max((m for m in stores if m[2] == best[2]), key=lambda m: lines._brl_n(m[3]) or 0)
        echo = (lines._brl_n(most_expensive[3]) or 0) - (lines._brl_n(best[3]) or 0)
        out.append({"nome": f"Mais barato: {best[1]}", "valor": best[3] + (f" · economiza {lines._brl(echo)}" if echo >= 0.01 else ""),
                    "destaque": True})
    now, week = [], []
    for m in (RESTOCK_RE.match(x) for x in str(restock or "").splitlines()):
        if not m:
            continue
        if m[2]:
            now.append({"nome": m[1], "valor": "na hora de repor", "tom": "atrasado", "cartao": {"ic": "repor"}})
            continue
        try:
            d = datetime.datetime.strptime(m[3], "%d/%m/%Y").date()
        except ValueError:
            continue
        if (d - today).days <= 7:
            week.append({"nome": m[1], "valor": f"volta {lines._short_day(d.isoformat(), today)}", "cartao": {"ic": "repor"}})
    out += (now + week) or ([lines._nothing("Nada para repor nesta semana")] if str(restock or "").strip() else [])
    return lines._with_more(out) if out else [lines._nothing("Nada para comprar nesta semana")]


HOLIDAY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}) \([^)]*\): (.+)$")
SLACK = {0: "fim de semana de 3 dias", 4: "fim de semana de 3 dias", 1: "ponte na segunda", 3: "ponte na sexta", 2: "no meio da semana",
         5: "cai no sábado", 6: "cai no domingo"}


def _holidays(text, today=None):
    """Feriados e pontes: o cronologia_feriados (CronologIA, em texto: «AAAA-MM-DD (dia): nome»): os próximos e o que
     dão de folga. Na segunda ou na sexta, o fim de semana de 3 dias, e na terça ou na quinta, a ponte, em verde; no meio da
     semana e no fim de semana, sem cor."""
    if not isinstance(text, str) or not text.strip():
        return []
    today = today or datetime.date.today()
    out = []
    for m in (HOLIDAY_RE.match(x.strip()) for x in text.splitlines()):
        try:
            d = datetime.date.fromisoformat(m[1]) if m else None
        except ValueError:
            d = None
        if d is None or d < today:
            continue
        k, wd = (d - today).days, d.weekday()
        when = "hoje" if k == 0 else "amanhã" if k == 1 else f"{catalog.SHORT_DAYS[wd].lower()} {d:%d/%m}"
        out.append({"nome": m[2], "valor": f"{when} · {SLACK[wd]}", **({"tom": "hoje"} if wd in (0, 1, 3, 4) else {}), "cartao": {"ic": "evento"}})
    return out[:catalog.MAX_SENSORS] or [lines._nothing("Nenhum feriado nacional à vista")]


HOME_Q = {"piorou": _got_worse, "acaba": _runs_out, "orcamento": _budget, "pendencias": _pending_issues, "paradas_mem": _mem_stops}


def _benefits(text):
    """Benefícios: a parte «Benefícios (nome | de onde | o que é | situação):» do gerencia_beneficios (em texto): o que sobra de cada um e até quando
    (25/12/2027; o GerencIA manda 2027-12-25); o vencido em vermelho."""
    if not isinstance(text, str) or not text.strip():
        return []
    out, inside = [], False
    for row in text.splitlines():
        t = row.strip()
        if t.startswith("Benefícios ("):
            inside = True
            continue
        if not t or t.endswith("):"):
            inside = False
            continue
        p = [x.strip() for x in t.split(" | ")]
        if inside and len(p) >= 4 and p[0]:
            due_d = "(vencido)" in p[3]
            leftover = re.sub(r"\b(\d{4})-(\d\d)-(\d\d)\b", r"\3/\2/\1", p[3].replace(" (vencido)", ""))
            out.append({"nome": p[0], "valor": leftover, **({"tom": "atrasado"} if due_d else {}), "cartao": {"ic": "beneficio"}})
    return lines._with_more(out) or [lines._nothing("Nenhum benefício")]


def _off_default(text):
    """Gastos fora do padrão: o gerencia_fora_do_padrao (em texto): o mais caro que o costume (com o quanto a mais), o que parece
    repetido e a compra grande."""
    if not isinstance(text, str) or not text.strip():
        return []
    out = []
    for row in text.splitlines():
        m = re.match(r"^- (.+): (R\$ .+|\d+ vezes de .+)$", row.strip())
        if not m:
            continue
        pct = re.search(r"\+(\d+)%\)", m.group(2))
        out.append({"nome": m.group(1), "valor": m.group(2).split(" (")[0] + (f" · +{pct.group(1)}%" if pct else ""), "cartao": {"ic": "aviso"}})
    return lines._with_more(out) or [lines._nothing("Nada fora do padrão")]


def _coupons(text):
    """Cupons: o economia_cupons (em texto: «- Loja: benefício (código X) (condição) até dd/mm/aaaa»): a loja, o desconto, o
    código e a validade."""
    if not isinstance(text, str) or not text.strip():
        return []
    out = []
    for row in text.splitlines():
        m = re.match(r"^- ([^:]+): (.+)$", row.strip())
        if not m:
            continue
        store, rest = m.groups()
        code_id, until = re.search(r"\(código ([^)]+)\)", rest), re.search(r" até (\d{2}/\d{2})(?:/\d{4})?", rest)
        ben = re.split(r" \(| até \d{2}/|, guardado pela pessoa", rest)[0].strip()
        out.append({"nome": f"{store.strip()} · {ben}", "valor": " · ".join(x for x in (code_id.group(1) if code_id else "", f"até {until.group(1)}" if until else "") if x),
                    "cartao": {"ic": "beneficio"}})
    return lines._with_more(out) or [lines._nothing("Nenhum cupom válido")]


def _begin(text):
    """Por onde começar: o resolvia_comece_por_aqui (em texto: «- Tarefa (Lista; id …): motivo»): o que a IA do ResolvIA já
    escolheu, com a lista de cada uma (sem pedir de novo: não gasta a IA)."""
    if not isinstance(text, str) or not text.strip():
        return []
    out = []
    for row in text.splitlines():
        m = re.match(r"^- (.+?) \(([^;()]+); id [^)]*\)(?:: .*)?$", row.strip())
        if m:
            out.append({"nome": m.group(1), "valor": m.group(2), "cartao": {"ic": "tarefa"}})
    t = text.strip()
    empty = "Tudo feito" if "já foram feitas" in t else "Nenhuma tarefa pendente" if t.startswith("Nenhuma tarefa") else "Nada escolhido ainda"
    return lines._with_more(out) or [lines._nothing(empty)]


NONE_THIS_WEEK = ("Remédio", "Rotina da casa")  # os modelos da CronologIA que já estão na Agenda de hoje, todo dia


def _week(text, today=None):
    """Próximos 7 dias: os eventos da agenda da CronologIA (o cronologia_agenda sem período: de hoje a 7 dias, em JSON) a partir
    de amanhã, sem os remédios e as rotinas, pelo dia e pela hora."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    today = today or datetime.date.today()
    evs = sorted((e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") > today.isoformat()
                  and e.get("modelo") not in NONE_THIS_WEEK),
                 key=lambda e: (str(e.get("data")), not e.get("dia_todo"), str(e.get("inicio") or "")))
    if not evs:
        return [lines._nothing("Nada marcado nos próximos dias")]
    return lines._with_more([{"nome": str(e["titulo"]), "valor": lines._short_day(e["data"], today) + ("" if e.get("dia_todo") or not e.get("inicio") else f" · {e['inicio']}"),
                       "cartao": {"ic": "evento"}} for e in evs])


def _i_want(kind, empty):
    """Quero jogar e Quero ler: o odisseia_buscar com o tipo (em texto: «- id | Nome (ano) · jogo · quero jogar» ou, no livro,
    «… · livro · quero ler · Autor»): o nome e o ano (no livro, o autor)."""
    def read(text):
        if not isinstance(text, str):
            return []
        out = []
        for row in text.splitlines():
            row = row.strip()
            if not row.startswith("- ") or " | " not in row:
                continue
            parts = [p.strip() for p in row[2:].split(" | ", 1)[1].split(" · ")]
            if len(parts) < 2 or parts[1] != kind:
                continue
            m = re.match(r"^(.*?)\s*\((\d{4})\)$", parts[0])
            extra = parts[3] if kind == "livro" and len(parts) > 3 else (m.group(2) if m else "")
            out.append({"nome": m.group(1) if m else parts[0], "valor": extra, "cartao": {"ic": kind}})
        return out[:catalog.MAX_SENSORS] or ([lines._nothing(empty)] if text.strip() else [])
    return read


# ---------- Atenção agora (atrasados de todos os apps) e Amados e odiados (InventarIA) ----------
def _attention(apps):
    """Só o que está atrasado agora em CronologIA, GerencIA, ResolvIA e InventarIA (tom == 'atrasado'). O que está ligado e não respondeu
    (correria:mudos) fica dito: sem ele, «Tudo em dia agora» e o total enganavam."""
    if not isinstance(apps, dict):
        return []
    sources = (("cronologia", "CronologIA"), ("gerencia", "GerencIA"), ("resolvia", "ResolvIA"), ("inventario", "InventarIA"))
    muted_list = [name for k, name in sources if k in (apps.get("correria:mudos") or {})]
    if not muted_list and not any(isinstance(apps.get(k), dict) for k, _ in sources):
        return []
    findings, more = [], False
    for key, app_name in sources:
        v = apps.get(key)
        if not isinstance(v, dict):
            continue
        more = more or lines._did_cut(v, late=True)
        for l in v.get("linhas") or []:
            if not isinstance(l, dict) or not l.get("texto") or l.get("tom") != "atrasado":
                continue
            det = str(l.get("detalhe") or "").strip()
            value_txt = f"{det} · {app_name}" if det else app_name
            findings.append({
                "nome": str(l["texto"]),
                "valor": value_txt,
                "tom": "atrasado",
                **({"cartao": {"ic": l["tipo"]}} if l.get("tipo") in catalog.IC_KIND else {}),
            })
    notice = [lines._nothing(lines.did_not_answer(muted_list))] if muted_list else []
    if not findings:
        return notice or [lines._nothing("Tudo em dia agora")]
    total = len(findings)
    late = sum(1 for l in findings if (l.get("cartao") or {}).get("ic") != "aviso")  # O aviso (o perigo do tempo) pede atenção, mas não está atrasado
    counts = [f"{n} {word}{'s' if n != 1 else ''}" for n, word in ((late, "atrasado"), (total - late, "aviso")) if n]
    rows = [{"nome": "Pedem atenção agora", "valor": ("pelo menos " if more else "") + " · ".join(counts),
               "destaque": True, "tom": "atrasado"}, *notice]
    slots = catalog.MAX_SENSORS - len(rows)
    rows += findings[:slots]
    if total > slots:
        rows[-1] = {"nome": f"E mais {total - slots + 1}", "valor": "", "tom": "atrasado"}
    return rows


def _loved(text):
    """Amados e odiados do InventarIA (inventario_amados_e_odiados em JSON): verdes os amados, vermelhos os odiados."""
    d = house._json_of(text)
    if d is None:
        return []
    loved, disliked = [], []
    for it in d.get("amados") or []:
        if isinstance(it, dict) and it.get("nome") and not it.get("arquivado"):
            loved.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("marcas_e_produtos_amados") or []:
        if isinstance(it, dict) and it.get("nome"):
            loved.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("odiados") or []:
        if isinstance(it, dict) and it.get("nome") and not it.get("arquivado"):
            disliked.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("marcas_e_produtos_odiados") or []:
        if isinstance(it, dict) and it.get("nome"):
            disliked.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    if not loved and not disliked:
        return [lines._nothing("Nenhum item amado ou odiado ainda")]
    summary = []
    if loved:
        summary.append(f"{len(loved)} amado" + ("s" if len(loved) != 1 else ""))
    if disliked:
        summary.append(f"{len(disliked)} odiado" + ("s" if len(disliked) != 1 else ""))
    rows = [{"nome": "Gostos da casa", "valor": " · ".join(summary), "destaque": True}]
    slots = catalog.MAX_SENSORS - 1
    n_am = min(len(loved), max(slots - len(disliked), slots // 2 + 1))
    n_od = min(len(disliked), slots - n_am)
    for name, by in loved[:n_am]:
        rows.append({"nome": name, "valor": f"Amado · {by}" if by else "Amado", "tom": "hoje", "cartao": {"ic": "consumivel"}})
    for name, by in disliked[:n_od]:
        rows.append({"nome": name, "valor": f"Odiado · {by}" if by else "Odiado", "tom": "atrasado", "cartao": {"ic": "aviso"}})
    return rows


def _to_do(v):
    """InventarIA: por fazer: quantas notas faltam lançar e quantas novidades ninguém leu (o por_fazer do clear_now, no now.py), cada
    número com os dois primeiros nomes. Um recall no meio das novidades deixa o número em vermelho. Os dois em zero, uma linha só; o app
    fora, nenhuma."""
    if not isinstance(v, dict):
        return []
    out = []
    for k, name, icon_name in (("notas", "Notas por lançar", "nota"), ("novidades", "Novidades", "novidade")):  # os dois nomes cabem numa linha no quadrinho do celular
        x = (v.get("por_fazer") or {}).get(k)
        if not x:
            continue
        names, n = x.get("nomes") or [], x["n"]
        # um nome só, ou dois; com mais, os que couberam e quantos faltam
        who = "" if not names else " e ".join(names) if n <= len(names) else f"{', '.join(names)} e mais\u00a0{n - len(names)}"
        out.append({"nome": name, "valor": f"{n} · {who}" if who else str(n), **({"tom": "atrasado"} if x.get("recall") else {}),
                    "cartao": {"ic": "recall" if x.get("recall") else icon_name, "grande": str(n), **({"pequeno": who} if who else {})}})
    return out or [dict(lines._nothing("Notas e novidades"), valor="Em dia")]
