"""O Relatório dos gráficos, em HTML e em PDF."""
from shared import pdf_parts
import html
import json
from shared import pdf
import re
from datetime import date, datetime

from data import tables
from services import calc
from services import chart_output, charts_gerencia as graficos
from services import hourly_salary
from services import income_tax
from reports import common, wealth

# A aba Gráficos do Relatório, na página e no PDF: os mesmos gráficos da tela, do graficos.py.
common.ICONES_REL.update({
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>',
    "chart": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M19 9l-5 5-4-4-3 3"/>',
    "fluxo": '<path d="m21 16-4 4-4-4"/><path d="M17 20V4"/><path d="m3 8 4-4 4 4"/><path d="M7 4v16"/>',
    "minus": '<path d="M5 12h14"/>',
    "receipt": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
})
common.IC_RESUMO.update({"Saldo em caixa": "wallet", "Renda comprometida": "percent", "Quanto sobrou": "wallet", "Uso do limite": "card",
                  **{f"Saiu em {m}": "minus" for m in graficos.MESES_LONGOS}})
SINAL_REL = {"ruim": "Atenção", "bom": "Bom"}
CSS_GRAF = """main,.relatorio{--ruim:#cf222e;--bom:#1a7f37}
.relatorio.escuro{--ruim:#ff7b72;--bom:#3fb950}
.graf{display:block;width:100%;height:auto;margin:6px auto 4px;font-family:Barlow,system-ui,sans-serif}
.gtx{margin:8px 0 2px;font-size:14px}
.gnota{margin:4px 0 6px;color:var(--mut);font-size:12.5px}
.sin{font:600 12.5px/1 Barlow,sans-serif !important;padding:5px 10px;border-radius:99px;align-self:center}
.sin.ruim{color:var(--ruim);background:color-mix(in srgb,var(--ruim) 14%,transparent)}
.sin.bom{color:var(--bom);background:color-mix(in srgb,var(--bom) 14%,transparent)}
.gleg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--mut);justify-content:center}
.gleg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.gcart{display:flex;align-items:center;gap:14px;margin:12px 0 0}
.gcart .graf{width:66px;margin:0;flex:none}
.gcart b{display:block;font-size:15px}
.gcart span{color:var(--mut);font-size:13px}
.irt tr.pes td{padding-top:14px;font-weight:600;font-size:16px;border-bottom-color:var(--linha)}
.irt tr:first-child.pes td{padding-top:4px}
.irt tr.nt td{color:var(--mut);font-size:13px}
.gnota a{color:var(--at);font-weight:600}"""


def _cor_leg(c):
    if c.endswith("~"):  # a parte prevista: a cor mais clara
        return f"color-mix(in srgb,{_cor_leg(c[:-1])} 45%,transparent)"
    return {"a": "var(--a)", "ruim": "var(--ruim)", "bom": "var(--bom)", "mut": "var(--mut)"}.get(c) or chart_output.CORES_FIXAS.get(c) or c


def dados_relatorio_graficos(d, hoje=None, uso=None, agora=None, com_horas=False, ano_ir=None, **tam):
    """O que vai no Relatório › Gráficos: o resumo e os blocos do graficos.py; com_horas, o apontamento das horas. tam: a largura e a letra
    dos desenhos; sem elas, as do PDF."""
    hoje = hoje or date.today()
    g = graficos.dados(d, hoje)
    cx = calc.caixa(d, hoje)
    mes = graficos.MESES_LONGOS[int(cx["mes"][5:7]) - 1]
    resumo = [("Saldo em caixa", calc.fmt_brl(cx["saldo"], 0)), (f"Saiu em {mes}", calc.fmt_brl(cx["saiu_mes"], 0))]
    if g["renda"]["pct"] is not None:
        resumo.append(("Renda comprometida", f"{calc.fmt_pct(g['renda']['pct'])}%"))
    if g["sobra"]["pct"] is not None:
        resumo.append(("Quanto sobrou", f"{calc.fmt_pct(g['sobra']['pct'])}%"))
    if g["cartoes"]["pior"] is not None:
        resumo.append(("Uso do limite", f"{calc.fmt_pct(g['cartoes']['pior'])}%"))
    vazio = not g["sobra"]["meses"] and not g["renda"]["meses"] and not g["cartoes"]["cartoes"] and not g["horas"]
    blocos = [] if vazio else graficos.blocos(d, g, hoje, uso, **tam)
    ms = g["sobra"]["meses"]
    saldos = graficos.saldos_fim(d, [x["mes"] for x in ms])
    fluxo = [(graficos.nome_mes(x["mes"], True), x["renda"], x["gastos"], x["sobrou"], saldos[x["mes"]]) for x in ms]
    evo = graficos.evolucao(d)[-graficos.MESES:]
    # Depois do Fluxo, o Saldo em caixa e a Evolução do patrimônio, com o sinal e a frase, como os de cima
    fim = [b for b in ([] if vazio else [graficos.bloco_saldo(d, hoje, saldos, **tam)]) + [graficos.bloco_evolucao(d, **tam)] if b]
    hs = hourly_salary.apontamento(d, hoje) if com_horas else []
    ir = income_tax.resumo(d, hoje, ano_ir)  # Os gastos que abatem no Imposto de renda, de um ano
    rel = wealth.cartoes_rel(d, "graficos", {"g_resumo", *(b["id"] for b in blocos + fim), *(["fluxo"] if fluxo else []), *(["imposto"] if ir else []),
                                      *(["apontamento"] if hs else [])})
    n_ruim = sum(1 for b in blocos + fim if b["sinal"] == "ruim" and b["id"] in rel["ordem"])  # os que aparecem
    return {"gerado": (agora or datetime.now()).strftime("%d/%m/%Y às %H:%M"), **calc.cores(d["ajustes"]), "resumo": resumo,
            "blocos": blocos, "fluxo": fluxo, "evolucao": evo, "fim": fim,
            "contagem": f"{n_ruim} {'sinal pede' if n_ruim == 1 else 'sinais pedem'} atenção" if n_ruim else "Nenhum sinal vermelho",
            "vazio": vazio, "horas": hs, "imposto": ir, **rel}


def _ano_ir(q):
    """O ano do Imposto de renda que a tela pediu."""
    v = (q.get("ano") or [""])[0]
    return int(v) if re.fullmatch(r"\d{4}", v) else None


def nome_relatorio_graficos():
    return f"graficos-{date.today().isoformat()}.pdf"


VAZIO_GRAF = "Os gráficos aparecem com o primeiro lançamento no Caixa."
TIT_IR = "Imposto de renda"


def colunas_horas(m):
    """As colunas do apontamento das horas, [(posição, nome)]: sem as que ninguém preencheu no mês."""
    return [(k, t) for k, t in enumerate(("Dia", "Horário", "Horas", "Observação")) if t in ("Dia", "Horas") or any(str(l[k]).strip(" —-") for l in m["linhas"])]


def _parte_graficos(r, e):
    por = {"g_resumo": "".join(common.quadro_resumo(n, v) for n, v in r["resumo"]), "apontamento": []}

    def um(b):  # um gráfico com o sinal (os de cima e, depois do Fluxo, o Saldo em caixa e a Evolução)
        cab = (f'<h2><span><span class=hic>{common.svg_rel(b["ic"])}</span>{e(b["titulo"])}</span>'
               + (f'<b class="sin {b["sinal"]}">{SINAL_REL[b["sinal"]]}</b>' if b["sinal"] in SINAL_REL else "") + "</h2>")
        corpo = f'<p class="gtx">{e(b["texto"])}</p>' if b["texto"] else ""
        if b.get("aneis"):
            for c in b["aneis"]:
                anel = chart_output.svg(c["anel"], f"{c['nome']}: {calc.fmt_pct(c['pct'])}% do limite") if c["anel"] else ""
                det = f"{calc.fmt_brl(c['usado'], 0)} de {calc.fmt_brl(c['limite'], 0)}" if c["limite"] else "Sem limite cadastrado"
                corpo += f'<div class="gcart">{anel}<div><b>{e(c["nome"])}</b><span>{e(det)}</span></div></div>'
                corpo += chart_output.svg(c["faturas"], f"Faturas de {c['nome']}")
                corpo += chart_output.svg(c["historico"], f"Uso do limite de {c['nome']}") if c["historico"] else ""
        elif b["vazio"]:
            corpo += f'<p class="vazio">{e(b["vazio"])}</p>'
        else:
            corpo += chart_output.svg(b["desenho"], b["titulo"])
            if b["legenda"]:
                corpo += '<div class="gleg">' + "".join(f'<span><i style="background:{_cor_leg(c)}"></i>{e(t)}</span>' for c, t in b["legenda"]) + "</div>"
        return f"<section>{cab}{corpo}<p class=\"gnota\">{e(b['nota'])}</p></section>"
    por.update((b["id"], um(b)) for b in r["blocos"] + r["fim"])
    if r["fluxo"]:
        brl = lambda v: ("−" if v < 0 else "") + "<span class=rs>R$ </span>" + calc.fmt_num(abs(v), 0)  # noqa: E731
        linhas = "".join(f"<tr><td>{e(m)}</td><td class=n>{brl(a)}</td><td class=n>{brl(b)}</td><td class=n>{brl(c)}</td><td class=n>{brl(s)}</td></tr>"
                         for m, a, b, c, s in r["fluxo"])
        por["fluxo"] = (f"<section><h2><span><span class=hic>{common.svg_rel('fluxo')}</span>Fluxo de caixa mensal</span></h2>"
                        f"<div class=rola><table><thead><tr><th>Mês</th><th class=n>Entrou</th><th class=n>Saiu</th><th class=n>Sobrou</th><th class=n>Saldo</th></tr></thead>"
                        f"<tbody>{linhas}</tbody></table></div><p class=\"gnota\">Os meses fechados, pela data do caixa (os aportes contam como sobra); o saldo em caixa no fim de cada um.</p></section>")
    if r.get("imposto"):
        def linha(t, texto, sub, valor):
            if t == "nota":
                return f"<tr class=nt><td colspan=2>{e(texto)}</td></tr>"
            return f"<tr{' class=pes' if t == 'pessoa' else ''}><td>{e(texto)}{f'<small>{e(sub)}</small>' if sub else ''}</td><td class=n>{e(valor)}</td></tr>"
        page = tables.address("health_expenses")
        rules = f'<a href="{e(page)}" target="_blank" rel="noopener">Ver as regras na Receita</a>' if page else "As regras estão no site da Receita, em Despesas dedutíveis."
        por["imposto"] = (f"<section><h2><span><span class=hic>{common.svg_rel('receipt')}</span>{TIT_IR} {r['imposto']['ano'] + 1}</span></h2>"
                          f"<table class=irt><tbody>{''.join(linha(*x) for x in income_tax.linhas(r['imposto']))}</tbody></table>"
                          f"<p class=\"gnota\">{e(' '.join(income_tax.notas(r['imposto'])))} {rules}</p></section>")
    for m in r.get("horas") or []:  # O apontamento das horas, um mês por seção
        cols = colunas_horas(m)
        cab = "".join(f"<th{' class=n' if t == 'Horas' else ''}>{t}</th>" for _, t in cols)
        linhas = "".join("<tr>" + "".join(f"<td{' class=n' if t == 'Horas' else ''}>{e(l[k])}</td>" for k, t in cols) + "</tr>" for l in m["linhas"])
        sal = f" · {e(m['salario'])} no salário" if m["salario"] else ""
        por["apontamento"].append(f"<section><h2><span><span class=hic>{common.svg_rel('clock')}</span>Horas de {e(m['mes'])}</span></h2>"
                                  f"<table><thead><tr>{cab}</tr></thead>"
                                  f"<tbody>{linhas}</tbody></table><p class=\"gnota\">Total: {e(m['total'])}{sal}.</p></section>")
    vazio = f'\n<p class="vazio">{VAZIO_GRAF}</p>' if r["vazio"] and r["ordem"] else ""
    return wealth.cartoes_html(r, por) + vazio + f"\n{common.MARCA}"


@common.valor_junto
def gerar_relatorio_graficos(d, tema=None, parte=False, uso=None, com_horas=False, larg=None, ano_ir=None):
    """O Relatório › Gráficos em HTML: a página para ver, ou a parte que vai na tela do app. larg: a largura que um gráfico tem na tela (a
    letra sai sempre com 12 px)."""
    tema = tema if tema in ("claro", "escuro") else d["ajustes"].get("tema") if d["ajustes"].get("tema") in ("claro", "escuro") else None
    try:
        larg = max(200, min(1600, int(larg)))
    except (TypeError, ValueError):
        larg = graficos.W
    r = dados_relatorio_graficos(d, uso=uso, com_horas=com_horas, ano_ir=ano_ir, W=larg, letra=graficos.LETRA)
    e = html.escape
    cabecalho = (f'<header class="cab">{common.ICONE_SVG}<div><div class="app"><span class="wm">Gerenc<b>IA</b></span> · finanças</div>'
                 f'<h1>Relatório</h1><p>{e(r["contagem"])} · {r["gerado"]}</p></div></header>')
    claro = f"--at:{r['cor_letra']};" "--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22;--mut:#5b6573;--linha:#e3e7ec;--linha2:#eef1f4;--borda:#d6dbe2;--seg:#e9edf1"
    escuro = "--at:var(--a);--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);--fg:#e8edf3;--mut:#9aa6b4;--linha:#2a3340;--linha2:#1f2732;--borda:#334051;--seg:#0b0f14"
    corpo = cabecalho + "\n" + _parte_graficos(r, e)
    if parte:
        ir = r["imposto"] or {}
        escolhas = {"pdf": nome_relatorio_graficos(), "cartoes": r["cartoes"], "ano_ir": ir.get("ano"), "anos_ir": ir.get("anos") or []}
        return (f'<style>:host{{display:block;--a:{r["cor"]};{escuro if tema == "escuro" else claro};color:var(--fg);'
                f'font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}\n*{{box-sizing:border-box}}\n'
                f'{wealth.CSS_RELATORIO}\n{CSS_GRAF}</style><div class="relatorio{" escuro" if tema == "escuro" else ""}" '
                f'data-escolhas="{e(json.dumps(escolhas, ensure_ascii=False))}">{corpo}\n</div>').encode("utf-8")
    script_tema = "" if tema else """<script>try{var h=parent!==window?parent.document.querySelector('home-assistant'):null,m=h&&h.hass&&h.hass.themes?h.hass.themes.darkMode:null;
if(typeof m==='boolean')document.documentElement.setAttribute('data-theme',m?'dark':'light')}catch(e){}</script>"""
    attr_tema = {"claro": ' data-theme="light"', "escuro": ' data-theme="dark"'}.get(tema, "")
    return f"""<!doctype html><html lang="pt-BR"{attr_tema}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Relatório · GerencIA</title>{script_tema}<script src="ha-theme.js"></script>
<style>
:root{{--a:{r['cor']};{claro};color-scheme:light}}
:root[data-theme="dark"]{{{escuro};color-scheme:dark}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{{escuro};color-scheme:dark}}}}
:root[data-theme="dark"] main{{--ruim:#ff7b72;--bom:#3fb950}}
@font-face{{font-family:Barlow;font-weight:400;src:url(fonts/barlow-400.woff2) format("woff2")}}
@font-face{{font-family:Barlow;font-weight:600;src:url(fonts/barlow-600.woff2) format("woff2")}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url(fonts/barlow-condensed-700.woff2) format("woff2")}}
*{{box-sizing:border-box}}
body{{font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:20px 16px 48px}}
main{{max-width:860px;margin:0 auto}}
.barra{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:18px}}
.barra a{{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font:inherit;font-size:14px;font-weight:600;padding:8px 10px;border-radius:12px;border:1px solid var(--borda);background:var(--card);color:var(--fg);text-decoration:none}}
.barra a.pri{{background:var(--a);border-color:transparent;color:#0b0f14}}
{wealth.CSS_RELATORIO}
{CSS_GRAF}
@media print{{:root,:root[data-theme],:root:not([data-theme="light"]){{{claro};--bg:#fff;color-scheme:light}} .barra{{display:none}} body{{padding:0}} section,.marca{{break-inside:avoid-page}}}}
</style></head><body><main>
<div class="barra"><a href="./" onclick="if(history.length>1){{history.back();return false}}">{common.svg_rel("back")}<span>Voltar</span></a><a class="pri" href="relatorio-graficos.pdf" download="{nome_relatorio_graficos()}" onclick="{common.BAIXAR}">{common.svg_rel("download")}<span>Baixar PDF</span></a></div>
{corpo}
</main></body></html>""".encode("utf-8")


def gerar_relatorio_graficos_pdf(d, uso=None, com_horas=False, ano_ir=None):
    """O mesmo relatório em PDF (A4 deitada, sempre claro): o cabeçalho, os números e os gráficos em duas colunas."""
    doc = pdf.Documento("Relatório · GerencIA", deitada=True)
    M, W, FIM = 36, doc.largura_pagina - 72, doc.altura_pagina - 62
    DIR, COLW, GAP = M + W, (W - 24) / 2, 24
    r = dados_relatorio_graficos(d, uso=uso, com_horas=com_horas, ano_ir=ano_ir, W=COLW, letra=graficos.LETRA_PDF)
    TXT, MUT, LIN = common.PDF_TXT, common.PDF_MUT, common.PDF_LIN
    COR, LETRA = pdf.cor_rgb(r["cor"]), pdf.cor_rgb(r["cor_letra"])

    def tom(a):
        return tuple(1 - a * (1 - c) for c in COR)

    y = [common._pdf_cartao(doc, M, W, COR, LETRA, "Relatório", f"{r['contagem']} · {r['gerado']}")]

    def folha_nova():
        doc.nova_pagina()
        with doc.artifact():
            doc.texto(M, 42, "Relatório · GerencIA", 9, False, MUT)
        y[0] = 72

    def numeros():
        if y[0] + 62 > FIM:
            folha_nova()
        larg = (W - 10 * (len(r["resumo"]) - 1)) / len(r["resumo"])
        for k, (n, v) in enumerate(r["resumo"]):
            x = M + k * (larg + 10)
            doc.retangulo(x, y[0], larg, 62, borda=tom(0.45) if k == 0 else LIN, fundo=tom(0.12) if k == 0 else None, raio=8)
            doc.icone_quadro(x + 12, y[0] + 9, 17, common.ICONES_REL[common.IC_RESUMO.get(n, "trend")], LETRA, tom(0.24 if k == 0 else 0.14))
            with doc.tag("P"):
                doc.texto(x + 35, y[0] + 21, pdf.cortar(n, larg - 47, 8.5), 8.5, False, MUT)
                doc.texto(x + 12, y[0] + 49, pdf.cortar(v, larg - 24, 15, True), 15, True, TXT)
        y[0] += 84
    S_RUIM, S_BOM = pdf.cor_rgb(chart_output.PDF_COR["ruim"]), pdf.cor_rgb(chart_output.PDF_COR["bom"])

    ALTO = FIM - 72  # o que cabe numa folha

    def alto(b):
        txt, nota = pdf.quebrar(b["texto"], COLW, 9) if b["texto"] else [], pdf.quebrar(b["nota"], COLW, 7.5) if b["nota"] else []
        if b.get("aneis"):
            corpo = sum(74 + c["faturas"]["h"] + 8 + (c["historico"]["h"] if c["historico"] else 0) + 10 for c in b["aneis"])
        else:
            corpo = 16 if b["vazio"] else b["desenho"]["h"] + (16 if b["legenda"] else 0)
        return 36 + (12 * len(txt) + 2 if txt else 0) + corpo + 10 * len(nota) + 24

    def em_partes(b):
        """Os Cartões que não cabem numa folha, em partes que cabem. A nota vai com a última."""
        if not b.get("aneis") or alto(b) <= ALTO:
            return [b]
        out, resto = [], list(b["aneis"])
        while resto:
            p = dict(b, aneis=[resto.pop(0)], nota="" if resto else b["nota"])
            if out:
                p.update(titulo=b["titulo"] + " (continuação)", texto="", sinal="neutro")
            while resto:
                mais = dict(p, aneis=p["aneis"] + resto[:1], nota="" if resto[1:] else b["nota"])
                if alto(mais) > ALTO:
                    break
                p, resto = mais, resto[1:]
            out.append(p)
        return out

    def bloco(b, x, y0):
        doc.icone_quadro(x, y0 - 13, 18, common.ICONES_REL.get(b["ic"], common.ICONES_REL["trend"]), LETRA, tom(0.14))
        doc.texto(x + 25, y0, b["titulo"], 12.5, True, TXT, tag="H2")
        if b["sinal"] in SINAL_REL:
            doc.texto(x + COLW, y0, SINAL_REL[b["sinal"]], 9.5, True, S_RUIM if b["sinal"] == "ruim" else S_BOM, "direita")
        yy = y0 + 6
        doc.linha(x, yy, x + COLW, yy, COR, 1.4)
        yy += 16
        if b["texto"]:
            doc.begin("P")
            for t in pdf.quebrar(b["texto"], COLW, 9):
                doc.texto(x, yy, t, 9, False, TXT)
                yy += 12
            doc.end()
            yy += 2
        if b.get("aneis"):
            for c in b["aneis"]:
                doc.texto(x + 76, yy + 28, pdf.cortar(c["nome"], COLW - 80, 10.5, True), 10.5, True, TXT, tag="H3")
                if c["anel"]:
                    chart_output.no_pdf(doc, c["anel"], x, yy, r["cor"], f"{c['nome']}: {calc.fmt_pct(c['pct'])}% do limite")
                det = f"{calc.fmt_brl(c['usado'], 0)} de {calc.fmt_brl(c['limite'], 0)}" if c["limite"] else "Sem limite cadastrado"
                doc.texto(x + 76, yy + 42, det, 9, False, MUT)
                yy += 74
                chart_output.no_pdf(doc, c["faturas"], x, yy, r["cor"], f"Faturas de {c['nome']}")
                yy += c["faturas"]["h"] + 8
                if c["historico"]:
                    chart_output.no_pdf(doc, c["historico"], x, yy, r["cor"], f"Uso do limite de {c['nome']}")
                    yy += c["historico"]["h"]
                yy += 10
        elif b["vazio"]:
            doc.texto(x, yy + 8, pdf.cortar(b["vazio"], COLW, 9.5), 9.5, False, MUT)
            yy += 16
        else:
            chart_output.no_pdf(doc, b["desenho"], x, yy, r["cor"], b["titulo"])
            yy += b["desenho"]["h"]
            if b["legenda"]:
                lx = x
                for c, t in b["legenda"]:
                    cor = chart_output.calc_rgb(r["cor"] if c.rstrip("~") == "a" else chart_output.PDF_COR.get(c) or chart_output.CORES_FIXAS.get(c) or "#888888")
                    if c.endswith("~"):
                        cor = tuple(1 - 0.45 * (1 - k) for k in cor)
                    doc.retangulo(lx, yy + 4, 8, 8, fundo=cor, raio=2)
                    with doc.artifact():  # a legenda das cores
                        doc.texto(lx + 12, yy + 11, t, 8.5, False, MUT)
                    lx += 24 + pdf.largura(t, 8.5)
                yy += 16
        doc.begin("P")
        for t in pdf.quebrar(b["nota"], COLW, 7.5) if b["nota"] else []:
            doc.texto(x, yy + 8, t, 7.5, False, MUT)
            yy += 10
        doc.end()

    def cab(x, y0, ic, titulo, larg):
        doc.icone_quadro(x, y0 - 13, 18, common.ICONES_REL[ic], LETRA, tom(0.14))
        doc.texto(x + 25, y0, titulo, 12.5, True, TXT, tag="H2")
        doc.linha(x, y0 + 6, x + larg, y0 + 6, COR, 1.4)

    def fluxo(x, y0):  # a tabela do Fluxo de caixa mensal, com o saldo no fim de cada mês (o Saldo em caixa)
        cab(x, y0, "fluxo", "Fluxo de caixa mensal", COLW)
        yy = y0 + 24
        cols = [(x + 4, "Mês", "esquerda"), (x + COLW * 0.38, "Entrou", "direita"), (x + COLW * 0.58, "Saiu", "direita"),
                (x + COLW * 0.78, "Sobrou", "direita"), (x + COLW - 4, "Saldo", "direita")]
        doc.begin("Table")
        with doc.tag("TR", cell="TH"):
            for cx, t, al in cols:
                doc.texto(cx, yy, t, 8, True, MUT, al)
        for linha in r["fluxo"]:
            yy += 16
            doc.begin("TR")
            for (cx, _, al), v in zip(cols, linha):
                t = v if isinstance(v, str) else calc.fmt_brl(v, 0)
                doc.texto(cx, yy, t, 9, False, S_RUIM if t.startswith("−") else TXT, al)
            doc.end()
        doc.end()
        doc.texto(x, yy + 18, "Os meses fechados, pela data do caixa (os aportes contam como sobra); o saldo em caixa no fim de cada um.", 7.5, False, MUT)

    LIN_H = int((ALTO - 60) // 16)  # as linhas da tabela das horas que cabem numa folha

    def tabela_horas(m, ini, x, y0):  # O apontamento das horas de um mês; Em partes, se passa da folha
        cab(x, y0, "clock", f"Horas de {m['mes']}" + (" (continuação)" if ini else ""), COLW)
        yy = y0 + 24
        lugar = {"Dia": (x + 4, 0.22), "Horário": (x + COLW * 0.24, 0.42), "Horas": (x + COLW * 0.78, 0), "Observação": (x + COLW * 0.81, 0.19)}
        cols = [(k, t, *lugar[t]) for k, t in colunas_horas(m)]
        doc.begin("Table")
        with doc.tag("TR", cell="TH"):
            for _, t, cx, _ in cols:
                doc.texto(cx, yy, t, 8, True, MUT, "direita" if t == "Horas" else "esquerda")
        for linha in m["linhas"][ini:ini + LIN_H]:
            yy += 16
            doc.begin("TR")
            for k, t, cx, frac in cols:
                if t == "Horas":
                    doc.texto(cx, yy, linha[k], 9, False, TXT, "direita")
                else:
                    doc.texto(cx, yy, pdf.cortar(linha[k], COLW * frac - 6, 9), 9, False, TXT)
            doc.end()
        doc.end()
        if ini + LIN_H >= len(m["linhas"]):
            sal = f" · {m['salario']} no salário" if m["salario"] else ""
            doc.texto(x, yy + 18, f"Total: {m['total']}{sal}.", 8.5, True, TXT)

    # O Imposto de renda, em partes que cabem na folha; a nota vai com a última
    ir_linhas = [(t, a, b, v, 28 if b else 24 if t == "pessoa" else 18) for t, a, b, v in income_tax.linhas(r["imposto"])] if r["imposto"] else []
    ir_notas = [q for n in income_tax.notas(r["imposto"]) for q in pdf.quebrar(n, COLW, 7.5)] if r["imposto"] else []
    ir_partes, soma = [], 0
    for x in ir_linhas:
        if not ir_partes or soma + x[4] > ALTO - 60 - 10 * len(ir_notas):
            ir_partes.append([])
            soma = 0
        ir_partes[-1].append(x)
        soma += x[4]

    def tabela_ir(k, x, y0):
        cab(x, y0, "receipt", f"{TIT_IR} {r['imposto']['ano'] + 1}" + (" (continuação)" if k else ""), COLW)
        yy = y0 + 10
        for t, a, b, v, h in ir_partes[k]:
            forte = t == "pessoa"
            doc.begin("H3" if forte else "P")
            doc.texto(x + 4, yy + (18 if forte else 13), pdf.cortar(a, COLW - 90, 10.5 if forte else 9, forte), 10.5 if forte else 9 if t == "item" else 8, forte, MUT if t == "nota" else TXT)
            if b:
                doc.texto(x + 4, yy + 23, pdf.cortar(b, COLW - 90, 7.5), 7.5, False, MUT)
            if v:
                doc.texto(x + COLW - 4, yy + (18 if forte else 13), v, 10.5 if forte else 9, forte, TXT, "direita")
            doc.end()
            yy += h
        doc.begin("P")
        for q in ir_notas if k == len(ir_partes) - 1 else []:
            doc.texto(x, yy + 14, q, 7.5, False, MUT)
            yy += 10
        doc.end()

    # os gráficos, o Fluxo, o Saldo em caixa, a Evolução e as horas em duas colunas, na ordem da tela (a da casa, sem os escondidos); o par que não
    # cabe vai para a página seguinte, e os números, na largura toda, separam os pares
    por = {b["id"]: [(alto(p), lambda x, y0, b=p: bloco(b, x, y0)) for p in em_partes(b)] for b in r["blocos"] + r["fim"]}
    por["fluxo"] = [(60 + 16 * len(r["fluxo"]), fluxo)]
    por["imposto"] = [(40 + sum(x[4] for x in p) + (10 * len(ir_notas) if k == len(ir_partes) - 1 else 0), lambda x, y0, k=k: tabela_ir(k, x, y0)) for k, p in enumerate(ir_partes)]
    por["apontamento"] = [(60 + 16 * len(m["linhas"][k:k + LIN_H]), lambda x, y0, m=m, k=k: tabela_horas(m, k, x, y0))
                          for m in r["horas"] for k in range(0, max(1, len(m["linhas"])), LIN_H)]

    def pares(itens):
        while itens:
            par, itens = itens[:2], itens[2:]
            h = max(a for a, _ in par)
            if y[0] + h > FIM:
                folha_nova()
            for k, (_, desenhar) in enumerate(par):
                desenhar(M + k * (COLW + GAP), y[0] + 14)
            y[0] += h + 6
    juntos = []
    for cartao in r["ordem"]:
        if cartao == "g_resumo":
            pares(juntos)
            juntos = []
            numeros()
        else:
            juntos += por[cartao]
    pares(juntos)
    if r["vazio"] or not r["ordem"]:
        doc.texto(M, y[0] + 14, VAZIO_GRAF if r["ordem"] else wealth.SEM_CARTOES, 10.5, False, MUT)
    pdf_parts.pe(doc, M, DIR, COR, LETRA, 30)
    return doc.bytes()
