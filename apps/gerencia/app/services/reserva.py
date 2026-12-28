"""Quantos meses a casa vive com o que dá para sacar na hora.

O que conta: os seus investimentos com liquidez diária, sem ações, ouro e bens, que podem valer menos no dia de vender. O gasto de um mês é o do meio
dos últimos 6 meses fechados (um mês com uma compra grande não puxa a conta), sem os aportes, mais a parte por mês do que vence de vez em quando (o
IPVA, o seguro). A meta, em meses, fica em ajustes.reserva_meta. As mesmas contas do reservaDaCasa do investments.js. Só biblioteca padrão do Python."""
import math
from datetime import date

from services import calc
from services import contasano

FORA = ("acoes", "ouro", "bens")
MESES, META, META_ATE = 6, 6, 60


def limpar_ajustes(aj):
    m = aj.get("reserva_meta")
    aj["reserva_meta"] = int(m) if isinstance(m, (int, float)) and not isinstance(m, bool) and m == m and 1 <= m <= META_ATE else META


def investimentos(d):
    """Os investimentos que contam na reserva."""
    return [i for i in d.get("investimentos") or [] if i.get("titular") != "terceiros" and i.get("liquidez") == "diaria"
            and i.get("tipo") not in FORA and i.get("indexador") != "deprecia"]


def gasto_do_mes(d, hoje):
    """(quanto a casa gasta num mês de costume, quantos meses entraram na conta)"""
    cfg, recs, totais = calc.fecha_cfg(d), {r.get("id"): r for r in d.get("recorrencias") or []}, []
    atual = calc.comp_ym(d, hoje, cfg)
    for k in range(1, MESES + 1):
        ym, tot = calc._ym_mais(atual, -k), 0.0
        for l in calc.ocorrencias_periodo(d, calc.ini_comp(d, ym, cfg), calc.fim_comp(d, ym, cfg)):
            r = recs.get(l.get("recorrencia")) or {}
            if not r.get("aporte") and calc.meses_fixo(r) == 1:
                tot += calc._gasto(l)
        if tot > 0:
            totais.append(tot)
    totais.sort()
    n = len(totais)
    meio = (totais[(n - 1) // 2] + totais[n // 2]) / 2 if n else 0.0
    return round(meio + sum(x["valor"] / x["meses"] for x in contasano._de_vez_em_quando(d, hoje, "despesa")), 2), n


def resumo(d, hoje=None):
    """None sem gasto nem investimento seu. meses: inteiros, para baixo; falta: em reais inteiros, até a meta."""
    hoje = hoje or date.today()
    gasto, n = gasto_do_mes(d, hoje)
    if not n or not any(i.get("titular") != "terceiros" for i in d.get("investimentos") or []):
        return None
    ind, corrigir = d.get("indices") or {}, calc.corrige_valores(d)
    itens = sorted(((i.get("nome") or "Investimento", round(calc.valor_hoje(i, ind, corrigir, hoje), 2)) for i in investimentos(d)), key=lambda x: (-x[1], x[0]))
    tem, meta = round(sum(v for _, v in itens), 2), (d.get("ajustes") or {}).get("reserva_meta") or META
    return {"tem": tem, "gasto": gasto, "meses": math.floor(round(tem / gasto, 4)), "meta": meta, "falta": max(0, math.ceil(round(meta * gasto - tem, 2))), "itens": itens}


def cobre(n):
    return "menos de 1 mês" if n < 1 else "1 mês" if n == 1 else f"{n} meses"


def texto(d, hoje=None):
    """Para a IA (a ferramenta reserva)."""
    r = resumo(d, hoje)
    if not r:
        return {"aviso": "Falta cadastrar os investimentos ou os gastos de um mês inteiro."}
    return {"cobre": cobre(r["meses"]), "da_para_sacar": r["tem"], "gasto_por_mes": r["gasto"], "meta_em_meses": r["meta"], "falta_para_a_meta": r["falta"],
            "investimentos_que_contam": [{"nome": n, "valor": v} for n, v in r["itens"]],
            "como_conta": "Só os investimentos da casa com liquidez diária, sem ações, ouro e bens. O gasto é o de um mês de costume, sem os aportes."}
