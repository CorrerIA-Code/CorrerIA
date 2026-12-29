"""O que entrou no inventário e o que foi vendido num ano, para a página do CorrerIA. O valor das vendas só vai quando ela pede
(`dinheiro`): lá, a chave começa desligada. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas:
{nome: n}, meses: {"2026-07": n}, mais: [frase] [, dinheiro: [frase]]}."""
from reports.relatorio_inventaria import brl

plural = lambda n, um, muitos: f"{n} {um if n == 1 else muitos}"  # noqa: E731


def da_casa(comodos, itens, vendidos, ano, hoje, dinheiro=False):
    """comodos e itens: os que aparecem (visible_data); vendidos: os da mesma casa, com o soldAt."""
    a, salas = str(ano), {r["id"]: r.get("name") or "" for r in comodos}
    dia = lambda i: str(i.get("createdAt") or "")[:10]  # noqa: E731
    todos = [i for i in list(itens) + list(vendidos) if dia(i)]
    novos = [i for i in todos if dia(i)[:4] == a]
    meses, por_sala = {}, {}
    for i in novos:
        m = dia(i)[:7]
        meses[m] = meses.get(m, 0) + 1
        s = salas.get(i.get("room")) or ""
        if s:
            por_sala[s] = por_sala.get(s, 0) + 1
    v = [i for i in vendidos if str(i.get("soldAt") or "")[:4] == a]
    mais = []
    if len(por_sala) > 1:
        s = min(por_sala, key=lambda x: (-por_sala[x], x))
        mais.append(f"Onde mais entrou coisa foi {s}: {plural(por_sala[s], 'item', 'itens')}.")
    if v:
        mais.append(f"{plural(len(v), 'item vendido', 'itens vendidos')}.")
    out = {"app": "inventario", "ano": ano, "desde": max(min((dia(i) for i in todos), default=hoje.isoformat()), f"{a}-01-01"),
           "ate": hoje.isoformat() if hoje.year == ano else f"{a}-12-31",
           "feito": {"n": len(novos), "um": "item cadastrado", "muitos": "itens cadastrados"}, "pessoas": {}, "meses": meses, "mais": mais}
    if dinheiro:
        total = sum(float(i.get("soldValue") or 0) for i in v)
        out["dinheiro"] = [f"As vendas renderam {brl(total)}."] if total else []
    return out
