# EconomIA 1.1.1: os textos só dizem o que vai acontecer. Com a opção ou a integração desligada, nada promete o que não
# acontece: Rotina de compras sem "Avisar no celular" (o aviso no celular ainda não existe), Compras online só com a aba
# Online, a ordem da busca sem as etapas desligadas em Opções, Similares e código de barras sem a busca direta, a Lista
# do Home Assistant sem sincronizar, o Instagram e a Shopee em Integrações e a loja adicionada à mão com a IA desligada.
import asyncio
import copy
import re

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, check, waits, new_entry, page, prod, summary

BOV = "Açougue/Bovinos"
EVERY = ["Lojas perto de casa.", "Site das lojas sem site.", "Site da loja.", "Busca do site.", "Páginas de produto.",
         "Página de ofertas do site.", "Amazon, Google Shopping e Mercado Livre.", "Shopee e AliExpress.", "Folheto da semana.", "Instagram das lojas.", "Busca na web com IA.",
         "Encarte do site.", "Itens sem preço.", "Site novo."]


def prepares(stores):
    g = [prod("Carne Moída Bovina de Primeira Kg", 39.90, BOV, "kg", 1), prod("Acém Moído Bovino Kg", 32.90, BOV, "kg", 1)]
    stores.catalog["giassi"] = g
    stores.catalog["angeloni"] = [dict(copy.deepcopy(g[0]), categories=[], link=g[0]["link"].replace("/p", "-ang/p"))]
    stores.catalog["angeloni"][0]["items"][0]["sellers"][0]["commertialOffer"]["Price"] = 42.90


def before(S):
    S.write_secrets({"instagram": {"token": "t", "ig_id": "99", "usuario": "casa"}})


async def more(pg, tab):
    await open_more(pg, tab)
    await pg.wait_for_timeout(300)


async def stages(pg):
    """As etapas visíveis da ordem da busca (fim de Mais › Lojas), pelo título de cada uma."""
    return [t.strip() for t in await pg.locator("#mp-lojas ol.instructions li:visible b").all_inner_texts()]


async def section(pg, tab, title):
    """O texto do cartão com esse título, como se lê, o mesmo no celular e no computador."""
    texts = []
    await more(pg, tab)
    for width in (1280, 390):
        await pg.set_viewport_size({"width": width, "height": 844})
        texts.append(" ".join((await pg.locator(f'#v-mais section[aria-labelledby="{title}"]').inner_text()).split()))
    check(texts[0] == texts[1], f"{title}: o mesmo no celular e no computador")
    return texts[1]


async def main():
    ha = FakeHA()
    ha.item_list("todo.compras", "Compras")
    # sem a aba Online (a chave "online" na config faz o app não ligar a aba sozinho)
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "online": {"marketplaces": ["mercadolivre", "amazon"]},
           "lista": [{"produto": "Carne moída bovina de primeira", "compras": []}]}
    with App(cfg, prepare=prepares, before=before, ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            # ----- Rotina de compras: o aviso no celular ainda não existe, então nada fala dele -----
            await more(pg, "casa")
            routine = pg.locator('#v-mais section[aria-labelledby="h-rotina"]')
            txt = await routine.inner_text()
            check(await pg.locator("#avisar").count() == 0 and await pg.locator("#proxAviso").count() == 0, "sem Avisar no celular")
            check("AVIS" not in txt.upper() and "ESPAÇO PARA ESTOQUE" in txt.upper() and "DIAS DE MERCADO" in txt.upper(), f"Rotina de compras não promete aviso ({txt!r})")
            await routine.screenshot(path=SHOTS + "/ecdl-rotina.png")
            # ----- as opções de Online: em Configurações › Casa, só com Online marcado -----
            check(await pg.locator("#online-options").is_hidden(), "sem Online: as opções de mercados que entregam somem")
            await more(pg, "lojas")
            check(await stages(pg) == EVERY, f"a ordem da busca com tudo ligado ({await stages(pg)})")
            how, fuels = await section(pg, "lojas", "h-como"), await section(pg, "opcoes", "h-opcomb")
            check(how.count("Sem IA.") == 8 and "Primeiro o que não gasta IA." in how and "e pela IA. Uma vez por mês." in how, f"com a IA, o cartão diz o que a gasta ({how})")
            check("Os que aparecem em Mais › Combustíveis e nas respostas da IA." in fuels, f"os combustíveis nas respostas da IA ({fuels})")
            # ----- Integrações: de onde vem a IA -----
            await more(pg, "integracoes")
            both = "Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA."
            for source in ("Usa a IA do Home Assistant.", both, "Usa a IA do Home Assistant."):
                check(await pg.text_content("#ai-source") == source, f"o cartão IA só cita o CorrerIA com ele ({source})")
                await pg.click("#correria")
                await pg.wait_for_timeout(400)
            await pg.click("#correria")
            await pg.wait_for_timeout(400)
            # ----- Integrações: Instagram e Shopee -----
            await waits(pg, "() => /Ligado/.test(document.getElementById('iSt').textContent)")
            check(await pg.text_content("#iSt") == "Ligado com a conta @casa: os encartes postados pelas lojas entram na busca.", "Instagram com IA e Folhetos: entra na busca")
            check(await pg.text_content("#shSt") == "Desligada.", f"Shopee sem a API e sem a aba Online: só Desligada ({await pg.text_content('#shSt')})")
            # ----- Lista do Home Assistant: "aparece aqui" só sincronizando -----
            check(await pg.locator("#syncDesc").is_hidden() and await pg.is_disabled("#sync-new"), "Não sincronizar: sem a explicação, opções inativas")
            await pg.select_option("#sync-incoming", "todo.compras")
            await pg.wait_for_timeout(500)
            check(await pg.locator("#syncDesc").is_visible() and "aparece aqui" in await pg.text_content("#syncDesc"), "sincronizando: explica o que acontece")
            await pg.locator('#v-mais section[aria-labelledby="h-ha"]').screenshot(path=SHOTS + "/ecdl-lista-ha.png")
            # ----- Usar IA desligado: o Instagram não lê, a loja adicionada à mão não entra na busca -----
            await pg.click("#use-ai")
            await pg.wait_for_timeout(600)
            check(await pg.text_content("#iSt") == "Ligado com a conta @casa.", f"Instagram sem IA: não diz que entra na busca ({await pg.text_content('#iSt')})")
            await more(pg, "lojas")
            await pg.click("#tabAdd")
            await waits(pg, "() => !document.getElementById('window').hidden && !!document.querySelector('#window-body #add-store')")
            await pg.fill("#new-store", "Mercado da Esquina")
            await pg.click('#new-store-cat-choice [data-v="mercados"]')  # O Tipo de loja em botões
            await pg.fill("#new-store-site", "mercadoesquina.com.br/ofertas")
            await pg.click('#add-store button[type="submit"]')
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.wait_for_timeout(400)
            check(await pg.text_content("#toast") == '"Mercado da Esquina" adicionada.', f"sem IA: só adicionada ({await pg.text_content('#toast')})")
            left = pg.locator("#stores-cats li.row", has_text="Mercado da Esquina")
            t = (await left.inner_text()) if await left.count() == 1 else ""
            check("Adicionada por você" in t and "encarte" not in t and "próxima busca" not in t, f"sem IA: a loja não promete o encarte ({t!r})")
            check(await stages(pg) == ["Lojas perto de casa.", "Site das lojas sem site.", "Site da loja.", "Busca do site.", "Páginas de produto.",
                                       "Página de ofertas do site.", "Amazon, Google Shopping e Mercado Livre.", "Shopee e AliExpress.", "Folhetos já lidos.", "Site novo."], f"sem IA: só as etapas sem IA ({await stages(pg)})")
            without, fuels_without = await section(pg, "lojas", "h-como"), await section(pg, "opcoes", "h-opcomb")
            near = await section(pg, "lojas", "h-lojas")
            check(not re.search(r"\bIA\b", near) and "Mercado da Esquina" in near, f"nem as lojas pedem para ligar a IA ({near})")
            check(not re.search(r"\bIA\b", without) and "Pela busca do Brave, com a chave em Mais fontes de preço. Uma vez por mês." in without, f"sem a IA, o cartão só conta o que funciona e não fala dela ({without})")
            check(not re.search(r"\bIA\b", fuels_without) and "Os que aparecem em Mais › Combustíveis." in fuels_without, f"nem os combustíveis ({fuels_without})")
            await more(pg, "integracoes")
            await pg.click("#use-ai")
            await pg.wait_for_timeout(600)
            check((await section(pg, "lojas", "h-como"), await section(pg, "opcoes", "h-opcomb")) == (how, fuels), "religada, os textos voltam")
            await more(pg, "lojas")
            t = await pg.locator("#stores-cats li.row", has_text="Mercado da Esquina").inner_text()
            check("o encarte de mercadoesquina.com.br é lido a cada busca" in t, f"com IA: o encarte é lido ({t!r})")
            # ----- Opções desligadas: somem da ordem da busca -----
            await more(pg, "opcoes")
            for sw in ("#option-direct", "#option-leaflets", "#option-items"):
                await pg.click(sw)
                await pg.wait_for_timeout(400)
            await more(pg, "lojas")
            check(await stages(pg) == ["Lojas perto de casa.", "Site das lojas sem site.", "Amazon, Google Shopping e Mercado Livre.", "Shopee e AliExpress.", "Busca na web com IA.", "Encarte do site.", "Site novo."],
                  f"sem busca direta, folhetos e itens sem preço: as etapas somem ({await stages(pg)})")
            await pg.locator('#v-mais section[aria-labelledby="h-como"]').screenshot(path=SHOTS + "/ecdl-etapas.png")
            await more(pg, "integracoes")
            await waits(pg, "() => /Ligado/.test(document.getElementById('iSt').textContent)")
            check(await pg.text_content("#iSt") == "Ligado com a conta @casa.", "Instagram com Folhetos desligados: não diz que entra na busca")
            # ----- Minha lista: Similares e código de barras sem a busca direta -----
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            # Sem a busca direta não há similares: o cartão nem oferece o Buscar similares
            meat = pg.locator("#wish li.item", has_text="Carne moída").first
            check(await meat.locator(".i-yes").count() == 0 and await meat.locator(".i-search-again").count() == 1, "Similares sem busca direta: sem o Buscar similares")
            await pg.evaluate("document.getElementById('toast').hidden = true")
            await meat.screenshot(path=SHOTS + "/ecdl-similares.png")
            await new_entry(pg)
            await pg.click("#barcode-btn")
            await pg.fill("#barcode-num", "7891234567895")
            await pg.click("#barcode-find")
            await waits(pg, "() => !document.getElementById('barcode-result').hidden")
            await pg.fill("#barcode-name", "Detergente Teste 500 ml")
            await pg.click("#barcode-by")
            await pg.wait_for_timeout(500)
            check(await pg.text_content("#toast") == '"Detergente Teste 500 ml" entrou na lista com o código de barras.', f"código sem busca direta ({await pg.text_content('#toast')})")
            # ----- religar a busca direta: volta o Buscar similares -----
            await more(pg, "opcoes")
            await pg.click("#option-direct")
            await pg.wait_for_timeout(400)
            await pg.click('.tabbar [data-view="lista"]')
            check(await pg.locator("#wish li.item", has_text="Carne moída").first.locator(".i-yes").get_attribute("aria-pressed") == "false", "com busca direta: o Similares, desligado")
            # ----- aba Online ligada: as opções dela voltam, e a Shopee pela IA quando marcada -----
            c = app.saved_config()  # a busca ainda não trouxe nada online: liga a aba pela config, como o Salvar de Configurações › Casa
            c["categorias"] = ["mercados", "online"]
            app.api("PUT", "api/config", c)
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await more(pg, "casa")
            check(await pg.locator("#online-options").is_visible(), "com Online: as opções de mercados que entregam em Configurações › Casa")
            await more(pg, "lojas")
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            await pg.wait_for_timeout(300)
            # A Shopee se liga na lista da aba Online (sem o Onde procurar de Compras online)
            await pg.locator("#mp-lojas details.inactive > summary").click()  # os marketplaces desmarcados ficam nas Inativas
            await pg.locator('#mp-lojas input[data-mkt="shopee"]').check()
            await pg.wait_for_timeout(500)
            await more(pg, "integracoes")
            await waits(pg, "() => /Desligada:/.test(document.getElementById('shSt').textContent)")
            check(await pg.text_content("#shSt") == "Desligada: a Shopee entra pela busca com IA.", "Shopee marcada, com IA e a aba Online: entra pela busca com IA")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
