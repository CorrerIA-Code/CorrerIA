"""O Relatório dos gráficos, em HTML e em PDF."""
from shared import pdf_parts
import html
import json
from shared import pdf
import re
from datetime import date, datetime

from data import tables
from services import calc
from services import chart_output, charts_gerencia as charts
from services import hourly_salary
from services import income_tax
from reports import common, wealth

# A aba Gráficos do Relatório, na página e no PDF: os mesmos gráficos da tela, do graficos.py.
common.REPORT_ICONS.update({
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>',
    "chart": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M19 9l-5 5-4-4-3 3"/>',
    "fluxo": '<path d="m21 16-4 4-4-4"/><path d="M17 20V4"/><path d="m3 8 4-4 4 4"/><path d="M7 4v16"/>',
    "minus": '<path d="M5 12h14"/>',
    "receipt": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
})
common.IC_SUMMARY.update({"Saldo em caixa": "wallet", "Renda comprometida": "percent", "Quanto sobrou": "wallet", "Uso do limite": "card",
                  **{f"Saiu em {m}": "minus" for m in charts.LONG_MONTHS}})
SIGNAL_REL = {"ruim": "Atenção", "bom": "Bom"}
CSS_CHART = """main,.report{--poor-tone:#cf222e;--good-tone:#1a7f37}
.report.dark{--poor-tone:#ff7b72;--good-tone:#3fb950}
.chart-figure{display:block;width:100%;height:auto;margin:6px auto 4px;font-family:Barlow,system-ui,sans-serif}
.gtx{margin:8px 0 2px;font-size:14px}
.gnota{margin:4px 0 6px;color:var(--mut);font-size:12.5px}
.sin{font:600 12.5px/1 Barlow,sans-serif !important;padding:5px 10px;border-radius:99px;align-self:center}
.sin.ruim{color:var(--poor-tone);background:color-mix(in srgb,var(--poor-tone) 14%,transparent)}
.sin.bom{color:var(--good-tone);background:color-mix(in srgb,var(--good-tone) 14%,transparent)}
.gleg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--mut);justify-content:center}
.gleg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.gcart{display:flex;align-items:center;gap:14px;margin:12px 0 0}
.gcart .chart-figure{width:66px;margin:0;flex:none}
.gcart b{display:block;font-size:15px}
.gcart span{color:var(--mut);font-size:13px}
.irt tr.footers td{padding-top:14px;font-weight:600;font-size:16px;border-bottom-color:var(--rule-line)}
.irt tr:first-child.footers td{padding-top:4px}
.irt tr.nt td{color:var(--mut);font-size:13px}
.gnota a{color:var(--at);font-weight:600}"""


def _legend_color(c):
    if c.endswith("~"):  # a parte prevista: a cor mais clara
        return f"color-mix(in srgb,{_legend_color(c[:-1])} 45%,transparent)"
    return {"a": "var(--a)", "ruim": "var(--poor-tone)", "bom": "var(--good-tone)", "mut": "var(--mut)"}.get(c) or chart_output.FIXED_COLORS.get(c) or c


def report_charts_data(d, today=None, usage=None, now=None, with_hours=False, tax_year=None, **size):
    """O que vai no Relatório › Gráficos: o resumo e os blocos do graficos.py; with_hours, o apontamento das horas. tam: a largura e a letra
    dos desenhos; sem elas, as do PDF."""
    today = today or date.today()
    g = charts.data(d, today)
    cx = calc.box(d, today)
    month = charts.LONG_MONTHS[int(cx["mes"][5:7]) - 1]
    summary = [("Saldo em caixa", calc.fmt_brl(cx["saldo"], 0)), (f"Saiu em {month}", calc.fmt_brl(cx["saiu_mes"], 0))]
    if g["renda"]["pct"] is not None:
        summary.append(("Renda comprometida", f"{calc.fmt_pct(g['renda']['pct'])}%"))
    if g["sobra"]["pct"] is not None:
        summary.append(("Quanto sobrou", f"{calc.fmt_pct(g['sobra']['pct'])}%"))
    if g["cartoes"]["pior"] is not None:
        summary.append(("Uso do limite", f"{calc.fmt_pct(g['cartoes']['pior'])}%"))
    empty = not g["sobra"]["meses"] and not g["renda"]["meses"] and not g["cartoes"]["cartoes"] and not g["horas"]
    blocks = [] if empty else charts.blocks(d, g, today, usage, **size)
    ms = g["sobra"]["meses"]
    balances = charts.end_balances(d, [x["mes"] for x in ms])
    flux = [(charts.month_name(x["mes"], True), x["renda"], x["gastos"], x["sobrou"], balances[x["mes"]]) for x in ms]
    evo = charts.trend(d)[-charts.MONTHS:]
    # Depois do Fluxo, o Saldo em caixa e a Evolução do patrimônio, com o sinal e a frase, como os de cima
    end = [b for b in ([] if empty else [charts.balance_block(d, today, balances, **size)]) + [charts.evolution_block(d, **size)] if b]
    hs = hourly_salary.time_log(d, today) if with_hours else []
    go_to = income_tax.summary(d, today, tax_year)  # Os gastos que abatem no Imposto de renda, de um ano
    rel = wealth.rel_cards(d, "graficos", {"g_resumo", *(b["id"] for b in blocks + end), *(["fluxo"] if flux else []), *(["imposto"] if go_to else []),
                                      *(["apontamento"] if hs else [])})
    n_bad = sum(1 for b in blocks + end if b["sinal"] == "ruim" and b["id"] in rel["ordem"])  # os que aparecem
    return {"gerado": (now or datetime.now()).strftime("%d/%m/%Y às %H:%M"), **calc.colors(d["ajustes"]), "resumo": summary,
            "blocos": blocks, "fluxo": flux, "evolucao": evo, "fim": end,
            "contagem": f"{n_bad} {'sinal pede' if n_bad == 1 else 'sinais pedem'} atenção" if n_bad else "Nenhum sinal vermelho",
            "vazio": empty, "horas": hs, "imposto": go_to, **rel}


def _tax_year(q):
    """O ano do Imposto de renda que a tela pediu."""
    v = (q.get("ano") or [""])[0]
    return int(v) if re.fullmatch(r"\d{4}", v) else None


def chart_report_name():
    return f"graficos-{date.today().isoformat()}.pdf"


CHART_EMPTY = "Os gráficos aparecem com o primeiro lançamento no Caixa."
TIT_IR = "Imposto de renda"


def hour_columns(m):
    """As colunas do apontamento das horas, [(posição, nome)]: sem as que ninguém preencheu no mês."""
    return [(k, t) for k, t in enumerate(("Dia", "Horário", "Horas", "Observação")) if t in ("Dia", "Horas") or any(str(l[k]).strip(" —-") for l in m["linhas"])]


def _charts_part(r, e):
    by = {"g_resumo": "".join(common.board_summary(n, v) for n, v in r["resumo"]), "apontamento": []}

    def one(b):  # um gráfico com o sinal (os de cima e, depois do Fluxo, o Saldo em caixa e a Evolução)
        hdr = (f'<h2><span><span class=hic>{common.svg_rel(b["ic"])}</span>{e(b["titulo"])}</span>'
               + (f'<b class="sin {b["sinal"]}">{SIGNAL_REL[b["sinal"]]}</b>' if b["sinal"] in SIGNAL_REL else "") + "</h2>")
        body = f'<p class="gtx">{e(b["texto"])}</p>' if b["texto"] else ""
        if b.get("aneis"):
            for c in b["aneis"]:
                ring = chart_output.svg(c["anel"], f"{c['nome']}: {calc.fmt_pct(c['pct'])}% do limite") if c["anel"] else ""
                det = f"{calc.fmt_brl(c['usado'], 0)} de {calc.fmt_brl(c['limite'], 0)}" if c["limite"] else "Sem limite cadastrado"
                body += f'<div class="gcart">{ring}<div><b>{e(c["nome"])}</b><span>{e(det)}</span></div></div>'
                body += chart_output.svg(c["faturas"], f"Faturas de {c['nome']}")
                body += chart_output.svg(c["historico"], f"Uso do limite de {c['nome']}") if c["historico"] else ""
        elif b["vazio"]:
            body += f'<p class="empty-text">{e(b["vazio"])}</p>'
        else:
            body += chart_output.svg(b["desenho"], b["titulo"])
            if b["legenda"]:
                body += '<div class="gleg">' + "".join(f'<span><i style="background:{_legend_color(c)}"></i>{e(t)}</span>' for c, t in b["legenda"]) + "</div>"
        return f"<section>{hdr}{body}<p class=\"gnota\">{e(b['nota'])}</p></section>"
    by.update((b["id"], one(b)) for b in r["blocos"] + r["fim"])
    if r["fluxo"]:
        brl = lambda v: ("−" if v < 0 else "") + "<span class=rs>R$ </span>" + calc.fmt_num(abs(v), 0)  # noqa: E731
        rows = "".join(f"<tr><td>{e(m)}</td><td class=n>{brl(a)}</td><td class=n>{brl(b)}</td><td class=n>{brl(c)}</td><td class=n>{brl(s)}</td></tr>"
                         for m, a, b, c, s in r["fluxo"])
        by["fluxo"] = (f"<section><h2><span><span class=hic>{common.svg_rel('fluxo')}</span>Fluxo de caixa mensal</span></h2>"
                        f"<div class=scroll><table><thead><tr><th>Mês</th><th class=n>Entrou</th><th class=n>Saiu</th><th class=n>Sobrou</th><th class=n>Saldo</th></tr></thead>"
                        f"<tbody>{rows}</tbody></table></div><p class=\"gnota\">Os meses fechados, pela data do caixa (os aportes contam como sobra); o saldo em caixa no fim de cada um.</p></section>")
    if r.get("imposto"):
        def row(t, text, sub, value):
            if t == "nota":
                return f"<tr class=nt><td colspan=2>{e(text)}</td></tr>"
            return f"<tr{' class=footers' if t == 'pessoa' else ''}><td>{e(text)}{f'<small>{e(sub)}</small>' if sub else ''}</td><td class=n>{e(value)}</td></tr>"
        page = tables.address("health_expenses")
        rules = f'<a href="{e(page)}" target="_blank" rel="noopener">Ver as regras na Receita</a>' if page else "As regras estão no site da Receita, em Despesas dedutíveis."
        by["imposto"] = (f"<section><h2><span><span class=hic>{common.svg_rel('receipt')}</span>{TIT_IR} {r['imposto']['ano'] + 1}</span></h2>"
                          f"<table class=irt><tbody>{''.join(row(*x) for x in income_tax.rows(r['imposto']))}</tbody></table>"
                          f"<p class=\"gnota\">{e(' '.join(income_tax.notes_list(r['imposto'])))} {rules}</p></section>")
    for m in r.get("horas") or []:  # O apontamento das horas, um mês por seção
        cols = hour_columns(m)
        hdr = "".join(f"<th{' class=n' if t == 'Horas' else ''}>{t}</th>" for _, t in cols)
        rows = "".join("<tr>" + "".join(f"<td{' class=n' if t == 'Horas' else ''}>{e(l[k])}</td>" for k, t in cols) + "</tr>" for l in m["linhas"])
        salt = f" · {e(m['salario'])} no salário" if m["salario"] else ""
        by["apontamento"].append(f"<section><h2><span><span class=hic>{common.svg_rel('clock')}</span>Horas de {e(m['mes'])}</span></h2>"
                                  f"<table><thead><tr>{hdr}</tr></thead>"
                                  f"<tbody>{rows}</tbody></table><p class=\"gnota\">Total: {e(m['total'])}{salt}.</p></section>")
    empty = f'\n<p class="empty-text">{CHART_EMPTY}</p>' if r["vazio"] and r["ordem"] else ""
    return wealth.cards_html(r, by) + empty + f"\n{common.BRAND}"


@common.value_together
def generate_charts_report(d, theme_name=None, part=False, usage=None, with_hours=False, wid=None, tax_year=None):
    """O Relatório › Gráficos em HTML: a página para ver, ou a parte que vai na tela do app. larg: a largura que um gráfico tem na tela (a
    letra sai sempre com 12 px)."""
    theme_name = theme_name if theme_name in ("claro", "escuro") else d["ajustes"].get("tema") if d["ajustes"].get("tema") in ("claro", "escuro") else None
    try:
        wid = max(200, min(1600, int(wid)))
    except (TypeError, ValueError):
        wid = charts.W
    r = report_charts_data(d, usage=usage, with_hours=with_hours, tax_year=tax_year, W=wid, letter=charts.FONT)
    e = html.escape
    header = (f'<header class="header">{common.SVG_ICON}<div><div class="app"><span class="wm">Gerenc<b>IA</b></span> · finanças</div>'
                 f'<h1>Relatório</h1><p>{e(r["contagem"])} · {r["gerado"]}</p></div></header>')
    light = f"--at:{r['cor_letra']};" "--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22;--mut:#5b6573;--rule-line:#e3e7ec;--rule-line-2:#eef1f4;--border:#d6dbe2;--seg:#e9edf1"
    dark_tone = "--at:var(--a);--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);--fg:#e8edf3;--mut:#9aa6b4;--rule-line:#2a3340;--rule-line-2:#1f2732;--border:#334051;--seg:#0b0f14"
    body = header + "\n" + _charts_part(r, e)
    if part:
        go_to = r["imposto"] or {}
        choices = {"pdf": chart_report_name(), "cartoes": r["cartoes"], "ano_ir": go_to.get("ano"), "anos_ir": go_to.get("anos") or []}
        return (f'<style>:host{{display:block;--a:{r["cor"]};{dark_tone if theme_name == "escuro" else light};color:var(--fg);'
                f'font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}\n*{{box-sizing:border-box}}\n'
                f'{wealth.CSS_REPORT}\n{CSS_CHART}</style><div class="report{" dark" if theme_name == "escuro" else ""}" '
                f'data-escolhas="{e(json.dumps(choices, ensure_ascii=False))}">{body}\n</div>').encode("utf-8")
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
:root[data-theme="dark"] main{{--poor-tone:#ff7b72;--good-tone:#3fb950}}
@font-face{{font-family:Barlow;font-weight:400;src:url(fonts/barlow-400.woff2) format("woff2")}}
@font-face{{font-family:Barlow;font-weight:600;src:url(fonts/barlow-600.woff2) format("woff2")}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url(fonts/barlow-condensed-700.woff2) format("woff2")}}
*{{box-sizing:border-box}}
body{{font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:20px 16px 48px}}
main{{max-width:860px;margin:0 auto}}
.meter-bar{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:18px}}
.meter-bar a{{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font:inherit;font-size:14px;font-weight:600;padding:8px 10px;border-radius:12px;border:1px solid var(--border);background:var(--card);color:var(--fg);text-decoration:none}}
.meter-bar a.pri{{background:var(--a);border-color:transparent;color:#0b0f14}}
{wealth.CSS_REPORT}
{CSS_CHART}
@media print{{:root,:root[data-theme],:root:not([data-theme="light"]){{{light};--bg:#fff;color-scheme:light}} .meter-bar{{display:none}} body{{padding:0}} section,.brand-mark{{break-inside:avoid-page}}}}
</style></head><body><main>
<div class="meter-bar"><a href="./" onclick="if(history.length>1){{history.back();return false}}">{common.svg_rel("back")}<span>Voltar</span></a><a class="pri" href="relatorio-graficos.pdf" download="{chart_report_name()}" onclick="{common.DOWNLOAD}">{common.svg_rel("download")}<span>Baixar PDF</span></a></div>
{body}
</main></body></html>""".encode("utf-8")


def generate_charts_report_pdf(d, usage=None, with_hours=False, tax_year=None):
    """O mesmo relatório em PDF (A4 deitada, sempre claro): o cabeçalho, os números e os gráficos em duas colunas."""
    doc = pdf.Document("Relatório · GerencIA", horizontal=True)
    M, W, END = 36, doc.page_width - 72, doc.page_height - 62
    DIR, COLW, GAP = M + W, (W - 24) / 2, 24
    r = report_charts_data(d, usage=usage, with_hours=with_hours, tax_year=tax_year, W=COLW, letter=charts.PDF_FONT)
    TXT, MUT, LIN = common.PDF_TXT, common.PDF_MUTED, common.PDF_LIN
    COLOR, FONT = pdf.rgb_color(r["cor"]), pdf.rgb_color(r["cor_letra"])

    def hue(a):
        return tuple(1 - a * (1 - c) for c in COLOR)

    y = [common._pdf_card(doc, M, W, COLOR, FONT, "Relatório", f"{r['contagem']} · {r['gerado']}")]

    def new_sheet():
        doc.add_new_page()
        with doc.artifact():
            doc.text(M, 42, "Relatório · GerencIA", 9, False, MUT)
        y[0] = 72

    def numbers():
        if y[0] + 62 > END:
            new_sheet()
        wid = (W - 10 * (len(r["resumo"]) - 1)) / len(r["resumo"])
        for k, (n, v) in enumerate(r["resumo"]):
            x = M + k * (wid + 10)
            doc.rectangle(x, y[0], wid, 62, border=hue(0.45) if k == 0 else LIN, background=hue(0.12) if k == 0 else None, radius=8)
            doc.board_icon(x + 12, y[0] + 9, 17, common.REPORT_ICONS[common.IC_SUMMARY.get(n, "trend")], FONT, hue(0.24 if k == 0 else 0.14))
            with doc.tag("P"):
                doc.text(x + 35, y[0] + 21, pdf.cut(n, wid - 47, 8.5), 8.5, False, MUT)
                doc.text(x + 12, y[0] + 49, pdf.cut(v, wid - 24, 15, True), 15, True, TXT)
        y[0] += 84
    S_BAD, S_BOM = pdf.rgb_color(chart_output.PDF_COLOR["ruim"]), pdf.rgb_color(chart_output.PDF_COLOR["bom"])

    TOP_EDGE = END - 72  # o que cabe numa folha

    def top_edge(b):
        txt, note = pdf.break_text(b["texto"], COLW, 9) if b["texto"] else [], pdf.break_text(b["nota"], COLW, 7.5) if b["nota"] else []
        if b.get("aneis"):
            body = sum(74 + c["faturas"]["h"] + 8 + (c["historico"]["h"] if c["historico"] else 0) + 10 for c in b["aneis"])
        else:
            body = 16 if b["vazio"] else b["desenho"]["h"] + (16 if b["legenda"] else 0)
        return 36 + (12 * len(txt) + 2 if txt else 0) + body + 10 * len(note) + 24

    def in_parts(b):
        """Os Cartões que não cabem numa folha, em partes que cabem. A nota vai com a última."""
        if not b.get("aneis") or top_edge(b) <= TOP_EDGE:
            return [b]
        out, rest = [], list(b["aneis"])
        while rest:
            p = dict(b, aneis=[rest.pop(0)], nota="" if rest else b["nota"])
            if out:
                p.update(titulo=b["titulo"] + " (continuação)", texto="", sinal="neutro")
            while rest:
                more = dict(p, aneis=p["aneis"] + rest[:1], nota="" if rest[1:] else b["nota"])
                if top_edge(more) > TOP_EDGE:
                    break
                p, rest = more, rest[1:]
            out.append(p)
        return out

    def block(b, x, y0):
        doc.board_icon(x, y0 - 13, 18, common.REPORT_ICONS.get(b["ic"], common.REPORT_ICONS["trend"]), FONT, hue(0.14))
        doc.text(x + 25, y0, b["titulo"], 12.5, True, TXT, tag="H2")
        if b["sinal"] in SIGNAL_REL:
            doc.text(x + COLW, y0, SIGNAL_REL[b["sinal"]], 9.5, True, S_BAD if b["sinal"] == "ruim" else S_BOM, "direita")
        yy = y0 + 6
        doc.row(x, yy, x + COLW, yy, COLOR, 1.4)
        yy += 16
        if b["texto"]:
            doc.begin("P")
            for t in pdf.break_text(b["texto"], COLW, 9):
                doc.text(x, yy, t, 9, False, TXT)
                yy += 12
            doc.end()
            yy += 2
        if b.get("aneis"):
            for c in b["aneis"]:
                doc.text(x + 76, yy + 28, pdf.cut(c["nome"], COLW - 80, 10.5, True), 10.5, True, TXT, tag="H3")
                if c["anel"]:
                    chart_output.no_pdf(doc, c["anel"], x, yy, r["cor"], f"{c['nome']}: {calc.fmt_pct(c['pct'])}% do limite")
                det = f"{calc.fmt_brl(c['usado'], 0)} de {calc.fmt_brl(c['limite'], 0)}" if c["limite"] else "Sem limite cadastrado"
                doc.text(x + 76, yy + 42, det, 9, False, MUT)
                yy += 74
                chart_output.no_pdf(doc, c["faturas"], x, yy, r["cor"], f"Faturas de {c['nome']}")
                yy += c["faturas"]["h"] + 8
                if c["historico"]:
                    chart_output.no_pdf(doc, c["historico"], x, yy, r["cor"], f"Uso do limite de {c['nome']}")
                    yy += c["historico"]["h"]
                yy += 10
        elif b["vazio"]:
            doc.text(x, yy + 8, pdf.cut(b["vazio"], COLW, 9.5), 9.5, False, MUT)
            yy += 16
        else:
            chart_output.no_pdf(doc, b["desenho"], x, yy, r["cor"], b["titulo"])
            yy += b["desenho"]["h"]
            if b["legenda"]:
                lx = x
                for c, t in b["legenda"]:
                    color = chart_output.calc_rgb(r["cor"] if c.rstrip("~") == "a" else chart_output.PDF_COLOR.get(c) or chart_output.FIXED_COLORS.get(c) or "#888888")
                    if c.endswith("~"):
                        color = tuple(1 - 0.45 * (1 - k) for k in color)
                    doc.rectangle(lx, yy + 4, 8, 8, background=color, radius=2)
                    with doc.artifact():  # a legenda das cores
                        doc.text(lx + 12, yy + 11, t, 8.5, False, MUT)
                    lx += 24 + pdf.width(t, 8.5)
                yy += 16
        doc.begin("P")
        for t in pdf.break_text(b["nota"], COLW, 7.5) if b["nota"] else []:
            doc.text(x, yy + 8, t, 7.5, False, MUT)
            yy += 10
        doc.end()

    def hdr(x, y0, ic, title, wid):
        doc.board_icon(x, y0 - 13, 18, common.REPORT_ICONS[ic], FONT, hue(0.14))
        doc.text(x + 25, y0, title, 12.5, True, TXT, tag="H2")
        doc.row(x, y0 + 6, x + wid, y0 + 6, COLOR, 1.4)

    def flux(x, y0):  # a tabela do Fluxo de caixa mensal, com o saldo no fim de cada mês (o Saldo em caixa)
        hdr(x, y0, "fluxo", "Fluxo de caixa mensal", COLW)
        yy = y0 + 24
        cols = [(x + 4, "Mês", "esquerda"), (x + COLW * 0.38, "Entrou", "direita"), (x + COLW * 0.58, "Saiu", "direita"),
                (x + COLW * 0.78, "Sobrou", "direita"), (x + COLW - 4, "Saldo", "direita")]
        doc.begin("Table")
        with doc.tag("TR", cell="TH"):
            for cx, t, al in cols:
                doc.text(cx, yy, t, 8, True, MUT, al)
        for row in r["fluxo"]:
            yy += 16
            doc.begin("TR")
            for (cx, _, al), v in zip(cols, row):
                t = v if isinstance(v, str) else calc.fmt_brl(v, 0)
                doc.text(cx, yy, t, 9, False, S_BAD if t.startswith("−") else TXT, al)
            doc.end()
        doc.end()
        doc.text(x, yy + 18, "Os meses fechados, pela data do caixa (os aportes contam como sobra); o saldo em caixa no fim de cada um.", 7.5, False, MUT)

    LIN_H = int((TOP_EDGE - 60) // 16)  # as linhas da tabela das horas que cabem numa folha

    def hours_table(m, ini, x, y0):  # O apontamento das horas de um mês; Em partes, se passa da folha
        hdr(x, y0, "clock", f"Horas de {m['mes']}" + (" (continuação)" if ini else ""), COLW)
        yy = y0 + 24
        place = {"Dia": (x + 4, 0.22), "Horário": (x + COLW * 0.24, 0.42), "Horas": (x + COLW * 0.78, 0), "Observação": (x + COLW * 0.81, 0.19)}
        cols = [(k, t, *place[t]) for k, t in hour_columns(m)]
        doc.begin("Table")
        with doc.tag("TR", cell="TH"):
            for _, t, cx, _ in cols:
                doc.text(cx, yy, t, 8, True, MUT, "direita" if t == "Horas" else "esquerda")
        for row in m["linhas"][ini:ini + LIN_H]:
            yy += 16
            doc.begin("TR")
            for k, t, cx, frac in cols:
                if t == "Horas":
                    doc.text(cx, yy, row[k], 9, False, TXT, "direita")
                else:
                    doc.text(cx, yy, pdf.cut(row[k], COLW * frac - 6, 9), 9, False, TXT)
            doc.end()
        doc.end()
        if ini + LIN_H >= len(m["linhas"]):
            salt = f" · {m['salario']} no salário" if m["salario"] else ""
            doc.text(x, yy + 18, f"Total: {m['total']}{salt}.", 8.5, True, TXT)

    # O Imposto de renda, em partes que cabem na folha; a nota vai com a última
    tax_rows = [(t, a, b, v, 28 if b else 24 if t == "pessoa" else 18) for t, a, b, v in income_tax.rows(r["imposto"])] if r["imposto"] else []
    tax_notes = [q for n in income_tax.notes_list(r["imposto"]) for q in pdf.break_text(n, COLW, 7.5)] if r["imposto"] else []
    tax_parts, total = [], 0
    for x in tax_rows:
        if not tax_parts or total + x[4] > TOP_EDGE - 60 - 10 * len(tax_notes):
            tax_parts.append([])
            total = 0
        tax_parts[-1].append(x)
        total += x[4]

    def ir_table(k, x, y0):
        hdr(x, y0, "receipt", f"{TIT_IR} {r['imposto']['ano'] + 1}" + (" (continuação)" if k else ""), COLW)
        yy = y0 + 10
        for t, a, b, v, h in tax_parts[k]:
            strong = t == "pessoa"
            doc.begin("H3" if strong else "P")
            doc.text(x + 4, yy + (18 if strong else 13), pdf.cut(a, COLW - 90, 10.5 if strong else 9, strong), 10.5 if strong else 9 if t == "item" else 8, strong, MUT if t == "nota" else TXT)
            if b:
                doc.text(x + 4, yy + 23, pdf.cut(b, COLW - 90, 7.5), 7.5, False, MUT)
            if v:
                doc.text(x + COLW - 4, yy + (18 if strong else 13), v, 10.5 if strong else 9, strong, TXT, "direita")
            doc.end()
            yy += h
        doc.begin("P")
        for q in tax_notes if k == len(tax_parts) - 1 else []:
            doc.text(x, yy + 14, q, 7.5, False, MUT)
            yy += 10
        doc.end()

    # os gráficos, o Fluxo, o Saldo em caixa, a Evolução e as horas em duas colunas, na ordem da tela (a da casa, sem os escondidos); o par que não
    # cabe vai para a página seguinte, e os números, na largura toda, separam os pares
    by = {b["id"]: [(top_edge(p), lambda x, y0, b=p: block(b, x, y0)) for p in in_parts(b)] for b in r["blocos"] + r["fim"]}
    by["fluxo"] = [(60 + 16 * len(r["fluxo"]), flux)]
    by["imposto"] = [(40 + sum(x[4] for x in p) + (10 * len(tax_notes) if k == len(tax_parts) - 1 else 0), lambda x, y0, k=k: ir_table(k, x, y0)) for k, p in enumerate(tax_parts)]
    by["apontamento"] = [(60 + 16 * len(m["linhas"][k:k + LIN_H]), lambda x, y0, m=m, k=k: hours_table(m, k, x, y0))
                          for m in r["horas"] for k in range(0, max(1, len(m["linhas"])), LIN_H)]

    def pairs(items):
        while items:
            pair, items = items[:2], items[2:]
            h = max(a for a, _ in pair)
            if y[0] + h > END:
                new_sheet()
            for k, (_, draw) in enumerate(pair):
                draw(M + k * (COLW + GAP), y[0] + 14)
            y[0] += h + 6
    together_list = []
    for card in r["ordem"]:
        if card == "g_resumo":
            pairs(together_list)
            together_list = []
            numbers()
        else:
            together_list += by[card]
    pairs(together_list)
    if r["vazio"] or not r["ordem"]:
        doc.text(M, y[0] + 14, CHART_EMPTY if r["ordem"] else wealth.NO_CARDS, 10.5, False, MUT)
    pdf_parts.foot(doc, M, DIR, COLOR, FONT, 30)
    return doc.bytes()
