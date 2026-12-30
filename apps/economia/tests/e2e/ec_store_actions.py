# EconomIA 0.19.0: Mais › Lojas, as ações: Encontrar lojas (o mapa falso, o andamento do teste de preço e o resumo),
# o resultado do teste em cada loja ("Preço pelo site", "Como foi testado"), Adicionar site de ofertas numa loja (site
# inválido, @ do Instagram), Testar agora, Adicionar loja que não apareceu (com e sem site, remover) e Buscar preços agora.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_actions, open_more, check, waits, page, prod, summary


def prepares(stores):
    b = stores.base
    stores.regions["super-vale"] = "vale01"
    stores.catalog["super-vale"] = [prod("Leite Integral Tirol 1L", 4.59, "Laticínios/Leites")]
    stores.route_list["/overpass"] = lambda p: {"elements": [
        {"type": "node", "lat": -23.5045, "lon": -46.65, "tags": {"name": "Farmácia Bem Estar", "amenity": "pharmacy", "addr:street": "Rua das Flores", "addr:housenumber": "100"}},
        {"type": "node", "lat": -23.509, "lon": -46.65, "tags": {"name": "Super Vale", "shop": "supermarket", "website": b + "/super-vale/"}}]}


async def row(pg, name):
    return pg.locator("#stores-cats li.row", has_text=name).first


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["farmacias", "mercados", "online"], "usar_ia": False, "lista": [{"produto": "Leite integral"}]}
    with App(cfg, fetch=False, prepare=prepares, ha=FakeHA(), service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "lojas")
            # ----- Encontrar lojas -----
            await pg.click("#find-stores-2")
            await waits(pg, "() => /Testei 2 lojas/.test(document.getElementById('stores-find-msg').textContent)", 30000)
            msg = await pg.text_content("#stores-find-msg")
            check("até 5 km (OpenStreetMap)." in msg and "1 com preço direto do site, 1 sem fonte de preço sem IA." in msg, f"o resumo do mapa e do teste ({msg})")
            check(await pg.locator("#stores-find-msg [data-buscar-ja]").is_visible(), "oferece Buscar preços agora")
            check(not await pg.is_disabled("#find-stores-2"), "o botão volta")
            await pg.click('#stores-tabs [data-loja-aba="mercados"]')
            # De onde vem o preço (e o exemplo) fica dentro do Como foi testado, recolhido
            shop = (await (await row(pg, "Super Vale")).inner_text()).replace("\xa0", " ")
            check("PREÇO PELO SITE" not in shop.upper() and "Como foi testado" in shop, f"Super Vale: recolhido ({shop[:140]})")
            await (await row(pg, "Super Vale")).locator("details.source-detail summary").click()
            shop = (await (await row(pg, "Super Vale")).locator("details.source-detail").inner_text()).replace("\xa0", " ")
            check("PREÇO PELO SITE" in shop.upper() and "ex.: Leite Integral Tirol 1L por R$ 4,59" in shop, f"Super Vale: preço pelo site, ao abrir ({shop[:140]})")
            steps = await (await row(pg, "Super Vale")).locator("details.source-detail ul").inner_text()
            check("✓ Site com busca direta" in steps and "✓ Achei \"leite\" no site" in steps, f"Como foi testado ({steps})")
            await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecla-mercados.png")
            await pg.click('#stores-tabs [data-loja-aba="farmacias"]')
            well = (await (await row(pg, "Farmácia Bem Estar")).inner_text()).upper()
            check("SEM FONTE DE PREÇO" in well and "ADICIONAR SITE" in well and "RUA DAS FLORES, 100" in well, "a farmácia sem site: sem fonte, com o botão do site")
            check("LIGUE A IA" not in well, "com a IA desligada, nada pede para ligar")
            # ----- site da loja: inválido e @ do Instagram -----
            await (await row(pg, "Farmácia Bem Estar")).locator("[data-site]").click()
            form = pg.locator("#stores-cats form[data-site-form]")
            await form.locator("input").fill("abc")
            await form.locator("button[type=submit]").click()
            check(await pg.text_content("#toast") == "Esse endereço não parece um site.", "site inválido")
            await form.locator("input").fill("@bemestar_farma")
            await form.locator("button[type=submit]").click()
            await pg.wait_for_timeout(700)
            add = app.saved_config()["lojas"]["adicionar"]
            check(add == [{"categoria": "farmacias", "nome": "Farmácia Bem Estar", "site": "https://www.instagram.com/bemestar_farma/"}], f"o @ vira o endereço do Instagram ({add})")
            check("@bemestar_farma" in await (await row(pg, "Farmácia Bem Estar")).inner_text(), "a loja mostra o Instagram")
            # ----- Testar agora -----
            await open_actions(await row(pg, "Farmácia Bem Estar"))
            await (await row(pg, "Farmácia Bem Estar")).locator("[data-testar]").click()
            check("Testando…" in await (await row(pg, "Farmácia Bem Estar")).inner_text(), "Testando…")
            await waits(pg, "() => /Farmácia Bem Estar:/.test(document.getElementById('toast').textContent)", 20000)
            check(await pg.text_content("#toast") == "Farmácia Bem Estar: veja em Como foi testado.", "o resumo do teste")
            await waits(pg, "() => /Tem Instagram/.test(document.getElementById('stores-cats').textContent)")
            det = (await row(pg, "Farmácia Bem Estar")).locator("details.source-detail")
            check(await det.get_attribute("open") is not None and "Tem Instagram (@bemestar_farma): ligue o Instagram em Mais › Configurações › Integrações › Mais fontes de preço" in await det.inner_text(),
                  "Como foi testado abre sozinho, com o passo do Instagram")
            await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecla-testar.png")
            # ----- Adicionar loja que não apareceu (pela janela Nova loja, pelo + / Adicionar / F2) -----
            await pg.click("#tabAdd")
            await waits(pg, "() => !document.getElementById('window').hidden && !!document.querySelector('#window-body #add-store')")
            await pg.fill("#new-store", "ab")
            await pg.click('#add-store button[type="submit"]')
            check(await pg.text_content("#store-msg") == "Escreva o nome da loja.", "nome curto")
            await pg.fill("#new-store", "Mercado da Esquina")
            await pg.click('#new-store-cat-choice [data-v="mercados"]')  # O Tipo de loja em botões
            await pg.fill("#new-store-site", "não é site")
            await pg.click('#add-store button[type="submit"]')
            check(await pg.text_content("#store-msg") == "O site de ofertas não parece um endereço válido.", "site inválido")
            await pg.fill("#new-store-site", "mercadoesquina.com.br/ofertas")
            await pg.click('#add-store button[type="submit"]')
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.wait_for_timeout(400)
            check(await pg.text_content("#toast") == '"Mercado da Esquina" adicionada.', "adicionada (com a IA desligada, não promete o encarte)")
            add = app.saved_config()["lojas"]["adicionar"]
            check({"categoria": "mercados", "nome": "Mercado da Esquina", "site": "https://mercadoesquina.com.br/ofertas"} in add, "com https://")
            # A aba Online aparece antes da primeira busca com ela; a loja sem localização fica nela, como as outras
            check(await pg.locator('#stores-tabs [data-loja-aba="online"]').count() == 1, "a busca ainda não trouxe nada online: a aba Online já aparece")
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            left = pg.locator("#stores-cats li.row", has_text="Mercado da Esquina")
            check(await left.count() == 1 and "Adicionada por você" in await left.inner_text() and "encarte" not in await left.inner_text(),
                  "a loja adicionada, ainda sem localização, aparece em Online")
            check("MERCADOS SEM LOCALIZAÇÃO" in (await pg.text_content("#stores-cats")).upper(), "no grupo sem localização")
            await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecla-adicionada.png")
            await pg.fill("#store-search", "ESQUINA mercado")
            await pg.wait_for_timeout(120)
            vis = await pg.evaluate("[...document.querySelectorAll('#stores-cats li.row')].filter(l => l.getClientRects().length).map(l => l.textContent)")
            check(len(vis) == 1 and "Mercado da Esquina" in vis[0], f"1.145.2: o Procurar acha as palavras em qualquer ordem ({len(vis)})")
            await pg.fill("#store-search", "")
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            await left.locator("button.rm").click()
            await pg.wait_for_timeout(700)
            await pg.click('#stores-tabs [data-loja-aba="mercados"]')
            check(not any(a["nome"] == "Mercado da Esquina" for a in app.saved_config()["lojas"]["adicionar"]), "remover")
            # ----- Buscar preços agora -----
            await pg.click("#stores-find-msg [data-buscar-ja]")
            await waits(pg, "() => document.getElementById('fetch').disabled", 10000)
            await waits(pg, "() => !document.getElementById('fetch').disabled", 30000)
            await pg.click('.tabbar [data-view="lista"]')
            await waits(pg, "() => /4,59/.test(document.getElementById('wish').textContent)")
            milk = (await pg.locator("#wish li.item", has_text="Leite integral").inner_text()).replace("\xa0", " ")
            check("Super Vale" in milk and "R$ 4,59" in milk, "a loja achada pelo mapa já traz o preço pelo site, sem IA")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
