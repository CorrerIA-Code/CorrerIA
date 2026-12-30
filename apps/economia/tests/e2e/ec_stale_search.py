# EconomIA 1.31.0: a última busca completa com mais de 3 dias ficava em alerta no alto (Última busca há N dias, com Buscar agora). A linha saiu,
# também da barra lateral; o Buscar ofertas fica no alto, à vista. Lojas e preços inventados.
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary, shot


def offers(days):
    d = (date.today() - timedelta(days=days)).isoformat()
    return {"versao": 2, "gerado_em": f"{d}T16:38:00-03:00",
            "categorias": [category("mercados", [("merc-azul", "Mercado Azul", 1.0)])],
            "lista": [{"produto": "Café torrado em grãos", "precos": {"merc-azul": 81.9}}]}


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café torrado em grãos"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, offers(9))) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator("#sync, #syncText, #syncBuscar").count() == 0, "9 dias: nenhuma linha da última busca no alto")
            check("Última busca" not in await pg.inner_text("header.header"), "nem o texto dela")
            await shot(pg, "search-velha")
            await b.close()
            b, pg = await page(p, 1280, 800)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator(".side-sync, .side-search").count() == 0, "no computador, a barra lateral também sem ela")
            check(await pg.locator("#fetch-top").is_visible() and "Buscar ofertas" in await pg.inner_text("#fetch-top"), "o Buscar ofertas no alto")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())
