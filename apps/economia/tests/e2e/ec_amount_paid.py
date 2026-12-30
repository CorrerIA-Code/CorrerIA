# EconomIA: o aviso do Comprei hoje ganha o Quanto pagou?: a janela com o preço da loja escolhida já preenchido (o de cada um, com 2 ou mais), a loja
# em botões e o Salvar, sem abrir o teclado sozinho. O preço vai para o Histórico de preços do item e o total para o gasto do mês; o Desfazer tira os
# dois; sem conexão, o preço vai quando ela volta. Casa inventada; 390 px claro, 1280 px escuro e 320 px claro.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, App, did_notify, category, check, waits, close_dialog, listens_notices, page, summary, shot

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date().isoformat()
MILK, COFFEE, BREAD = "Leite integral Vale Verde 1 L", "Café Serra Azul 500 g", "Pão francês"
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-solaris", "Mercado Solaris", 0.8), ("merc-lume", "Mercado Lume", 1.4), ("merc-bom", "Bom Dia Supermercados", 2.1)]),
    category("farmacias", [("farm-lar", "Farmácia Lar", 0.5)])],
    "lista": [{"produto": MILK, "precos": {"merc-solaris": 4.5, "merc-lume": 4.9}}, {"produto": COFFEE, "precos": {"merc-solaris": 18.9, "merc-lume": 21.5}}]}


def config():
    return {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "lista": [{"produto": MILK, "qtd": 6}, {"produto": COFFEE}, {"produto": BREAD}]}


async def i_bought(pg, name):
    await listens_notices(pg)
    await pg.locator("#wish .item", has_text=name).locator("[data-comprei]").click()
    await waits(pg, "() => !document.getElementById('toast').hidden && !!document.getElementById('toastMais')")


async def how_much(pg):
    await pg.click("#toastMais")
    await waits(pg, "() => !document.getElementById('janela').hidden && !!document.getElementById('pagoForm')")


async def writes(cond, s=8):
    for _ in range(int(s * 10)):
        if cond():
            return True
        await asyncio.sleep(0.1)
    return False


async def main():
    async with async_playwright() as p:
        for width, dark_tone in ((390, False), (1280, True), (320, False)):
            tag = f"{width} px"
            with App(config(), fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
                paid_items = lambda: app._saved("pagos.json")  # noqa: E731, B023
                expenses = lambda: (app._saved("gastos.json").get("dias") or {}).get(TODAY, [])  # noqa: E731, B023
                purchases = lambda name: next(i for i in app.saved_config()["lista"] if i["produto"] == name).get("compras") or []  # noqa: E731, B023
                b, pg = await page(p, width=width, height=844 if width < 1000 else 900, dark_tone=dark_tone, tap=width < 1000, open_items=True)
                await pg.goto(app.url)
                await pg.wait_for_selector("[data-comprei]")

                # o aviso: os dois botões inteiros, lado a lado, dentro da tela
                await i_bought(pg, MILK)
                g = await pg.evaluate("""() => { const t = document.getElementById('toast').getBoundingClientRect(), bs = [...document.querySelectorAll('#toast button')].map((x) => x.getBoundingClientRect());
                  return {rot: [...document.querySelectorAll('#toast button')].map((x) => x.textContent.trim()), ic: document.querySelectorAll('#toast button svg').length, dentro: t.left >= 0 && t.right <= innerWidth && bs.every((r) => r.left >= t.left && r.right <= t.right),
                    linha: Math.abs(bs[0].top - bs[1].top) < 1, alto: Math.min(...bs.map((r) => r.height)),
                    toque: [...document.querySelectorAll('#toast button')].every((x) => { const r = x.getBoundingClientRect(), m = r.left + r.width / 2; return [r.top - 6, r.bottom + 6].every((y) => x.contains(document.elementFromPoint(m, y))); })}; }""")
                check(" ".join((await pg.text_content("#toast")).split()) == f"Comprado: {MILK} Quanto pagou? Desfazer", f"{tag}: lido em voz alta, cada parte separada")
                check(await did_notify(pg, f"Comprado: {MILK}") == f"Comprado: {MILK}" and g["rot"] == ["Quanto pagou?", "Desfazer"] and g["ic"] == 2, f"{tag}: o aviso com os dois botões ({g['rot']})")
                check(g["dentro"] and g["linha"] and g["alto"] >= 32 and g["toque"], f"{tag}: numa linha, dentro da tela, fáceis de tocar ({g})")
                await shot(pg, f"pago-aviso-{width}")

                # a janela: o preço da loja mais barata, a loja marcada, as outras em volta, sem o teclado
                await how_much(pg)
                g = await pg.evaluate("""() => { semCorte.conferir(document); const c = document.getElementById('jnCorpo'), r = (s) => c.querySelector(s).getBoundingClientRect(), bs = [...c.querySelectorAll('#pagoLojas button')];
                  return {tit: document.getElementById('jnTit').textContent, nome: c.querySelector('#pagoForm > .hint').textContent, tits: [...c.querySelectorAll('.jn-tit')].map((x) => x.textContent.trim()), v: c.querySelector('#pagoPreco').value,
                    vezes: c.querySelector('#pagoVezes').textContent.replace(/\\u00a0/g, ' '), lojas: bs.map((x) => x.textContent.trim()), marcada: bs.filter((x) => x.getAttribute('aria-pressed') === 'true').map((x) => x.textContent.trim()),
                    outra: c.querySelector('#pagoOutra').hidden, foco: document.activeElement.id, campo: Math.round(r('#pagoPreco').height), salvar: Math.round(r('#pagoSalvar').height), altos: [...new Set(bs.map((x) => Math.round(x.getBoundingClientRect().height)))],
                    vao: Math.round(r('.jn-campo:nth-of-type(2)').top - r('.jn-campo:nth-of-type(1)').bottom), passa: c.scrollWidth <= c.clientWidth, cortados: bs.filter((x) => x.scrollWidth > x.clientWidth + 1).length}; }""")
                check((g["tit"], g["nome"]) == ("Quanto pagou?", MILK) and g["tits"] == ["Preço de cada um", "Loja"], f"{tag}: a janela do item ({g['tit']}, {g['tits']})")
                check((g["v"], g["vezes"]) == ("4,50", "6 unidades: R$ 27,00"), f"{tag}: o preço de cada um, e o das 6 ({g['v']}, {g['vezes']})")
                check(g["lojas"] == ["Mercado Solaris", "Mercado Lume", "Bom Dia Supermercados", "Outra"] and g["marcada"] == ["Mercado Solaris"], f"{tag}: a loja marcada, sem a farmácia ({g['lojas']}, {g['marcada']})")
                check(g["outra"] and (g["foco"] == "pagoPreco") == (width > 1000), f"{tag}: no computador, o cursor já no preço; no celular, nada abre o teclado ({g['foco']})")
                check((g["campo"], g["salvar"]) == (50, 50) and min(g["altos"]) >= 50 and g["vao"] == 18 and g["passa"] and not g["cortados"], f"{tag}: as medidas da família ({g})")
                await shot(pg, f"pago-janela-{width}")

                # o preço acompanha a loja até a pessoa escrever o dela
                await pg.click('#pagoLojas [data-ploja="merc-lume"]')
                check(await pg.input_value("#pagoPreco") == "4,90", f"{tag}: na outra loja, o preço dela")
                await pg.fill("#pagoPreco", "5,10")
                await pg.click('#pagoLojas [data-ploja="merc-solaris"]')
                await pg.click('#pagoLojas [data-ploja="merc-lume"]')
                times = (await pg.text_content("#pagoVezes")).replace("\xa0", " ")
                check(await pg.input_value("#pagoPreco") == "5,10" and times == "6 unidades: R$ 30,60", f"{tag}: o que a pessoa escreveu fica ({times})")

                # sem o preço, ou sem o nome da outra loja, a frase diz o que falta
                await pg.fill("#pagoPreco", "")
                check(await pg.locator("#pagoVezes").is_hidden(), f"{tag}: sem preço, sem a conta das 6")
                await pg.click("#pagoSalvar")
                check(await pg.inner_text("#pagoErro") == "Escreva quanto pagou, em reais.", f"{tag}: sem o preço, diz o que falta")
                await pg.fill("#pagoPreco", "5,10")
                check(await pg.locator("#pagoErro").is_hidden(), f"{tag}: escrevendo, a frase sai")
                await pg.click('#pagoLojas [data-ploja=""]')
                check(await pg.locator("#pagoOutra").is_visible() and await pg.evaluate("document.activeElement.id") != "pagoOutra", f"{tag}: a Outra mostra o campo, sem o teclado")
                await pg.click("#pagoSalvar")
                check(await pg.inner_text("#pagoErro") == "Escreva o nome da loja.", f"{tag}: sem o nome da loja, diz o que falta")

                # fechada sem salvar, pergunta; descartada, o aviso volta com o Desfazer
                await listens_notices(pg)
                await close_dialog(pg)
                await waits(pg, "() => !document.getElementById('toast').hidden && !!document.getElementById('toastMais')")
                check(await did_notify(pg, f"Comprado: {MILK}") == f"Comprado: {MILK}" and paid_items() == {}, f"{tag}: fechada sem salvar, o aviso volta e nada foi guardado")

                # salvo: o preço no histórico do item, o total no gasto do dia; o Desfazer tira os três
                await how_much(pg)
                await pg.click('#pagoLojas [data-ploja="merc-lume"]')
                await pg.fill("#pagoPreco", "5,10")
                await listens_notices(pg)
                await pg.press("#pagoPreco", "Enter")
                await waits(pg, "() => document.getElementById('janela').hidden")
                txt = await did_notify(pg, f"{MILK}: R$ 30,60 em Mercado Lume")
                check(txt == f"{MILK}: R$ 30,60 em Mercado Lume" and await pg.locator("#toastMais").count() == 0 and await pg.locator("#selDesfazer").is_visible(), f"{tag}: diz o que guardou ({txt})")
                check(list(paid_items().values()) == [[[TODAY, 5.1, "Mercado Lume"]]] and [(x["total"], x["fonte"]) for x in expenses()] == [(30.6, "item")], f"{tag}: no histórico do item e no gasto ({paid_items()}, {expenses()})")
                check(await writes(lambda: purchases(MILK) == [TODAY]), f"{tag}: a compra de hoje")
                await shot(pg, f"pago-guardado-{width}")
                await pg.click("#selDesfazer")
                check(await writes(lambda: paid_items() == {} and not expenses() and not purchases(MILK)), f"{tag}: o Desfazer tira a compra, o preço e o gasto ({paid_items()}, {expenses()}, {purchases(MILK)})")

                # o aviso que chega sozinho (a busca que acabou, outro aparelho) não passa por cima do que tem os botões
                await i_bought(pg, COFFEE)
                await writes(lambda: purchases(COFFEE) == [TODAY])
                await pg.evaluate("() => { window._antes = document.getElementById('toast').textContent; }")
                app.api("PUT", "/api/config", dict(app.saved_config(), raio_km=6))
                async with pg.expect_response("**/api/estado"):
                    await pg.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
                await pg.wait_for_timeout(400)
                check(await pg.evaluate("() => document.getElementById('toast').textContent === window._antes && !document.getElementById('toast').hidden"), f"{tag}: a mudança de outro aparelho não tira o aviso com os botões")
                await pg.click("#selDesfazer")
                await writes(lambda: not purchases(COFFEE))

                # um item só, noutra loja, que não está entre as do bairro
                await i_bought(pg, COFFEE)
                await how_much(pg)
                check([(await x.text_content()).strip() for x in await pg.locator("#jnCorpo .jn-tit").all()] == ["Preço", "Loja"] and await pg.locator("#pagoVezes").is_hidden(), f"{tag}: de um só, Preço")
                await pg.click('#pagoLojas [data-ploja=""]')
                await pg.fill("#pagoOutra", "  Empório   da Esquina ")
                await pg.fill("#pagoPreco", "1.017,9")
                await listens_notices(pg)
                await pg.click("#pagoSalvar")
                await waits(pg, "() => document.getElementById('janela').hidden")
                txt = await did_notify(pg, f"{COFFEE}: R$ 1.017,90 em Empório da Esquina")
                check(txt == f"{COFFEE}: R$ 1.017,90 em Empório da Esquina", f"{tag}: a loja escrita, e o preço como se escreve ({txt})")
                check([x[1:] for x in list(paid_items().values())[0]] == [[1017.9, "Empório da Esquina"]], f"{tag}: guardado ({paid_items()})")
                await pg.click("#selDesfazer")
                await writes(lambda: paid_items() == {})

                # o item sem preço nenhum: o campo vazio, a loja opcional
                await i_bought(pg, BREAD)
                await how_much(pg)
                g = await pg.evaluate("() => [document.getElementById('pagoPreco').value, document.querySelectorAll('#pagoLojas [aria-pressed=\"true\"]').length]")
                check(g == ["", 0], f"{tag}: sem preço, o campo vazio e nenhuma loja marcada ({g})")
                await pg.fill("#pagoPreco", "8")
                await listens_notices(pg)
                await pg.click("#pagoSalvar")
                await waits(pg, "() => document.getElementById('janela').hidden")
                check(await did_notify(pg, f"{BREAD}: R$ 8,00") == f"{BREAD}: R$ 8,00" and list(paid_items().values()) == [[[TODAY, 8.0, ""]]], f"{tag}: sem a loja também guarda ({paid_items()})")
                await pg.click("#selDesfazer")
                await writes(lambda: paid_items() == {})

                if width == 390:
                    # sem conexão: o preço fica neste aparelho e vai quando ela volta; desfeito antes, não vai
                    await pg.wait_for_timeout(600)
                    await pg.context.set_offline(True)
                    await i_bought(pg, COFFEE)
                    await how_much(pg)
                    await pg.click("#pagoSalvar")
                    await waits(pg, "() => document.getElementById('janela').hidden")
                    queue = "() => JSON.parse(localStorage.getItem('ofertas-bairro:pago-por-salvar') || '[]').length"
                    sentence = "Sem conexão. O preço vai quando a conexão voltar."
                    check(await did_notify(pg, sentence) == sentence and await pg.evaluate(queue) == 1, f"{tag}: sem conexão, diz que vai depois")
                    await pg.click("#selDesfazer")
                    check(await pg.evaluate(queue) == 0, f"{tag}: desfeito, sai da fila")
                    await i_bought(pg, COFFEE)
                    await how_much(pg)
                    await pg.click("#pagoSalvar")
                    await waits(pg, "() => document.getElementById('janela').hidden")
                    await pg.context.set_offline(False)
                    check(await writes(lambda: list(paid_items().values()) == [[[TODAY, 18.9, "Mercado Solaris"]]]) and await writes(lambda: purchases(COFFEE) == [TODAY]), f"{tag}: a conexão volta: o preço e a compra vão ({paid_items()}, {purchases(COFFEE)})")
                    await waits(pg, "() => JSON.parse(localStorage.getItem('ofertas-bairro:pago-por-salvar') || '[]').length === 0")
                    if await pg.locator("#selDesfazer").is_visible():
                        await pg.click("#selDesfazer")
                        check(await writes(lambda: paid_items() == {} and not purchases(COFFEE)), f"{tag}: e o Desfazer tira o que foi depois ({paid_items()})")
                    # o servidor recusa: a janela fica, com a frase e o que a pessoa escreveu
                    await pg.route("**/api/pago", lambda r: r.fulfill(status=500, content_type="application/json", body='{"erro": "Não consegui guardar o preço. Tente de novo."}'))
                    await i_bought(pg, COFFEE)
                    await how_much(pg)
                    await pg.fill("#pagoPreco", "17,30")
                    await pg.click("#pagoSalvar")
                    await waits(pg, "() => !document.getElementById('pagoErro').hidden")
                    check(await pg.inner_text("#pagoErro") == "Não consegui guardar o preço. Tente de novo." and await pg.input_value("#pagoPreco") == "17,30" and await pg.is_enabled("#pagoSalvar"), f"{tag}: o servidor recusou: a frase, e o preço escrito fica")
                    await pg.unroute("**/api/pago")
                    await pg.click("#pagoSalvar")
                    await waits(pg, "() => document.getElementById('janela').hidden")
                    check([x[1] for x in list(paid_items().values())[0]] == [17.3], f"{tag}: o Salvar de novo guarda")
                    # no Selecionar: com um item o aviso tem o Quanto pagou?; com dois, só o Desfazer
                    await pg.reload()
                    await pg.wait_for_selector("[data-comprei]")
                    for n in (1, 2):
                        await pg.click("#selBtn")
                        for name in (MILK, BREAD)[:n]:
                            await pg.locator("#wish .item", has_text=name).locator(".sel-marca, .item-nome, b").first.click()
                        await listens_notices(pg)
                        await pg.click("#selComprei")
                        await waits(pg, "() => !document.getElementById('toast').hidden && !!document.getElementById('selDesfazer')")
                        sentence = "1 item comprado hoje" if n == 1 else "2 itens comprados hoje"
                        check(await did_notify(pg, sentence) == sentence and await pg.locator("#toastMais").count() == (1 if n == 1 else 0), f"{tag}: no Selecionar com {n}")
                        await pg.click("#selDesfazer")
                        await pg.wait_for_timeout(500)
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
