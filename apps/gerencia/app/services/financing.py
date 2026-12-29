"""O financiamento da casa, do carro ou o empréstimo. `financiamentos` nos dados: [{"id", "nome", "tipo": casa | carro | emprestimo | outro,
"valor", "juros" (em %), "juros_em": mes | ano (a taxa efetiva), "vezes", "primeira" (o dia da primeira parcela), "sac": as parcelas vão
diminuindo, "banco"?: {"valor", "faltam", "data"} (o que o banco disse que falta: dali para a frente a conta parte dele), "extras":
[{"id", "data", "valor", "corta": parcelas | valor}]}].

As parcelas iguais são a tabela Price, e as que diminuem, a SAC. Cada parcela com vencimento antes de hoje conta como paga. As mesmas
contas do parcelasFin, do resumoFin e do simularFin da tela, centavo a centavo."""
import math
import re
from datetime import date

from services import calc
from services import investment_tax

MAX, VEZES_MAX, JUROS_MAX = 20, 600, 100
TIPOS = ("casa", "carro", "emprestimo", "outro")


def _c(x):  # o arredondar do JavaScript: o meio centavo sobe
    return math.floor(x * 100 + 0.5) / 100


def _dia(x):
    d = calc.parse_data(x)
    return d.isoformat()[:10] if d else ""


def limpar(lista):
    out = []
    for f in lista[:MAX]:
        nome = re.sub(r"\s+", " ", str(f.get("nome") or "")).strip()[:60]
        valor, juros, vezes = _c(calc.num(f.get("valor"))), calc.num(f.get("juros")), int(calc.num(f.get("vezes")))
        if not (f.get("id") and nome and valor > 0 and 0 <= juros <= JUROS_MAX and 1 <= vezes <= VEZES_MAX and _dia(f.get("primeira"))):
            continue
        x = {"id": str(f["id"]), "nome": nome, "tipo": f["tipo"] if f.get("tipo") in TIPOS else "outro", "valor": valor, "juros": juros,
             "juros_em": "mes" if f.get("juros_em") == "mes" else "ano", "vezes": vezes, "primeira": _dia(f["primeira"]), "sac": f.get("sac") is True,
             "extras": [{"id": str(e.get("id") or f"fx-{k}"), "data": _dia(e.get("data")), "valor": _c(calc.num(e.get("valor"))),
                         "corta": "valor" if e.get("corta") == "valor" else "parcelas"}
                        for k, e in enumerate(f["extras"] if isinstance(f.get("extras"), list) else [])
                        if isinstance(e, dict) and _dia(e.get("data")) and calc.num(e.get("valor")) > 0]}
        b = f.get("banco") if isinstance(f.get("banco"), dict) else {}
        if _dia(b.get("data")) and calc.num(b.get("valor")) > 0 and 1 <= int(calc.num(b.get("faltam"))) <= VEZES_MAX:
            x["banco"] = {"valor": _c(calc.num(b["valor"])), "faltam": int(calc.num(b["faltam"])), "data": _dia(b["data"])}
        out.append(x)
    return out


def ligado(d):
    return (d.get("ajustes") or {}).get("financia") is True


def taxa_mes(f):
    j = f["juros"] / 100
    return j if f["juros_em"] == "mes" else (1 + j) ** (1 / 12) - 1


def _prestacao(saldo, i, n):
    return _c(saldo * i / (1 - (1 + i) ** -n)) if i > 0 else _c(saldo / n)


def parcelas(f, extra=None):
    """(quantas venceram antes da conta do banco, [{"data", "valor", "juros", "saldo"}]): o saldo é o de antes da parcela."""
    i, b, inicio = taxa_mes(f), f.get("banco"), date.fromisoformat(f["primeira"])
    vence = lambda k: calc.mais_meses(inicio, k).isoformat()  # noqa: E731
    k, saldo, n, sac = 0, f["valor"], f["vezes"], f["sac"]
    if b:
        saldo, n = b["valor"], b["faltam"]
        while k < VEZES_MAX and vence(k) <= b["data"]:
            k += 1
    antes = k
    fila = sorted([e for e in f["extras"] + ([extra] if extra else []) if not b or e["data"] > b["data"]], key=lambda e: e["data"])
    fixo = saldo / n if sac else _prestacao(saldo, i, n)  # na SAC, a parte que abate a dívida
    out = []
    while saldo > 0 and n > 0:
        dia = vence(k)
        k += 1
        while fila and fila[0]["data"] < dia:
            e = fila.pop(0)
            saldo = max(0.0, _c(saldo - e["valor"]))
            if saldo and e["corta"] == "valor":
                fixo = saldo / n if sac else _prestacao(saldo, i, n)
            elif saldo:
                resta = saldo / fixo if sac or i <= 0 else -math.log(max(1e-12, 1 - saldo * i / fixo)) / math.log(1 + i)
                n = min(n, max(1, math.ceil(resta - 1e-3)))
        if saldo <= 0:
            break
        juros = _c(saldo * i)
        v = _c(fixo) + juros if sac else fixo
        if n == 1 or v >= saldo + juros:
            v = saldo + juros
        v = _c(v)
        out.append({"data": dia, "valor": v, "juros": juros, "saldo": saldo})
        saldo, n = _c(saldo + juros - v), n - 1
    return antes, out


def resumo(f, hoje=None, extra=None):
    """O que falta hoje: "falta" (para quitar), "faltam" e "pagas" (parcelas), "soma" (o que ainda se paga, com os juros), "juros",
    "proxima" {"data", "valor"} e "fim"; "resta" são as parcelas."""
    h = (hoje or date.today()).isoformat()[:10]
    antes, ps = parcelas(f, extra)
    resta = [p for p in ps if p["data"] >= h]
    return {"falta": resta[0]["saldo"] if resta else 0.0, "faltam": len(resta), "pagas": antes + len(ps) - len(resta),
            "soma": _c(sum(p["valor"] for p in resta)), "juros": _c(sum(p["juros"] for p in resta)),
            "proxima": {"data": resta[0]["data"], "valor": resta[0]["valor"]} if resta else None, "fim": resta[-1]["data"] if resta else "", "resta": resta}


def simular(d, f, valor, corta="parcelas", hoje=None):
    """Antecipar valor hoje: "menos" (as parcelas cortadas), "economia" (os juros que não se paga), "renderia" (o mesmo dinheiro
    investido e tirado para pagar o que a antecipação pouparia de cada parcela, já sem o IR), "melhor": antecipar | investir | tanto_faz,
    "quita", "de" e "para" (a próxima parcela). None sem nada a pagar."""
    hoje = hoje or date.today()
    sem = resumo(f, hoje)
    valor = min(_c(valor), sem["falta"])
    if valor <= 0:
        return None
    com = resumo(f, hoje, {"id": "", "data": hoje.isoformat()[:10], "valor": valor, "corta": corta})
    rs = calc.renda_reserva(d, hoje)
    poupa = pv = 0.0
    for k, p in enumerate(sem["resta"]):
        dif = p["valor"] - (com["resta"][k]["valor"] if k < com["faltam"] else 0)
        dias = (date.fromisoformat(p["data"]) - hoje).days
        poupa += dif
        pv += dif / (1 + ((1 + rs["r"]) ** (dias / 365) - 1) * (1 - investment_tax.tax_rate(rs["tax"], dias)))
    economia, renderia = max(0.0, _c(poupa - valor)), max(0.0, _c(valor * poupa / pv - valor)) if pv > 0 else 0.0
    dif = economia - renderia
    return {"valor": valor, "menos": sem["faltam"] - com["faltam"], "economia": economia, "renderia": renderia, "quita": not com["resta"],
            "melhor": "tanto_faz" if abs(dif) < max(1, max(economia, renderia) * 0.03) else "antecipar" if dif > 0 else "investir",
            "de": sem["proxima"]["valor"], "para": com["proxima"]["valor"] if com["resta"] else 0.0}


def falta_total(d, hoje=None):
    """Quanto a casa deve hoje, para o patrimônio descontar (0 com a opção desligada)."""
    return _c(sum(resumo(f, hoje)["falta"] for f in d.get("financiamentos") or [])) if ligado(d) else 0.0
