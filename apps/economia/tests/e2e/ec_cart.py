"""No Roteiro, a parada numa loja com o carrinho no site (VTEX) tem o Simular carrinho: a janela com o preço de agora, o frete de entregar e de
retirar, o frete grátis, as promoções e o que está fora do estoque."""
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, new_entry, page, prod, summary

REQUESTS = []


def prepares(stores):
    g = [prod("Café Torrado e Moído 500g", 19.90, "Mercearia/Café"), prod("Leite Integral 1L", 4.58, "Laticínios/Leite")]
    stores.catalog["giassi"] = g
    skus = {}
    for i, p in enumerate(g):
        slug = p["link"].strip("/").split("/")[0]
        skus[str(11 + i)] = p
        stores.route_list[f"/giassi/api/catalog_system/pub/products/search/{slug}/p"] = (lambda q, s=str(11 + i): [{"items": [{"itemId": s}]}])

    def yes(q):
        c = json.loads(q.body)
        REQUESTS.append(c)
        price = {"11": (1790, 1990, "available"), "12": (458, 458, "withoutStock")}
        return {"items": [{"id": x["id"], "quantity": x["quantity"], "price": price[x["id"]][1], "listPrice": price[x["id"]][1],
                           "sellingPrice": price[x["id"]][0], "availability": price[x["id"]][2]} for x in c["items"]],
                "logisticsInfo": [{"slas": [{"id": "Receba em Casa", "price": 496, "shippingEstimate": "1bd", "deliveryChannel": "delivery"},
                                            {"id": "r", "name": "Retire na Loja", "price": 0, "shippingEstimate": "2h", "deliveryChannel": "pickup-in-point"}]}],
                "ratesAndBenefitsData": {"rateAndBenefitsIdentifiers": [{"name": "Frete Grátis acima de R$ 300"}]}}
    stores.route_list["/giassi/api/checkout/pub/orderForms/simulation"] = yes


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café torrado 500 g", "qtd": 2}, {"produto": "Leite integral 1 L"}]}
    with App(cfg, prepare=prepares) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(1500)
            await pg.wait_for_selector("#route-result [data-carrinho]", timeout=12000)
            bt = pg.locator("#route-result [data-carrinho]")
            check(await bt.count() == 1, "a parada no Giassi tem o Simular carrinho")
            check("Simular carrinho" in (await bt.first.inner_text()), "o nome do botão")
            # O Simular carrinho e o Abrir rota no Maps do mesmo tamanho, alinhados, os dois com o ícone
            two = await pg.evaluate("""() => [...document.querySelectorAll('#route-result [data-carrinho], #route-result a.ghost.big')].map(e => { const r = e.getBoundingClientRect();
              return [Math.round(r.left), Math.round(r.width), Math.round(r.height), !!e.querySelector('svg')]; })""")
            check(len(two) == 2 and two[0] == two[1] and two[0][3], f"o Simular carrinho e o Abrir rota do mesmo tamanho, alinhados, com o ícone ({two})")
            await bt.first.click()

            await pg.wait_for_selector("#window:not([hidden])", timeout=8000)
            dlg = await pg.inner_text("#window")
            check("Carrinho no Giassi" in dlg, f"a janela com a loja ({dlg[:60]!r})")
            check(REQUESTS and REQUESTS[-1]["items"][0] == {"id": "11", "quantity": 2, "seller": "giassi01"} and REQUESTS[-1]["postalCode"] == CEP,
                  f"o SKU, a quantidade, a loja e o CEP ({REQUESTS[-1] if REQUESTS else None})")
            for t in ("2 × Café torrado 500 g", "35,80", "Entregar", "Retirar", "grátis", "Frete Grátis acima de R$ 300", "Fora do estoque agora: Leite integral 1 L"):
                check(t in dlg, f"na janela: {t}")
            check("Só uma simulação" not in dlg, f"1.128.0: sem a frase 'Só uma simulação' ({dlg})")
            await pg.locator("#window .window").screenshot(path=SHOTS + "/ec-carrinho.png")
            await pg.click("#window-x")
            # O site da loja demora, e a pessoa foi pôr um item na lista: a janela do carrinho não toma o lugar da dela
            await pg.evaluate("() => { const f = window.fetch; window.fetch = (u, o) => (u === 'api/carrinho' ? new Promise((ok) => { window.arrives = ok; }).then(() => f(u, o)) : f(u, o)); }")
            await bt.first.click()
            await pg.click('.tabbar [data-view="lista"]')
            await new_entry(pg)
            await pg.fill("#new-item", "Sabão de coco")
            asked = len(REQUESTS)
            await pg.evaluate("() => window.arrives()")
            for _ in range(40):
                if len(REQUESTS) > asked: break
                await pg.wait_for_timeout(100)
            await pg.wait_for_timeout(600)
            here = [await pg.text_content("#window-heading-txt"), await pg.locator("#new-item").is_visible() and await pg.input_value("#new-item"), await pg.text_content("#toast")]
            check(here == ["Novo item", "Sabão de coco", "O carrinho no Giassi está pronto. Toque em Simular carrinho para ver."], f"a janela aberta fica, e o aviso diz onde ver ({here})")
            await pg.fill("#new-item", "") if here[1] else None
            await pg.click("#window-x")
            await pg.click('.tabbar [data-view="roteiro"]')
            await bt.first.click()
            await pg.wait_for_function("() => document.getElementById('window-heading-txt').textContent === 'Carrinho no Giassi'")
            check(len(REQUESTS) == asked + 1, f"o que já veio aparece na hora, sem pedir de novo ({len(REQUESTS) - asked})")
            await pg.click("#window-x")
            # O Incluir o que acabou no InventarIA (que foi para o Agora, no Acabando no InventarIA) e o Pedir online saíram da Preparação, também
            # com os consumíveis ligados
            c2 = app.saved_config()
            c2["repor"] = {"cronologia": False, "inventario": True}
            app.api("PUT", "api/config", c2)
            await pg.reload()
            await pg.wait_for_timeout(800)
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(400)
            check(await pg.locator("#rotInvAcabouRow, #rotOnlineRow, #rotPrep .rot-chaves").count() == 0, "sem as duas chaves na Preparação")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
