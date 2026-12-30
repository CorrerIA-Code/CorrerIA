# O TomTom sem nenhuma chave do Google: a linha dele em Integrações (os passos, a chave recusada, a que vale, as consultas do mês e a Hora de sair do
# CronologIA) e a melhor ordem do Roteiro, com o crédito. O serviço é de mentira, com a forma da documentação.
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_e2e import CEP, SHOTS, App, open_sources, open_more, category, check, waits, page, summary  # noqa: E402
from test_tomtom import KEY, TomTomFalso  # noqa: E402

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("aurora", "Mercado Aurora", 1.0, {"lat": -23.509, "lon": -46.65}), ("brisa", "Mercado Brisa", 1.5, {"lat": -23.5, "lon": -46.664})])],
    "lista": [{"produto": "Café Vale 500 g", "precos": {"aurora": 10.0, "brisa": 20.0}}, {"produto": "Arroz Campo 5 kg", "precos": {"aurora": 30.0, "brisa": 20.0}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "roteiro": {"paradas": 2}, "lista": [{"produto": "Café Vale 500 g"}, {"produto": "Arroz Campo 5 kg"}]}
fake = []


def t(s):
    return (s or "").replace("\xa0", " ")


def before(S):
    S.write_json(S.OFFERS, OFFERS)


async def main():
    with App(CFG, fetch=False, prepare=lambda stores: fake.append(TomTomFalso(stores)), before=before, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            await open_sources(pg, "tomtom")
            row = pg.locator('#sources [data-fonte="tomtom"]')
            check(await row.locator(".grouping-val").inner_text() == "· Desligado" and await pg.locator("#t-leave").is_hidden(), "desligado de início, sem a Hora de sair")
            check(await pg.evaluate("document.getElementById('t-how-to').open") and await row.locator("ol.instructions li").count() == 3, "sem a chave, os três passos abertos")
            await pg.click("#t-save")
            check(await pg.text_content("#tSt") == "Cole a chave do TomTom.", "sem a chave, diz o que falta")
            fake[0].state = 403
            await pg.fill("#t-key", KEY)
            await pg.click("#t-save")
            await waits(pg, "() => /recusou a chave/.test(document.getElementById('tSt').textContent)")
            fake[0].state = None
            await pg.click("#t-test")
            await waits(pg, "() => /^Pronta/.test(document.getElementById('tSt').textContent)")
            check(t(await pg.text_content("#tLimits")).count("de 18.000") == 2, "as consultas do mês à vista, dos caminhos e dos endereços")
            await pg.click("#option-leave-t")
            await pg.wait_for_timeout(700)
            check(app.saved_config()["repor"]["sair"] is True, "a Hora de sair ligada só com o TomTom")
            check(KEY not in await pg.content(), "a chave não volta para a tela")
            for wid, theme_name in ((390, "light"), (320, "dark"), (1280, "dark")):
                await pg.set_viewport_size({"width": wid, "height": 900})
                await pg.emulate_media(color_scheme=theme_name)
                await pg.wait_for_timeout(300)
                check(await pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{wid} px: nada passa da largura")
                await row.screenshot(path=f"{SHOTS}/ec-tomtom-{wid}.png")
            await pg.set_viewport_size({"width": 390, "height": 844})
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="roteiro"]')
            await waits(pg, "() => /Ordem pelo TomTom/.test(document.getElementById('route-result').textContent)", 10000)
            text = t(await pg.text_content("#route-result"))
            check("Ordem pelo TomTom, de carro: 12,3 km e 34 min, ida e volta. © TomTom" in text, f"a ordem do TomTom com o crédito ({text[:200]})")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            check(KEY not in json.dumps(app.saved_config()), "a chave fica fora da configuração")
            await b.close()


asyncio.run(main())
summary()
