# Nada some por passar de um número: o Ler o resto da lista por foto e dos cupons (a IA que para no meio, duas vezes, e o pedido que cai), o Mostrar mais dos
# tamanhos e dos similares de um item, a Conversa comprida com o Mensagens anteriores e o Avisar quando baixar. Com a API de mentira (fake_api.py).
import asyncio
import json

from playwright.async_api import async_playwright

from fake_api import open_addon, in_order
from base_e2e import check, code_png, new_entry, open_more, summary, waits

PHOTO = {"name": "foto.png", "mimeType": "image/png", "buffer": code_png("7891000100103", module=2, background=(300, 220))}
NAMES = "() => [...document.querySelectorAll('#photo-items textarea')].map((t) => t.value)"
WIDE = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


async def text(pg, sel):
    return (await pg.text_content(sel) or "").strip()


async def the_rest(p):
    """Treze fotos: a IA lê seis, para, continua e para outra vez; cada pedido leva só as que faltam."""
    b, pg, api = await open_addon(p, "vazio")
    api.responses["POST api/ler-lista"] = in_order((200, {"id": "L1"}), (200, {"id": "L2"}), (500, {"erro": "Sem conexão com a IA."}), (200, {"id": "L3"}))
    stopped = "Falta ler o resto das fotos."
    api.responses["GET api/ler-lista"] = in_order(
        (200, {"status": "pronto", "itens": [{"produto": "Leite integral"}], "resto": {"fotos": 6, "texto": ""}, "falhou": stopped}),
        (200, {"status": "pronto", "itens": [{"produto": "Leite integral"}, {"produto": "Pão de forma"}], "resto": {"fotos": 6, "texto": ""}, "falhou": stopped}),
        (200, {"status": "pronto", "itens": [{"produto": "Café"}]}))
    await new_entry(pg)
    await pg.set_input_files("#photo-file", [dict(PHOTO, name=f"foto{i}.png") for i in range(13)])
    await waits(pg, "() => document.querySelectorAll('#photo-prev img').length === 13", 15000)
    await pg.click("#photo-read")
    await waits(pg, "() => !document.getElementById('photo-rest').hidden", 12000)
    check(await pg.evaluate(NAMES) == ["Leite integral"] and stopped in await text(pg, "#photo-msg"), f"parou no meio: o que veio fica, e a tela diz ({await text(pg, '#photo-msg')})")
    check(await text(pg, "#photo-rest") == "Ler o resto" and await pg.evaluate(WIDE) <= 0, "o Ler o resto cabe na tela")
    await pg.locator("#photo-items textarea").first.fill("Leite sem lactose")
    await pg.click("#photo-rest")
    await waits(pg, "() => !document.getElementById('photo-rest').hidden && document.querySelectorAll('#photo-items li').length === 3", 12000)
    check(await pg.evaluate(NAMES) == ["Leite sem lactose", "Leite integral", "Pão de forma"], f"o nome mudado à mão continua, e o resto entra embaixo ({await pg.evaluate(NAMES)})")
    await pg.click("#photo-rest")
    await waits(pg, "() => document.getElementById('photo-msg').textContent.includes('Sem conexão com a IA')", 12000)
    check(await pg.locator("#photo-rest").is_visible(), "o pedido que cai não perde o Ler o resto")
    await pg.click("#photo-rest")
    await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 4", 12000)
    sent = [len(json.loads(x)["imagens"] if isinstance(x, str) else x["imagens"]) for x in api.bodies("POST api/ler-lista")]
    check(sent == [13, 7, 1, 1] and await pg.locator("#photo-rest").is_hidden(), f"cada pedido leva só as fotos que faltam ({sent})")
    await b.close()


async def the_chat(p):
    b, pg, api = await open_addon(p, "vazio")
    await pg.evaluate("() => localStorage.setItem('ofertas-bairro:chat', JSON.stringify({msgs: Array.from({length: 150}, (_, i) => ({de: i % 2 ? 'ia' : 'eu', texto: 'Mensagem ' + i}))}))")
    await pg.reload()
    await pg.wait_for_timeout(800)
    await pg.evaluate("() => document.querySelector('[data-chat], #chatBtn, .chat-fab, [aria-label^=\"Conversar\"]').click()")
    more = pg.locator("[data-chat-antes]")
    await more.wait_for()
    seen = "() => document.querySelectorAll('#chatMsgs > *').length"
    before = await pg.evaluate(seen)
    await more.click()
    await pg.wait_for_timeout(200)
    check(await pg.evaluate(seen) > before, f"o Mensagens anteriores traz mais ({before} e {await pg.evaluate(seen)})")
    await more.click()
    await pg.wait_for_timeout(200)
    check(await more.count() == 0 and "Mensagem 0" in await pg.inner_text("#chatMsgs"), "até a primeira, e o botão sai")
    check(await pg.locator("#chat-left").count() == 0, "nada saiu: nenhuma frase")
    # o espaço do aparelho acaba: as mais antigas saem, com um aviso na hora e uma frase que fica no lugar delas
    api.responses["POST api/chat"] = (200, {"resposta": "Certo.", "acoes": []})
    await pg.evaluate("""() => { const put = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k === 'ofertas-bairro:chat' && v.length > 6000) throw new DOMException('cheio', 'QuotaExceededError'); return put.call(this, k, v); }; }""")
    await pg.fill("#chatTxt", "Mais uma")
    await pg.click("#chatEnv")
    await waits(pg, "() => /O espaço deste aparelho acabou/.test(document.getElementById('toast').textContent)", 8000)
    await waits(pg, "() => document.getElementById('chatMsgs').textContent.includes('Certo.')", 8000)
    await pg.reload()
    await pg.wait_for_timeout(800)
    await pg.evaluate("() => document.querySelector('[data-chat], #chatBtn, .chat-fab, [aria-label^=\"Conversar\"]').click()")
    await pg.wait_for_timeout(400)
    while await more.count():
        await more.click()
        await pg.wait_for_timeout(150)
    said = await pg.inner_text("#chatMsgs")
    check(said.startswith("As mensagens mais antigas saíram: acabou o espaço deste aparelho.") and "Mais uma" in said and "Mensagem 0\n" not in said, f"a frase fica no lugar das que saíram ({said[:90]})")
    check(await pg.evaluate(WIDE) <= 0, "a frase cabe na tela")
    await pg.click("#chat-new")
    await pg.wait_for_timeout(200)
    check(await pg.locator("#chat-left").count() == 0, "a Nova conversa começa sem a frase")
    await b.close()


async def the_sizes(p):
    b, pg, api = await open_addon(p, "vazio")
    item = next(i for i in api.state["ofertas"]["lista"] if i["produto"] == "Desinfetante lavanda")
    item["tamanhos"] = [{"rede": "estrela", "embalagem": f"Galão {n} L", "quantidade": n, "preco": round(6.5 * n + n / 10, 2)} for n in range(3, 18)]
    await pg.evaluate("() => localStorage.clear()")
    await pg.reload()
    await pg.wait_for_timeout(800)
    await pg.click('.tabbar [data-view="lista"]')
    await pg.wait_for_timeout(300)
    for d in ("details.i-more", "details.i-detail:not(.i-outside)", "details.i-outside"):  # as Outras opções, o Comparar tamanhos e os Desconsiderados
        if not await pg.locator(f"#wish {d}", has_text="Galão").last.evaluate("(e) => e.open"):
            await pg.locator(f"#wish {d}", has_text="Galão").last.locator("summary").first.click()
            await pg.wait_for_timeout(150)
    row = "() => new Set([...document.querySelectorAll('#wish')].map((e) => e.textContent.match(/Galão \\d+ L/g) || []).flat()).size"
    more = pg.locator("#wish .i-outside [data-mais-de]")
    before = await pg.evaluate(row)
    check(before < 15 and await more.inner_text() == "Mostrar mais", f"os primeiros tamanhos ({before})")
    await more.click()
    await pg.wait_for_timeout(300)
    check(await pg.evaluate(row) == 15 and await more.count() == 0 and await pg.locator("#wish .i-outside").evaluate("(e) => e.open"), f"o Mostrar mais traz todos, e a lista continua aberta ({await pg.evaluate(row)})")
    check(await pg.evaluate(WIDE) <= 0, "a lista toda, sem rolagem para o lado")
    await b.close()


async def the_drop(p):
    b, pg, api = await open_addon(p, "vazio")
    await open_more(pg, "opcoes")
    check(await pg.locator("#drop-pct").is_hidden(), "com o aviso desligado, sem o Avisar quando baixar")
    await pg.click("#opBaixou-notice")
    await pg.locator("#drop-pct").wait_for()
    picks = "() => [...document.querySelectorAll('#option-drop .pick')].map((x) => [x.textContent.trim(), x.getAttribute('aria-pressed')])"
    check(await pg.evaluate(picks) == [["5%", "true"], ["10%", "false"], ["20%", "false"], ["Outro", "false"]], f"5% de início ({await pg.evaluate(picks)})")
    await pg.click('#option-drop .pick:has-text("20%")')
    await pg.wait_for_timeout(900)
    saved = [json.loads(x) if isinstance(x, str) else x for x in api.bodies("PUT api/config")]
    check(saved and saved[-1]["opcoes"].get("baixou_pct") == 20, "a escolha é gravada")
    check(await pg.evaluate(WIDE) <= 0, "sem rolagem para o lado")
    await b.close()


async def main():
    async with async_playwright() as p:
        await the_rest(p)
        await the_sizes(p)
        await the_chat(p)
        await the_drop(p)
    summary()


asyncio.run(main())
