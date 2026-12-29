"""Consertar ou trocar? Só contas, sem rede e sem IA, do que o app sabe do item: quanto vale usado, quanto custa um novo, a idade, a
garantia, o que já foi gasto. A tela e o CorrerIA mostram o mesmo palpite: um número contra o outro, com o motivo numa frase. O app não
conhece o defeito, e a tela diz isso."""
from datetime import date

from reports.report_inventaria import brl

# quantos anos dura o comum de cada categoria; a casa pode mudar (o anos da categoria). Uma sem número não tem: aí o palpite fica só com os preços
VIDA = {"eletronicos": 5, "utilidades": 10, "cozinha": 10, "moveis": 10, "saude": 5, "veiculos": 15}
RECENTE = 90  # até quantos dias vale um preço já pesquisado


def dura(cat, cats) -> int:
    """Quantos anos dura um item desta categoria: o que a casa escreveu ou o de sempre; 0 sem nenhum. cats: as categorias da casa."""
    return next((c["anos"] for c in cats if c["id"] == cat and c.get("anos")), 0) or VIDA.get(cat, 0)


def _anos(n) -> str:
    return "1 ano" if n == 1 else f"uns {n} anos"


def _dia(v):
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def meses(de, ate) -> int:
    """Os meses inteiros entre dois dias."""
    return max(0, (ate.year - de.year) * 12 + ate.month - de.month - (1 if ate.day < de.day else 0))


def tempo(n: int) -> str:
    """14 → «1 ano e 2 meses»; menos de um mês, «menos de 1 mês»."""
    a, m = divmod(n, 12)
    partes = ([f"{a} {'ano' if a == 1 else 'anos'}"] if a else []) + ([f"{m} {'mês' if m == 1 else 'meses'}"] if m else [])
    return " e ".join(partes) or "menos de 1 mês"


def idade(comprado, cadastrado, hoje) -> dict | None:
    """{meses, certa, desde}. Com o dia da compra, certa; sem ele, o item tem pelo menos o tempo que está no app (menos de um mês
    não diz nada: None)."""
    d = _dia(comprado)
    if d and d <= hoje:
        return {"meses": meses(d, hoje), "certa": True, "desde": d.isoformat()}
    d = _dia(cadastrado)
    if d and meses(d, hoje) >= 1:
        return {"meses": meses(d, hoje), "certa": False, "desde": d.isoformat()}
    return None


def recente(em, hoje) -> bool:
    d = _dia(em)
    return bool(d) and (hoje - d).days <= RECENTE


def _pct(a, b) -> str:
    n = round(100 * a / b)
    return f"{n}%" if n else "menos de 1%"


def _passa(a, b) -> str:
    return "o mesmo que" if round(a, 2) == round(b, 2) else "mais do que"


def palpite(preco, d) -> dict | None:
    """{acao: garantia | servico | trocar | consertar, titulo, motivo}; None sem nada com que comparar. d: o conserto_de do market_price.py.
    A garantia vem antes de qualquer conta. Depois, o preço de um novo: acima da metade dele, só um item que não passou da metade do que
    costuma durar ainda vale o conserto. Sem o preço de um novo (e num veículo, que ninguém troca por um zero por causa de um conserto),
    vale quanto o item vale usado."""
    sai = lambda acao, titulo, motivo: {"acao": acao, "titulo": titulo, "motivo": motivo.replace("R$ ", "R$\u00a0")}  # noqa: E731
    gar, prazo, serv = d.get("garantia") or {}, d.get("prazo") or {}, d.get("servico") or {}
    if prazo.get("tipo") == "devolver":
        return sai("garantia", "devolver", f"Dá para devolver para a loja até {_br(prazo['ate'])}.")
    if gar.get("dias", -1) >= 0 and gar.get("cartao"):  # A do fabricante acabou, e o bilhete do cartão foi emitido
        return sai("garantia", "acionar a garantia do cartão", f"Com o bilhete, ela vai até {_br(gar['ate'])}: o conserto pode sair de graça.")
    if gar.get("dias", -1) >= 0:
        return sai("garantia", "acionar a garantia", f"A garantia vai até {_br(gar['ate'])}: o conserto pode sair de graça.")
    if prazo:
        return sai("garantia", "falar com a loja", f"Dá para reclamar de defeito até {_br(prazo['ate'])}: o conserto pode sair de graça.")
    if serv:
        return sai("servico", "falar com quem consertou", f"O serviço de {serv['quem']} tem garantia até {_br(serv['ate'])}, se o problema for o mesmo.")
    novo, usado, gasto = (d.get("novo") or {}).get("valor") or 0, (d.get("usado") or {}).get("valor") or 0, (d.get("gasto") or {}).get("valor") or 0
    vida, ida = d.get("vida") or 0, d.get("idade") or {}
    # passou da metade do que costuma durar? None: não dá para saber
    velho = None if not vida or not ida else True if ida["meses"] * 2 >= vida * 12 else False if ida["certa"] else None
    if novo:
        pct = _pct(preco, novo)
        if preco >= novo:
            return sai("trocar", "trocar", f"O conserto custa {_passa(preco, novo)} um novo.")
        if preco * 2 > novo and velho is not False:
            return sai("trocar", "trocar", f"O conserto custa {pct} de um novo" + (f", e o item já passou da metade do que costuma durar: {_anos(vida)}." if velho
                       else ": mais da metade."))
        if gasto and preco + gasto > novo:
            return sai("trocar", "trocar", f"Somando os {brl(gasto)} já gastos, os consertos passam do preço de um novo.")
        if preco * 2 > novo:
            return sai("consertar", "consertar", f"O conserto custa {pct} de um novo, mas o item tem só {tempo(ida['meses'])}. O comum é durar {_anos(vida)}.")
        return sai("consertar", "consertar", f"O conserto custa {pct} de um novo.")
    if usado:
        if preco >= usado:
            return sai("trocar", "trocar", f"O conserto custa {_passa(preco, usado)} o item vale usado.")
        return sai("consertar", "consertar", f"O conserto custa {_pct(preco, usado)} do que o item vale usado.")
    return None


def _br(iso) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"
