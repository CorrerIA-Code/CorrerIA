"""O Relatório de oportunidades e benefícios, em HTML e em PDF."""
from shared import pdf_parts
import html
import json
import math
from shared import pdf
from datetime import date, datetime

from services import calc
from services import investment_tax
from services import rate_opportunities
from reports import common, wealth
from services import investment_offers, promotions, savings_tips

# O relatório de benefícios e oportunidades, na página e no PDF: os benefícios com o que resta, as milhas e o Para ganhar mais; as taxas do
# Tesouro e dos bancos, as assinaturas em promoção e as dicas de economia.
SHOW_OB = {"tudo": "Tudo", "beneficios": "Benefícios", "oportunidades": "Oportunidades"}
SUB_OB = {"tudo": "", "beneficios": "Só os benefícios · ", "oportunidades": "Só as oportunidades · "}
GROUP_NAME_OB = {"pos": "Pós-fixado", "pre": "Prefixado", "ipca": "IPCA+"}
IC_GROUP_OB = {"pos": "percent", "pre": "calendar", "ipca": "trend"}
MAX_OFFERS_OB = 12  # de cada família, as melhores
MSG_NO_GOAL_OB = {"origem": "Diga de onde vem", "cartao": "A conta não tem esse cartão", "faturas": "Sem gastos nos últimos 3 meses"}


def report_name_ob(show, d=None):
    """oportunidades-AAAA-MM-DD.pdf (tudo) ou com -beneficios / -oportunidades; outra coisa no pedido vale como tudo. Sem as Oportunidades, beneficios-AAAA-MM-DD.pdf."""
    if not investment_offers.oport_on(d):
        return f"beneficios-{date.today().isoformat()}.pdf"
    return f"oportunidades-{date.today().isoformat()}" + (f"-{show}" if show in ("beneficios", "oportunidades") else "") + ".pdf"


def opportunity_inputs(d):
    """O que o relatório lê fora do gerencia.json, como a tela: as oportunidades de investimento de agora, avaliadas, o
    dia das taxas do Tesouro, as assinaturas em promoção e as dicas de economia (essas duas, só com a IA ligada)."""
    c = investment_offers.oport_read()
    return {"avaliadas": rate_opportunities.rate(investment_offers.oport_all(d, c), d) if investment_offers.oport_on(d) else [], "tesouro_dia": str((c.get("tesouro") or {}).get("dia") or ""),
            "promos": (promotions.promos_state(d, fire=False).get("promocoes") or []) if promotions.promos_on(d) else [],
            "dicas": savings_tips.valid_tips(d)}


def _br_date(s):
    x = calc.parse_data(s)
    return x.strftime("%d/%m/%Y") if x else ""


def _qty_ben(b, v):
    """10 · R$ 50 · US$ 12,50: o que um benefício tem (o qty_ben da tela)."""
    if b.get("tipo") == "saldo":
        t = calc.fmt_num(v, 2)
        return f"{'US$' if b.get('moeda') == 'USD' else 'R$'} {t[:-3] if t.endswith(',00') else t}"
    return calc.fmt_num(v, 0)


def _miles_name(b):
    return str(b.get("nome") or "Milhas") + (f" · {b['pessoa']}" if b.get("pessoa") else "")


def _cond_goal(m, p, thousand):
    """Como se ganha (o cond_goal da tela)."""
    if m.get("tipo") == "investido":
        cart = calc.card_names(m.get("cartoes")) if m.get("cartoes") else ""
        return f"com {calc.fmt_brl(p['pede'], 0)} investidos" + (f" · {cart}" if cart else "")
    if m.get("tipo") == "gasto":
        return f"gastando {calc.fmt_brl(p['pede'], 0)} por mês {calc.on_cards(m.get('cartoes'))}".strip()
    if m.get("tipo") == "milhas":
        pr = calc.miles_of(thousand, None)["proximo"] if thousand else None
        return f"com {calc.fmt_num(p['pede'], 0)} {pr['unidade'] if pr else 'milhas'} qualificáveis"
    return f"{(str(m.get('plano') or '') + ' ').lstrip()}por {calc.fmt_brl(p['pede'])} por mês"


def ob_report_data(d, show="tudo", now=None, inputs_data=None):
    """O que vai no relatório. mostrar: tudo, beneficios ou oportunidades. insumos: o que opportunity_inputs lê. Cada seção tem quatro colunas: o
    nome (com uma linha embaixo), duas no meio e o valor à direita; pct desenha a barra (o que já foi usado, o que já tem)."""
    offers = investment_offers.oport_on(d)  # sem elas, a aba é a Benefícios e mostra tudo o que ficou
    show = show if show in SHOW_OB and offers else "tudo"
    now = now or datetime.now()
    today = now.date()
    ins = inputs_data if inputs_data is not None else opportunity_inputs(d)
    ben, opo = show in ("tudo", "beneficios"), show in ("tudo", "oportunidades")
    sections, summary, notes_list, account = [], [], [], []  # notas: (os cartões dela, a frase)
    bs = [b for b in d.get("beneficios") or [] if isinstance(b, dict)]
    thousand = [b for b in bs if b.get("tipo") == "milhas"]
    if ben:
        def ended(b):
            return calc.benefit_cycle(b, today)["vencido"] or (bool(b.get("origem")) and not calc.source_of_benefit(b, d, today)["ativa"])
        counting = [b for b in bs if b.get("tipo") != "milhas" and not ended(b)]
        outside = sum(1 for b in bs if b.get("tipo") != "milhas" and ended(b))
        rows, balance = [], 0.0
        for b in counting:
            c, o = calc.benefit_cycle(b, today), calc.source_of_benefit(b, d, today)
            total = calc.num(b.get("total"))
            account_b = c["restante"] is not None
            when = (f"renova em {_br_date(c['fim'])}" if c.get("fim")
                      else f"vale até {_br_date(c['ate'])}" if c.get("ate") else "")
            per = " ".join(x for x in (_qty_ben(b, total), calc.by_time(calc.renewal_txt(b))) if x) if account_b else "Vantagem"
            if b.get("tipo") == "saldo" and b.get("moeda", "BRL") != "USD":
                balance += c["restante"] or 0
            rows.append({"nome": str(b.get("nome") or ""), "sub": " ".join(str(b.get("descricao") or "").split())[:160],
                           "c1": o["nome"] or "Sem origem", "c2": " · ".join(x for x in (per, when) if x),
                           "valor": ("restam " + _qty_ben(b, c["restante"]) if c["restante"] > 0 else "acabou") if account_b else "Vantagem",
                           "valor_sub": f"de {_qty_ben(b, total)}" if account_b else "",
                           "pct": min(100.0, c["usado"] / total * 100) if account_b and total > 0 else None, "_o": o["nome"] or "~"})
        rows.sort(key=lambda l: (calc._strip_accent(l.pop("_o")), calc._strip_accent(l["nome"])))
        if rows:
            sections.append({"id": "beneficios", "titulo": "Benefícios", "ic": "gift", "total": str(len(rows)),
                           "colunas": ["Benefício", "De onde", "Período", "O que resta"], "linhas": rows})
        if counting:
            summary.append(("Benefícios", str(len(counting))))
            account.append(f"{len(counting)} {'benefício' if len(counting) == 1 else 'benefícios'}")
        if balance > 0:
            summary.append(("Saldo para usar", calc.fmt_brl(balance)))
        if outside:
            notes_list.append((("o_resumo", "beneficios"), f"{outside} {'benefício encerrado ficou' if outside == 1 else 'benefícios encerrados ficaram'} de fora: {'vencido' if outside == 1 else 'vencidos'}, de um fixo que acabou ou de uma conta que saiu."))
        if rows:
            notes_list.append((("beneficios",), "Benefícios: o que resta no período de agora; a barra mostra o que já foi usado."))
        if thousand:
            lm, grand_total = [], 0
            for b in thousand:
                m = calc.miles_of(b, today)
                grand_total += m["saldo"]
                pr = m["proximo"]
                lm.append({"nome": _miles_name(b), "sub": (f"{pr['nivel']}: já dá" if pr["ja"] else f"{pr['nivel']}: faltam {calc.fmt_num(pr['falta'], 0)} {pr['unidade']}") if pr else "",
                           "c1": str(b.get("nivel") or "") or "—",
                           "c2": f"{calc.fmt_num(m['vence']['qtd'], 0)} em {_br_date(m['vence']['data'])}" if m["vence"] else "—",
                           "valor": calc.fmt_num(m["saldo"], 0), "valor_sub": "milhas", "pct": pr["pct"] if pr else None})
            sections.append({"id": "milhas", "titulo": "Milhas", "ic": "plane", "total": f"{calc.fmt_num(grand_total, 0)} milhas",
                           "colunas": ["Programa", "Nível", "Vencem", "Saldo"], "linhas": lm})
            summary.append(("Milhas", calc.fmt_num(grand_total, 0)))
            account.append(f"{len(thousand)} {'programa' if len(thousand) == 1 else 'programas'} de milhas")
        goals = [m for m in d.get("metas") or [] if isinstance(m, dict)] + calc.goals_account(d) + calc.miles_goals(d, today)
        if goals:
            by_id = {b.get("id"): b for b in thousand}
            ps = [(m, calc.goal_progress(m, d, today)) for m in goals]
            ps.sort(key=lambda x: (2 if x[1]["ja"] else 1 if x[1]["sem"] else 0, -(x[1]["pct"] or 0), x[1]["falta"] or 0))
            lt = []
            for m, p in ps:
                mb = by_id.get(m.get("milhas")) if m.get("tipo") == "milhas" else None
                asks_miles = m.get("tipo") == "milhas"
                has = (f"tem {calc.fmt_num(p['tem'] or 0, 0)}" if asks_miles else f"média {calc.fmt_brl(p['tem'] or 0, 0)}" if m.get("tipo") == "gasto"
                       else "" if m.get("tipo") == "plano" else f"tem {calc.fmt_brl(p['tem'] or 0, 0)}")
                value = ("Sem como saber" if p["sem"] else "Já dá" if p["ja"]
                         else f"+{calc.fmt_brl(p['falta'])} por mês" if m.get("tipo") == "plano"
                         else f"faltam {calc.fmt_num(p['falta'], 0)}" if asks_miles else f"faltam {calc.fmt_brl(p['falta'], 0)}")
                lt.append({"nome": ("Nível " if m.get("nivel") or asks_miles else "") + str(m.get("ganha") or ""), "sub": _cond_goal(m, p, mb),
                           "c1": _miles_name(mb) if mb else calc.source_of_benefit(m, d, today)["nome"] or "Sem origem",
                           "c2": "", "valor": value, "valor_sub": MSG_NO_GOAL_OB.get(p["sem"], "") if p["sem"] else has,
                           "pct": p["pct"] if p["tem"] is not None and m.get("tipo") != "plano" and not p["sem"] else None, "ja": bool(p["ja"])})
            already = sum(1 for _, p in ps if p["ja"])
            sections.append({"id": "metas", "titulo": "Para ganhar mais", "ic": "trend", "total": f"{already} de {len(ps)} já dão" if already else str(len(ps)),
                           "colunas": ["O que ganha", "De onde", "", "Situação"], "linhas": lt})
            summary.append(("Metas que já dão", f"{already} de {len(ps)}"))
            account.append(f"{len(ps)} {'meta' if len(ps) == 1 else 'metas'}")
    if opo:
        ind, aj = d.get("indices") or {}, d.get("ajustes") or {}
        simulate = calc.num(aj.get("op_simular")) or 10000
        av = ins.get("avaliadas") or []
        they_pass = 0
        for g in ("pos", "pre", "ipca"):
            item_list = [x for x in av if x["eq"]["grupo"] == g][:MAX_OFFERS_OB]
            if not item_list:
                continue
            lo = []
            for x in item_list:
                eq, m = x["eq"], x.get("meus")
                where = ("Tesouro Direto" if x.get("origem") == "tesouro" else f"{x.get('banco') or ''} · vista em {x.get('fonte') or ''}".strip(" ·")
                        if x.get("origem") == "busca" else str(x.get("fonte") or ""))
                extra = (f"como CDB de {rate_opportunities.value_txt(g, eq['valor'])}" if investment_tax.is_special(x)
                         else rate_opportunities.value_txt("pos", eq["valor"]) if x.get("indexador") in ("selic_mais", "cdi_mais") else "")
                gain = calc.yields_in_a_year(g, eq["valor"], simulate, ind)
                diff = gain - calc.yields_in_a_year(g, m["melhor"]["valor"], simulate, ind) if m else 0
                passes = x.get("passa")
                they_pass += 1 if passes else 0
                lo.append({"nome": str(x.get("nome") or ""), "sub": " · ".join(t for t in (where, f"vence {_br_date(x['vencimento'])}" if x.get("vencimento") else "",
                                                                                     "liquidez diária" if x.get("origem") != "tesouro" and x.get("liquidez") == "diaria" else "",
                                                                                     str(x.get("condicao") or "")) if t),
                           "c1": rate_opportunities.rate_txt(x), "c2": extra, "valor": f"+{calc.fmt_brl(gain, 0)}",
                           "valor_sub": (f"{calc.fmt_brl(abs(diff), 0)} {'a mais' if diff > 0 else 'a menos'} que o seu melhor" if m and abs(diff) >= 1 else ""),
                           "tag": ("No alvo" if passes == "alvo" else "Melhor que os seus" if passes == "meus" else ""), "pct": None})
            n = sum(1 for x in av if x["eq"]["grupo"] == g)
            sections.append({"id": g, "titulo": GROUP_NAME_OB[g], "ic": IC_GROUP_OB[g], "total": f"{n} {'oferta' if n == 1 else 'ofertas'}",
                           "colunas": ["Oferta", "Taxa", "Equivale a", "Em 1 ano"], "linhas": lo})
        if av:
            summary.append(("Investimentos no alvo", str(they_pass)))
            account.append(f"{len(av)} {'oferta' if len(av) == 1 else 'ofertas'} de investimento")
            notes_list.append((("pos", "pre", "ipca"), f"Em 1 ano: quanto {calc.fmt_brl(simulate, 0)} rendem em um ano, já sem o imposto de renda, com as taxas de hoje "
                         f"(CDI {calc.fmt_pct(calc.num(ind.get('cdi')))}% a.a., IPCA {calc.fmt_pct(calc.num(ind.get('ipca')))}% em 12 meses)."
                         + (f" Tesouro Direto: taxas de {_br_date(ins['tesouro_dia'])}." if ins.get("tesouro_dia") else "")
                         + (f" De cada tipo, as {MAX_OFFERS_OB} melhores." if any(sum(1 for x in av if x['eq']['grupo'] == g) > MAX_OFFERS_OB for g in ("pos", "pre", "ipca")) else "")))
        promos = ins.get("promos") or []
        if promos:
            lp = []
            for x in promos:
                months = int(x.get("meses") or 0)
                lp.append({"nome": str(x.get("nome") or ""), "sub": " · ".join(t for t in (str(x.get("plano") or ""), f"em {x['onde']}" if x.get("onde") else "",
                                                                                     f"até {_br_date(x['ate'])}" if x.get("ate") else "") if t),
                           "c1": f"por {months} {'mês' if months == 1 else 'meses'}" if months else "—",
                           "c2": f"{calc.fmt_brl(x['normal'])} por mês" if x.get("normal") else "",
                           "valor": calc.fmt_brl(calc.num(x.get("preco"))), "valor_sub": "por mês", "pct": None})
            sections.append({"id": "promos", "titulo": "Assinaturas em promoção", "ic": "percent", "total": str(len(lp)),
                           "colunas": ["Assinatura", "Por quanto tempo", "Depois", "Preço"], "linhas": lp})
            summary.append(("Promoções", str(len(lp))))
            account.append(f"{len(lp)} {'promoção' if len(lp) == 1 else 'promoções'}")
        tips = ins.get("dicas") or []
        if tips:
            ld = [{"nome": str(x.get("nome") or ""), "sub": f"preço conferido em {_br_date(str(x['conferido'])[:10])}" if x.get("conferido") else "",
                   "c1": f"{calc.fmt_brl(calc.num(x.get('valor')))} por mês", "c2": f"{calc.fmt_brl(calc.num(x.get('preco_anual')))} por ano",
                   "valor": calc.fmt_brl(calc.num(x.get("real")), 0), "valor_sub": "por ano", "pct": None} for x in tips]
            grand_total = sum(calc.num(x.get("real")) for x in tips)
            sections.append({"id": "dicas", "titulo": "Dicas de economia", "ic": "wallet", "total": f"{calc.fmt_brl(grand_total, 0)} por ano",
                           "colunas": ["Assinatura", "Paga hoje", "Plano anual", "Sobra"], "linhas": ld})
            summary.append(("Sobra com as dicas", f"{calc.fmt_brl(grand_total, 0)} por ano"))
            notes_list.append((("dicas",), "Dicas de economia: pagar o plano anual; a sobra já desconta o que o dinheiro renderia guardado."))
    empty = {"tudo": "Nenhum benefício nem oportunidade. Cadastre em Mais › Benefícios.", "beneficios": "Nenhum benefício. Cadastre em Mais › Benefícios.",
             "oportunidades": "Nenhuma oportunidade. Cadastre em Mais › Benefícios."}[show if offers else "beneficios"]
    rel = wealth.rel_cards(d, "ob", {*(["o_resumo"] if summary else []), *(s["id"] for s in sections)})
    # A nota sai com o cartão dela; com tudo escondido, nenhuma
    notes_list = [n for src, n in notes_list if (not src or set(src) & set(rel["ordem"])) and (rel["ordem"] or not rel["cartoes"])]
    return {"mostrar": show, "ofertas": offers, "gerado": now.strftime("%d/%m/%Y às %H:%M"), "secoes": sections, "resumo": summary,
            "notas": notes_list, "contagem": " · ".join(account), **calc.colors(d["ajustes"]), "vazio": empty, **rel}


# o que só este relatório tem: a barra embaixo do nome, a etiqueta do que passa e, no celular, a 3ª coluna embaixo do nome
CSS_OB = """.obar{display:block;height:6px;max-width:240px;margin-top:7px;border-radius:3px;background:var(--rule-line-2);overflow:hidden}
.obar i{display:block;height:100%;border-radius:3px;background:var(--a)}
.otag{display:inline-block;margin-top:4px;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;color:var(--fg);background:color-mix(in srgb,var(--a) 24%,transparent)}
td.n small{white-space:normal}
tr.already td:first-child{opacity:.75}
@media (max-width:600px){.ob .c1,.ob .c2{display:none}}"""


def _part_ob(r, e):
    """Os números, as seções, as notas e a marca: o mesmo na página e na tela do app. No celular, as duas colunas do meio vão
    para a linha embaixo do nome (.bm): fica o nome e o valor."""
    by = {"o_resumo": "".join(common.board_summary(n, v) for n, v in r["resumo"])}
    for s in r["secoes"]:
        has3 = any(l["c2"] for l in s["linhas"])
        def middle(l):
            t = " · ".join(x for x in (l["c1"], l["c2"]) if x and x != "—")
            return f'<span class=bm>{" · " if l["sub"] and t else ""}{e(t)}</span>' if t else ""
        rows = "".join(
            '<tr{}><td>{}{}{}</td><td class=c1>{}</td>{}<td class=n>{}{}{}</td></tr>'.format(
                ' class=already' if l.get("ja") else "", e(l["nome"]),
                f'<small>{e(l["sub"])}{middle(l)}</small>' if l["sub"] or middle(l) else "",
                f'<span class=obar aria-hidden=true><i style="width:{max(0.0, min(100.0, l["pct"])):.1f}%"></i></span>' if l.get("pct") is not None else "",
                e(l["c1"]), f"<td class=c2>{e(l['c2'])}</td>" if has3 else "", e(l["valor"]),
                f'<small>{e(l["valor_sub"])}</small>' if l["valor_sub"] else "",
                f'<span class=otag>{e(l["tag"])}</span>' if l.get("tag") else "")
            for l in s["linhas"])
        hdr = f"<th>{e(s['colunas'][0])}</th><th class=c1>{e(s['colunas'][1])}</th>" + (f"<th class=c2>{e(s['colunas'][2])}</th>" if has3 else "")
        by[s["id"]] = (f"<section><h2><span><span class=hic>{common.svg_rel(s['ic'])}</span>{e(s['titulo'])}</span><b>{e(s['total'])}</b></h2>"
                        f"<table class=ob><thead><tr>{hdr}<th class=n>{e(s['colunas'][3])}</th></tr></thead><tbody>{rows}</tbody></table></section>")
    body = wealth.cards_html(r, by, grid=False)
    if not r["secoes"] and (r["ordem"] or not r["cartoes"]):
        body += f'\n<p class="empty-text">{e(r["vazio"])}</p>'
    notes_list = "".join(f"<p>{e(n)}</p>" for n in r["notas"])
    return body + (f'\n<div class="notes">{notes_list}</div>' if notes_list else "") + f"\n{common.BRAND}"


@common.value_together
def generate_ob_report(d, theme_name=None, show="tudo", part=False, inputs_data=None):
    """O Relatório de oportunidades e benefícios em HTML (como o generate_report): a página para ver, ou a parte que vai
    dentro da tela do app (parte), com as escolhas em data-escolhas."""
    theme_name = theme_name if theme_name in ("claro", "escuro") else d["ajustes"].get("tema") if d["ajustes"].get("tema") in ("claro", "escuro") else None
    r = ob_report_data(d, show, inputs_data=inputs_data)
    e = html.escape
    q_theme = f"&tema={theme_name}" if theme_name else ""
    header = (f'<header class="header">{common.SVG_ICON}<div><div class="app"><span class="wm">Gerenc<b>IA</b></span> · finanças</div>'
                 f'<h1>Relatório</h1><p>{SUB_OB[r["mostrar"]]}{e(r["contagem"]) + " · " if r["contagem"] else ""}{r["gerado"]}</p></div></header>')
    light = f"--at:{r['cor_letra']};" "--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22;--mut:#5b6573;--rule-line:#e3e7ec;--rule-line-2:#eef1f4;--border:#d6dbe2;--seg:#e9edf1"
    dark_tone = "--at:var(--a);--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);--fg:#e8edf3;--mut:#9aa6b4;--rule-line:#2a3340;--rule-line-2:#1f2732;--border:#334051;--seg:#0b0f14"
    body = header + "\n" + _part_ob(r, e)
    if part:
        choices = {"mostrar": r["mostrar"], "pdf": report_name_ob(r["mostrar"], d), "cartoes": r["cartoes"]}
        return (f'<style>:host{{display:block;--a:{r["cor"]};{dark_tone if theme_name == "escuro" else light};color:var(--fg);'
                f'font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}\n*{{box-sizing:border-box}}\n'
                f'{wealth.CSS_REPORT}\n{CSS_OB}</style><div class="report" data-escolhas="{e(json.dumps(choices, ensure_ascii=False))}">'
                f'{body}\n</div>').encode("utf-8")
    filter_sel = "".join(f'<a href="relatorio-oportunidades?mostrar={k}{q_theme}" onclick="location.replace(this.href);return false"'
                     f'{" class=on aria-current=page" if k == r["mostrar"] else ""}>{n}</a>' for k, n in SHOW_OB.items())
    theme_script = "" if theme_name else """<script>try{var h=parent!==window?parent.document.querySelector('home-assistant'):null,m=h&&h.hass&&h.hass.themes?h.hass.themes.darkMode:null;
if(typeof m==='boolean')document.documentElement.setAttribute('data-theme',m?'dark':'light')}catch(e){}</script>"""
    theme_attr = {"claro": ' data-theme="light"', "escuro": ' data-theme="dark"'}.get(theme_name, "")
    return f"""<!doctype html><html lang="pt-BR"{theme_attr}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Relatório · GerencIA</title>{theme_script}<script src="ha-theme.js"></script>
<style>
:root{{--a:{r['cor']};{light};color-scheme:light}}
:root[data-theme="dark"]{{{dark_tone};color-scheme:dark}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{{dark_tone};color-scheme:dark}}}}
@font-face{{font-family:Barlow;font-weight:400;src:url(fonts/barlow-400.woff2) format("woff2")}}
@font-face{{font-family:Barlow;font-weight:600;src:url(fonts/barlow-600.woff2) format("woff2")}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url(fonts/barlow-condensed-700.woff2) format("woff2")}}
*{{box-sizing:border-box}}
@media (hover:hover) and (pointer:fine){{*::-webkit-scrollbar{{width:10px;height:10px}}*::-webkit-scrollbar-track,*::-webkit-scrollbar-corner{{background:transparent}}*::-webkit-scrollbar-thumb{{background:color-mix(in srgb,currentColor 22%,transparent);border:3px solid transparent;border-radius:99px;background-clip:padding-box}}*::-webkit-scrollbar-button{{display:none}}@supports not selector(::-webkit-scrollbar){{*{{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,currentColor 25%,transparent) transparent}}}}}}
body{{font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:20px 16px 48px}}
main{{max-width:860px;margin:0 auto}}
.filter{{display:flex;gap:4px;padding:4px;border-radius:12px;background:var(--seg);border:1px solid var(--rule-line);margin:0 0 8px}}
.filter a{{flex:1;text-align:center;padding:8px 6px;border-radius:9px;color:var(--mut);text-decoration:none;font-weight:600;font-size:14px}}
.filter a.on{{background:var(--card);color:var(--fg);box-shadow:0 1px 2px rgba(0,0,0,.15)}}
.meter-bar{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:18px}}
.meter-bar a{{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font:inherit;font-size:14px;font-weight:600;padding:8px 10px;border-radius:12px;border:1px solid var(--border);background:var(--card);color:var(--fg);text-decoration:none}}
.meter-bar a.pri{{background:var(--a);border-color:transparent;color:#0b0f14}}
{wealth.CSS_REPORT}
{CSS_OB}
@media print{{:root,:root[data-theme],:root:not([data-theme="light"]){{{light};--bg:#fff;color-scheme:light}} .meter-bar,.filter{{display:none}} body{{padding:0}} section,.brand-mark{{break-inside:avoid-page}} .header,section,.overview div{{border-color:#d6dbe2}} .bolt{{box-shadow:none}}}}
</style></head><body><main>
{f'<nav class="filter" aria-label="Mostrar">{filter_sel}</nav>' if r["ofertas"] else ""}
<div class="meter-bar"><a href="./" onclick="if(history.length>1){{history.back();return false}}">{common.svg_rel("back")}<span>Voltar</span></a><a class="pri" href="relatorio-oportunidades.pdf?mostrar={r['mostrar']}" download="{report_name_ob(r['mostrar'], d)}" onclick="{common.DOWNLOAD}">{common.svg_rel("download")}<span>Baixar PDF</span></a></div>
{body}
</main></body></html>""".encode("utf-8")


def generate_ob_report_pdf(d, show="tudo", inputs_data=None):
    """O mesmo relatório em PDF (A4 deitada, sempre claro): o cabeçalho dos relatórios, os números, cada seção numa
    tabela de quatro colunas (com a barra do que já foi usado ou do que já tem) e, no pé de cada página, a marca."""
    r = ob_report_data(d, show, inputs_data=inputs_data)
    doc = pdf.Document("Relatório · GerencIA", horizontal=True)
    TXT, MUT, LIN, LIN2 = common.PDF_TXT, common.PDF_MUTED, common.PDF_LIN, common.PDF_LIN2
    COLOR, FONT = pdf.rgb_color(r["cor"]), pdf.rgb_color(r["cor_letra"])

    def hue(a):
        return tuple(1 - a * (1 - c) for c in COLOR)

    M, W, END = 36, doc.page_width - 72, doc.page_height - 62
    DIR = M + W
    COLS = [(M + 6, 262), (M + 278, 150), (M + 438, 196)]  # o nome, a 2ª e a 3ª coluna: (x, largura)
    y = [0]

    def top(continues=None):
        with doc.artifact():
            doc.text(M, 42, "Relatório · GerencIA", 9, False, MUT)
            if continues:
                doc.text(M, 68, continues + " (continuação)", 11, True, MUT)
        y[0] = 68
        if continues:
            y[0] += 18

    def head(s):
        doc.rectangle(M, y[0] - 12, W, 19, background=(0.955, 0.962, 0.972), radius=3)
        with doc.tag("TR", cell="TH"):
            for (x, _), t in zip(COLS, s["colunas"][:3]):
                doc.text(x, y[0], t, 8, True, MUT)
            doc.text(DIR - 6, y[0], s["colunas"][3], 8, True, MUT, "direita")
        y[0] += 21

    def fits(height, s=None):
        if y[0] + height > END:
            doc.add_new_page()
            top(s["titulo"] if s else None)
            if s:
                with doc.artifact():  # as colunas de novo são só para os olhos
                    head(s)

    y[0] = common._pdf_card(doc, M, W, COLOR, FONT, "Relatório", f"{SUB_OB[r['mostrar']]}{r['contagem'] + ' · ' if r['contagem'] else ''}{r['gerado']}")
    notes_list = [t for n in r["notas"] for t in pdf.break_text(n, W, 8)]
    notes_top = 12 + 11 * len(notes_list) if notes_list else 0
    last = r["ordem"][-1] if r["ordem"] else ""

    def numbers():
        fits(74 * math.ceil(len(r["resumo"]) / 4) + (notes_top if last == "o_resumo" else 0))
        for i in range(0, len(r["resumo"]), 4):  # os números, até 4 por linha
            row = r["resumo"][i:i + 4]
            wid = (W - 10 * 3) / 4
            for k, (n, v) in enumerate(row):
                x = M + k * (wid + 10)
                if i == 0 and k == 0:
                    doc.rectangle(x, y[0], wid, 62, border=hue(0.45), background=hue(0.12), radius=8)
                else:
                    doc.rectangle(x, y[0], wid, 62, border=LIN, radius=8)
                # O ícone da tela (o IC_SUMMARY) num quadrado na cor do app, o nome ao lado
                doc.board_icon(x + 12, y[0] + 9, 17, common.REPORT_ICONS[common.IC_SUMMARY.get(n, "trend")], FONT, hue(0.24 if i == 0 and k == 0 else 0.14))
                with doc.tag("P"):
                    doc.text(x + 35, y[0] + 21, pdf.cut(n, wid - 47, 8.5), 8.5, False, MUT)
                    doc.text(x + 12, y[0] + 49, pdf.cut(v, wid - 24, 15, True), 15, True, TXT)
            y[0] += 74
        y[0] += 14

    def top_edge(s, k):  # a linha; a última do relatório vai com as notas (nem o nome da seção nem as notas sozinhos na folha)
        l = s["linhas"][k]
        return (26 + (10 if l["sub"] else 0) + (8 if l.get("pct") is not None else 0)
                + (notes_top if s["id"] == last and k == len(s["linhas"]) - 1 else 0))

    by = {s["id"]: s for s in r["secoes"]}
    for i, card in enumerate(r["ordem"]):  # Na ordem da casa e sem os escondidos, como na tela
        if card == "o_resumo":
            y[0] -= 10 if i else 0
            numbers()
            continue
        y[0] += 0 if i else 14
        s = by[card]
        fits(45 + (top_edge(s, 0) if s["linhas"] else 0))
        doc.board_icon(M, y[0] - 13, 18, common.REPORT_ICONS.get(s["ic"], common.REPORT_ICONS["trend"]), FONT, hue(0.14))  # O da tela
        doc.text(M + 25, y[0], s["titulo"], 12.5, True, TXT, tag="H2")
        doc.text(DIR, y[0], s["total"], 12.5, True, TXT, "direita")
        y[0] += 6
        doc.row(M, y[0], DIR, y[0], COLOR, 1.6)
        y[0] += 18
        doc.begin("Table")
        head(s)
        for k, l in enumerate(s["linhas"]):
            fits(top_edge(s, k), s)
            yy = y[0] + (11 if l["sub"] else 0)
            doc.begin("TR", "TD")
            doc.text(COLS[0][0], y[0], pdf.cut(l["nome"], COLS[0][1], 9.5), 9.5, bool(l.get("tag")), TXT)
            if l["sub"]:
                doc.text(COLS[0][0], yy, pdf.cut(l["sub"], COLS[0][1], 7.5), 7.5, False, MUT)
            doc.end()
            with doc.tag("TD"):
                doc.text(COLS[1][0], y[0], pdf.cut(l["c1"], COLS[1][1], 9), 9, False, TXT)
                if l.get("tag"):  # No alvo, Melhor que os seus: embaixo da taxa
                    doc.text(COLS[1][0], y[0] + 11, pdf.cut(l["tag"], COLS[1][1], 7.5, True), 7.5, True, FONT)
            doc.text(COLS[2][0], y[0], pdf.cut(l["c2"], COLS[2][1], 9), 9, False, TXT)
            with doc.tag("TD"):
                doc.text(DIR - 6, y[0], pdf.cut(l["valor"], 110, 9.5, True), 9.5, True, TXT, "direita")
                if l["valor_sub"]:
                    doc.text(DIR - 6, y[0] + 11, pdf.cut(l["valor_sub"], 190, 7.5), 7.5, False, MUT, "direita")
            doc.end()
            if l.get("pct") is not None:
                yy += 7
                doc.rectangle(COLS[0][0], yy, 180, 5, background=LIN2, radius=2.5)
                p = max(0.0, min(100.0, l["pct"]))
                if p > 0:
                    doc.rectangle(COLS[0][0], yy, max(5, 180 * p / 100), 5, background=COLOR, radius=2.5)
                yy += 5
            y[0] = max(yy, y[0] + 11) + 4
            doc.row(M, y[0], DIR, y[0], LIN2, 0.5)
            y[0] += 13
        doc.end()
        y[0] += 12
    if not r["ordem"]:
        y[0] += 14
    if not r["secoes"] or not r["ordem"]:
        doc.text(M, y[0], wealth.NO_CARDS if r["cartoes"] and not r["ordem"] else r["vazio"], 10.5, False, MUT)
        y[0] += 20
    y[0] += 10
    doc.begin("P")
    for t in notes_list:
        doc.text(M, y[0], t, 8, False, MUT)
        y[0] += 11
    doc.end()
    pdf_parts.foot(doc, M, DIR, COLOR, FONT, 30)
    return doc.bytes()
