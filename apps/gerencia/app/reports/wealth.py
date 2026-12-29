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

def bens_relatorio(d):
    """Os itens do InventarIA para o relatório, quando Bens no InventarIA está ligado: {"itens", "categorias", "aviso"}.
    Instalado mas sem responder: sem itens, com o aviso; não instalado: nada (como no Início)."""
    if d["ajustes"].get("bens") is False or not apps.BENS.conexao():
        return None
    try:
        dados = apps.BENS.ler()
    except Exception as e:  # noqa: BLE001
        settings.log("Bens no relatório:", e)
        return {"itens": [], "categorias": {}, "aviso": "Não consegui ler o InventarIA: os bens da casa ficaram de fora."}
    return {"itens": house_goods.itens_hoje(dados, d["ajustes"]), "categorias": dados.get("categorias") or {}, "aviso": house_goods.frase_aviso(dados)}


COLUNAS_INVEST = ["Investimento", "Banco", "Rendimento", "Vencimento"]
COLUNAS_BENS = ["Bem", "Cômodo", "Por ano", "Informado em"]


# A frase dos Gráficos com tudo escondido
SEM_CARTOES = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."


def cartoes_rel(d, aba, tem):
    """Os cartões de uma aba do Relatório, pelo calc.REL_CARTOES: cartoes, os que têm o que mostrar (tem: os ids), para a
    janela da tela; ordem, os que aparecem na página e no PDF, na ordem da casa e sem os escondidos."""
    return {"cartoes": [x for x in calc.REL_CARTOES[aba] if x in tem],
            "ordem": [x for x in calc.relatorio_a_mostrar(d["ajustes"], aba) if x in tem]}


def dados_relatorio(d, agora=None, inventaria=None, detalhar=False, usuario=""):
    """O que vai no Relatório de patrimônio, na página e no PDF: a casa toda. O patrimônio é o mesmo do Início; o dinheiro de terceiros fica
    à parte. inventaria: os itens do InventarIA, que entram em Bens junto com os daqui. detalhar: os bens um por um; sem ele, uma linha
    para os imóveis e outra para os outros bens. usuario: o nome de quem abriu, para os investimentos sem conta num banco com várias
    pessoas."""
    ind = d["indices"]
    corrigir = calc.corrige_valores(d)
    bancos = {b.get("id"): b for b in d["bancos"]}
    invs = d["investimentos"]
    vh = {id(i): calc.valor_hoje(i, ind, corrigir) for i in invs}
    # quanto muda por mês e o valor em 1 e em 5 anos (com as taxas de hoje, sem aportes, antes do IR)
    fut = {id(i): {"mes": calc.valor_em(i, ind, 1 / 12, corrigir) - calc.valor_em(i, ind, 0, corrigir),
                   "ano1": calc.valor_em(i, ind, 1, corrigir), "ano5": calc.valor_em(i, ind, 5, corrigir)} for i in invs}
    e_bem = lambda i: i.get("tipo") == "bens"  # noqa: E731
    meu = lambda i: i.get("titular") != "terceiros"  # noqa: E731
    nomes_cat = dict(house_goods.NOMES_PADRAO, **((inventaria or {}).get("categorias") or {}))

    def linha_inv(inv, data_bem=True):
        venc = calc.parse_data(inv.get("vencimento"))
        if e_bem(inv):  # um bem cadastrado aqui (um carro, um terreno…): a categoria no lugar do tipo; a data só em Bens
            ps = inv.get("partes") if isinstance(inv.get("partes"), list) else []
            cat = f"{len(ps)} categorias" if len(ps) > 1 else nomes_cat.get((ps[0].get("categoria") if ps else inv.get("categoria_bem")) or "outros", "Outros")
            dv = calc.parse_data(inv.get("data_valor"))
            return {"nome": inv.get("nome", ""), "tipo": cat, "banco": "", "pessoa": "", "rendimento": calc.rotulo_taxa(inv),
                    "vencimento": dv.strftime("%d/%m/%Y") if dv and data_bem else "", "valor": vh[id(inv)], **fut[id(inv)]}
        banco, pessoa = calc.banco_e_pessoa(inv, d["bancos"], usuario)  # de quem é a conta, num banco com várias pessoas
        return {"nome": inv.get("nome", ""), "tipo": calc.TIPOS.get(inv.get("tipo"), ""), "banco": banco, "pessoa": pessoa,
                "rendimento": calc.rotulo_taxa(inv),
                "vencimento": venc.strftime("%d/%m/%Y") if venc else ("Diária" if inv.get("liquidez") == "diaria" else ""),
                "valor": vh[id(inv)], **fut[id(inv)]}

    def linha_casa(it):
        h, t = it["hoje"], it["taxa"] / 100
        dv = calc.parse_data(it.get("valor_em"))
        return {"nome": it["nome"], "tipo": it["categoria_nome"], "banco": it["comodo_nome"], "pessoa": "",
                "rendimento": calc.rotulo_taxa({"indexador": "deprecia", "taxa": it["taxa"]}),
                "vencimento": dv.strftime("%d/%m/%Y") if dv else "", "valor": h,
                "mes": h * ((1 - t) ** (1 / 12) - 1), "ano1": h * (1 - t), "ano5": h * (1 - t) ** 5}

    def secao(titulo, linhas, colunas, cartao):  # cartao: o id dela na Ordem dos cartões
        linhas = sorted(linhas, key=lambda l: -l["valor"])
        return {"id": cartao, "titulo": titulo, "colunas": colunas, "linhas": linhas, "total": sum(l["valor"] for l in linhas),
                **{k: sum(l[k] for l in linhas) for k in ("mes", "ano1", "ano5")}}

    secoes = []
    seus = [i for i in invs if meu(i) and not e_bem(i)]
    if seus:
        secoes.append(secao("Seu dinheiro", [linha_inv(i) for i in seus], COLUNAS_INVEST, "dinheiro"))
    itens_casa = (inventaria or {}).get("itens") or []
    da_casa = [linha_casa(it) for it in itens_casa]
    meus_bens = [i for i in invs if meu(i) and e_bem(i)]
    bens_seus = [linha_inv(i) for i in meus_bens] + da_casa
    # cada pedaço de bem (um item do InventarIA, um bem daqui ou uma parte dele): de quem é (para contar), categoria,
    # valor de hoje e a taxa da categoria; dá o resumo em duas linhas (imóveis e os outros bens)
    pedacos = [(("c", k), it["categoria"], it["hoje"], it["taxa"]) for k, it in enumerate(itens_casa)]
    pedacos += [(("i", k), p["categoria"], p["valor"], p["taxa"]) for k, inv in enumerate(meus_bens) for p in calc.partes_hoje(inv, ind, corrigir)]
    tem_imoveis = any(c == "imoveis" and v > 0 for _, c, v, _ in pedacos)
    if bens_seus:
        titulo_bens = "Bens e imóveis" if tem_imoveis else "Bens"
        if detalhar:
            secoes.append(secao(titulo_bens, bens_seus, COLUNAS_BENS, "bens"))
        else:
            resumidas = []
            for nome, dos_imoveis in (("Imóveis", True), ("Bens", False)):
                ps = [x for x in pedacos if (x[1] == "imoveis") == dos_imoveis]
                if not ps:
                    continue
                v = sum(x[2] for x in ps)
                proj = {k: sum(x[2] * (1 - x[3] / 100) ** anos for x in ps) for k, anos in (("ano1", 1), ("ano5", 5))}
                mes = sum(x[2] * ((1 - x[3] / 100) ** (1 / 12) - 1) for x in ps)
                n = len({x[0] for x in ps})
                var = (proj["ano1"] / v - 1) * 100 if v else 0  # quanto o grupo muda num ano, em %
                rot = "mantém o valor" if abs(var) < 0.005 else f"{'valoriza' if var > 0 else 'perde'} {calc.fmt_pct(round(abs(var), 1))}% a.a."
                resumidas.append({"nome": nome, "tipo": f"{n} {'item' if n == 1 else 'itens'}", "banco": "", "pessoa": "", "rendimento": rot,
                                  "vencimento": "", "valor": v, "mes": mes, **proj})
            secoes.append(secao(titulo_bens, resumidas, ["Bem", "", "Por ano", ""], "bens"))
    grupos = {}
    for inv in invs:
        if not meu(inv):
            grupos.setdefault(calc.dono(inv), []).append(inv)
    for p in sorted(grupos, key=str.lower):
        secoes.append(secao(f"De {p}", [linha_inv(i, False) for i in grupos[p]], COLUNAS_INVEST, "terceiros"))

    por_banco = {}
    for inv in invs:
        if not e_bem(inv):
            nome = bancos.get(inv.get("banco"), {}).get("nome", "Sem banco")
            por_banco[nome] = por_banco.get(nome, 0) + vh[id(inv)]
    total_bancos = sum(por_banco.values())
    investido = sum(vh[id(i)] for i in seus)
    v_bens = sum(l["valor"] for l in bens_seus)
    terc = sum(vh[id(i)] for i in invs if not meu(i))
    # com Corrigir valores pelo rendimento desligado, o valor de hoje é o último informado (sem estimar pelos índices)
    rodape = (f"Valores de hoje estimados a partir do último valor informado e dos índices: CDI {calc.fmt_pct(calc.num(ind.get('cdi')))}% a.a., "
              f"Selic {calc.fmt_pct(calc.num(ind.get('selic')))}% a.a., IPCA {calc.fmt_pct(calc.num(ind.get('ipca')))}% em 12 meses."
              if corrigir else "Valores de hoje: o último valor informado de cada investimento.") + " Antes do imposto de renda."
    com_bens = ([("Investido", investido)] if investido else []) + [("Bens", v_bens)] if v_bens else []
    # quem não guarda dinheiro de outras pessoas não vê um «De terceiros R$ 0,00»
    deve = financing.falta_total(d)  # O que falta dos financiamentos sai do patrimônio
    if deve:
        com_bens = (com_bens or [("Investido", investido)]) + [("Falta pagar", deve)]
    resumo = [("Patrimônio", investido + v_bens - deve)] + com_bens + ([("De terceiros", terc)] if terc else [])
    return {"gerado": (agora or datetime.now()).strftime("%d/%m/%Y às %H:%M"),
            "quantidade": sum(1 for i in invs if not e_bem(i)), "n_bens": sum(1 for i in invs if e_bem(i)) + len(da_casa),
            "total": total_bancos, "resumo": resumo, "secoes": secoes, "rodape": rodape, **calc.cores(d["ajustes"]),
            "bancos": [(n, v, v / total_bancos * 100 if total_bancos else 0) for n, v in sorted(por_banco.items(), key=lambda x: -x[1])],
            "aviso": (inventaria or {}).get("aviso") or "",
            "detalhar": bool(detalhar), "tem_bens": bool(bens_seus), "tem_imoveis": tem_imoveis,
            "vazio": "Nenhum investimento cadastrado.",
            **cartoes_rel(d, "patrimonio", {"p_resumo", *(s["id"] for s in secoes), *(["bancos"] if por_banco else [])})}


def _contagem(r):
    """30 investimentos em 3 bancos · 12 bens"""
    nb = sum(1 for n, _, _ in r["bancos"] if n != "Sem banco")
    partes = [_n_invest(r["quantidade"]) + (f" em {nb} banco{'' if nb == 1 else 's'}" if nb else "")] if r["quantidade"] or not r["n_bens"] else []
    if r["n_bens"]:
        partes.append(f"{r['n_bens']} {'bem' if r['n_bens'] == 1 else 'bens'}")
    return " · ".join(partes)


def _n_invest(n):
    return f"{n} investimento{'' if n == 1 else 's'}"


def nome_relatorio():
    """patrimonio-AAAA-MM-DD.pdf"""
    return f"patrimonio-{date.today().isoformat()}.pdf"


def notas_relatorio(r, no_pdf=False):
    """As notas do pé: como as colunas são calculadas (as de 1 e de 5 anos, só o PDF tem) e de onde vêm os valores."""
    notas, vai = [], set(r["ordem"])  # A nota sai com o cartão dela; com tudo escondido, nenhuma
    if not vai:
        return []
    if no_pdf and vai & {"dinheiro", "bens", "terceiros"}:
        notas.append("Por mês, em 1 ano e em 5 anos: com as taxas de hoje, sem novos aportes e reaplicando o que vence.")
    if r["tem_bens"] and vai & {"p_resumo", "bens"}:
        notas.append("Bens: perdem ou ganham por ano a taxa da categoria (Configurações › Opções), contada desde a data informada.")
    return [*notas, r["rodape"]]


# O visual do relatório (o cabeçalho, os números, as seções, as notas e a marca), o mesmo na página e na tela do app (o relatório é uma tela do app,
# com a parte da página dentro dela)
CSS_RELATORIO = """.cab{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--linha);border-left:6px solid var(--a);border-radius:16px;padding:16px 18px;margin-bottom:18px}
.cab .ic{width:52px;height:52px;flex:none}
.cab .app{font:600 13.5px/1.2 Barlow,sans-serif;color:var(--mut)}
.cab .app .wm{font:700 19px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg);letter-spacing:.01em}
.cab .app .wm b{color:var(--at)}
.cab h1{font:700 30px/1.05 "Barlow Condensed",Barlow,sans-serif;margin:4px 0;letter-spacing:-.01em}
.cab p{margin:0;color:var(--mut);font-size:13.5px}
.resumo{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:18px;margin-bottom:0}
.resumo div{display:grid;grid-template-columns:30px minmax(0,1fr);gap:6px 10px;align-items:center;background:var(--card);border:1px solid var(--linha);border-radius:12px;padding:10px 12px}
.resumo div > b{grid-column:1/-1;display:block;font:700 26px/1.1 "Barlow Condensed",Barlow,sans-serif;font-variant-numeric:tabular-nums}
.resumo .rt{min-width:0;font-size:14px;font-weight:600;line-height:1.2;color:var(--fg);overflow-wrap:anywhere}
.resumo div > b.longo{font-size:21px}
.resumo div.com-anel{grid-template-columns:30px minmax(0,1fr) auto}
.resumo .com-anel .rt{grid-column:2/-1}
.resumo .com-anel > b{grid-column:1/3}
.resumo .com-anel > .anel{grid-column:3;grid-row:2}
.anel{position:relative;width:44px;height:44px;flex:none;display:inline-grid;place-items:center}
.anel svg{position:absolute;inset:0;width:100%;height:100%;transform:rotate(-90deg)}
.anel circle{fill:none;stroke-width:3.6}
.anel .a-bg{stroke:var(--linha)}
.anel .a-fg{stroke:var(--a);stroke-linecap:round}
.anel.ok .a-fg{stroke:#1a7f37}
.anel b{font:700 13px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg);font-variant-numeric:tabular-nums;white-space:nowrap}
.anel.longo{width:52px;height:52px}
.anel.longo b{font-size:12px}
.vazio,.aviso{color:var(--mut)}
.vazio{margin:20px 0}
.aviso{margin:10px 0 0;font-size:13px}
section{background:var(--card);border:1px solid var(--linha);border-radius:16px;padding:6px 16px 10px;margin-top:18px}
.cab + section,.cab + .secoes > section:first-child,.cab + .aviso{margin-top:0}
.secoes + .resumo,section + .resumo,.aviso + .resumo{margin-top:18px}
h2{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 12px;border-bottom:2px solid var(--a);padding:8px 0 6px;margin:0 0 4px}
h2 span,h2 b{font:700 20px/1.2 "Barlow Condensed",Barlow,sans-serif}
h2 > span:first-child{display:inline-flex;align-items:center;gap:10px}
.hic{display:inline-grid;place-items:center;flex:none;width:30px;height:30px;border-radius:9px;background:color-mix(in srgb,var(--a) 22%,transparent);color:var(--fg)}
.hic .i{width:17px;height:17px}
.barra .i{width:18px;height:18px;flex:none}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;color:var(--mut);font-weight:600;font-size:13px;padding:8px 6px;border-bottom:1px solid var(--linha)}
td{padding:9px 6px;border-bottom:1px solid var(--linha2);vertical-align:top}
tr:last-child td{border-bottom:0}
td small{display:block;color:var(--mut);font-size:12.5px}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.notas{color:var(--mut);font-size:12px;margin-top:22px}
.notas p{margin:0 0 4px}
.marca{display:flex;align-items:center;justify-content:center;gap:12px;margin-top:28px;padding-top:20px;border-top:1px solid var(--linha)}
.raio{display:grid;place-items:center;width:34px;height:34px;flex:none;border-radius:11px;background:var(--a);transform:rotate(-8deg);box-shadow:0 8px 18px -10px var(--a)}
.raio svg{width:19px;height:19px;fill:#0b0f14}
.marca .nome{display:block;font:700 20px/1 "Barlow Condensed",Barlow,sans-serif;color:var(--fg)}
.marca .nome i{font-style:normal;color:var(--at)}
.marca small{display:block;margin-top:4px;color:var(--mut);font-size:10.5px;font-weight:600;letter-spacing:.14em;text-transform:uppercase}
.bm{display:none}
@media (max-width:600px){.inv th:nth-child(2),.inv td:nth-child(2),.inv th:nth-child(4),.inv td:nth-child(4){display:none} .bm{display:inline}}
main,.relatorio{container-type:inline-size}
section{container-type:inline-size}
.rola{overflow-x:auto}
@container (max-width:340px){table{font-size:13px}th{font-size:12px}th,td{padding-left:4px;padding-right:4px}th:first-child,td:first-child{padding-left:0}th:last-child,td:last-child{padding-right:0}.rs{display:none}}
@container (max-width:600px){.inv th:nth-child(2),.inv td:nth-child(2),.inv th:nth-child(4),.inv td:nth-child(4){display:none} .bm{display:inline}}
@container (min-width:900px){.secoes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:18px;align-items:stretch}.secoes>section{margin-top:0}.cab + .secoes{margin-top:0}}"""
# A grade (.secoes) só fica com duas colunas a partir de 900 px de relatório (a tela do app no computador); a página solta (860 px), o
# celular e o Benefícios e oportunidades ficam com uma. Numa coluna estreita, a tabela esconde o Banco e o Vencimento, como no celular.


def cartoes_html(r, por, grade=True, aviso=""):
    """Os cartões de uma aba na ordem da casa (r["ordem"]). por: {id: o HTML do cartão, ou uma lista (as pessoas, os
    meses)}. As <section> seguidas vão numa .secoes, a grade de duas colunas do computador (grade=False: uma embaixo da
    outra); os números, na largura toda, no lugar deles. aviso: uma linha embaixo dos números (sem eles, no alto)."""
    out, sec = [], []

    def fecha():
        if sec:
            out.append(f'<div class="secoes">{"".join(sec)}</div>' if grade else "".join(sec))
            sec.clear()
    if not any(k.endswith("_resumo") for k in r["ordem"]):
        out.append(aviso)
    for k in r["ordem"]:
        if k.endswith("_resumo"):
            fecha()
            out += [f'<div class="resumo">{por[k]}</div>', aviso]
        else:
            sec += por[k] if isinstance(por[k], list) else [por[k]]
    fecha()
    if r["cartoes"] and not r["ordem"]:
        out.append(f'<p class="vazio">{SEM_CARTOES}</p>')
    return "\n".join(x for x in out if x)


@common.valor_junto
def gerar_relatorio(d, tema=None, inventaria=None, detalhar=False, usuario="", parte=False):
    """O relatório de patrimônio em HTML, para ver; o Baixar PDF leva ao mesmo em PDF, porque o app do Home Assistant no Android não imprime
    a página. tema: "claro" ou "escuro"; sem ele, o de Mais › Aparência e, no automático, o do Home Assistant ou do aparelho. No papel é
    sempre claro. detalhar: os bens um por um; o interruptor da página começa desligado e vai junto no Baixar PDF."""
    tema = tema if tema in ("claro", "escuro") else d["ajustes"].get("tema") if d["ajustes"].get("tema") in ("claro", "escuro") else None
    attr_tema = {"claro": ' data-theme="light"', "escuro": ' data-theme="dark"'}.get(tema, "")
    r = dados_relatorio(d, inventaria=inventaria, detalhar=detalhar, usuario=usuario)
    e = html.escape

    por = {}
    for s in r["secoes"]:
        linhas = "".join(
            # no celular a 2ª coluna (banco ou cômodo) some e vai embaixo do nome (senão o valor fica cortado)
            # e de quem é a conta, embaixo do banco, num banco com conta de mais de uma pessoa
            "<tr><td>{}<small>{}<span class=bm>{}</span></small></td><td>{}{}</td><td>{}</td><td>{}</td><td class=n>{}</td></tr>".format(
                e(l["nome"]), e(l["tipo"]), ((" · " if l["tipo"] else "") + e(l["banco"]) + (" · " + e(l["pessoa"]) if l.get("pessoa") else "")) if l["banco"] else "",
                e(l["banco"]), f"<small>{e(l['pessoa'])}</small>" if l.get("pessoa") else "", e(l["rendimento"]), e(l["vencimento"]), calc.fmt_brl(l["valor"]))
            for l in s["linhas"])
        cab = "".join(f"<th>{e(c)}</th>" for c in s["colunas"])
        por.setdefault(s["id"], []).append(
            f"<section><h2><span><span class=hic>{common.svg_rel(common.icone_secao(s['titulo']))}</span>{e(s['titulo'])}</span><b>{calc.fmt_brl(s['total'])}</b></h2>"
            f"<div class=rola><table class=inv><thead><tr>{cab}<th class=n>Valor hoje</th></tr></thead><tbody>" + linhas + "</tbody></table></div></section>")
    if r["bancos"]:
        bancos_html = "".join(f"<tr><td>{e(n)}</td><td class=n>{calc.fmt_brl(v)}</td><td class=n>{calc.fmt_pct(p)}%</td></tr>"
                              for n, v, p in r["bancos"])
        por["bancos"] = f"""<section><h2><span><span class=hic>{common.svg_rel("bank")}</span>Por banco</span><b>{calc.fmt_brl(r['total'])}</b></h2>
<table><thead><tr><th>Banco</th><th class=n>Valor</th><th class=n>Parte</th></tr></thead><tbody>{bancos_html}</tbody></table></section>"""
    por["p_resumo"] = "".join(common.quadro_resumo(n, calc.fmt_brl(v)) for n, v in r["resumo"])
    corpo = cartoes_html(r, por, aviso=f'<p class="aviso">{e(r["aviso"])}</p>' if r["aviso"] else "")
    if not r["secoes"] and r["ordem"]:
        corpo += f'\n<p class="vazio">{e(r["vazio"])}</p>'
    notas = "".join(f"<p>{e(n)}</p>" for n in notas_relatorio(r))
    rotulo_det = "Detalhar bens e imóveis" if r["tem_imoveis"] else "Detalhar bens"
    # o Detalhar não empilha páginas: o Voltar (e o do celular) volta direto ao app
    troca = "&".join(([] if r["detalhar"] else ["detalhar=1"]) + ([f"tema={tema}"] if tema else []))
    detalhe = (f'<a class="det" role="switch" aria-checked="{"true" if r["detalhar"] else "false"}" href="relatorio{"?" + troca if troca else ""}"'
               f' onclick="location.replace(this.href);return false">'
               f'<span>{rotulo_det}</span><i class="sw{" on" if r["detalhar"] else ""}"></i></a>') if r["tem_bens"] else ""
    cabecalho = (f'<header class="cab">{common.ICONE_SVG}<div><div class="app"><span class="wm">Gerenc<b>IA</b></span> · finanças</div>'
                 f'<h1>Relatório</h1>'
                 f'<p>{e(_contagem(r))} · {r["gerado"]}</p></div></header>')

    claro = f"--at:{r['cor_letra']};" "--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22;--mut:#5b6573;--linha:#e3e7ec;--linha2:#eef1f4;--borda:#d6dbe2"
    escuro = "--at:var(--a);--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);--fg:#e8edf3;--mut:#9aa6b4;--linha:#2a3340;--linha2:#1f2732;--borda:#334051"
    # no automático, sem o tema do app: o do Home Assistant (a página abre dentro dele) ou o do aparelho
    if parte:
        # A parte que vai dentro da tela do app (num Shadow DOM: o visual fica só dela), no tema do app; o app desenha o alto da tela, o Detalhar e o
        # Baixar PDF, com o que vem em data-escolhas
        escolhas = {"detalhar": bool(r["detalhar"]), "tem_bens": bool(r["tem_bens"]), "rotulo_det": rotulo_det, "pdf": nome_relatorio(),
                    "cartoes": r["cartoes"], "imoveis": bool(r["tem_imoveis"])}
        return (f'<style>:host{{display:block;--a:{r["cor"]};{escuro if tema == "escuro" else claro};color:var(--fg);'
                f'font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}\n*{{box-sizing:border-box}}\n'
                f'{CSS_RELATORIO}</style><div class="relatorio" data-escolhas="{e(json.dumps(escolhas, ensure_ascii=False))}">'
                f'{cabecalho}\n{corpo}\n<div class="notas">{notas}</div>\n{common.MARCA}\n</div>').encode("utf-8")
    script_tema = "" if tema else """<script>try{var h=parent!==window?parent.document.querySelector('home-assistant'):null,m=h&&h.hass&&h.hass.themes?h.hass.themes.darkMode:null;
if(typeof m==='boolean')document.documentElement.setAttribute('data-theme',m?'dark':'light')}catch(e){}</script>"""
    return f"""<!doctype html><html lang="pt-BR"{attr_tema}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Relatório · GerencIA</title>{script_tema}<script src="ha-theme.js"></script>
<style>
:root{{--a:{r['cor']};{claro};color-scheme:light}}
:root[data-theme="dark"]{{{escuro};color-scheme:dark}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{{escuro};color-scheme:dark}}}}
@font-face{{font-family:Barlow;font-weight:400;src:url(fonts/barlow-400.woff2) format("woff2")}}
@font-face{{font-family:Barlow;font-weight:600;src:url(fonts/barlow-600.woff2) format("woff2")}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url(fonts/barlow-condensed-700.woff2) format("woff2")}}
*{{box-sizing:border-box}}
/* 1.116.1 (o PADROES.md, «Rolagem fina»): no computador, a rolagem fina, sem as setas, na cor do texto bem clara; no celular, a do aparelho */
@media (hover:hover) and (pointer:fine){{*::-webkit-scrollbar{{width:10px;height:10px}}*::-webkit-scrollbar-track,*::-webkit-scrollbar-corner{{background:transparent}}*::-webkit-scrollbar-thumb{{background:color-mix(in srgb,currentColor 22%,transparent);border:3px solid transparent;border-radius:99px;background-clip:padding-box}}*::-webkit-scrollbar-button{{display:none}}@supports not selector(::-webkit-scrollbar){{*{{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,currentColor 25%,transparent) transparent}}}}}}
body{{font:15px/1.45 Barlow,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:20px 16px 48px}}
main{{max-width:860px;margin:0 auto}}
.barra{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:18px}}
.barra a{{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font:inherit;font-size:14px;font-weight:600;padding:8px 10px;border-radius:12px;border:1px solid var(--borda);background:var(--card);color:var(--fg);text-decoration:none}}
.barra a.pri{{background:var(--a);border-color:transparent;color:#0b0f14}}
.det{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:-8px 0 18px;padding:10px 14px;border-radius:12px;border:1px solid var(--linha);background:var(--card);color:var(--fg);text-decoration:none;font-weight:600;font-size:14px}}
.det .sw{{flex:none;width:44px;height:26px;border-radius:13px;background:var(--borda);position:relative}}
.det .sw::after{{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:#fff;transition:left .15s}}
.det .sw.on{{background:var(--a)}}
.det .sw.on::after{{left:21px}}
{CSS_RELATORIO}
@media print{{:root,:root[data-theme],:root:not([data-theme="light"]){{{claro};--bg:#fff;color-scheme:light}} .barra,.det{{display:none}} body{{padding:0}} section,.marca{{break-inside:avoid-page}} .cab,section,.resumo div{{border-color:#d6dbe2}} .raio{{box-shadow:none}}}}
</style></head><body><main>
<div class="barra"><a href="./" onclick="if(history.length>1){{history.back();return false}}">{common.svg_rel("back")}<span>Voltar</span></a><a class="pri" href="relatorio.pdf{'?detalhar=1' if r['detalhar'] else ''}" download="{nome_relatorio()}" onclick="{common.BAIXAR}">{common.svg_rel("download")}<span>Baixar PDF</span></a></div>
{detalhe}
{cabecalho}
{corpo}
<div class="notas">{notas}</div>
{common.MARCA}
</main></body></html>""".encode("utf-8")


def gerar_relatorio_pdf(d, inventaria=None, detalhar=False, usuario=""):
    """O mesmo relatório em PDF (A4 deitada, sempre claro): o resumo, os investimentos e os bens (com quanto mudam por mês e o valor em 1 e
    em 5 anos) e a divisão por banco."""
    r = dados_relatorio(d, inventaria=inventaria, detalhar=detalhar, usuario=usuario)
    doc = pdf.Documento("Relatório · GerencIA", deitada=True)
    TXT, MUT, LIN, LIN2 = (0.08, 0.10, 0.13), (0.36, 0.40, 0.45), (0.85, 0.87, 0.90), (0.92, 0.93, 0.95)
    COR, LETRA = pdf.cor_rgb(r["cor"]), pdf.cor_rgb(r["cor_letra"])

    def tom(a):  # a cor do app clareada (a = quanto da cor fica)
        return tuple(1 - a * (1 - c) for c in COR)

    M, W, FIM = 36, doc.largura_pagina - 72, doc.altura_pagina - 62
    DIR = M + W
    # à esquerda, o texto: investimento (ou bem), banco (ou cômodo), rendimento (ou por ano), vencimento (ou data): (x, largura)
    COLS = [(M + 6, 170), (M + 184, 88), (M + 280, 84), (M + 372, 54)]
    # à direita, os valores (a ponta direita de cada um): valor hoje, por mês, em 1 ano, em 5 anos
    NUM = [DIR - 262, DIR - 182, DIR - 94, DIR - 6]
    VALORES = ["Valor hoje", "Por mês", "Em 1 ano", "Em 5 anos"]
    y = [0]

    def topo(primeira=False, continua=None):
        """O alto da página: na primeira, o cartão com o app (como no ResolvIA); nas outras, uma linha com o nome."""
        if primeira:
            y[0] = common._pdf_cartao(doc, M, W, COR, LETRA, "Relatório", f"{_contagem(r)} · {r['gerado']}")
            return
        with doc.artifact():
            doc.texto(M, 42, "Relatório · GerencIA", 9, False, MUT)
            if continua:
                doc.texto(M, 68, continua + " (continuação)", 11, True, MUT)
        y[0] = 68
        if continua:
            y[0] += 18

    def cabeca_tabela(colunas):
        doc.retangulo(M, y[0] - 12, W, 19, fundo=(0.955, 0.962, 0.972), raio=3)
        with doc.tag("TR", cell="TH"):
            for (x, _), t in zip(COLS, colunas):
                doc.texto(x, y[0], t, 8, True, MUT)
            for x, t in zip(NUM, VALORES):
                doc.texto(x, y[0], t, 8, True, MUT, "direita")
        y[0] += 21

    # O nome da seção nunca fica sozinho no pé da folha (vai com o alto da tabela e a primeira linha), e as notas ficam na folha dos últimos dados,
    # com as últimas linhas
    notas = [t for n in notas_relatorio(r, True) for t in pdf.quebrar(n, W, 8)]
    alto_notas = 12 + 11 * len(notas)

    def cabe(altura, titulo=None, colunas=None):
        if y[0] + altura > FIM:
            doc.nova_pagina()
            topo(False, titulo)
            if colunas:
                with doc.artifact():  # as colunas de novo são só para os olhos
                    cabeca_tabela(colunas)

    def titulo_secao(t, valor=None, ic="trend"):
        # O ícone da seção, como na tela (o icone_secao), num quadrado na cor do app
        doc.icone_quadro(M, y[0] - 13, 18, common.ICONES_REL.get(ic, common.ICONES_REL["trend"]), LETRA, tom(0.14))
        doc.texto(M + 25, y[0], t, 12.5, True, TXT, tag="H2")
        if valor is not None:
            doc.texto(DIR, y[0], calc.fmt_brl(valor), 12.5, True, TXT, "direita")
        y[0] += 6
        doc.linha(M, y[0], DIR, y[0], COR, 1.6)
        y[0] += 18

    def valores(lin, negrito=False):
        for x, v in zip(NUM, (calc.fmt_brl(lin["valor"]), common._brl_sinal(lin["mes"]), calc.fmt_brl(lin["ano1"]), calc.fmt_brl(lin["ano5"]))):
            doc.texto(x, y[0], v, 9, negrito, TXT if negrito or v != "—" else MUT, "direita")

    def numeros(ultimo):
        cabe(62 + (alto_notas if ultimo else 0))
        larg = (W - 10 * (len(r["resumo"]) - 1)) / len(r["resumo"])
        for k, (n, v) in enumerate(r["resumo"]):
            x = M + k * (larg + 10)
            if k == 0:  # o primeiro (o patrimônio) em destaque, na cor do app
                doc.retangulo(x, y[0], larg, 62, borda=tom(0.45), fundo=tom(0.12), raio=8)
            else:
                doc.retangulo(x, y[0], larg, 62, borda=LIN, raio=8)
            # O ícone da tela (o IC_RESUMO) num quadrado na cor do app, o nome ao lado
            doc.icone_quadro(x + 12, y[0] + 9, 17, common.ICONES_REL[common.IC_RESUMO.get(n, "trend")], LETRA, tom(0.24 if k == 0 else 0.14))
            with doc.tag("P"):
                doc.texto(x + 35, y[0] + 21, pdf.cortar(n, larg - 47, 8.5), 8.5, False, MUT)
                doc.texto(x + 12, y[0] + 49, pdf.cortar(calc.fmt_brl(v), larg - 24, 15, True), 15, True, TXT)
        y[0] += 88

    def secao(s, ultima):
        fim = 24 + (alto_notas if ultima else 0)  # a última linha vai junto com o total
        cabe(45 + 26 + (fim if len(s["linhas"]) == 1 else 0))
        titulo_secao(s["titulo"], ic=common.icone_secao(s["titulo"]))
        doc.begin("Table")
        cabeca_tabela(s["colunas"])
        for k, l in enumerate(s["linhas"]):
            cabe(26 + (fim if k == len(s["linhas"]) - 1 else 0), s["titulo"], s["colunas"])
            doc.begin("TR", "TD")
            doc.texto(COLS[0][0], y[0], pdf.cortar(l["nome"], COLS[0][1], 9.5), 9.5, False, TXT)
            if l["tipo"]:
                doc.texto(COLS[0][0], y[0] + 10, pdf.cortar(l["tipo"], COLS[0][1], 7), 7, False, MUT)
            doc.end()
            with doc.tag("TD"):
                doc.texto(COLS[1][0], y[0], pdf.cortar(l["banco"], COLS[1][1], 9), 9, False, TXT)
                if l.get("pessoa"):  # de quem é a conta, embaixo do banco
                    doc.texto(COLS[1][0], y[0] + 10, pdf.cortar(l["pessoa"], COLS[1][1], 7), 7, False, MUT)
            for (x, w), t, tam in zip(COLS[2:], (l["rendimento"], l["vencimento"]), (9, 8.5)):
                doc.texto(x, y[0], pdf.cortar(t, w, tam), tam, False, TXT)
            valores(l)
            doc.end()
            y[0] += 15
            doc.linha(M, y[0], DIR, y[0], LIN2, 0.5)
            y[0] += 11
        # o total da seção, em todas as colunas de valor
        cabe(24, s["titulo"], s["colunas"])
        doc.retangulo(M, y[0] - 12, W, 19, fundo=tom(0.10), raio=3)
        with doc.tag("TR"):
            doc.texto(COLS[0][0], y[0], "Total", 9, True, TXT)
            for _ in COLS[1:]:
                doc.texto(0, 0, "")
            valores({"valor": s["total"], "mes": s["mes"], "ano1": s["ano1"], "ano5": s["ano5"]}, True)
        doc.end()  # a tabela
        y[0] += 28

    def por_banco(ultimo):
        nb, juntos = len(r["bancos"]), min(3, len(r["bancos"]))  # as três últimas vão com as notas, se é o último cartão
        fim = alto_notas if ultimo else 0
        cabe(24 + (24 * nb + fim if nb == juntos else 24))
        titulo_secao("Por banco", r["total"], "bank")
        BX, BW = M + 180, W - 180 - 170  # a barra da parte de cada banco
        doc.begin("L")
        for k, (n, v, p) in enumerate(r["bancos"]):
            cabe(24 * juntos + fim if nb - k == juntos else 24, "Por banco")
            doc.begin("LI", "LBody")
            doc.texto(M, y[0], pdf.cortar(n, 170, 9.5), 9.5, False, TXT)
            doc.retangulo(BX, y[0] - 6.5, BW, 7, fundo=LIN2, raio=3.5)
            if p > 0:
                doc.retangulo(BX, y[0] - 6.5, max(7, BW * min(p, 100) / 100), 7, fundo=COR, raio=3.5)
            doc.texto(DIR - 58, y[0], calc.fmt_brl(v), 9.5, False, TXT, "direita")
            doc.texto(DIR, y[0], f"{calc.fmt_pct(p)}%", 9.5, False, MUT, "direita")
            doc.end(2)
            y[0] += 9
            doc.linha(M, y[0], DIR, y[0], LIN2, 0.5)
            y[0] += 15
        doc.end()

    # Na ordem da casa e sem os escondidos, como na tela (o cartoes_html); o aviso embaixo dos números ou, sem eles, no alto
    def aviso():
        if r["aviso"]:
            doc.texto(M, y[0] - 8, r["aviso"], 9, False, MUT)
            y[0] += 14
    topo(True)
    itens = [x for k in r["ordem"] for x in ([s for s in r["secoes"] if s["id"] == k] or [k])]
    y[0] += 0 if itens[:1] == ["p_resumo"] else 14  # o nome de uma seção começa mais embaixo que os números
    if "p_resumo" not in itens:
        aviso()
    for i, x in enumerate(itens):
        ultimo = i == len(itens) - 1
        if x == "p_resumo":
            y[0] -= 10 if i else 0
            numeros(ultimo)
            aviso()
        elif x == "bancos":
            por_banco(ultimo)
            y[0] += 0 if ultimo else 13  # o mesmo vão das outras seções
        else:
            secao(x, ultimo)
    if not r["secoes"] or not itens:
        doc.texto(M, y[0], r["vazio"] if itens else SEM_CARTOES, 10.5, False, MUT)
        y[0] += 20

    y[0] += 10
    doc.begin("P")
    for t in notas:
        doc.texto(M, y[0], t, 8, False, MUT)
        y[0] += 11
    doc.end()
    pdf_parts.pe(doc, M, DIR, COR, LETRA, 30)
    return doc.bytes()
