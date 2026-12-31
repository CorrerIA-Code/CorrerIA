# EconomIA 1.40.0: Mais › Configurações › Integrações › AliExpress Afiliados: App Key e App Secret (o errado é recusado
# pela assinatura), Salvar e testar com o exemplo, o App Secret só como ••••, o AliExpress marcado sozinho em Mais › Lojas ›
# Online, o Preço direto da loja na linha dele, o status ao recarregar, Apagar; nada passa da largura no celular de 320 px.
import asyncio
import hashlib
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_sources, open_more, check, waits, page, summary

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "relatorio": {"aliexpress": 1}, "categorias": [
    {"id": "online", "nome": "Online", "singular": "Online", "redes": [], "lojas": [], "cupons": [], "ofertas": []}], "lista": []}


def there(p):
    everything = dict({k: v[0] for k, v in p.query.items()}, **p.form())
    signs = everything.pop("sign", "")
    correct = hashlib.md5(("segredo-ali" + "".join(k + everything[k] for k in sorted(everything)) + "segredo-ali").encode()).hexdigest().upper()
    if signs != correct:
        return {"error_response": {"type": "ISV", "code": "IncompleteSignature", "msg": "The request signature does not conform to platform standards"}}
    return {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 200, "result": {"products": {"product": [
        {"product_title": "Garrafa Térmica Inox 1 L", "target_sale_price": "39.90", "target_sale_price_currency": "BRL", "evaluate_rate": "97%",
         "product_detail_url": "https://pt.aliexpress.com/item/1005009876543.html"}]}}}}}


async def st(pg, el, txt, ms=20000):
    try:
        await waits(pg, f"() => document.getElementById('{el}').textContent.indexOf({json.dumps(txt)}) >= 0", ms)
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"#{el} não mostrou {txt!r} (está: {await pg.text_content('#' + el)!r})") from e
    return await pg.text_content("#" + el)


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados", "online"], "lista": [], "online": {"marketplaces": ["mercadolivre", "amazon"]}}
    with App(cfg, fetch=False, prepare=lambda lj: lj.route_list.__setitem__("/aliexpress", there), before=lambda S: S.write_json(S.OFFERS, OFFERS),
             service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            await st(pg, "alSt", "Desligado")
            await open_sources(pg, "ali")
            ints = await pg.eval_on_selector_all("#sources > .source", "els => els.map(e => e.dataset.fonte)")
            check(ints.index("ali") == ints.index("shopee") + 1, f"AliExpress logo depois da Shopee ({ints})")
            card = pg.locator('#sources [data-fonte="ali"]')
            check(await card.locator(".grouping-l > svg").count() == 1 and await pg.inner_text("#h-there") == "AliExpress", "a linha, com o ícone")
            # App Secret errado: a assinatura não confere
            await pg.fill("#al-app", "512345")
            await pg.fill("#al-password", "errado")
            await pg.click("#al-save")
            await st(pg, "alSt", "recusou a assinatura")
            check("error" in await pg.get_attribute("#alSt", "class"), "App Secret errado: o AliExpress recusa (a assinatura não confere)")
            for _ in range(20):  # a tela grava logo depois de mostrar a resposta
                if "aliexpress" in app.saved_config()["online"]["marketplaces"]:
                    break
                await pg.wait_for_timeout(250)
            check("aliexpress" in app.saved_config()["online"]["marketplaces"], "salvar marca o AliExpress em Mais › Lojas › Online")
            # certo
            await pg.fill("#al-password", "segredo-ali")
            await pg.click("#al-save")
            t = await st(pg, "alSt", "Pronto")
            check(t == "Pronto. Exemplo: Garrafa Térmica Inox 1 L por R$ 39,90.", f"o exemplo do teste ({t})")
            check(await pg.input_value("#al-password") == "••••••••••••••••" and await pg.locator("#al-password-ok").is_visible(), "o App Secret aparece só como ••••")
            check((app.S.read_json(app.folder + "/segredos.json") or {}).get("aliexpress") == {"app_key": "512345", "secret": "segredo-ali"}, "fica no Home Assistant")
            await card.screenshot(path=SHOTS + "/ecal-cartao.png")
            # recarregar: ligado, e o App Secret não volta para a página
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await open_more(pg, "integracoes")
            await open_sources(pg, "ali")
            t = await st(pg, "alSt", "Ligado")
            check(t == "Ligado. Os preços do AliExpress vêm direto do AliExpress.", f"ligado ({t})")
            check(await pg.input_value("#al-app") == "512345", "o App Key aparece")
            check("segredo-ali" not in await pg.content(), "o App Secret não está na página")
            # Mais › Lojas › Online: marcado, com o Preço direto da loja
            await open_more(pg, "lojas")
            if await pg.locator('#stores-tabs [data-loja-aba="online"]').is_visible():  # só Online com lojas: sem as abas
                await pg.click('#stores-tabs [data-loja-aba="online"]')
            await pg.wait_for_timeout(300)
            row = pg.locator("#mp-lojas li.row", has=pg.locator('input[data-mkt="aliexpress"]')).first
            check(await row.locator('input[data-mkt="aliexpress"]').is_checked(), "AliExpress marcado em Online")
            check(await row.locator(".chip", has_text="Preço direto da loja").count() == 1, "com o Preço direto da loja")
            # desmarcado: o status diz
            await row.locator('input[data-mkt="aliexpress"]').uncheck()
            await pg.wait_for_timeout(800)
            await open_more(pg, "integracoes")
            t = await st(pg, "alSt", "desmarcado")
            check(t == "Ligado, mas o AliExpress está desmarcado em Mais › Lojas › Online.", f"desmarcado ({t})")
            # Apagar
            await pg.click("#al-delete")
            await st(pg, "alSt", "Desligado")
            check("aliexpress" not in (app.S.read_json(app.folder + "/segredos.json") or {}), "Apagar tira as chaves")
            check(await pg.input_value("#al-app") == "" and await pg.locator("#al-delete").is_hidden(), "os campos vazios, sem o Apagar")
            await b.close()
            # 320 px: nada passa da largura
            b, pg = await page(p, width=320)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            await open_sources(pg, "ali")
            await pg.locator('#sources [data-fonte="ali"]').scroll_into_view_if_needed()
            wide = await pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(wide <= 0, f"320 px: nada passa da largura ({wide})")
            await pg.locator('#sources [data-fonte="ali"]').screenshot(path=SHOTS + "/ecal-320.png")
            await b.close()
    summary()


asyncio.run(main())
