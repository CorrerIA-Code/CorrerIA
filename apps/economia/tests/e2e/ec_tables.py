# EconomIA: Configurações › Dados › Tabelas: uma linha por tabela do governo, com o dia em que foi conferida e a fonte; o Atualizar agora busca na hora, e a
# lista nova da Farmácia Popular vale sem reabrir a página. O servidor das tabelas é de mentira (fake_tables.py), e na página solta o cartão é o do exemplo.
import asyncio
import os
from datetime import date

from playwright.async_api import async_playwright

from base_e2e import APP, CEP, SHOTS, App, open_more, check, waits, page, summary
from fake_tables import FakeTables, bundled, every_name

PAGE = os.path.join(APP, "www", "index.html")
ROWS = "() => [...document.querySelectorAll('#tablesList li')].map((l) => [l.querySelector('b').textContent, l.querySelector('span').textContent.trim(), l.querySelector('a').href])"
TOAST = "(t) => document.getElementById('toast').textContent === t"
WIDE = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
BUTTON = """() => { const b = document.getElementById('tablesRefresh'), r = b.getBoundingClientRect(), c = document.getElementById('cfgTabelas').getBoundingClientRect(), v = document.getElementById('backup-see').getBoundingClientRect();
  return {height: Math.round(r.height), same: Math.round(v.height), inside: r.left >= c.left && r.right <= c.right, icon: !!b.querySelector('svg')}; }"""


def day(name):
    """O dia em que foi conferida; a do Google, o mais antigo dos números dele que o EconomIA usa."""
    table = bundled(name)
    when = min(table["data"]["servicos"][s]["lido"] for s in ("lojas_perto", "lojas_texto", "lugares", "rotas", "distancias")) if name == "google-limits" else table["updated"]
    return "/".join(reversed(when.split("-")))


async def main():
    today = date.today().isoformat()
    with FakeTables() as site, App({"cep": CEP, "categorias": ["farmacias"], "lista": [{"produto": "Losartana 50 mg"}]}, fetch=False, env={"TABELAS_URL": site.url}) as app:
        expected = [[title, f"Conferida em {day(name)}. Ver a fonte", bundled(name)["source"]] for name, title in (("medicine-icms", "ICMS dos remédios por estado"), ("popular-pharmacy", "Lista da Farmácia Popular"), ("allergens", "Alimentos das alergias"), ("google-limits", "Limites do Google"), ("stores", "Lojas da internet"), ("flyer-sites", "Sites de folhetos"), ("suggested-names", "Clubes das lojas"))]
        expected.append(["Códigos de erro das lojas", f"Conferida em {day('service-errors')}. Ver a fonte", "https://github.com/CorrerIA-Code/.github/blob/main/tables/service-errors.json"])
        expected += [[title, f"Conferida em {day(name)}. Ver a fonte", bundled(name)["source"]] for name, title in (("produce-season", "Fruta e verdura da época"), ("food-storage", "Quanto dura o que estraga"), ("dog-food", "Quanto come um cachorro"))]
        expected.append(["Limites do TomTom", expected[3][1], "https://docs.tomtom.com/pricing"])
        async with async_playwright() as p:
            for width, dark in ((320, True), (390, False), (1280, False)):
                wide = width > 1000
                site.tables.clear()
                b, pg = await page(p, width, 900 if wide else 844, tap=not wide, dark_tone=dark)
                await pg.goto(app.url)
                await open_more(pg, "dados", wide)
                card = pg.locator("#cfgTabelas")
                await card.scroll_into_view_if_needed()
                rows = await pg.evaluate(ROWS)
                if width == 320:
                    check(rows == expected, f"uma linha por tabela, com o dia e a fonte ({rows})")
                m = await pg.evaluate(BUTTON)
                check(m["height"] == m["same"] and m["inside"] and m["icon"], f"{width}: o botão como os outros da aba ({m})")
                check(await pg.evaluate(WIDE) <= 0, f"{width}: nada passa da largura")
                await card.screenshot(path=f"{SHOTS}/ec-tabelas-{width}.png")
                await pg.click("#tablesRefresh")
                await pg.wait_for_function(TOAST, arg="Não consegui buscar agora. Continua valendo a tabela que está aqui.")
                check(await pg.is_enabled("#tablesRefresh") and (await pg.inner_text("#tablesRefresh")).strip() == "Atualizar agora", f"{width}: sem resposta, diz e o botão volta")
                if width == 320:
                    for name in every_name():
                        site.tables[name] = bundled(name)
                    await pg.click("#tablesRefresh")
                    await pg.wait_for_function(TOAST, arg="As tabelas já estão em dia")
                    await pg.click('.tabbar [data-view="lista"]')
                    check("De graça" in await pg.inner_text("#wish"), "a losartana está na lista de hoje")
                    # a lista do mês novo, sem ela
                    new = site.tables["popular-pharmacy"]
                    new["updated"] = today
                    new["data"].update(mes="2026-12", remedios=[r for r in new["data"]["remedios"] if not r["nome"].startswith("Losartana")])
                    await open_more(pg, "dados")
                    await pg.click("#tablesRefresh")
                    await pg.wait_for_function(TOAST, arg="Tabela nova: Lista da Farmácia Popular")
                    check((await pg.evaluate(ROWS))[1][1] == f"Conferida em {'/'.join(reversed(today.split('-')))}. Ver a fonte", "a linha diz o dia novo")
                    await pg.click('.tabbar [data-view="lista"]')
                    await waits(pg, "() => !document.getElementById('wish').textContent.includes('De graça')")
                    check(True, "a lista nova vale na hora, sem reabrir")
                check(not pg.errors, f"{width}: sem erro na página ({pg.errors})")
                await b.close()
            b, pg = await page(p, 390, 844, tap=True)

            async def loose(route):
                await route.fulfill(**({"path": PAGE, "content_type": "text/html"} if route.request.url == "http://exemplo.test/" else {"status": 404, "body": ""}))
            await pg.route("**/*", loose)
            await pg.goto("http://exemplo.test/")
            await open_more(pg, "dados")
            check([r[0] for r in await pg.evaluate(ROWS)] == ["ICMS dos remédios por estado", "Lista da Farmácia Popular", "Alimentos das alergias", "Limites do Google", "Lojas da internet", "Sites de folhetos", "Clubes das lojas", "Códigos de erro das lojas", "Fruta e verdura da época", "Quanto dura o que estraga", "Quanto come um cachorro", "Limites do TomTom"], "na página solta, as do exemplo")
            await pg.click("#tablesRefresh")
            await pg.wait_for_function(TOAST, arg="No Home Assistant, este botão busca as tabelas na hora.")
            await open_more(pg, "opcoes")
            await pg.locator("#option-generic").scroll_into_view_if_needed()
            if not await pg.is_checked("#option-generic"):
                await pg.click("#option-generic")
            rate = [r for r in bundled("medicine-icms")["data"]["geral"] if r["uf"] == "ES" and r["desde"] <= today][-1]["icms"].replace(".", ",")
            check(" ".join((await pg.text_content("#option-icms-st")).split()) == f"Muda o preço máximo por lei. Na tabela de {day('medicine-icms')}, é {rate}%.", "na página solta, o ICMS e o dia são os da tabela")
            await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
