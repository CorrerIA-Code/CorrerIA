"""Consertar ou trocar? Só contas, sem rede e sem IA, do que o app sabe do item: quanto vale usado, quanto custa um novo, a idade, a
garantia, o que já foi gasto. A tela e o CorrerIA mostram o mesmo palpite: um número contra o outro, com o motivo numa frase. O app não
conhece o defeito, e a tela diz isso."""
from datetime import date

from reports.report_inventaria import brl

# quantos anos dura o comum de cada categoria; a casa pode mudar (o anos da categoria). Uma sem número não tem: aí o palpite fica só com os preços
LIFE = {"eletronicos": 5, "utilidades": 10, "cozinha": 10, "moveis": 10, "saude": 5, "veiculos": 15}
RECENT = 90  # até quantos dias vale um preço já pesquisado


def lasts(cat, cats) -> int:
    """Quantos anos dura um item desta categoria: o que a casa escreveu ou o de sempre; 0 sem nenhum. cats: as categorias da casa."""
    return next((c["anos"] for c in cats if c["id"] == cat and c.get("anos")), 0) or LIFE.get(cat, 0)


def _anos(n) -> str:
    return "1 ano" if n == 1 else f"uns {n} anos"


def _day(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def months(src, until) -> int:
    """Os meses inteiros entre dois dias."""
    return max(0, (until.year - src.year) * 12 + until.month - src.month - (1 if until.day < src.day else 0))


def duration(n: int) -> str:
    """14 → «1 ano e 2 meses»; menos de um mês, «menos de 1 mês»."""
    a, m = divmod(n, 12)
    parts = ([f"{a} {'ano' if a == 1 else 'anos'}"] if a else []) + ([f"{m} {'mês' if m == 1 else 'meses'}"] if m else [])
    return " e ".join(parts) or "menos de 1 mês"


def age(bought, registered, today) -> dict | None:
    """{meses, certa, desde}. Com o dia da compra, certa; sem ele, o item tem pelo menos o tempo que está no app (menos de um mês
    não diz nada: None)."""
    d = _day(bought)
    if d and d <= today:
        return {"meses": months(d, today), "certa": True, "desde": d.isoformat()}
    d = _day(registered)
    if d and months(d, today) >= 1:
        return {"meses": months(d, today), "certa": False, "desde": d.isoformat()}
    return None


def recent(at, today) -> bool:
    d = _day(at)
    return bool(d) and (today - d).days <= RECENT


def _pct(a, b) -> str:
    n = round(100 * a / b)
    return f"{n}%" if n else "menos de 1%"


def _passes(a, b) -> str:
    return "o mesmo que" if round(a, 2) == round(b, 2) else "mais do que"


def guess(price, d) -> dict | None:
    """{acao: garantia | servico | trocar | consertar, titulo, motivo}; None sem nada com que comparar. d: o repair_of do market_price.py.
    A garantia vem antes de qualquer conta. Depois, o preço de um novo: acima da metade dele, só um item que não passou da metade do que
    costuma durar ainda vale o conserto. Sem o preço de um novo (e num veículo, que ninguém troca por um zero por causa de um conserto),
    vale quanto o item vale usado."""
    leaves = lambda action, title, reason: {"acao": action, "titulo": title, "motivo": reason.replace("R$ ", "R$\u00a0")}  # noqa: E731
    war, due_date, serv = d.get("garantia") or {}, d.get("prazo") or {}, d.get("servico") or {}
    if due_date.get("tipo") == "devolver":
        return leaves("garantia", "devolver", f"Dá para devolver para a loja até {_br(due_date['ate'])}.")
    if war.get("dias", -1) >= 0 and war.get("cartao"):  # A do fabricante acabou, e o bilhete do cartão foi emitido
        return leaves("garantia", "acionar a garantia do cartão", f"Com o bilhete, ela vai até {_br(war['ate'])}: o conserto pode sair de graça.")
    if war.get("dias", -1) >= 0:
        return leaves("garantia", "acionar a garantia", f"A garantia vai até {_br(war['ate'])}: o conserto pode sair de graça.")
    if due_date:
        return leaves("garantia", "falar com a loja", f"Dá para reclamar de defeito até {_br(due_date['ate'])}: o conserto pode sair de graça.")
    if serv:
        return leaves("servico", "falar com quem consertou", f"O serviço de {serv['quem']} tem garantia até {_br(serv['ate'])}, se o problema for o mesmo.")
    new_item, used, expense = (d.get("novo") or {}).get("valor") or 0, (d.get("usado") or {}).get("valor") or 0, (d.get("gasto") or {}).get("valor") or 0
    life, going = d.get("vida") or 0, d.get("idade") or {}
    # passou da metade do que costuma durar? None: não dá para saber
    stale = None if not life or not going else True if going["meses"] * 2 >= life * 12 else False if going["certa"] else None
    if new_item:
        pct = _pct(price, new_item)
        if price >= new_item:
            return leaves("trocar", "trocar", f"O conserto custa {_passes(price, new_item)} um novo.")
        if price * 2 > new_item and stale is not False:
            return leaves("trocar", "trocar", f"O conserto custa {pct} de um novo" + (f", e o item já passou da metade do que costuma durar: {_anos(life)}." if stale
                       else ": mais da metade."))
        if expense and price + expense > new_item:
            return leaves("trocar", "trocar", f"Somando os {brl(expense)} já gastos, os consertos passam do preço de um novo.")
        if price * 2 > new_item:
            return leaves("consertar", "consertar", f"O conserto custa {pct} de um novo, mas o item tem só {duration(going['meses'])}. O comum é durar {_anos(life)}.")
        return leaves("consertar", "consertar", f"O conserto custa {pct} de um novo.")
    if used:
        if price >= used:
            return leaves("trocar", "trocar", f"O conserto custa {_passes(price, used)} o item vale usado.")
        return leaves("consertar", "consertar", f"O conserto custa {_pct(price, used)} do que o item vale usado.")
    return None


def _br(iso) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"
