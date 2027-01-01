# EconomIA: o que a casa ama vem do InventarIA (o servidor diz o item da lista e as lojas cujo preço é o amado, no amados do api/estado). O cartão
# mostra o coração com o porquê e, com preço, a conta contra o mais barato do item; a lista resumida, o coração ao lado do nome. Os odiados saem no
# servidor (tests/test_tastes.py). A página do add-on com a API de mentira (fake_api.py), marcas inventadas.
import asyncio

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi, example
from base_e2e import check, waits, page, summary, shot

ITEM_LIST = [i["produto"] for i in example()["lista"]]
MILK, CREAM, COFFEE = (next(p for p in ITEM_LIST if p.startswith(c)) for c in ("Leite UHT", "Creme dental", "Café"))
LOVED = {MILK: {"nome": "Leite Rex Integral", "porque": "Não talha no café", "redes": ["sol"]},
          CREAM: {"nome": CREAM, "redes": ["estrela"]},
          COFFEE: {"nome": "Café Zeta", "porque": "O cheiro", "redes": []}}

LOVED_ONE = """(k) => { const li = [...document.querySelectorAll('#wish li.item')].find(l => l.querySelector('.i-prod').textContent === k);
  return li ? [...li.querySelectorAll('.i-loved')].map(p => p.textContent.replace(/\\u00a0/g, ' ')) : null; }"""


async def main():
    async with async_playwright() as p:
        api = FakeApi("vazio")
        api.state["amados"] = LOVED
        b, pg = await page(p, dark_tone=False)
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        milk = await pg.evaluate(LOVED_ONE, MILK)
        check(milk and milk[0] == "Vocês amam Leite Rex Integral: Não talha no café", f"o coração com o nome e o porquê ({milk})")
        check(milk and len(milk) == 2 and "sai R$ 5,49 (Mercado Sol), 17% a mais que o mais barato: R$ 4,69" in milk[1],
              f"a conta: o amado (R$ 5,49) contra o mais barato (R$ 4,69, o do clube no Mercado Serra) ({milk})")
        cream = await pg.evaluate(LOVED_ONE, CREAM)
        check(cream and cream[0] == "Vocês amam" and "O que vocês amam é o mais barato: R$ 8,99" in cream[1],
              f"o amado é o mais barato; com o mesmo nome do item, sem repetir o nome ({cream})")
        coffee = await pg.evaluate(LOVED_ONE, COFFEE)
        check(coffee == ["Vocês amam Café Zeta: O cheiro"], f"sem uma loja com o amado: só o coração ({coffee})")
        other = next(p for p in ITEM_LIST if p not in LOVED)
        check(await pg.evaluate(LOVED_ONE, other) == [], "o item sem amado: nada")
        check(await pg.evaluate("() => getComputedStyle(document.querySelector('.i-loved svg')).fill") != "none", "o coração cheio")
        await pg.evaluate("(k) => [...document.querySelectorAll('#wish li.item')].find(l => l.querySelector('.i-prod').textContent === k).scrollIntoView()", MILK)
        await shot(pg, "amados-cartao")
        # a lista resumida: o coração ao lado do nome
        await pg.click('#vis-list [data-vis="resumida"]')
        await waits(pg, "() => document.querySelector('#wish li.mini')")
        n = await pg.evaluate("() => [...document.querySelectorAll('#wish li.mini')].filter(l => l.querySelector('.i-mini-loved')).length")
        check(n == 3, f"resumida: o coração nos 3 amados ({n})")
        await shot(pg, "amados-resumida")

        # só o odiado tem preço: o item diz qual é, no lugar de «A última busca não achou.»
        api.state["ofertas"]["lista"] = [dict(i, precos={}, tamanhos=[], so_odiado="Café Ômega", vistos={"sol": {"em": "2099-01-01T09:00:00-03:00"}}) if i["produto"] == COFFEE else i for i in api.state["ofertas"]["lista"]]
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        await pg.click('#vis-list [data-vis="completa"]')
        why = await pg.evaluate("""() => [...document.querySelectorAll("#wish li.item")].map((e) => e.textContent.replace(/\\s+/g, ' ').trim()).filter((t) => t.includes("odiados"))""")
        check(len(why) == 1 and "Sem preço" in why[0] and "Só achei Café Ômega, que está nos odiados." in why[0], f"só o odiado: o item diz ({why})")
        await b.close()
    summary()


asyncio.run(main())
