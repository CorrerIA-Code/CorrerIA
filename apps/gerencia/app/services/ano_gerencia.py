"""O que passou pelo caixa num ano, para a página do CorrerIA. Os valores só vão quando ela pede (`dinheiro`): lá, a chave deles começa
desligada. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n},
mais: [frase] [, dinheiro: [frase]]}."""
from datetime import date

from services import calc
from services import graficos_gerencia as graficos

MESES = graficos.MESES_LONGOS


def da_casa(d, ano, dinheiro=False, hoje=None):
    hoje = hoje or date.today()
    fim = 12 if ano < hoje.year else hoje.month if ano == hoje.year else 0
    meses, cats, sobra, n, inicio = {}, {}, {}, 0, ""
    entrou = saiu = 0.0
    for k in range(1, fim + 1):
        ym = f"{ano}-{k:02d}"
        ate = hoje.day if ym == hoje.isoformat()[:7] else 31
        ls = [l for l in calc.ocorrencias_da_data(d, ym)
              if calc.conta_no_mes(dict(l, tipo="despesa") if l.get("tipo") == "receita" else l, ym, ate)]
        if not ls:
            continue
        meses[ym] = len(ls)
        n += len(ls)
        inicio = inicio or min(str(l["data"])[:10] for l in ls)
        t = graficos.gastos_indicadores(d, ym, ate)
        entrou, saiu = entrou + t["receita_total"], saiu + t["gasto_total"]
        sobra[ym] = (t["receita_total"], t["gasto_total"])
        for c, v in calc.gastos_categorias(d, ym, ate).items():
            cats[c] = cats.get(c, 0.0) + v
    # o mês de hoje ainda não acabou: o Sobrou só conta os fechados em que entrou dinheiro
    fechados = [v for ym, v in sobra.items() if ym < hoje.isoformat()[:7] and v[0] > 0]
    mais = []
    if len(fechados) > 1:
        bons = sum(1 for e, s in fechados if e > s)
        mais.append(f"Sobrou dinheiro em {bons} de {len(fechados)} meses.")
    nomes = {c["id"]: c["nome"] for c in d.get("categorias") or [] if c.get("nome")}
    com = [c for c in cats if c in nomes and cats[c] > 0]
    if len(com) > 1:
        mais.append(f"A categoria com mais gastos foi {nomes[min(com, key=lambda c: (-cats[c], nomes[c]))]}.")
    out = {"app": "gerencia", "ano": ano, "desde": inicio or min(hoje.isoformat(), f"{ano}-12-31"),
           "ate": hoje.isoformat() if hoje.year == ano else f"{ano}-12-31",
           "feito": {"n": n, "um": "lançamento no caixa", "muitos": "lançamentos no caixa"}, "pessoas": {}, "meses": meses, "mais": mais}
    if dinheiro:
        out["dinheiro"] = [f"Entraram {graficos._brl(entrou)} e saíram {graficos._brl(saiu)}."] if entrou or saiu else []
        if len(sobra) > 1 and saiu:
            ym = max(sobra, key=lambda m: (sobra[m][1], m))
            out["dinheiro"].append(f"O mês com mais gastos foi {MESES[int(ym[5:7]) - 1]}: {graficos._brl(sobra[ym][1])}.")
    return out
