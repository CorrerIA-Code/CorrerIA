# Com as listas prontas ligadas, o item que já está numa lista entra também na outra, venha da mensagem lida pela IA, do código de barras ou da
# Conversa (o escrito à mão já entrava). Com a API de mentira (o fake_api.py).
import asyncio

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import check, new_entry, page, summary, waits

CODE = "7891000100103"
LISTS = [{"id": "semanal", "nome": "Semanal", "padrao": True}, {"id": "mensal", "nome": "Mensal"}]
ITEMS = [{"produto": "Arroz", "listas": ["semanal"]}, {"produto": "Café", "listas": ["semanal"]}, {"produto": "Azeite", "listas": ["semanal"], "ean": CODE}, {"produto": "Sabão", "listas": ["mensal"]}]
ROWS = "() => [...document.querySelectorAll('#photo-items li')].map((l) => [l.querySelector('textarea').value, l.querySelector('input').checked, !!l.querySelector('.chip')])"


def saved(api):
    """{o item: as listas dele}, do último Salvar da tela."""
    return {i["produto"]: i.get("listas") for i in api.bodies("PUT api/config")[-1]["lista"]}


async def open_mensal(pg):
    await new_entry(pg)
    await pg.evaluate("() => document.querySelector('#new-list-choice [data-v=\"mensal\"]').click()")


async def main():
    async with async_playwright() as p:
        api = FakeApi("vazio")
        api.state["config"] = dict(api.state["config"], opcoes={"listas": True}, listas=LISTS, lista=ITEMS)
        api.responses["POST api/ler-lista"] = (200, {"id": "L1"})
        api.responses["GET api/ler-lista"] = (200, {"status": "pronto", "itens": [{"produto": "Arroz", "quantidade": "3"}, {"produto": "Feijão"}]})
        api.responses["POST api/chat"] = (200, {"resposta": "Falta o café.", "acoes": [{"tipo": "por_na_lista", "produto": "Café"}]})
        b, pg = await page(p)
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish > li').length > 0")
        # a mensagem
        await open_mensal(pg)
        await pg.click("#text-btn")
        await pg.fill("#fotoTxt", "3 arroz e feijão")
        await pg.click("#photo-read")
        await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 2", 6000)
        rows = [await pg.evaluate(ROWS)]
        for name in ("semanal", "mensal"):
            await pg.evaluate("(v) => document.querySelector(`#new-list-choice [data-v=\"${v}\"]`).click()", name)
            rows.append(await pg.evaluate(ROWS))
        there, elsewhere = [["Arroz", False, True], ["Feijão", True, False]], [["Arroz", True, False], ["Feijão", True, False]]
        check(rows == [elsewhere, there, elsewhere], f"«Já na lista» só quando está na lista escolhida ({rows})")
        await pg.click("#photo-add")
        await pg.wait_for_timeout(500)
        got = saved(api) if api.bodies("PUT api/config") else {}
        check(got.get("Arroz") == ["semanal", "mensal"] and got.get("Feijão") == ["mensal"], f"os dois na Mensal ({got})")
        rice = next(i for i in api.bodies("PUT api/config")[-1]["lista"] if i["produto"] == "Arroz")
        check(rice.get("qtd") == 3, f"com a quantidade lida ({rice})")
        # o código de barras
        await open_mensal(pg)
        await pg.click("#barcode-btn")
        await pg.fill("#barcode-num", CODE)
        await pg.click("#barcode-find")
        said = await pg.text_content("#barcode-msg")
        check(said == "Está em Semanal: ponha também em Mensal.", f"o código de um item de outra lista ({said})")
        if await pg.locator("#barcode-by").is_visible():
            await pg.click("#barcode-by")
            await pg.wait_for_timeout(500)
        else:
            await pg.keyboard.press("Escape")
        check(saved(api).get("Azeite") == ["semanal", "mensal"], f"entra na escolhida ({saved(api)})")
        # a Conversa, com a Mensal aberta no Agora
        await pg.evaluate("() => { const l = [...document.querySelectorAll('button')].find((x) => x.offsetWidth && /^Mensal/.test(x.textContent.trim())); l.click(); }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("() => document.querySelector('[data-acao=\"chat\"]').click()")
        await pg.fill("#chatTxt", "o que falta?")
        await pg.click("#chatEnv")
        await pg.click("#chatMsgs .chat-msg-action")
        await pg.wait_for_timeout(500)
        check(saved(api).get("Café") == ["semanal", "mensal"], f"o Pôr na lista da Conversa ({saved(api)})")
        check(not pg.errors, f"sem erro na página ({pg.errors})")
        await b.close()
    summary()


asyncio.run(main())
