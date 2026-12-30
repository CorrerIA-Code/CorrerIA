# EconomIA: o nome de cada item, de cada grupo e de cada linha sai inteiro, em quantas linhas precisar, na Minha lista resumida, no Agrupar por, no
# Novo da Reposição e na barra do lado; no celular de 390 e no de 320 px e no computador, também com a letra um pouco mais larga (a do iPhone). Itens
# e lojas inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, waits, page, summary, shot

PAPER, COFFEE, STORE = "Papel higiênico folha dupla neutro 30 metros leve 12 pague 11", "Café torrado em grãos", "Supermercado Boa Compra do Bairro Novo"
OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-boa", STORE, 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)])],
           "lista": [{"produto": PAPER, "precos": {"merc-boa": 24.9, "merc-atacado-norte": 32.9}}, {"produto": COFFEE, "precos": {"merc-boa": 81.9, "merc-atacado-norte": 95.8}}]}
# os nomes à vista que não cabem na linha ou que ficaram cortados
CLIPPED = """(s) => [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 2))
  .map((e) => e.className + ': ' + e.textContent.trim())"""
WIDE = "* { letter-spacing: .3px !important }"


async def integers(pg, sel, how_many, where):
    for letter in ("de costume", "larga"):
        if letter == "larga":
            await pg.add_style_tag(content=WIDE)
        n = await pg.evaluate("(s) => [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length).length", sel)
        check(n >= how_many, f"{where}: {n} nomes à vista")
        check(await pg.evaluate(CLIPPED, sel) == [], f"{where}: cada nome inteiro (letra {letter}) {await pg.evaluate(CLIPPED, sel)}")
        check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{where}: nada passa da largura (letra {letter})")


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": PAPER}, {"produto": COFFEE}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            for w, pc in ((390, False), (320, False), (1280, True)):
                b, pg = await page(p, w, 844, group="loja", tap=not pc)
                await pg.goto(app.url)
                await pg.click('#sidebar [data-lado="lista"]' if pc else '.tabbar [data-view="lista"]')
                await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 2")
                await pg.click('#vis-list [data-vis="resumida"]')
                await waits(pg, "() => document.querySelectorAll('#wish li.mini').length === 2")
                await shot(pg, f"nomes-{w}")
                await integers(pg, "#wish .i-mini .i-prod, #wish .grp-h b" + (", #sidebar .sl-name" if pc else ""), 5 if pc else 3, f"{w} px, a Minha lista")
                check(not pg.errors, f"{w} px: sem erros na página {pg.errors}")
                await b.close()
    summary()


asyncio.run(main())
