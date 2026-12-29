# A rolagem ao sair de uma tela de Mais: pela barra de baixo, a tela nova começa no alto; pelo Voltar do celular, no lugar em que a pessoa estava.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, pagina, resumo

ITEMS = ["Leite integral", "Café", "Arroz", "Feijão preto", "Açúcar", "Macarrão", "Óleo de soja", "Farinha de trigo", "Sal", "Manteiga", "Queijo", "Pão de forma"]
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": x} for x in ITEMS]}


async def open_from_menu(pg):
    """No menu Mais rolado até o fim, abre as Configurações. Devolve onde o menu estava."""
    await pg.click('.tabbar [data-view="mais"]')
    await pg.wait_for_function("!(history.state && history.state.tela) && !document.getElementById('maisMenu').hidden")
    await pg.wait_for_timeout(200)
    await pg.evaluate("window.scrollTo(0, 9999)")
    y = await pg.evaluate("Math.round(scrollY)")
    check(y > 50, f"o menu Mais rola ({y})")
    await pg.click('#maisMenu [data-mais="config"]')
    await pg.wait_for_function("history.state && history.state.tela === 'config' && scrollY === 0")
    return y


async def left(pg):
    await pg.wait_for_function("!(history.state && history.state.tela)")
    await pg.wait_for_timeout(350)  # o navegador põe a rolagem de antes um pouco depois do Voltar
    return await pg.evaluate("[Math.round(scrollY), history.scrollRestoration]")


async def main():
    async with async_playwright() as p:
        with App(CFG, buscar=False) as app:
            b, pg = await pagina(p, largura=390, altura=560)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1000)
            for tab in ("lista", "ofertas"):
                await open_from_menu(pg)
                await pg.click(f'.tabbar [data-view="{tab}"]')
                got = await left(pg)
                check(got == [0, "auto"], f"pela barra, {tab} começa no alto {got}")
            y = await open_from_menu(pg)
            await pg.go_back()
            got = await left(pg)
            check(got == [y, "auto"], f"pelo Voltar, o menu fica no lugar {got}")
            y = await open_from_menu(pg)
            await pg.click("#maisVolta")
            got = await left(pg)
            check(got == [y, "auto"], f"pelo ‹ Mais, também {got}")
            check(not pg.erros, f"sem erros na página {pg.erros}")
            await b.close()


asyncio.run(main())
resumo()
