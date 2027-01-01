# O Roteiro conta um frete por loja online: 3 do mesmo item, ou itens diferentes da mesma loja, vão num pedido só. O total das lojas do bairro,
# que não tem frete, continua o mesmo na tela, na ferramenta da IA, na Conversa e no sensor.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary, waits

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-mercado-sol", "Mercado Sol", 0.8, {"endereco": "Rua A, 10"})]), category("online", [("onli-amazon", "Amazon", None)])],
    "lista": [{"produto": "Café Lume", "precos": {"merc-mercado-sol": 10, "onli-amazon": {"preco": 6, "frete": 9, "prazo_dias": 2}}},
              {"produto": "Shampoo Lume", "precos": {"merc-mercado-sol": 12, "onli-amazon": {"preco": 5, "frete": 4, "prazo_dias": 2}}},
              {"produto": "Arroz Lume", "precos": {"merc-mercado-sol": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "online": {"marketplaces": ["amazon"]},
       "lista": [{"produto": "Café Lume", "qtd": 3}, {"produto": "Shampoo Lume"}, {"produto": "Arroz Lume", "qtd": 2}]}
ROUTE = """() => { const t = (e) => e.textContent.replace(/\\u00a0/g, ' ').trim(), r = document.getElementById('route-result');
  return {total: t(r.querySelector('.route-total .via')), paradas: [...r.querySelectorAll('.stop')].map((s) => [t(s.querySelector('b')), t(s.querySelector('.sub')).split(' · ').pop(),
    [...s.querySelectorAll('ul li')].map((l) => l.textContent.replace(/\\u00a0/g, ' ').trim())])}; }"""


async def route(pg, url):
    await pg.goto(url)
    await waits(pg, "() => document.querySelector('.tabbar [data-view=\"roteiro\"]')")
    await pg.click('.tabbar [data-view="roteiro"]')
    await waits(pg, "() => document.querySelector('#route-result .route-total')")
    return await pg.evaluate(ROUTE)


async def main():
    def opens(categories):
        return App(dict(CFG, categorias=categories), fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS))
    async with async_playwright() as p:
        b, pg = await page(p)
        with opens(["mercados", "online"]) as app:
            r = await route(pg, app.url)
            check(r["total"] == "R$ 72,00", f"40 do bairro, 3 cafés e o shampoo por 23, e um frete de 9 ({r['total']})")
            check(r["paradas"] == [["Mercado Sol", "R$ 40,00", ["2 × Arroz LumeR$ 40,00"]],
                                   ["Amazon", "R$ 32,00", ["3 × Café LumeR$ 27,00 c/ frete", "Shampoo LumeR$ 5,00 no mesmo frete"]]],
                  f"com um frete só, os 3 cafés saem mais baratos online; cada linha diz o que entrou nela ({r['paradas']})")

        # Só as lojas do bairro: a conta de sempre, igual nos quatro
        with opens(["mercados"]) as app:
            r, S = await route(pg, app.url), app.S
            best = S.list_states()["sensor.economia_melhor_loja"]
            check(r["total"] == "R$ 82,00", f"na tela ({r['total']})")
            check("- Mercado Sol: 3 itens, R$ 82,00" in S._tool_itinerary({}, S.load_config(), S.read_json(S.OFFERS)), "na ferramenta da IA")
            check("- Mercado Sol: 3 itens, R$ 82,00" in S.chat_context("lista"), "na Conversa")
            check((best["state"], best["attributes"]["total"]) == ("Mercado Sol", 82.0), f"no sensor ({best})")
        await b.close()
    summary()


asyncio.run(main())
