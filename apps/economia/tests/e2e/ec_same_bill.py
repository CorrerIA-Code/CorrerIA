# A mesma conta em todo lugar: a Minha lista, o Agora, o Roteiro, o Deixar para depois e o Mandar a lista dizem o mesmo valor e a mesma loja, com
# uma e com várias unidades. O frete é um por loja online, e o parecido nunca ganha do produto certo. Lojas, preços e casa inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary, waits
from inside import on_the_inside

MARKET, NORTH, AMAZON, STORE_B = "merc-mercado-sol", "merc-norte", "onli-amazon", "onli-loja-b"
CATEGORIES = [category("mercados", [(MARKET, "Mercado Sol", 0.8, {"endereco": "Rua A, 10"}), (NORTH, "Atacado Norte", 1.5, {"endereco": "Rua B, 20"})]),
              category("online", [(AMAZON, "Amazon", None), (STORE_B, "Loja B", None)])]
COFFEE, SHAMPOO, WING, RICE = "Café Lume", "Shampoo Lume", "Coxinha da asa", "Arroz Lume"


def net(price, shipping):
    return {"preco": price, "frete": shipping, "prazo_dias": 2}


def opens(prices, quantities=None, similar=None, stops=2, categories=("mercados", "online")):
    items = [{"produto": k, **({"qtd": quantities[k]} if k in (quantities or {}) else {})} for k in prices]
    offers = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": CATEGORIES, "lista": [{"produto": k, "precos": v} for k, v in prices.items()]}

    def before(S):
        S.write_json(S.OFFERS, offers)
        S.write_json(S.loose.SIMILAR, similar or {})
    return App({"cep": CEP, "raio_km": 5, "categorias": list(categories), "online": {"marketplaces": ["amazon"]}, "roteiro": {"paradas": stops, "escopo": "tudo"}, "lista": items},
               fetch=False, before=before)


# O que cada lugar diz. O texto do Mandar a lista é o que vai para a área de transferência
SAYS = """async () => { const t = (e) => e ? e.textContent.replace(/[\\u00a0\\s]+/g, ' ').trim() : '', T = ECO_T, r = document.getElementById('route-result');
  const card = (li) => ({valor: t(li.querySelector('.i-best .via')), loja: t(li.querySelector('.i-store')), outras: [...li.querySelectorAll('.i-others .i-chip')].map(t), online: t(li.querySelector('.i-online'))});
  T.ui.listaResumida = false; T.renderList(); const cards = {}; document.querySelectorAll('#wish li.item').forEach((li) => { cards[t(li.querySelector('.i-prod'))] = card(li); });
  let sent = ''; Object.defineProperty(navigator, 'clipboard', {configurable: true, get: () => ({writeText: (x) => { sent = x; return Promise.resolve(); }})});
  Object.defineProperty(navigator, 'share', {configurable: true, get: () => undefined}); T.sendList(); await new Promise((f) => setTimeout(f, 50));
  const sum = {}; T.state.lista.forEach((it) => { const p = T.pricesOf(it.produto, T.qtyOf(it)); if (p.length){ const s = T.summaryPrice({it: it, r: T.pace(it.compras)}, p); sum[it.produto] = [s.v, T.G[s.id].nome]; } });
  return {cartoes: cards, resumida: sum, agora: [t(document.getElementById('heroK')), t(document.getElementById('hero-value'))], total: t(r.querySelector('.route-total .via')), sub: t(r.querySelector('.route-sub')),
    paradas: Object.fromEntries([...r.querySelectorAll('.stop')].map((s) => [t(s.querySelector('b')), [...s.querySelectorAll('ul li')].map(t)])), dicas: [...r.querySelectorAll('p.hint')].map(t), texto: sent}; }"""


async def says(pg, app):
    await on_the_inside(pg, app.url)
    await waits(pg, "() => document.querySelector('.tabbar [data-view=\"roteiro\"]')")
    await pg.click('.tabbar [data-view="roteiro"]')
    await waits(pg, "() => document.querySelector('#route-result .route-total')")
    return await pg.evaluate(SAYS)


async def units(pg):
    with opens({COFFEE: {MARKET: 10, AMAZON: net(6, 9)}}, {COFFEE: 3}) as app:
        r = await says(pg, app)
        c = r["cartoes"][COFFEE]
        check(c["valor"] == "R$ 27,003 × R$ 6,00 + frete R$ 9,00" and c["loja"].startswith("Amazon"), f"3 unidades, na Minha lista: um frete só, e a Amazon ({c})")
        check(c["outras"] == ["Mercado SolR$ 30,00"], f"as outras opções também são das 3 ({c['outras']})")
        check("R$ 27,00 por 3 unidades na Amazon (frete R$ 9,00)" in c["online"] and "Economiza R$ 3,00 pedindo online" in c["online"], f"o online ou na loja ({c['online']})")
        check(r["resumida"] == {COFFEE: [27, "Amazon"]}, f"a lista resumida ({r['resumida']})")
        check(r["agora"] == ["Economia possível", "R$ 3,00"], f"o Agora ({r['agora']})")
        check(r["total"] == "R$ 27,00" and list(r["paradas"]) == ["Amazon"] and "economia de R$ 1,50" in r["sub"], f"o Roteiro ({r['total']}, {r['sub']}, {r['paradas']})")
        check("Total: R$ 27,00" in r["texto"] and "Amazon (online)" in r["texto"], f"o Mandar a lista ({r['texto']})")
        t = await pg.evaluate("() => { const c = ECO_T.itemPaid(ECO_T.state.lista[0]); return [c.loja, c.precos[c.loja], c.precos['merc-mercado-sol'], c.n]; }")
        check(t == [AMAZON, 9, 10, 3], f"o Quanto pagou?: a mesma loja, e cada uma com a parte dela do frete ({t})")
        t = await pg.evaluate("""() => { const T = ECO_T; T.state.lista[0].escolha = {rede: 'merc-mercado-sol'}; T.renderList(); T.renderItinerary();
          const t = (s) => document.querySelector(s).textContent.replace(/\\u00a0/g, ' '); return [t('#wish .i-best .via'), t('#wish .i-choice-note'), t('#route-result .route-total .via')]; }""")
        check(t[0] == "R$ 30,003 × R$ 10,00" and t[1].startswith("O mais barato é R$ 27,00 no Amazon.") and t[2] == "R$ 30,00", f"com a sua escolha no mercado ({t})")
    with opens({COFFEE: {MARKET: 10, AMAZON: net(6, 9)}}) as app:
        r = await says(pg, app)
        check(r["cartoes"][COFFEE]["valor"] == "R$ 10,00" and r["resumida"] == {COFFEE: [10, "Mercado Sol"]}, f"com uma unidade, o mercado ({r['cartoes']})")
        check(r["agora"][1] == "R$ 5,00" and list(r["paradas"]) == ["Mercado Sol"] and "Total: R$ 10,00" in r["texto"], f"e o resto igual ({r})")
    # Dois itens do mesmo pedido: um frete só no Agora e no Roteiro
    with opens({COFFEE: {MARKET: 20, AMAZON: net(6, 9)}, SHAMPOO: {MARKET: 20, AMAZON: net(5, 9)}}) as app:
        r = await says(pg, app)
        check(r["total"] == "R$ 20,00" and r["agora"][1] == "R$ 20,00", f"dois do mesmo pedido pagam um frete só ({r['total']}, {r['agora']})")
    # Só uma loja tem os dois: juntar o frete não é economia
    with opens({COFFEE: {AMAZON: net(6, 9)}, SHAMPOO: {AMAZON: net(5, 9)}}) as app:
        r = await says(pg, app)
        check(r["total"] == "R$ 20,00" and "economia" not in r["sub"], f"sem outra loja, não há economia ({r['total']}, {r['sub']})")


async def similar(pg):
    with opens({WING: {AMAZON: net(20, 0), STORE_B: net(10, 0)}}, similar={"coxinha da asa": ["Loja B"]}) as app:
        r = await says(pg, app)
        check(r["cartoes"][WING]["valor"] == "R$ 20,00" and r["total"] == "R$ 20,00" and list(r["paradas"]) == ["Amazon"], f"online, o parecido mais barato não toma o lugar ({r['total']}, {r['paradas']})")
        check("Amazon (online)" in r["texto"] and "Loja B" not in r["texto"], f"nem no texto ({r['texto']})")
        check("economia" not in r["sub"], f"nem entra na economia ({r['sub']})")
    # Nas lojas do bairro: com o parecido e o arroz no Atacado Norte, a parada é onde há o produto certo. Nem o Sem limite de paradas o troca
    with opens({WING: {MARKET: 20, NORTH: 10}, RICE: {MARKET: 9, NORTH: 4}}, similar={"coxinha da asa": ["Atacado Norte"]}, stops=1, categories=["mercados"]) as app:
        r = await says(pg, app)
        check(r["total"] == "R$ 29,00" and list(r["paradas"]) == ["Mercado Sol"], f"no bairro também ({r['total']}, {r['paradas']})")
        check([x for x in r["dicas"] if "Sem limite" in x] == ["Sem limite de paradas: 2 lojas, R$ 24,00."], f"o Sem limite de paradas também ({r['dicas']})")
    with opens({WING: {NORTH: 10}}, similar={"coxinha da asa": ["Atacado Norte"]}) as app:
        r = await says(pg, app)
        check(r["total"] == "R$ 10,00", f"só com o parecido, ele entra ({r['total']})")


async def later(pg):
    async def limit(route):
        await route.fulfill(json={"tem": True, "ligado": True, "aviso": "", "ate": "2027-01-31", "nome": "Mercado", "limite": 800, "gasto": 790, "categorias": ["Mercado"]})
    await pg.route("**/api/limite*", limit)
    with opens({COFFEE: {MARKET: 20, AMAZON: net(6, 9)}, SHAMPOO: {AMAZON: net(5, 9)}}, {COFFEE: 3}) as app:
        await on_the_inside(pg, app.url)
        await waits(pg, "() => document.querySelector('.tabbar [data-view=\"roteiro\"]')")
        await pg.click('.tabbar [data-view="roteiro"]')
        await pg.evaluate("() => { ECO_T.state.repor.limite = true; ECO_T.renderItinerary(); }")
        await waits(pg, "() => { ECO_T.renderItinerary(); return document.getElementById('route-later'); }")
        await pg.click("#route-later")
        dialog = "() => [document.getElementById('purchase-tot').textContent.replace(/\\u00a0/g, ' '), ...[...document.querySelectorAll('[data-dep] .purchase-v')].map((x) => x.textContent.replace(/\\u00a0/g, ' '))]"
        r = await pg.evaluate(dialog)
        check(r == ["R$ 32,00Passa R$ 22,00", "R$ 27,00", "R$ 5,00"], f"o café leva o frete do pedido ({r})")
        await pg.click(f'[data-dep]:has-text("{COFFEE}")')
        r = await pg.evaluate(dialog)
        check(r == ["R$ 14,00Passa R$ 4,00", "R$ 27,00", "R$ 14,00"], f"sem o café, o shampoo paga o frete: ainda não cabe ({r})")
        await pg.click("#dep-end")
        await waits(pg, "() => !document.getElementById('purchase-tot')")
        await waits(pg, "() => document.getElementById('route-result').textContent.indexOf('Passa') >= 0")
        t = await pg.evaluate("() => document.getElementById('route-result').textContent.replace(/[\\u00a0\\s]+/g, ' ')")
        check("Passa R$ 4,00 do limite" in t and "TotalR$ 14,00" in t, f"e o Roteiro diz o mesmo ({t[:260]})")


async def main():
    async with async_playwright() as p:
        b, pg = await page(p, without_csp=True)
        for part in (units, similar, later):
            await part(pg)
        await b.close()
    summary()


asyncio.run(main())
