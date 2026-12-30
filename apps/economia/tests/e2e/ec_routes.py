# EconomIA 1.117.0: de carro, pelo Routes do Google (a chave do Google Places). No Roteiro, os km e o tempo de carro de
# cada parada e a melhor ordem pelo Google (ida e volta); na oferta comparada, o que a outra loja economiza e os km a mais
# (ida e volta); no cartão do Google Places, os passos com a Routes API. Com o Routes recusando: a linha que explica,
# no Roteiro e no cartão, e as distâncias em linha reta.
import asyncio
from datetime import datetime, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_sources, open_more, category, check, waits, page, summary

PLACE = {(-23.509, -46.65): (1400, 300), (-23.5, -46.664): (2100, 420), (-23.518, -46.65): (3000, 600)}
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("aurora", "Mercado Aurora", 1.0, {"lat": -23.509, "lon": -46.65}),
                           ("brisa", "Mercado Brisa", 1.5, {"lat": -23.5, "lon": -46.664}),
                           ("cedro", "Mercado Cedro", 2.0, {"lat": -23.518, "lon": -46.65})],
              offers=[{"id": "of1", "rede": "aurora", "produto": "Café Vale 500 g", "preco_normal": 24.9, "preco_oferta": 19.9}])],
    "lista": [{"produto": "Café Vale 500 g", "precos": {"aurora": 10.0, "brisa": 20.0, "cedro": 20.0}},  # cada loja com o seu mais barato:
              {"produto": "Arroz Campo 5 kg", "precos": {"aurora": 30.0, "brisa": 20.0, "cedro": 30.0}},  # o Roteiro recomenda as três
              {"produto": "Feijão Serra 1 kg", "precos": {"aurora": 30.0, "brisa": 30.0, "cedro": 20.0}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "roteiro": {"paradas": 3},
       "lista": [{"produto": "Café Vale 500 g"}, {"produto": "Arroz Campo 5 kg"}, {"produto": "Feijão Serra 1 kg"}]}


def routes(refusal):
    def matrix(p):
        if refusal:
            return 403, {"error": {"code": 403, "message": "Routes API has not been used in project 1 before or it is disabled."}}
        out = []
        for i, d in enumerate(p.json()["destinations"]):
            ll = d["waypoint"]["location"]["latLng"]
            m, s = PLACE[(round(ll["latitude"], 3), round(ll["longitude"], 3))]
            out.append({"originIndex": 0, "destinationIndex": i, "distanceMeters": m, "duration": f"{s}s", "condition": "ROUTE_EXISTS"})
        return out

    def route(p):
        if refusal:
            return 403, {"error": {"code": 403}}
        n = len(p.json()["intermediates"])
        return {"routes": [{"distanceMeters": 7400, "duration": "1500s", "optimizedIntermediateWaypointIndex": list(range(n))[::-1]}]}

    def prepares(stores):
        stores.route_list["/rotas/matriz"], stores.route_list["/rotas/rota"] = matrix, route
    return prepares


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    S.write_secrets({"google": {"key": "chave-google"}})
    S.write_json(S.COMPARISONS, {"of1": {"precos": [{"loja": "Mercado Cedro", "preco": 15.9, "equivale": 15.9}],
                                          "em": datetime.now(timezone.utc).isoformat(timespec="seconds")}})


def t(s):
    return (s or "").replace("\xa0", " ")


async def stops(pg):
    return [t(await li.locator(".stop-h").inner_text()) for li in await pg.locator("#route-result .stop").all()]


async def itinerary(pg):
    await pg.click('.tabbar [data-view="roteiro"]')
    await pg.wait_for_timeout(400)


async def main():
    with App(CFG, fetch=False, prepare=routes(False), before=before, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await itinerary(pg)
            await waits(pg, "() => /Ordem pelo Google/.test(document.getElementById('route-result').textContent)", 10000)
            ps = await stops(pg)
            check([x.split("\n")[0].strip() for x in ps] == ["1", "2", "3"] and len(ps) == 3, f"três paradas ({ps})")
            names = [await li.locator(".stop-h b").inner_text() for li in await pg.locator("#route-result .stop").all()]
            check(names == ["Mercado Cedro", "Mercado Brisa", "Mercado Aurora"], f"na ordem do Google ({names})")
            ced = t(await pg.locator("#route-result .stop", has_text="Mercado Cedro").locator(".sub").inner_text())
            check(ced.startswith("3,0 km · 10 min de carro · "), f"os km e o tempo de carro da parada ({ced})")
            hint = t(await pg.text_content("#route-result"))
            check("Ordem pelo Google, de carro: 7,4 km e 25 min, ida e volta." in hint, "a ordem do Google, com o total de ida e volta")
            check("Routes API" not in hint, "sem a linha da recusa")
            await pg.locator("#roteiro").screenshot(path=SHOTS + "/ecs-rotas-roteiro.png")
            await pg.click('.tabbar [data-view="ofertas"]')
            await pg.wait_for_timeout(600)
            cmp = t(await pg.text_content('[data-cmpdet="of1"]'))
            check("Mercado Cedro: economiza R$ 4,00, mas são 3,2 km a mais (ida e volta)." in cmp, f"na oferta, o que economiza e os km a mais ({cmp})")
            await open_more(pg, "integracoes")
            await open_sources(pg, "google")
            steps = [t(x) for x in await pg.locator("#g-how-to ol.instructions li").all_text_contents()]
            check(len(steps) == 5 and "só avisa por e-mail: ele não trava nada" in steps[4] and any("Ative também a Routes API e inclua na restrição da chave" in x for x in steps), f"o passo da Routes API ({steps})")
            check(not await pg.evaluate("document.getElementById('g-how-to').open"), "com a chave, os passos fechados")
            check(await pg.locator("#g-routes-st").is_hidden(), "o Routes respondeu: sem a linha da recusa")
            # A Hora de sair do CronologIA, com a mesma chave: desligada de início; ligada, as consultas do mês
            check(await pg.locator("#g-leave").is_visible() and not await pg.is_checked("#option-leave") and "Achar endereços" not in await pg.text_content("#gLimits"),
                  "Hora de sair do CronologIA: à vista com a chave, desligada, sem as consultas")
            await pg.click("#option-leave")
            await waits(pg, "() => document.getElementById('gLimits').textContent.includes('Achar endereços')")
            ct = [t(x) for x in await pg.locator("#gLimits .api-quota-top").all_text_contents()]
            check(len(ct) == 4 and "de 900" in ct[0] and "de 4.500" in ct[1] and "de 9.000" in ct[3], f"ligada, as consultas do mês, por tipo ({ct})")
            await pg.wait_for_timeout(700)
            check(app.saved_config()["repor"]["sair"] is True, "guardada")
            # o limite da pessoa, no lugar do da tabela
            await pg.click("#gLimits summary")
            check(await pg.get_attribute("#google-limit-lojas", "placeholder") == "900" and round((await pg.locator("#google-limit-lojas").bounding_box())["height"]) == 50, "vazio, o da tabela, num campo de 50 px")
            await pg.fill("#google-limit-lojas", "3.000")
            await pg.press("#google-limit-lojas", "Tab")
            await waits(pg, "() => document.querySelector('#gLimits .api-quota-v').textContent.includes('de 3.000')")
            check("Depois de 1.000 no mês, o Google cobra." in await pg.text_content("#gLimits"), "acima do grátis, diz que o Google cobra")
            for wid, theme_name in ((390, "light"), (320, "light"), (1280, "dark")):
                await pg.set_viewport_size({"width": wid, "height": 900})
                await pg.emulate_media(color_scheme=theme_name)
                await pg.wait_for_timeout(300)
                check(await pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{wid} px: nada passa da largura")
                await pg.locator('#sources [data-fonte="google"]').screenshot(path=f"{SHOTS}/ec-sair-{wid}.png")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    with App(CFG, fetch=False, prepare=routes(True), before=before, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await itinerary(pg)
            await waits(pg, "() => /Routes API/.test(document.getElementById('route-result').textContent)", 10000)
            hint = t(await pg.text_content("#route-result"))
            check("O Google recusou o Routes: ative também a Routes API e inclua na restrição da chave do Google Places. As distâncias ficam em linha reta." in hint,
                  "a recusa explicada no Roteiro")
            check("Ordem sugerida:" not in hint, "sem a legenda de ordem sugerida")
            ced = t(await pg.locator("#route-result .stop", has_text="Mercado Cedro").locator(".sub").inner_text())
            check(ced.startswith("2,0 km · "), f"a distância em linha reta ({ced})")
            await open_more(pg, "integracoes")
            await open_sources(pg, "google")
            st = await pg.text_content("#g-routes-st")
            check(await pg.locator("#g-routes-st").is_visible() and "Routes API" in st, f"a recusa no cartão do Google Places ({st})")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
