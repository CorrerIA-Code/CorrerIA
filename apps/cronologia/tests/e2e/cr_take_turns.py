# CronologIA: o Revezar no Quem faz da rotina. As pessoas na ordem do toque, com o número em cada uma, o «vez de Davi» no Agora, na agenda, em Mais ›
# Rotinas e na ficha, o Feito que passa a vez e o Desfazer que devolve. A casa é a inventada (Aurora, Davi e Mimi).
import os as _os
import os, shutil, subprocess, sys, time, asyncio
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from more_lib import open_more
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = _os.environ.get("E2E_CRONOLOGIA", "")
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crv-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
def turns_on():
    with open(f"{data}/ha.log", "w") as exit_:
        ps = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=exit_, stderr=subprocess.STDOUT)]
    time.sleep(0.8)
    with open(f"{data}/app.log", "w") as exit_:
        ps.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share"), stdout=exit_, stderr=subprocess.STDOUT))
    time.sleep(1.2)
    return ps
NOT_WIDER = "() => { const d = document.querySelector('cronologia-app').shadowRoot.querySelector('main'); return document.documentElement.scrollWidth <= innerWidth && d.scrollWidth <= d.clientWidth + 1; }"
CLIPPED = "el => [...el.querySelectorAll('button span, .field-hint span')].filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent.trim())"
# o campo Quem faz: as linhas de botões, o vão até a dica e a altura de cada um
FIELD = """el => { const bs = [...el.querySelectorAll('.pick')].map(b => { const r = b.getBoundingClientRect(); return { t: b.innerText.trim().replace(/\\s+/g, ' '), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) }; });
  const g = el.querySelector('.chip-row').getBoundingClientRect(), d = el.querySelector('.field-hint');
  return { bs, w: Math.round(g.width), dica: d ? Math.round(d.getBoundingClientRect().top - g.bottom) : null }; }"""
procs = []

async def main():
    global procs
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def open_(width, theme_name="dark"):
            ctx = await b.new_context(viewport={"width": width, "height": 844 if width < 1000 else 900}, timezone_id="America/Sao_Paulo", locale="pt-BR", color_scheme=theme_name)
            ctx.set_default_timeout(8000)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/")
            a = pg.locator("cronologia-app")
            await a.locator("main .page").first.wait_for()
            await a.locator(".chore").first.wait_for()
            await a.evaluate("el => { window._avisos = []; new MutationObserver(() => { const t = el.shadowRoot.querySelector('.toast'); const x = t && t.innerText.trim(); if (x && x !== window._avisos.at(-1)) window._avisos.push(x); }).observe(el.shadowRoot, { subtree: true, childList: true, characterData: true }); }")
            await pg.wait_for_timeout(500)
            return pg, a
        async def notice(pg, part):
            await pg.wait_for_function("p => window._avisos.some(x => x.includes(p))", arg=part)
            return True
        async def add(pg, a, name):
            sheet = a.locator(".sheet")
            new_one = a.locator(".top-acts .btn.new-button", has_text="Adicionar")  # no computador; no celular, o + da barra
            await (new_one if await new_one.count() and await new_one.is_visible() else a.locator("nav .tab.fab")).click()
            await sheet.locator(".model", has_text="Rotina").click()
            await sheet.locator('textarea[data-obrigatorio="title"]').fill(name)
            field = sheet.locator(".field", has=pg.locator('[data-obrigatorio="who"]'))
            await field.scroll_into_view_if_needed()
            return sheet, field
        button = lambda field, name: field.locator(".pick", has_text=name)
        procs = turns_on()

        # ---- a janela: as pessoas na ordem do toque
        pg, a = await open_(390)
        sheet, field = await add(pg, a, "Pôr a mesa")
        before = await field.evaluate(FIELD)
        check([x["t"] for x in before["bs"]] == ["A Aurora", "D Davi", "M Mimi", "Revezar"] and before["dica"] is None, f"Quem faz: as pessoas e o Revezar no fim, sem dica: {before['bs']}")
        check(len({x["w"] for x in before["bs"]}) == 1 and all(x["h"] == 50 for x in before["bs"]), "todos da mesma largura, com 50 px")
        await button(field, "Revezar").click()
        await button(field, "Davi").click()
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await notice(pg, "Escolha 2 pessoas ou mais para revezar") and await sheet.is_visible(), "com uma pessoa só, diz o que falta e a janela fica")
        await button(field, "Aurora").click()
        after = await field.evaluate(FIELD)
        check([x["t"] for x in after["bs"]] == ["2 Aurora", "1 Davi", "M Mimi", "Revezar"], f"o número da ordem no lugar da letra: {[x['t'] for x in after['bs']]}")
        check(after["dica"] == 10 and [(x["x"], x["w"], x["h"]) for x in after["bs"]] == [(x["x"], x["w"], x["h"]) for x in before["bs"]], f"a dica como as outras da janela, e nenhum botão sai do lugar ({after['dica']})")
        check(await field.locator('.pick[aria-pressed="true"]').count() == 3, "os três marcados, também para o leitor de tela")
        await sheet.locator(".sheet-actions .btn.primary").click()
        await sheet.wait_for(state="detached")

        # ---- o Agora
        row = a.locator(".chore", has_text="Pôr a mesa").first
        await row.wait_for()
        text = lambda l: l.locator(".chore-tx small").inner_text()
        check("vez de Davi" in await text(row), f"no Agora: {await text(row)}")
        await row.locator(".chk, .chk-btn, button").first.click()
        await pg.wait_for_function("() => [...document.querySelector('cronologia-app').shadowRoot.querySelectorAll('.chore.done')].some(x => x.innerText.includes('Pôr a mesa')) || window._avisos.some(x => x.includes('Desfazer'))")
        await open_more(a, "Rotinas")
        cad = a.locator(".cat-row, .row-item, .cat-line, [data-resultado]", has_text="Pôr a mesa").first
        await cad.locator("text=vez de Aurora").first.wait_for()
        check(True, "feita, a vez passa: em Mais › Rotinas, «vez de Aurora»")
        await pg.screenshot(path=f"{SP}/shots/crv-rotinas.png")
        search_field = a.locator('main input[type="search"], main .search input').first
        await search_field.fill("davi")
        await pg.wait_for_timeout(400)
        check(await a.locator("[data-resultado]", has_text="Pôr a mesa").count() >= 1, "o Procurar acha a rotina por quem se reveza")
        await search_field.fill("")

        # ---- a ficha e o Editar
        await cad.locator("button, [data-abre]").first.click()
        await sheet.locator(".ev-facts").wait_for()
        t = " ".join((await sheet.locator(".ev-facts").inner_text()).split())
        check("Foi a vez de Davi. Agora é a vez de Aurora" in t and "Revezam: Davi, Aurora" in t, f"a ficha: {t[:160]}")
        await pg.wait_for_timeout(350)
        await pg.screenshot(path=f"{SP}/shots/crv-ficha.png")
        await sheet.get_by_role("button", name="Editar").click()
        field = sheet.locator(".field", has=pg.locator('[data-obrigatorio="who"]'))
        await field.wait_for()
        check([x["t"] for x in (await field.evaluate(FIELD))["bs"]] == ["2 Aurora", "1 Davi", "M Mimi", "Revezar"], "o Editar abre com a ordem")
        await pg.keyboard.press("Escape")

        # ---- cada largura, no claro e no escuro
        for width, theme_name in ((320, "dark"), (390, "light"), (1280, "light"), (1280, "dark")):
            pg2, c = await open_(width, theme_name)
            ln = c.locator(".chore", has_text="Pôr a mesa").first
            if await ln.count():
                await ln.scroll_into_view_if_needed()
            check(await pg2.evaluate(NOT_WIDER), f"{width} {theme_name}: nada passa da largura")
            _f2, k2 = await add(pg2, c, "Regar o jardim")
            for name in ("Revezar", "Aurora", "Davi"): await button(k2, name).click()
            await k2.evaluate("el => el.scrollIntoView({ block: 'center' })")
            await pg2.wait_for_timeout(350)
            cutoff = await k2.evaluate(CLIPPED)
            check(not cutoff, f"{width} {theme_name}: nenhum texto cortado {cutoff}")
            m = await k2.evaluate(FIELD)
            check(m["dica"] == 10 and max(x["x"] + x["w"] for x in m["bs"]) <= width, f"{width} {theme_name}: a dica e os botões dentro")
            await pg2.screenshot(path=f"{SP}/shots/crv-janela-{width}-{theme_name}.png")
            await pg2.context.close()
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()

try:
    asyncio.run(main())
finally:
    for q in procs: q.terminate()
print(f"{n_ok} ok, {len(failed)} falhas")
if failed: raise SystemExit("FALHOU: " + " | ".join(failed))
