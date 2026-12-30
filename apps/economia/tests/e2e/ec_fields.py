# EconomIA 1.19.0, o padrão da família: os campos de texto aberto (o Colar mensagem) aumentam puxando o canto e guardam o tamanho no aparelho
# (text-areas.js, o mesmo arquivo dos outros apps; no add-on, embutido na página); aberto de novo, o campo volta como ficou. A caixa da Conversa (que
# cresce sozinha) fica de fora. 390 px, escuro. E os botões das telas de Mais (fora de Dados, que já era assim) na largura do cartão no celular, dois
# lado a lado dividindo a linha; 280 px no computador; o Salvar do CEP na largura do cartão. E a ação do meio da barra de baixo (Buscar) só com o
# ícone: o nome fica para o leitor de tela.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_sources, open_more, check, close_dialog, new_entry, page, summary

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "ia": {"fotos": "ai_task.claude"}, "lista": [{"produto": "Leite integral"}]}


WID = """(s) => [...document.querySelectorAll(s)].filter((b) => b.checkVisibility()).map((b) => { const p = b.closest('.sub-box, .panel, section'), cs = getComputedStyle(p);
  return [Math.round(b.getBoundingClientRect().width), Math.round(p.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight))]; })"""


async def paste(pg):
    await pg.click('.tabbar [data-view="lista"]')
    await pg.wait_for_timeout(300)
    await new_entry(pg)  # O Colar mensagem na janela Novo item
    await pg.click("#textoBtn")
    await pg.wait_for_timeout(300)


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    with App(CFG, fetch=False, ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await paste(pg)
            ta = pg.locator("#fotoTxt")
            check(await ta.is_visible(), "Colar mensagem aberto")
            check(await ta.evaluate("(e) => getComputedStyle(e).resize") == "vertical", "Colar mensagem: dá para aumentar")
            await ta.evaluate("(e) => { e.style.height = '240px'; }")  # como puxar o canto
            await pg.wait_for_timeout(700)
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await paste(pg)
            h = await pg.locator("#fotoTxt").evaluate("(e) => Math.round(parseFloat(e.style.height))")
            check(h == 240, f"aberto de novo, do tamanho que ficou ({h})")
            keys = await pg.evaluate("Object.keys(localStorage).filter((k) => k.startsWith('textareas:'))")
            check(keys == ["textareas:EconomIA:fotoTxt"], f"guardado no aparelho, com o nome do app ({keys})")
            check(await pg.locator("#chatTxt").evaluate("(e) => getComputedStyle(e).resize") != "vertical", "a caixa da Conversa fica de fora")
            await pg.locator("#fotoTxt").scroll_into_view_if_needed()
            await pg.screenshot(path=f"{SHOTS}/ec-campos-390.png")
            await close_dialog(pg)
            # O + no meio da barra, só o ícone
            middle = await pg.evaluate("""() => { const b = document.getElementById('tabAdd'), t = b.querySelector('.so-leitor'), c = (e) => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; };
              return [b.getAttribute('aria-label'), Math.round(t.getBoundingClientRect().width), Math.round(Math.abs(c(b.querySelector('.pill')) - c(document.querySelector('.tabbar [data-view="mais"]')))), !!b.querySelector('.pill svg path[d="M12 5v14"]')]; }""")
            check(middle[0] == "Adicionar: novo item" and middle[1] <= 1 and middle[2] <= 3 and middle[3], f"o + só com o ícone, no meio da barra ({middle})")
            # os botões de Mais › Configurações › Integrações
            await open_more(pg, "integracoes")
            await pg.wait_for_timeout(500)
            w = await pg.evaluate(WID, "#iaTestar")
            check(w and abs(w[0][0] - w[0][1]) <= 2, f"Verificar de novo na largura do cartão (no quadro da IA, 1.37.0) ({w})")
            await open_sources(pg, "shopee")  # Numa linha do Mais fontes de preço
            pair = await pg.evaluate(WID, "#shSalvar, #shTestar")
            check(len(pair) == 2 and pair[0][0] == pair[1][0] and abs(pair[0][0] * 2 + 8 - pair[0][1]) <= 3, f"Salvar e testar e Testar dividem a linha ({pair})")
            await pg.locator("#iaTestar").scroll_into_view_if_needed()
            await pg.screenshot(path=f"{SHOTS}/ec-campos-integracoes-390.png")
            await open_more(pg, "casa")
            await pg.wait_for_timeout(400)
            # O Onde, agora na aba Casa, salva sozinho
            check(await pg.locator("#ondeForm button[type=submit]").count() == 0 and await pg.locator("#mp-casa #cep").is_visible(), "o Onde sem o Salvar, na aba Casa")
            find = await pg.evaluate(WID, "#acharLojas")
            check(find and abs(find[0][0] - find[0][1]) <= 2, f"Encontrar lojas na largura do cartão ({find})")
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
            # no computador, 280 px
            b, pg = await page(p, width=1280, height=900, dark_tone=False, tap=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes", computer=True)
            await pg.wait_for_timeout(500)
            await open_sources(pg, "shopee")
            w = await pg.evaluate(WID, "#iaTestar, #shSalvar, #shTestar")
            check(len(w) == 3 and all(x == 280 for x, _ in w), f"no computador, 280 px ({w})")
            await b.close()


asyncio.run(main())
summary()
