# EconomIA: os tipos de loja do Onde (Configurações › Casa). O que não estava marcado na última busca continua lá para marcar, e, marcado só ele, a tela
# abre e diz o que fazer. A casa é inventada.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, open_more, page, summary, was_saved

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("farmacias", [("farm-azul", "Farmácia Azul", 0.8)])],
          "lista": [{"produto": "Sabonete de Exemplo", "precos": {"farm-azul": 4}}]}
CONFIG = {"cep": CEP, "raio_km": 5, "categorias": ["farmacias"], "online": {"marketplaces": []}, "lista": [{"produto": "Sabonete de Exemplo"}]}
KINDS = "() => [...document.querySelectorAll('#catsCfg .pick')].map((b) => [b.textContent.trim(), b.getAttribute('aria-pressed') === 'true'])"


async def opened(p, app):
    b, pg = await page(p)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    await pg.goto(app.url)
    await pg.wait_for_function("() => !document.documentElement.classList.contains('no-data')")
    return b, pg, errors


async def main():
    async with async_playwright() as p:
        with App(CONFIG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
            b, pg, _ = await opened(p, app)
            await open_more(pg, "casa")
            kinds = await pg.evaluate(KINDS)
            check(kinds == [["Farmácias", True], ["Mercados", False], ["Pet shops", False], ["Online", False], ["Postos de combustível", True]], f"todos os tipos, também os que a última busca não trouxe ({kinds})")
            if ["Mercados", False] in kinds:
                await pg.click('#catsCfg [data-v="mercados"]')
            check(await was_saved(app, lambda c: c["categorias"] == ["farmacias", "mercados"]), "e um deles se marca de novo")
            await b.close()
        with App(dict(CONFIG, categorias=["mercados"]), fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
            b, pg, errors = await opened(p, app)
            check(not errors and await pg.locator("#wish .item").count() == 1, f"a tela abre só com um tipo que nenhuma busca trouxe ({errors[:1]})")
            await pg.evaluate("() => document.querySelector('.tabbar [data-view=\"ofertas\"]').click()")
            empty = (await pg.text_content("#deals")).strip()
            check(empty == "Nenhuma oferta nas lojas que você acompanha. Toque em Buscar ofertas.", f"as Ofertas dizem o que fazer ({empty})")
            await b.close()
    summary()


asyncio.run(main())
