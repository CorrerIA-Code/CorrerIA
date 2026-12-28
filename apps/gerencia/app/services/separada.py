"""A compra separada por categoria. O InventarIA manda a nota do mercado já dividida (Mercado, Pets, Casa) e cada parte
vira um lançamento, todos com a mesma `compra`. No banco ela é uma linha só: quem junta as partes para comparar é o juntar_compra
do calc.py (o juntarCompra do cash-math.js)."""

import math
from datetime import date

from services import calc
from integrations import integracao

MAX_PARTES = 40


def repartir(centavos, n):
    """As n parcelas de cada parte, em centavos. A soma de cada mês é a parcela da compra (os centavos que sobram dela ficam na
    última, como no Lançar), e a soma de cada parte não muda."""
    base, resto = [c // n for c in centavos], [c % n for c in centavos]
    falta, meses = sum(centavos) // n - sum(base), []
    for _ in range(n - 1):
        mes = base[:]
        for i in sorted(range(len(base)), key=lambda i: -resto[i])[:falta]:
            mes[i] += 1
            resto[i] -= 1
        meses.append(mes)
    return [*meses, [b + r for b, r in zip(base, resto)]]


def _centavos(v, falta):
    try:
        c = float(v)
        if isinstance(v, bool) or not math.isfinite(c) or not 0 < c < 1e9:
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError(falta) from None
    return round(c * 100)


def _ler_partes(d, corpo):
    """[(categoria, centavos)], uma por categoria, na ordem em que vieram."""
    lista = corpo.get("partes")
    if not isinstance(lista, list) or not 1 <= len(lista) <= MAX_PARTES or not all(isinstance(p, dict) for p in lista):
        raise ValueError("Faltam as partes da compra.")
    cats = {c.get("id") for c in d.get("categorias", []) if c.get("tipo", "despesa") == "despesa" and c.get("id") != "c-investimentos"}
    soma = {}
    for p in lista:
        cat = str(p.get("categoria") or "")
        if cat and cat not in cats:
            raise ValueError("Uma das categorias não existe mais no GerencIA. Escolha outra.")
        soma[cat] = soma.get(cat, 0) + _centavos(p.get("valor"), "Uma das partes está sem valor.")
    if "valor" in corpo and _centavos(corpo["valor"], "Coloque o valor.") != sum(soma.values()):
        raise ValueError("A soma das partes não dá o valor da compra.")
    return list(soma.items())


def de(d, compra):
    """Os lançamentos de uma compra, com todas as parcelas."""
    return [l for l in d.get("lancamentos", []) if compra and l.get("compra") == compra]


def _resposta(d, compra, ja):
    """O que ficou lançado, por categoria, na ordem dos lançamentos."""
    soma = {}
    for l in de(d, compra):
        soma[l.get("categoria") or ""] = soma.get(l.get("categoria") or "", 0) + calc.num(l.get("valor"))
    return {"id": "compra:" + compra, "ja": ja, "partes": [{"categoria": k, "valor": round(v, 2)} for k, v in soma.items()]}


def nova(d, corpo, hoje=None):
    """Lança a compra: todas as partes, ou nenhuma. O número da compra vem de quem manda: o mesmo pedido de novo (a resposta que se
    perdeu) não lança outra vez."""
    hoje = hoje or date.today()
    compra = str(corpo.get("compra") or "")
    if not calc.COMPRA_RE.fullmatch(compra):
        raise ValueError("Falta o número da compra.")
    if de(d, compra):
        return _resposta(d, compra, True)
    desc = " ".join(str(corpo.get("descricao") or "").split())[:120]
    if not desc:
        raise ValueError("Coloque o nome da compra.")
    dia = calc.parse_data(corpo.get("data"))
    if not dia:
        raise ValueError("Data da compra inválida.")
    partes, contas = _ler_partes(d, corpo), calc.mapa_contas(d)
    conta, cartao = str(corpo.get("conta") or ""), corpo.get("cartao") is True
    if conta and conta not in contas:
        raise ValueError("A conta não existe mais no GerencIA. Escolha outra.")
    if cartao and not (contas.get(conta) or {}).get("cartao"):
        raise ValueError("Essa conta não tem cartão de crédito." if conta else "Diga a conta do cartão de crédito.")
    n = corpo.get("parcelas") or 1
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 120:
        raise ValueError("As parcelas vão de 2 a 120.")
    base = {"tipo": "despesa", "descricao": desc, "conta": conta, "cartao": cartao, "obs": " ".join(str(corpo.get("obs") or "").split())[:500], "compra": compra}
    grupos, novos = ["g-" + integracao.uid() for _ in partes], []
    for k, mes in enumerate(repartir([c for _, c in partes], n)):
        data = calc._data_mes(dia.year, dia.month + k, dia.day).isoformat()
        for (cat, _), cents, grupo in zip(partes, mes, grupos):
            if cents:  # uma parte de poucos centavos em muitas vezes: o mês sem nada dela não entra
                novos.append(dict(base, id=integracao.uid(), categoria=cat, valor=cents / 100, data=data, pago=False,
                                  **({"parcela": f"{k + 1}/{n}", "grupo": grupo} if n > 1 else {})))
    for l in novos:
        dc = calc.data_caixa(l, contas, d)
        l["pago"] = l["data"] == dia.isoformat() and bool(dc and dc <= hoje)
    d["lancamentos"].extend(novos)
    return _resposta(d, compra, False)


def tirar(d, compra):
    """O Desfazer de quem lançou: tira a compra inteira. Devolve quantos lançamentos saíram."""
    fora = {id(l) for l in de(d, compra)}
    d["lancamentos"] = [l for l in d["lancamentos"] if id(l) not in fora]
    return len(fora)
