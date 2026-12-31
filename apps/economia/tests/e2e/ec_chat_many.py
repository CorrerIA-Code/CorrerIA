# Uma compra ditada na Conversa: todos os produtos viram botão, os 6 primeiros à vista e o resto no Ver mais; o Fazer todas põe os que faltam de
# uma vez, com um Salvar só. Com a API de mentira (o fake_api.py).
import asyncio
import os

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import SHOTS, check, page, summary, waits

PRODUCTS = [f"Produto de Exemplo {i} 500 g" for i in range(1, 13)]
ANSWER = {"resposta": "Confira e toque para pôr na lista.", "acoes": [{"tipo": "por_na_lista", "produto": p} for p in PRODUCTS]}
BUTTONS = "() => [...document.querySelectorAll('#chatMsgs .chat-msg-actions button')].map((b) => b.textContent.trim())"


async def asks(pg, text):
    await pg.fill("#chatTxt", text)
    await pg.click("#chatEnv")
    await waits(pg, "() => !document.querySelector('#chatMsgs .thinking') && document.querySelector('#chatMsgs .chat-msg-actions')", 6000)


async def main():
    async with async_playwright() as p:
        api = FakeApi("vazio")
        api.state["config"] = dict(api.state["config"], lista=[{"produto": "Arroz"}])
        api.responses["POST api/chat"] = (200, ANSWER)
        b, pg = await page(p)
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish > li').length > 0")
        await pg.evaluate("() => document.querySelector('[data-acao=\"chat\"]').click()")
        await asks(pg, "põe na lista os 12 produtos que eu mandei")
        got = await pg.evaluate(BUTTONS)
        check(got == [f"Pôr na lista: {x}" for x in PRODUCTS[:6]] + ["Ver mais (6)", "Fazer todas (12)"], f"6 à vista e o resto a um toque ({got})")
        for theme in ("light", "dark"):
            await pg.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
            await pg.locator("#chat").screenshot(path=os.path.join(SHOTS, f"ec-chat-many-{theme}.png"))
        # um só: o botão marca, e o Fazer todas conta os que faltam
        await pg.click("#chatMsgs .chat-msg-action >> nth=0")
        await waits(pg, "() => document.querySelectorAll('#chatMsgs .chat-msg-action:disabled').length === 1")
        check((await pg.evaluate(BUTTONS))[-1] == "Fazer todas (11)", "faltam 11")
        # o Ver mais mostra todos, sem levar a conversa para o fim, e o teclado segue no primeiro que apareceu
        await pg.focus("#chatMsgs [data-chat-more]")
        await pg.keyboard.press("Enter")
        got = await pg.evaluate(BUTTONS)
        check(len(got) == 13 and got[-1] == "Fazer todas (11)", f"os 12 botões ({got})")
        check(await pg.evaluate("() => document.activeElement.textContent.trim()") == f"Pôr na lista: {PRODUCTS[6]}", "o foco no sétimo")
        before = await pg.evaluate("() => { const m = document.getElementById('chatMsgs'); m.scrollTop = 0; return m.scrollHeight - m.clientHeight; }")
        await pg.click("#chatMsgs .chat-msg-action >> nth=1")
        await waits(pg, "() => document.querySelectorAll('#chatMsgs .chat-msg-action:disabled').length === 2")
        if before > 0:
            check(await pg.evaluate("() => document.getElementById('chatMsgs').scrollTop") < before, "o toque num botão não leva a conversa para o fim")
        await pg.wait_for_timeout(500)
        # todas de uma vez: um Salvar só, com os 12 na lista
        n = len(api.bodies("PUT api/config"))
        await pg.click("#chatMsgs [data-chat-all]")
        await waits(pg, "() => document.querySelectorAll('#chatMsgs .chat-msg-action:disabled').length === 12")
        check(not await pg.locator("#chatMsgs [data-chat-all]").count(), "sem o Fazer todas")
        await pg.wait_for_timeout(500)
        sent = api.bodies("PUT api/config")
        check(len(sent) == n + 1, f"um Salvar para todas ({len(sent) - n})")
        check([i["produto"] for i in sent[-1]["lista"]] == ["Arroz"] + PRODUCTS, "todos os produtos pedidos na lista")
        check(await pg.text_content("#toast") == "10 itens entraram na lista", f"o aviso diz quantos ({await pg.text_content('#toast')})")
        # reabrir a página não perde os botões do pedido
        await pg.reload()
        await waits(pg, "() => document.querySelectorAll('#wish > li').length > 0")
        await pg.evaluate("() => document.querySelector('[data-acao=\"chat\"]').click()")
        got = await pg.evaluate(BUTTONS)
        check(got[-1] == "Ver mais (6)" and got[0] == f"Na lista: {PRODUCTS[0]}", f"a resposta guardada inteira ({got})")
        # um Buscar o preço de um que já saiu da lista não segura os de baixo
        api.responses["POST api/chat"] = (200, {"resposta": "Certo.", "acoes": [{"tipo": "buscar", "produto": "Saiu da lista"}, {"tipo": "por_na_lista", "produto": "Vassoura de Exemplo"},
                                                                               {"tipo": "por_na_lista", "produto": "Balde de Exemplo"}]})
        await asks(pg, "põe a vassoura e o balde")
        await pg.click("#chatMsgs [data-chat-all] >> nth=-1")
        await pg.wait_for_timeout(600)
        check([x["produto"] for x in api.bodies("PUT api/config")[-1]["lista"]][-2:] == ["Vassoura de Exemplo", "Balde de Exemplo"], "os de baixo entraram")
        check(await pg.text_content("#toast") == "2 de 3 feitas", f"diz quantas ({await pg.text_content('#toast')})")
        # um que não está mais na lista: o aviso diz quantas deram, e o botão dele fica
        api.responses["POST api/chat"] = (200, {"resposta": "Certo.", "acoes": [{"tipo": "comprei", "produto": "Arroz"}, {"tipo": "tirar_da_lista", "produto": "Sumiu"},
                                                                               {"tipo": "abrir", "tela": "ofertas"}]})
        await asks(pg, "comprei o arroz")
        await pg.click("#chatMsgs [data-chat-all]")
        await pg.wait_for_timeout(600)
        check(await pg.text_content("#toast") == "1 de 2 feitas", f"diz quantas ({await pg.text_content('#toast')})")
        got = (await pg.evaluate(BUTTONS))[-3:]
        check(got == ["Compra registrada: Arroz", "Tirar da lista: Sumiu", "Abrir Ofertas"], f"a que não deu continua ali ({got})")
        for w in (390, 320):
            await pg.set_viewport_size({"width": w, "height": 800})
            await pg.wait_for_timeout(200)
            check(await pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), f"{w} px: nada passa da largura")
        check(not pg.errors, f"sem erro na página ({pg.errors})")
        await b.close()
    summary()


asyncio.run(main())
