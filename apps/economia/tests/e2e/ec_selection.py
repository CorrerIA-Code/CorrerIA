# EconomIA 1.2.0 (fechada, igual aos outros campos, com a seta do app): as caixas de seleção (page/select-sheet.js, o mesmo arquivo dos outros apps;
# no add-on, embutido na página) não abrem a janela padrão do celular: abrem uma janela no visual do app, de baixo para cima, com as opções em linhas
# e a atual marcada na cor do app, no escuro e no claro. Escolher entra na própria caixa (o app ouve o change de sempre e grava); o Voltar do
# celular, o X e tocar fora fecham só ela, e o Voltar seguinte é o do app. No computador, no meio da tela; o teclado também.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, check, waits, page, summary

BOX = "#ai-photos"  # A Distância das lojas virou botões; a de Configurações › Integrações continua uma caixa

HEX = "(h) => { h = h.trim().replace('#', ''); return `rgb(${parseInt(h.slice(0, 2), 16)}, ${parseInt(h.slice(2, 4), 16)}, ${parseInt(h.slice(4, 6), 16)})`; }"


async def play(pg, sel):
    loc = pg.locator(sel).first
    await loc.scroll_into_view_if_needed()
    bx = await loc.bounding_box()
    await pg.touchscreen.tap(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
    await pg.wait_for_timeout(450)


async def open_box(pg, computer=False):
    await open_more(pg, "integracoes", computer)
    await waits(pg, f"() => document.querySelectorAll('{BOX} option').length === 3")
    await pg.wait_for_timeout(200)


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Leite integral"}], "ia": {"fotos": "ai_task.casa"}}
    ha = FakeHA()
    ha.task_ai("ai_task.casa", "Casa")
    ha.task_ai("ai_task.quintal", "Quintal")
    with App(cfg, fetch=False, ha=ha) as app:
        async with async_playwright() as p:
            for dark_tone in (True, False):
                tag = "escuro" if dark_tone else "claro"
                b, pg = await page(p, width=390, height=844, dark_tone=dark_tone)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                if not dark_tone:
                    await open_more(pg, "aparencia")
                    await pg.click('#theme [data-v="claro"]')
                shape = "(e) => { const c = getComputedStyle(e); return [Math.round(e.getBoundingClientRect().height), c.borderTopLeftRadius, c.borderTopWidth, c.fontSize, c.appearance, c.backgroundImage.includes('m6 9 6 6 6-6')]; }"
                await open_more(pg, "casa")
                cep = await pg.locator("#cep").evaluate(shape)
                await open_box(pg)
                # Fechada, a caixa é igual aos outros campos (altura, cantos, borda, letra) e tem a seta do app
                box = await pg.locator(BOX).evaluate(shape)
                check(box[:4] == cep[:4] and box[4] == "none" and box[5], f"{tag}: fechada, igual ao campo do CEP, com a seta do app ({box} / {cep})")
                speakers = await pg.evaluate("() => [...document.querySelectorAll('select')].filter((s) => getComputedStyle(s).appearance !== 'none').map((s) => s.id)")
                check(speakers == [], f"{tag}: nenhuma caixa com a seta do celular ({speakers})")
                await pg.locator(BOX).scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ecselecao-fechada-{tag}.png")
                cx = BOX
                check(await pg.locator(cx).evaluate("(s) => getComputedStyle(s).pointerEvents") == "none", f"{tag}: a caixa nunca recebe o toque (a janela do celular não abre)")
                opts = [o.strip() for o in await pg.locator(f"{cx} option").all_inner_texts()]
                current = await pg.locator(cx).evaluate("(s) => s.selectedIndex")
                hist = await pg.evaluate("history.length")
                await play(pg, cx)
                sheet = pg.locator(".ss-wrap.in .ss-sheet")
                check(await sheet.count() == 1, f"{tag}: tocar abre a janela")
                check((await sheet.locator(".ss-head b").inner_text()).strip() == "IA para ler fotos e PDFs", f"{tag}: o título é o rótulo da caixa ({(await sheet.locator('.ss-head b').inner_text()).strip()})")
                check([t.strip() for t in await sheet.locator(".ss-opt").all_inner_texts()] == opts, f"{tag}: as opções em linhas ({opts})")
                check([t.strip() for t in await sheet.locator(".ss-opt.on").all_inner_texts()] == [opts[current]], f"{tag}: a atual marcada")
                colors = await pg.evaluate(f"""(() => {{ const hex = {HEX}, c = getComputedStyle(document.documentElement), s = document.querySelector('.ss-sheet');
                  return [getComputedStyle(s).backgroundColor, hex(c.getPropertyValue('--surface')), getComputedStyle(s.querySelector('.ss-opt.on svg')).color,
                          hex(c.getPropertyValue('--accent-text')), getComputedStyle(s).color, hex(c.getPropertyValue('--ink'))]; }})()""")
                check(colors[0] == colors[1] and colors[2] == colors[3] and colors[4] == colors[5], f"{tag}: o fundo, a marca e o texto nas cores do app ({colors})")
                bx = await sheet.bounding_box()
                check(abs(bx["y"] + bx["height"] - 844) < 2 and bx["width"] >= 389, f"{tag}: de baixo para cima, na largura do celular ({bx})")
                await pg.screenshot(path=f"{SHOTS}/ecselecao-{tag}.png")
                # escolher: entra na caixa e o app grava
                another = (current + 1) % len(opts)
                await play(pg, f".ss-opt >> nth={another}")
                await pg.wait_for_timeout(600)
                check(await pg.locator(".ss-wrap").count() == 0, f"{tag}: escolher fecha")
                v = await pg.locator(f"{cx} option").nth(another).get_attribute("value")
                check(await pg.input_value(cx) == v, f"{tag}: a escolha entra na caixa ({v})")
                # Voltar, X e tocar fora: só a janela
                for how in ("Voltar", "X", "fora"):
                    await play(pg, cx)
                    check(await pg.locator(".ss-wrap.in").count() == 1, f"{tag} {how}: abre de novo")
                    if how == "Voltar":
                        await pg.go_back()
                        await pg.wait_for_timeout(500)
                    elif how == "X":
                        await play(pg, ".ss-x")
                    else:
                        await pg.touchscreen.tap(195, 40)
                        await pg.wait_for_timeout(450)
                    check(await pg.locator(".ss-wrap").count() == 0 and await pg.input_value(cx) == v and await pg.locator(BOX).is_visible(),
                          f"{tag} {how}: fecha só ela, nada muda")
                check(await pg.evaluate("history.length") >= hist, f"{tag}: o histórico do app intacto")
                # gravou: depois de recarregar, a escolha está lá
                await pg.wait_for_timeout(800)
                await pg.reload()
                await pg.wait_for_timeout(1200)
                await open_box(pg)
                check(await pg.input_value(cx) == v, f"{tag}: a escolha ficou gravada")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()
            # computador: no meio da tela, o teclado
            b, pg = await page(p, width=1280, height=900, dark_tone=True, tap=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_box(pg, computer=True)
            cx = pg.locator(BOX)
            await cx.scroll_into_view_if_needed()
            bx = await cx.bounding_box()
            await pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
            await pg.wait_for_timeout(400)
            sb = await pg.locator(".ss-wrap.in .ss-sheet").bounding_box()
            wb = await pg.locator(".ss-wrap").bounding_box()
            check(sb and abs(sb["x"] + sb["width"] / 2 - (wb["x"] + wb["width"] / 2)) < 2 and abs(sb["y"] + sb["height"] / 2 - 450) < 2 and sb["width"] <= 440,
                  f"computador: no meio da tela ({sb})")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(400)
            check(await pg.locator(".ss-wrap").count() == 0 and await cx.evaluate("(s) => document.activeElement === s"), "computador: Esc fecha e o foco volta para a caixa")
            i0 = await cx.evaluate("(s) => s.selectedIndex")
            n = await cx.locator("option").count()
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(300)
            await pg.keyboard.press("ArrowUp" if i0 == n - 1 else "ArrowDown")
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(600)
            check(await cx.evaluate("(s) => s.selectedIndex") == (i0 - 1 if i0 == n - 1 else i0 + 1), "computador: Enter abre, as setas e o Enter escolhem")
            check(not pg.errors, f"computador: sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
