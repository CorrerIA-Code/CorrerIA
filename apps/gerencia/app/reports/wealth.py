"""O Relatório de patrimônio, em HTML e em PDF."""
from shared import pdf_parts
import html
import json
from shared import pdf
from datetime import date, datetime

from services import house_goods
from services import calc
from services import financing
from integrations import apps
from reports import common
import settings

# ---------------------------------------------------------------- relatório

def assets_report(d):
    """Os itens do InventarIA para o relatório, quando Bens no InventarIA está ligado: {"itens", "categorias", "aviso"}.
    Instalado mas sem responder: sem itens, com o aviso; não instalado: nada (como no Início)."""
    if d["ajustes"].get("bens") is False or not apps.ASSETS.connection():
        return None
    try:
        data = apps.ASSETS.read()
    except Exception as e:  # noqa: BLE001
        settings.log("Bens no relatório:", e)
        return {"itens": [], "categorias": {}, "aviso": "Não consegui ler o InventarIA: os bens da casa ficaram de fora."}
    return {"itens": house_goods.items_today(data, d["ajustes"]), "categorias": data.get("categorias") or {}, "aviso": house_goods.notice_sentence(data)}


INVEST_COLUMNS = ["Investimento", "Banco", "Rendimento", "Vencimento"]
ASSET_COLUMNS = ["Bem", "Cômodo", "Por ano", "Informado em"]


# A frase dos Gráficos com tudo escondido
NO_CARDS = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."


def rel_cards(d, tab, has):
    """Os cartões de uma aba do Relatório, pelo calc.REL_CARTOES: cartoes, os que têm o que mostrar (tem: os ids), para a
    janela da tela; ordem, os que aparecem na página e no PDF, na ordem da casa e sem os escondidos."""
    return {"cartoes": [x for x in calc.REL_CARDS[tab] if x in has],
            "ordem": [x for x in calc.report_to_show(d["ajustes"], tab) if x in has]}


def report_data(d, now=None, inventaria=None, show_detail=False, user_id=""):
    """O que vai no Relatório de patrimônio, na página e no PDF: a casa toda. O patrimônio é o mesmo do Início; o dinheiro de terceiros fica
    à parte. inventaria: os itens do InventarIA, que entram em Bens junto com os daqui. detalhar: os bens um por um; sem ele, uma linha
    para os imóveis e outra para os outros bens. usuario: o nome de quem abriu, para os investimentos sem conta num banco com várias
    pessoas."""
    ind = d["indices"]
    fix_up = calc.fix_values(d)
    banks = {b.get("id"): b for b in d["bancos"]}
    invs = d["investimentos"]
    vh = {id(i): calc.today_value(i, ind, fix_up) for i in invs}
    # quanto muda por mês e o valor em 1 e em 5 anos (com as taxas de hoje, sem aportes, antes do IR)
    fut = {id(i): {"mes": calc.value_at(i, ind, 1 / 12, fix_up) - calc.value_at(i, ind, 0, fix_up),
                   "ano1": calc.value_at(i, ind, 1, fix_up), "ano5": calc.value_at(i, ind, 5, fix_up)} for i in invs}
    is_asset = lambda i: i.get("tipo") == "bens"  # noqa: E731
    my_one = lambda i: i.get("titular") != "terceiros"  # noqa: E731
    cat_names = dict(house_goods.DEFAULT_NAMES, **((inventaria or {}).get("categorias") or {}))

    def inv_row(inv, asset_data=True):
        due_d = calc.parse_data(inv.get("vencimento"))
        if is_asset(inv):  # um bem cadastrado aqui (um carro, um terreno…): a categoria no lugar do tipo; a data só em Bens
            ps = inv.get("partes") if isinstance(inv.get("partes"), list) else []
            cat = f"{len(ps)} categorias" if len(ps) > 1 else cat_names.get((ps[0].get("categoria") if ps else inv.get("categoria_bem")) or "outros", "Outros")
            dv = calc.parse_data(inv.get("data_valor"))
            return {"nome": inv.get("nome", ""), "tipo": cat, "banco": "", "pessoa": "", "rendimento": calc.rate_label(inv),
                    "vencimento": dv.strftime("%d/%m/%Y") if dv and asset_data else "", "valor": vh[id(inv)], **fut[id(inv)]}
        bank, person = calc.bank_and_person(inv, d["bancos"], user_id)  # de quem é a conta, num banco com várias pessoas
        return {"nome": inv.get("nome", ""), "tipo": calc.KINDS.get(inv.get("tipo"), ""), "banco": bank, "pessoa": person,
                "rendimento": calc.rate_label(inv),
                "vencimento": due_d.strftime("%d/%m/%Y") if due_d else ("Diária" if inv.get("liquidez") == "diaria" else ""),
                "valor": vh[id(inv)], **fut[id(inv)]}

    def home_row(it):
        h, t = it["hoje"], it["taxa"] / 100
        dv = calc.parse_data(it.get("valor_em"))
        return {"nome": it["nome"], "tipo": it["categoria_nome"], "banco": it["comodo_nome"], "pessoa": "",
                "rendimento": calc.rate_label({"indexador": "deprecia", "taxa": it["taxa"]}),
                "vencimento": dv.strftime("%d/%m/%Y") if dv else "", "valor": h,
                "mes": h * ((1 - t) ** (1 / 12) - 1), "ano1": h * (1 - t), "ano5": h * (1 - t) ** 5}

    def section(title, rows, columns, card):  # cartao: o id dela na Ordem dos cartões
        rows = sorted(rows, key=lambda l: -l["valor"])
        return {"id": card, "titulo": title, "colunas": columns, "linhas": rows, "total": sum(l["valor"] for l in rows),
                **{k: sum(l[k] for l in rows) for k in ("mes", "ano1", "ano5")}}

    sections = []
    yours = [i for i in invs if my_one(i) and not is_asset(i)]
    if yours:
        sections.append(section("Seu dinheiro", [inv_row(i) for i in yours], INVEST_COLUMNS, "dinheiro"))
    home_items = (inventaria or {}).get("itens") or []
    of_home = [home_row(it) for it in home_items]
    my_assets = [i for i in invs if my_one(i) and is_asset(i)]
    your_assets = [inv_row(i) for i in my_assets] + of_home
    # cada pedaço de bem (um item do InventarIA, um bem daqui ou uma parte dele): de quem é (para contar), categoria,
    # valor de hoje e a taxa da categoria; dá o resumo em duas linhas (imóveis e os outros bens)
    chunks = [(("c", k), it["categoria"], it["hoje"], it["taxa"]) for k, it in enumerate(home_items)]
    chunks += [(("i", k), p["categoria"], p["valor"], p["taxa"]) for k, inv in enumerate(my_assets) for p in calc.parts_today(inv, ind, fix_up)]
    has_properties = any(c == "imoveis" and v > 0 for _, c, v, _ in chunks)
    if your_assets:
        assets_title = "Bens e imóveis" if has_properties else "Bens"
        if show_detail:
            sections.append(section(assets_title, your_assets, ASSET_COLUMNS, "bens"))
        else:
            summarized_ones = []
            for name, of_properties in (("Imóveis", True), ("Bens", False)):
                ps = [x for x in chunks if (x[1] == "imoveis") == of_properties]
                if not ps:
                    continue
                v = sum(x[2] for x in ps)
                proj = {k: sum(x[2] * (1 - x[3] / 100) ** years for x in ps) for k, years in (("ano1", 1), ("ano5", 5))}
                month = sum(x[2] * ((1 - x[3] / 100) ** (1 / 12) - 1) for x in ps)
                n = len({x[0] for x in ps})
                var = (proj["ano1"] / v - 1) * 100 if v else 0  # quanto o grupo muda num ano, em %
                label_text = "mantém o valor" if abs(var) < 0.005 else f"{'valoriza' if var > 0 else 'perde'} {calc.fmt_pct(round(abs(var), 1))}% a.a."
                summarized_ones.append({"nome": name, "tipo": f"{n} {'item' if n == 1 else 'itens'}", "banco": "", "pessoa": "", "rendimento": label_text,
                                  "vencimento": "", "valor": v, "mes": month, **proj})
            sections.append(section(assets_title, summarized_ones, ["Bem", "", "Por ano", ""], "bens"))
    groups = {}
    for inv in invs:
        if not my_one(inv):
            groups.setdefault(calc.owner(inv), []).append(inv)
    for p in sorted(groups, key=str.lower):
        sections.append(section(f"De {p}", [inv_row(i, False) for i in groups[p]], INVEST_COLUMNS, "terceiros"))

    by_bank = {}
    for inv in invs:
        if not is_asset(inv):
            name = banks.get(inv.get("banco"), {}).get("nome", "Sem banco")
            by_bank[name] = by_bank.get(name, 0) + vh[id(inv)]
    total_banks = sum(by_bank.values())
    invested = sum(vh[id(i)] for i in yours)
    v_assets = sum(l["valor"] for l in your_assets)
    trd = sum(vh[id(i)] for i in invs if not my_one(i))
    # com Corrigir valores pelo rendimento desligado, o valor de hoje é o último informado (sem estimar pelos índices)
    footer = (f"Valores de hoje estimados a partir do último valor informado e dos índices: CDI {calc.fmt_pct(calc.num(ind.get('cdi')))}% a.a., "
              f"Selic {calc.fmt_pct(calc.num(ind.get('selic')))}% a.a., IPCA {calc.fmt_pct(calc.num(ind.get('ipca')))}% em 12 meses."
              if fix_up else "Valores de hoje: o último valor informado de cada investimento.") + " Antes do imposto de renda."
    with_assets = ([("Investido", invested)] if invested else []) + [("Bens", v_assets)] if v_assets else []
    # quem não guarda dinheiro de outras pessoas não vê um «De terceiros R$ 0,00»
    should = financing.missing_total(d)  # O que falta dos financiamentos sai do patrimônio
    if should:
        with_assets = (with_assets or [("Investido", invested)]) + [("Falta pagar", should)]
    summary = [("Patrimônio", invested + v_assets - should)] + with_assets + ([("De terceiros", trd)] if trd else [])
    return {"gerado": (now or datetime.now()).strftime("%d/%m/%Y às %H:%M"),
            "quantidade": sum(1 for i in invs if not is_asset(i)), "n_bens": sum(1 for i in invs if is_asset(i)) + len(of_home),
            "total": total_banks, "resumo": summary, "secoes": sections, "rodape": footer, **calc.colors(d["ajustes"]),
            "bancos": [(n, v, v / total_banks * 100 if total_banks else 0) for n, v in sorted(by_bank.items(), key=lambda x: -x[1])],
            "aviso": (inventaria or {}).get("aviso") or "",
            "detalhar": bool(show_detail), "tem_bens": bool(your_assets), "tem_imoveis": has_properties,
            "vazio": "Nenhum investimento cadastrado.",
            **rel_cards(d, "patrimonio", {"p_resumo", *(s["id"] for s in sections), *(["bancos"] if by_bank else [])})}


def _countdown(r):
    """30 investimentos em 3 bancos · 12 bens"""
    nb = sum(1 for n, _, _ in r["bancos"] if n != "Sem banco")
    parts = [_n_invest(r["quantidade"]) + (f" em {nb} banco{'' if nb == 1 else 's'}" if nb else "")] if r["quantidade"] or not r["n_bens"] else []
    if r["n_bens"]:
        parts.append(f"{r['n_bens']} {'bem' if r['n_bens'] == 1 else 'bens'}")
    return " · ".join(parts)


def _n_invest(n):
    return f"{n} investimento{'' if n == 1 else 's'}"


def report_name():
    """patrimonio-AAAA-MM-DD.pdf"""
    return f"patrimonio-{date.today().isoformat()}.pdf"


def report_notes(r, no_pdf=False):
    """As notas do pé: como as colunas são calculadas (as de 1 e de 5 anos, só o PDF tem) e de onde vêm os valores."""
    notes_list, goes = [], set(r["ordem"])  # A nota sai com o cartão dela; com tudo escondido, nenhuma
    if not goes:
        return []
    if no_pdf and goes & {"dinheiro", "bens", "terceiros"}:
        notes_list.append("Por mês, em 1 ano e em 5 anos: com as taxas de hoje, sem novos aportes e reaplicando o que vence.")
    if r["tem_bens"] and goes & {"p_resumo", "bens"}:
        notes_list.append("Bens: perdem ou ganham por ano a taxa da categoria (Configurações › Opções), contada desde a data informada.")
    return [*notes_list, r["rodape"]]


# O visual do relatório (o cabeçalho, os números, as seções, as notas e a marca), o mesmo na página e na tela do app (o relatório é uma tela do app,
# com a parte da página dentro dela)
CSS_REPORT = """.header{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--rule-line);border-left:6px solid var(--a);border-radius:16px;padding:16px 18px;margin-bottom:18px}
.header .ic{width:52px;height:52px;flex:none}
.header .app{font:600 13.5px/1.2 Barlow,sans-serif;color:var(--mut)}
.header .app .wm{font:700 19px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg);letter-spacing:.01em}
.header .app .wm b{color:var(--at)}
.header h1{font:700 30px/1.05 "Barlow Condensed",Barlow,sans-serif;margin:4px 0;letter-spacing:-.01em}
.header p{margin:0;color:var(--mut);font-size:13.5px}
.overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:18px;margin-bottom:0}
.overview div{display:grid;grid-template-columns:30px minmax(0,1fr);gap:6px 10px;align-items:center;background:var(--card);border:1px solid var(--rule-line);border-radius:12px;padding:10px 12px}
.overview div > b{grid-column:1/-1;display:block;font:700 26px/1.1 "Barlow Condensed",Barlow,sans-serif;font-variant-numeric:tabular-nums}
.overview .rt{min-width:0;font-size:14px;font-weight:600;line-height:1.2;color:var(--fg);overflow-wrap:anywhere}
.overview div > b.long{font-size:21px}
.overview div.with-ring{grid-template-columns:30px minmax(0,1fr) auto}
.overview .with-ring .rt{grid-column:2/-1}
.overview .with-ring > b{grid-column:1/3}
.overview .with-ring > .progress-ring{grid-column:3;grid-row:2}
.progress-ring{position:relative;width:44px;height:44px;flex:none;display:inline-grid;place-items:center}
.progress-ring svg{position:absolute;inset:0;width:100%;height:100%;transform:rotate(-90deg)}
.progress-ring circle{fill:none;stroke-width:3.6}
.progress-ring .a-bg{stroke:var(--rule-line)}
.progress-ring .a-fg{stroke:var(--a);stroke-linecap:round}
.progress-ring.ok .a-fg{stroke:#1a7f37}
.progress-ring b{font:700 13px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg);font-variant-numeric:tabular-nums;white-space:nowrap}
.progress-ring.long{width:52px;height:52px}
.progress-ring.long b{font-size:12px}
.empty-text,.notice{color:var(--mut)}
.empty-text{margin:20px 0}
.notice{margin:10px 0 0;font-size:13px}
section{background:var(--card);border:1px solid var(--rule-line);border-radius:16px;padding:6px 16px 10px;margin-top:18px}
.header + section,.header + .secoes > section:first-child,.header + .notice{margin-top:0}
.secoes + .overview,section + .overview,.notice + .overview{margin-top:18px}
h2{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 12px;border-bottom:2px solid var(--a);padding:8px 0 6px;margin:0 0 4px}
h2 span,h2 b{font:700 20px/1.2 "Barlow Condensed",Barlow,sans-serif}
h2 > span:first-child{display:inline-flex;align-items:center;gap:10px}
.hic{display:inline-grid;place-items:center;flex:none;width:30px;height:30px;border-radius:9px;background:color-mix(in srgb,var(--a) 22%,transparent);color:var(--fg)}
.hic .i{width:17px;height:17px}
.meter-bar .i{width:18px;height:18px;flex:none}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;color:var(--mut);font-weight:600;font-size:13px;padding:8px 6px;border-bottom:1px solid var(--rule-line)}
td{padding:9px 6px;border-bottom:1px solid var(--rule-line-2);vertical-align:top}
tr:last-child td{border-bottom:0}
td small{display:block;color:var(--mut);font-size:12.5px}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.notes{color:var(--mut);font-size:12px;margin-top:22px}
.notes p{margin:0 0 4px}
.brand-mark{display:flex;align-items:center;justify-content:center;gap:12px;margin-top:28px;padding-top:20px;border-top:1px solid var(--rule-line)}
.bolt{display:grid;place-items:center;width:34px;height:34px;flex:none;border-radius:11px;background:var(--a);transform:rotate(-8deg);box-shadow:0 8px 18px -10px var(--a)}
.bolt svg{width:19px;height:19px;fill:#0b0f14}
.brand-mark .name{display:block;font:700 20px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg)}
.brand-mark .name i{font-style:normal;color:var(--at)}
.brand-mark small{display:block;margin-top:4px;color:var(--mut);font-size:10.5px;font-weight:600;letter-spacing:.14em;text-transform:uppercase}
.bm{display:none}
@media (max-width:600px){.invest th:nth-child(2),.invest td:nth-child(2),.invest th:nth-child(4),.invest td:nth-child(4){display:none} .bm{display:inline}}
main,.report{container-type:inline-size}
section{container-type:inline-size}
.scroll{overflow-x:auto}
@container (max-width:340px){table{font-size:13px}th{font-size:12px}th,td{padding-left:4px;padding-right:4px}th:first-child,td:first-child{padding-left:0}th:last-child,td:last-child{padding-right:0}.rs{display:none}}
@container (max-width:600px){.invest th:nth-child(2),.invest td:nth-child(2),.invest th:nth-child(4),.invest td:nth-child(4){display:none} .bm{display:inline}}
@container (min-width:900px){.secoes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:18px;align-items:stretch}.secoes>section{margin-top:0}.header + .secoes{margin-top:0}}"""
# A grade (.secoes) só fica com duas colunas a partir de 900 px de relatório (a tela do app no computador); a página solta (860 px), o
# celular e o Benefícios e oportunidades ficam com uma. Numa coluna estreita, a tabela esconde o Banco e o Vencimento, como no celular.


def cards_html(r, by, grid=True, notice=""):
    """Os cartões de uma aba na ordem da casa (r["ordem"]). por: {id: o HTML do cartão, ou uma lista (as pessoas, os
    meses)}. As <section> seguidas vão numa .secoes, a grade de duas colunas do computador (grade=False: uma embaixo da
    outra); os números, na largura toda, no lugar deles. aviso: uma linha embaixo dos números (sem eles, no alto)."""
    out, sec = [], []

    def closes():
        if sec:
            out.append(f'<div class="secoes">{"".join(sec)}</div>' if grid else "".join(sec))
            sec.clear()
    if not any(k.endswith("_resumo") for k in r["ordem"]):
        out.append(notice)
    for k in r["ordem"]:
        if k.endswith("_resumo"):
            closes()
            out += [f'<div class="overview">{by[k]}</div>', notice]
        else:
            sec += by[k] if isinstance(by[k], list) else [by[k]]
    closes()
    if r["cartoes"] and not r["ordem"]:
        out.append(f'<p class="empty-text">{NO_CARDS}</p>')
    return "\n".join(x for x in out if x)


@common.value_together
def generate_report(d, theme_name=None, inventaria=None, show_detail=False, user_id="", part=False):
    """O relatório de patrimônio em HTML, para ver; o Baixar PDF leva ao mesmo em PDF, porque o app do Home Assistant no Android não imprime
    a página. tema: "claro" ou "escuro"; sem ele, o de Mais › Aparência e, no automático, o do Home Assistant ou do aparelho. No papel é
    sempre claro. detalhar: os bens um por um; o interruptor da página começa desligado e vai junto no Baixar PDF."""
    theme_name = theme_name if theme_name in ("claro", "escuro") else d["ajustes"].get("tema") if d["ajustes"].get("tema") in ("claro", "escuro") else None
    theme_attr = {"claro": ' data-theme="light"', "escuro": ' data-theme="dark"'}.get(theme_name, "")
    r = report_data(d, inventaria=inventaria, show_detail=show_detail, user_id=user_id)
    e = html.escape

    by = {}
    for s in r["secoes"]:
        rows = "".join(
            # no celular a 2ª coluna (banco ou cômodo) some e vai embaixo do nome (senão o valor fica cortado)
            # e de quem é a conta, embaixo do banco, num banco com conta de mais de uma pessoa
            "<tr><td>{}<small>{}<span class=bm>{}</span></small></td><td>{}{}</td><td>{}</td><td>{}</td><td class=n>{}</td></tr>".format(
                e(l["nome"]), e(l["tipo"]), ((" · " if l["tipo"] else "") + e(l["banco"]) + (" · " + e(l["pessoa"]) if l.get("pessoa") else "")) if l["banco"] else "",
                e(l["banco"]), f"<small>{e(l['pessoa'])}</small>" if l.get("pessoa") else "", e(l["rendimento"]), e(l["vencimento"]), calc.fmt_brl(l["valor"]))
            for l in s["linhas"])
        hdr = "".join(f"<th>{e(c)}</th>" for c in s["colunas"])
        by.setdefault(s["id"], []).append(
            f"<section><h2><span><span class=hic>{common.svg_rel(common.section_icon(s['titulo']))}</span>{e(s['titulo'])}</span><b>{calc.fmt_brl(s['total'])}</b></h2>"
            f"<div class=scroll><table class=invest><thead><tr>{hdr}<th class=n>Valor hoje</th></tr></thead><tbody>" + rows + "</tbody></table></div></section>")
    if r["bancos"]:
        banks_html = "".join(f"<tr><td>{e(n)}</td><td class=n>{calc.fmt_brl(v)}</td><td class=n>{calc.fmt_pct(p)}%</td></tr>"
                              for n, v, p in r["bancos"])
        by["bancos"] = f"""<section><h2><span><span class=hic>{common.svg_rel("bank")}</span>Por banco</span><b>{calc.fmt_brl(r['total'])}</b></h2>
<table><thead><tr><th>Banco</th><th class=n>Valor</th><th class=n>Parte</th></tr></thead><tbody>{banks_html}</tbody></table></section>"""
    by["p_resumo"] = "".join(common.board_summary(n, calc.fmt_brl(v)) for n, v in r["resumo"])
    body = cards_html(r, by, notice=f'<p class="notice">{e(r["aviso"])}</p>' if r["aviso"] else "")
    if not r["secoes"] and r["ordem"]:
        body += f'\n<p class="empty-text">{e(r["vazio"])}</p>'
    notes_list = "".join(f"<p>{e(n)}</p>" for n in report_notes(r))
    detail_label = "Detalhar bens e imóveis" if r["tem_imoveis"] else "Detalhar bens"
    # o Detalhar não empilha páginas: o Voltar (e o do celular) volta direto ao app
    swap = "&".join(([] if r["detalhar"] else ["detalhar=1"]) + ([f"tema={theme_name}"] if theme_name else []))
    detail = (f'<a class="detail" role="switch" aria-checked="{"true" if r["detalhar"] else "false"}" href="relatorio{"?" + swap if swap else ""}"'
               f' onclick="location.replace(this.href);return false">'
               f'<span>{detail_label}</span><i class="sw{" on" if r["detalhar"] else ""}"></i></a>') if r["tem_bens"] else ""
    header = (f'<header class="header">{common.SVG_ICON}<div><div class="app"><span class="wm">Gerenc<b>IA</b></span> · finanças</div>'
                 f'<h1>Relatório</h1>'
                 f'<p>{e(_countdown(r))} · {r["gerado"]}</p></div></header>')

    light = f"--at:{r['cor_letra']};" "--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22;--mut:#5b6573;--rule-line:#e3e7ec;--rule-line-2:#eef1f4;--border:#d6dbe2"
    dark_tone = "--at:var(--a);--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);--fg:#e8edf3;--mut:#9aa6b4;--rule-line:#2a3340;--rule-line-2:#1f2732;--border:#334051"
    # no automático, sem o tema do app: o do Home Assistant (a página abre dentro dele) ou o do aparelho
    if part:
        # A parte que vai dentro da tela do app (num Shadow DOM: o visual fica só dela), no tema do app; o app desenha o alto da tela, o Detalhar e o
        # Baixar PDF, com o que vem em data-escolhas
        choices = {"detalhar": bool(r["detalhar"]), "tem_bens": bool(r["tem_bens"]), "rotulo_det": detail_label, "pdf": report_name(),
                    "cartoes": r["cartoes"], "imoveis": bool(r["tem_imoveis"])}
        return (f'<style>:host{{display:block;--a:{r["cor"]};{dark_tone if theme_name == "escuro" else light};color:var(--fg);'
                f'font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}\n*{{box-sizing:border-box}}\n'
                f'{CSS_REPORT}</style><div class="report" data-escolhas="{e(json.dumps(choices, ensure_ascii=False))}">'
                f'{header}\n{body}\n<div class="notes">{notes_list}</div>\n{common.BRAND}\n</div>').encode("utf-8")
    theme_script = "" if theme_name else """<script>try{var h=parent!==window?parent.document.querySelector('home-assistant'):null,m=h&&h.hass&&h.hass.themes?h.hass.themes.darkMode:null;
if(typeof m==='boolean')document.documentElement.setAttribute('data-theme',m?'dark':'light')}catch(e){}</script>"""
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
/* 1.116.1 (o PADROES.md, «Rolagem fina»): no computador, a rolagem fina, sem as setas, na cor do texto bem clara; no celular, a do aparelho */
@media (hover:hover) and (pointer:fine){{*::-webkit-scrollbar{{width:10px;height:10px}}*::-webkit-scrollbar-track,*::-webkit-scrollbar-corner{{background:transparent}}*::-webkit-scrollbar-thumb{{background:color-mix(in srgb,currentColor 22%,transparent);border:3px solid transparent;border-radius:99px;background-clip:padding-box}}*::-webkit-scrollbar-button{{display:none}}@supports not selector(::-webkit-scrollbar){{*{{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,currentColor 25%,transparent) transparent}}}}}}
body{{font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:20px 16px 48px}}
main{{max-width:860px;margin:0 auto}}
.meter-bar{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:18px}}
.meter-bar a{{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font:inherit;font-size:14px;font-weight:600;padding:8px 10px;border-radius:12px;border:1px solid var(--border);background:var(--card);color:var(--fg);text-decoration:none}}
.meter-bar a.pri{{background:var(--a);border-color:transparent;color:#0b0f14}}
.detail{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:-8px 0 18px;padding:10px 14px;border-radius:12px;border:1px solid var(--rule-line);background:var(--card);color:var(--fg);text-decoration:none;font-weight:600;font-size:14px}}
.detail .sw{{flex:none;width:44px;height:26px;border-radius:13px;background:var(--border);position:relative}}
.detail .sw::after{{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:#fff;transition:left .15s}}
.detail .sw.on{{background:var(--a)}}
.detail .sw.on::after{{left:21px}}
{CSS_REPORT}
@media print{{:root,:root[data-theme],:root:not([data-theme="light"]){{{light};--bg:#fff;color-scheme:light}} .meter-bar,.detail{{display:none}} body{{padding:0}} section,.brand-mark{{break-inside:avoid-page}} .header,section,.overview div{{border-color:#d6dbe2}} .bolt{{box-shadow:none}}}}
</style></head><body><main>
<div class="meter-bar"><a href="./" onclick="if(history.length>1){{history.back();return false}}">{common.svg_rel("back")}<span>Voltar</span></a><a class="pri" href="relatorio.pdf{'?detalhar=1' if r['detalhar'] else ''}" download="{report_name()}" onclick="{common.DOWNLOAD}">{common.svg_rel("download")}<span>Baixar PDF</span></a></div>
{detail}
{header}
{body}
<div class="notes">{notes_list}</div>
{common.BRAND}
</main></body></html>""".encode("utf-8")


def generate_report_pdf(d, inventaria=None, show_detail=False, user_id=""):
    """O mesmo relatório em PDF (A4 deitada, sempre claro): o resumo, os investimentos e os bens (com quanto mudam por mês e o valor em 1 e
    em 5 anos) e a divisão por banco."""
    r = report_data(d, inventaria=inventaria, show_detail=show_detail, user_id=user_id)
    doc = pdf.Document("Relatório · GerencIA", horizontal=True)
    TXT, MUT, LIN, LIN2 = (0.08, 0.10, 0.13), (0.36, 0.40, 0.45), (0.85, 0.87, 0.90), (0.92, 0.93, 0.95)
    COLOR, FONT = pdf.rgb_color(r["cor"]), pdf.rgb_color(r["cor_letra"])

    def hue(a):  # a cor do app clareada (a = quanto da cor fica)
        return tuple(1 - a * (1 - c) for c in COLOR)

    M, W, END = 36, doc.page_width - 72, doc.page_height - 62
    DIR = M + W
    # à esquerda, o texto: investimento (ou bem), banco (ou cômodo), rendimento (ou por ano), vencimento (ou data): (x, largura)
    COLS = [(M + 6, 170), (M + 184, 88), (M + 280, 84), (M + 372, 54)]
    # à direita, os valores (a ponta direita de cada um): valor hoje, por mês, em 1 ano, em 5 anos
    NUM = [DIR - 262, DIR - 182, DIR - 94, DIR - 6]
    VALUES = ["Valor hoje", "Por mês", "Em 1 ano", "Em 5 anos"]
    y = [0]

    def top(first=False, continues=None):
        """O alto da página: na primeira, o cartão com o app (como no ResolvIA); nas outras, uma linha com o nome."""
        if first:
            y[0] = common._pdf_card(doc, M, W, COLOR, FONT, "Relatório", f"{_countdown(r)} · {r['gerado']}")
            return
        with doc.artifact():
            doc.text(M, 42, "Relatório · GerencIA", 9, False, MUT)
            if continues:
                doc.text(M, 68, continues + " (continuação)", 11, True, MUT)
        y[0] = 68
        if continues:
            y[0] += 18

    def table_head(columns):
        doc.rectangle(M, y[0] - 12, W, 19, background=(0.955, 0.962, 0.972), radius=3)
        with doc.tag("TR", cell="TH"):
            for (x, _), t in zip(COLS, columns):
                doc.text(x, y[0], t, 8, True, MUT)
            for x, t in zip(NUM, VALUES):
                doc.text(x, y[0], t, 8, True, MUT, "direita")
        y[0] += 21

    # O nome da seção nunca fica sozinho no pé da folha (vai com o alto da tabela e a primeira linha), e as notas ficam na folha dos últimos dados,
    # com as últimas linhas
    notes_list = [t for n in report_notes(r, True) for t in pdf.break_text(n, W, 8)]
    notes_top = 12 + 11 * len(notes_list)

    def fits(height, title=None, columns=None):
        if y[0] + height > END:
            doc.add_new_page()
            top(False, title)
            if columns:
                with doc.artifact():  # as colunas de novo são só para os olhos
                    table_head(columns)

    def section_title(t, value=None, ic="trend"):
        # O ícone da seção, como na tela (o section_icon), num quadrado na cor do app
        doc.board_icon(M, y[0] - 13, 18, common.REPORT_ICONS.get(ic, common.REPORT_ICONS["trend"]), FONT, hue(0.14))
        doc.text(M + 25, y[0], t, 12.5, True, TXT, tag="H2")
        if value is not None:
            doc.text(DIR, y[0], calc.fmt_brl(value), 12.5, True, TXT, "direita")
        y[0] += 6
        doc.row(M, y[0], DIR, y[0], COLOR, 1.6)
        y[0] += 18

    def values(lin, bold=False):
        for x, v in zip(NUM, (calc.fmt_brl(lin["valor"]), common._brl_sign(lin["mes"]), calc.fmt_brl(lin["ano1"]), calc.fmt_brl(lin["ano5"]))):
            doc.text(x, y[0], v, 9, bold, TXT if bold or v != "—" else MUT, "direita")

    def numbers(last):
        fits(62 + (notes_top if last else 0))
        wid = (W - 10 * (len(r["resumo"]) - 1)) / len(r["resumo"])
        for k, (n, v) in enumerate(r["resumo"]):
            x = M + k * (wid + 10)
            if k == 0:  # o primeiro (o patrimônio) em destaque, na cor do app
                doc.rectangle(x, y[0], wid, 62, border=hue(0.45), background=hue(0.12), radius=8)
            else:
                doc.rectangle(x, y[0], wid, 62, border=LIN, radius=8)
            # O ícone da tela (o IC_SUMMARY) num quadrado na cor do app, o nome ao lado
            doc.board_icon(x + 12, y[0] + 9, 17, common.REPORT_ICONS[common.IC_SUMMARY.get(n, "trend")], FONT, hue(0.24 if k == 0 else 0.14))
            with doc.tag("P"):
                doc.text(x + 35, y[0] + 21, pdf.cut(n, wid - 47, 8.5), 8.5, False, MUT)
                doc.text(x + 12, y[0] + 49, pdf.cut(calc.fmt_brl(v), wid - 24, 15, True), 15, True, TXT)
        y[0] += 88

    def section(s, last):
        end = 24 + (notes_top if last else 0)  # a última linha vai junto com o total
        fits(45 + 26 + (end if len(s["linhas"]) == 1 else 0))
        section_title(s["titulo"], ic=common.section_icon(s["titulo"]))
        doc.begin("Table")
        table_head(s["colunas"])
        for k, l in enumerate(s["linhas"]):
            fits(26 + (end if k == len(s["linhas"]) - 1 else 0), s["titulo"], s["colunas"])
            doc.begin("TR", "TD")
            doc.text(COLS[0][0], y[0], pdf.cut(l["nome"], COLS[0][1], 9.5), 9.5, False, TXT)
            if l["tipo"]:
                doc.text(COLS[0][0], y[0] + 10, pdf.cut(l["tipo"], COLS[0][1], 7), 7, False, MUT)
            doc.end()
            with doc.tag("TD"):
                doc.text(COLS[1][0], y[0], pdf.cut(l["banco"], COLS[1][1], 9), 9, False, TXT)
                if l.get("pessoa"):  # de quem é a conta, embaixo do banco
                    doc.text(COLS[1][0], y[0] + 10, pdf.cut(l["pessoa"], COLS[1][1], 7), 7, False, MUT)
            for (x, w), t, size in zip(COLS[2:], (l["rendimento"], l["vencimento"]), (9, 8.5)):
                doc.text(x, y[0], pdf.cut(t, w, size), size, False, TXT)
            values(l)
            doc.end()
            y[0] += 15
            doc.row(M, y[0], DIR, y[0], LIN2, 0.5)
            y[0] += 11
        # o total da seção, em todas as colunas de valor
        fits(24, s["titulo"], s["colunas"])
        doc.rectangle(M, y[0] - 12, W, 19, background=hue(0.10), radius=3)
        with doc.tag("TR"):
            doc.text(COLS[0][0], y[0], "Total", 9, True, TXT)
            for _ in COLS[1:]:
                doc.text(0, 0, "")
            values({"valor": s["total"], "mes": s["mes"], "ano1": s["ano1"], "ano5": s["ano5"]}, True)
        doc.end()  # a tabela
        y[0] += 28

    def by_bank(last):
        nb, together_list = len(r["bancos"]), min(3, len(r["bancos"]))  # as três últimas vão com as notas, se é o último cartão
        end = notes_top if last else 0
        fits(24 + (24 * nb + end if nb == together_list else 24))
        section_title("Por banco", r["total"], "bank")
        BX, BW = M + 180, W - 180 - 170  # a barra da parte de cada banco
        doc.begin("L")
        for k, (n, v, p) in enumerate(r["bancos"]):
            fits(24 * together_list + end if nb - k == together_list else 24, "Por banco")
            doc.begin("LI", "LBody")
            doc.text(M, y[0], pdf.cut(n, 170, 9.5), 9.5, False, TXT)
            doc.rectangle(BX, y[0] - 6.5, BW, 7, background=LIN2, radius=3.5)
            if p > 0:
                doc.rectangle(BX, y[0] - 6.5, max(7, BW * min(p, 100) / 100), 7, background=COLOR, radius=3.5)
            doc.text(DIR - 58, y[0], calc.fmt_brl(v), 9.5, False, TXT, "direita")
            doc.text(DIR, y[0], f"{calc.fmt_pct(p)}%", 9.5, False, MUT, "direita")
            doc.end(2)
            y[0] += 9
            doc.row(M, y[0], DIR, y[0], LIN2, 0.5)
            y[0] += 15
        doc.end()

    # Na ordem da casa e sem os escondidos, como na tela (o cards_html); o aviso embaixo dos números ou, sem eles, no alto
    def notice():
        if r["aviso"]:
            doc.text(M, y[0] - 8, r["aviso"], 9, False, MUT)
            y[0] += 14
    top(True)
    items = [x for k in r["ordem"] for x in ([s for s in r["secoes"] if s["id"] == k] or [k])]
    y[0] += 0 if items[:1] == ["p_resumo"] else 14  # o nome de uma seção começa mais embaixo que os números
    if "p_resumo" not in items:
        notice()
    for i, x in enumerate(items):
        last = i == len(items) - 1
        if x == "p_resumo":
            y[0] -= 10 if i else 0
            numbers(last)
            notice()
        elif x == "bancos":
            by_bank(last)
            y[0] += 0 if last else 13  # o mesmo vão das outras seções
        else:
            section(x, last)
    if not r["secoes"] or not items:
        doc.text(M, y[0], r["vazio"] if items else NO_CARDS, 10.5, False, MUT)
        y[0] += 20

    y[0] += 10
    doc.begin("P")
    for t in notes_list:
        doc.text(M, y[0], t, 8, False, MUT)
        y[0] += 11
    doc.end()
    pdf_parts.foot(doc, M, DIR, COLOR, FONT, 30)
    return doc.bytes()
