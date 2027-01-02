# EconomIA: o que só a casa sabe do preço, na tela: o Não é este em cada preço e a volta, o Tenho desconto neste, o Aqui eu não compro da loja, o Novo cupom escrito
# (o que entra na conta, o do valor mínimo na parada e o que só é lembrado), o Já usei e o Preço por quantidade do Comprar agora. Casa inventada; 390 px claro e
# 1280 px escuro.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, category, check, close_dialog, open_actions, open_more, page, summary, waits, was_saved

TOMATO, MEAT, SUNSCREEN, MILK = "Tomate", "Carne moída 500 g", "Protetor solar Lume FPS 50", "Leite Aurora 1 L"
SAUCE = "Molho de tomate Lume 340 g"
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8), ("merc-lua", "Mercado Lua", 1.4)])],
          "lista": [{"produto": TOMATO, "precos": {"merc-sol": {"preco": 3, "obs": SAUCE}, "merc-lua": {"preco": 9, "obs": "Tomate italiano"}}, "links": {"merc-sol": "https://mercadosol.exemplo/molho"}},
                    {"produto": MEAT, "precos": {"merc-sol": 30, "merc-lua": 35}}, {"produto": SUNSCREEN, "precos": {"merc-sol": 59.9, "merc-lua": 55}},
                    {"produto": MILK, "precos": {"merc-sol": 6, "merc-lua": 8}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": False, "lista": [{"produto": TOMATO}, {"produto": MEAT}, {"produto": SUNSCREEN}, {"produto": MILK, "qtd": 2}]}
BEST = "(k) => document.querySelector('#wish .item[data-k=\"' + k + '\"] .i-best').textContent.replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()"
CUT = "() => { semCorte.conferir(document); return document.documentElement.scrollWidth <= innerWidth; }"


async def coupon(pg, store, gives, product="", code=""):
    await pg.click("#coupon-new")
    await pg.select_option("#coupon-store", label=store)
    await pg.fill("#coupon-gives", gives)
    await pg.fill("#coupon-product", product)
    await pg.fill("#coupon-code", code)


async def main():
    async with async_playwright() as p:
        for width, dark_tone in ((390, False), (1280, True)):
            tag, computer = f"{width} px", width > 1000
            with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
                b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=not computer, open_items=True)
                await pg.goto(app.url)
                await pg.wait_for_selector("[data-comprei]", state="attached")
                best = lambda k: pg.evaluate(BEST, k)  # noqa: E731, B023
                await pg.click("#sidebar [data-lado='lista']" if computer else ".tabbar [data-view='lista']")
                card = pg.locator("#wish .item[data-k='tomate']")
                await pg.screenshot(path=f"{SHOTS}/own-list-{width}.png", full_page=True)

                # o Não é este e a volta
                await card.locator(".i-best-wrap .not-this").click()
                check("R$ 9,00" in await best("tomate") and "Mercado Lua" in await best("tomate"), f"{tag}: vale o próximo ({await best('tomate')})")
                check(await was_saved(app, lambda c: c["lista"][0]["recusados"][0]["nome"] == SAUCE), f"{tag}: guardado para as próximas buscas")
                row = (await card.locator(".i-refused").text_content()).replace("\u00a0", " ")
                check(row.startswith(f"Não é este: {SAUCE} (Mercado Sol)"), f"{tag}: o que foi tirado, no fim do item ({row})")
                await card.screenshot(path=f"{SHOTS}/own-refused-{width}.png")
                await card.locator("[data-not-back]").click()
                check("R$ 3,00" in await best("tomate") and await card.locator(".i-refused").count() == 0, f"{tag}: voltou")

                # o desconto de um produto só
                await card.locator("[data-own-discount]").click()
                await pg.fill("#own-discount-much", "muito")
                await pg.click("#own-discount-form .btn")
                check(await pg.locator("#own-discount-form").is_visible(), f"{tag}: o que não é um desconto não entra")
                await pg.fill("#own-discount-much", "80%")
                await pg.select_option("#own-discount-store", label="Mercado Lua")
                await pg.fill("#own-discount-how", "assinatura")
                await pg.screenshot(path=f"{SHOTS}/own-discount-{width}.png")
                await pg.click("#own-discount-form .btn")
                await waits(pg, "() => document.querySelector('#wish .item[data-k=\"tomate\"] .i-best').textContent.indexOf('com o seu desconto') > 0")
                check("R$ 1,80" in await best("tomate"), f"{tag}: o mais barato conta com ele ({await best('tomate')})")
                check("Desconto: 80%" in await card.locator("[data-own-discount]").text_content(), f"{tag}: o botão diz quanto")
                check(await pg.evaluate(CUT), f"{tag}: nada passa da largura")

                # o que não compro nesta loja
                await open_more(pg, "lojas", computer)
                store = pg.locator("#store-list li.row, .store-card li.row, li.row").filter(has_text="Mercado Sol").first
                await open_actions(store)
                await pg.locator("[data-not-here='merc-sol']").click()
                await pg.click("#not-here-parts [data-part='carne']")
                await pg.fill("#not-here-other", "Queijo")
                await pg.screenshot(path=f"{SHOTS}/own-not-here-{width}.png")
                await pg.click("#not-here-form .btn")
                check(await was_saved(app, lambda c: c["lojas"]["nao_compro"] == {"merc-sol": ["carne", "Queijo"]}), f"{tag}: guardado na loja")
                await waits(pg, "() => document.querySelector('[data-not-here=\"merc-sol\"]').textContent.trim() === 'Não compro: carne, Queijo'")

                # os cupons escritos, sem a IA
                await coupon(pg, "Mercado Sol", "20%", "Protetor solar")
                await pg.screenshot(path=f"{SHOTS}/own-coupon-{width}.png")
                await pg.click("#new-coupon-form .btn")
                await waits(pg, "() => document.querySelectorAll('#coupon-list li').length === 1")
                for args in (("Mercado Sol", "R$ 5 acima de R$ 200", "", "SOL5"), ("Mercado Sol", "Leve 3 pague 2", "")):
                    await coupon(pg, *args)
                    await pg.click("#new-coupon-form .btn")
                await waits(pg, "() => document.querySelectorAll('#coupon-list li').length === 3")
                await pg.locator("#cupSec").screenshot(path=f"{SHOTS}/own-coupons-{width}.png")
                check(await pg.evaluate(CUT), f"{tag}: os cupons cabem")

                await pg.click("#sidebar [data-lado='lista']" if computer else ".tabbar [data-view='lista']")
                text = await best("protetor solar lume fps 50")
                check("R$ 47,92" in text and "com o seu cupom" in text and "Mercado Sol" in text, f"{tag}: o cupom entra na conta ({text})")
                aside = (await pg.locator("#wish .item[data-k='carne moida 500 g'] .i-aside").text_content()).replace("\u00a0", " ")
                check("Mercado Lua" in await best("carne moida 500 g") and "aqui você não compra carne" in aside, f"{tag}: a carne passa para a outra loja, e a linha diz por quê ({aside})")
                await pg.screenshot(path=f"{SHOTS}/own-list2-{width}.png", full_page=True)

                # a parada: o que falta para o cupom e o que só dá para lembrar
                await pg.click("#sidebar [data-lado='roteiro']" if computer else ".tabbar [data-view='roteiro']")
                await pg.wait_for_selector("#route-result .stop")
                stops = (await pg.locator("#route-result").text_content()).replace("\u00a0", " ")
                check("para usar o cupom: R$ 5 acima de R$ 200 (SOL5)" in stops and "Você tem um cupom no Mercado Sol: Leve 3 pague 2" in stops, f"{tag}: a parada diz dos cupons")
                await pg.screenshot(path=f"{SHOTS}/own-route-{width}.png", full_page=True)

                # o preço por quantidade, anotado na loja
                await pg.locator("[data-comprar='merc-sol']").click()
                await pg.click("#purchase-tier")
                await pg.select_option("#tier-item", label=MILK)
                await pg.fill("#tier-n", "3")
                await pg.fill("#tier-price", "4,00")
                await pg.screenshot(path=f"{SHOTS}/own-tier-{width}.png")
                await pg.click("#tier-form .btn")
                await pg.wait_for_selector("#purchase-list")
                rows = (await pg.locator("#purchase-list").text_content()).replace("\u00a0", " ")
                check("com mais 1, cada um sai R$ 4,00" in rows, f"{tag}: a compra volta, com a dica ({rows})")
                await pg.screenshot(path=f"{SHOTS}/own-purchase-{width}.png")
                await close_dialog(pg)

                # usou o cupom: sai da conta
                await open_more(pg, "lojas", computer)
                await pg.locator("#coupon-list li").filter(has_text="20%").locator("[data-coupon-used]").click()
                check(await was_saved(app, lambda c: any(k.get("usado") for k in c["cupons_meus"])), f"{tag}: usado")
                await pg.click("#sidebar [data-lado='lista']" if computer else ".tabbar [data-view='lista']")
                check("Mercado Lua" in await best("protetor solar lume fps 50"), f"{tag}: sem o cupom, volta o mais barato")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
