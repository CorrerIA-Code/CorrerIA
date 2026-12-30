# Without a connection, what is added or marked waits on the device, in the card «Vai quando a conexão voltar» of Agora, Tarefas and the list, and
# goes once when it is back (offline-queue.js). The server stopped, the phone without signal, and what was refused. Invented tasks.
import os as _os
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
import asyncio, subprocess, os, time, shutil
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = RESOLVIA
HA_PORT = _os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = _os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvfl-data", f"{SP}/rvfl-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
def start_app():
    with open(f"{SP}/rvfl_app.log", "a") as exit_:
        return subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{HA_PORT}/api", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT), stdout=exit_, stderr=subprocess.STDOUT)
with open(f"{SP}/rvfl_fake.log", "a") as exit_:
    procs = {"fake": subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)}
time.sleep(0.6)
procs["app"] = start_app()
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)

# the card: inside the screen, 18 px to the next one, the rows in line with the ones of the other cards, the X at the end
MEASURE_JS = """(el) => { const q = (s) => el.shadowRoot.querySelector(s), r = (x) => x.getBoundingClientRect(), f = q('.fila'), c = r(f), xs = [...f.querySelectorAll('.item')];
  let p = f.nextElementSibling; while (p && !p.offsetHeight) p = p.nextElementSibling;
  if (p && p.classList.contains('now-cards')) p = p.querySelector('.panel');
  const o = q('.now-cards .check, .items:not(.fila) .check'), ic = f.querySelector('.fila-ic'), painel = o && r(o.closest('.panel'));
  return { fora: document.documentElement.scrollWidth - innerWidth, vao: p ? Math.round(r(p).top - c.bottom) : null, circulo: o && painel ? Math.round((r(o).left - painel.left) - (r(ic).left - c.left)) : 0,
    corta: xs.some((x) => [...x.querySelectorAll('.it-text, .tag, .icon-btn')].some((e) => r(e).right > c.right + 0.5 || r(e).left < c.left)), titulo: r(f.querySelector('h2')).height,
    x: xs.map((x) => { const b = r(x.querySelector('.icon-btn')); return [Math.round(b.width), Math.round(b.height), Math.round(c.right - b.right)]; }), alturas: [Math.round(c.height), Math.round(r(xs[0]).height)] }; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark", has_touch=True, timezone_id=TZ)
        ctx.set_default_timeout(9000)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.locator("resolvia-panel .page-title").wait_for()
        a = pg.locator("resolvia-panel")
        sheet, queue, toast, off = a.locator(".sheet"), a.locator(".fila"), a.locator(".toast"), a.locator(".offline")
        goes = lambda path: a.evaluate("(el, p) => el._go(p)", path)
        async def until(fn, secs=12):
            for _ in range(int(secs * 10)):
                if await fn(): return True
                await asyncio.sleep(0.1)
            return False
        async def account(loc, n): return await loc.count() == n
        async def has(loc, t): return any(t in x for x in await loc.all_inner_texts())
        rows = lambda: queue.locator(".it-text").all_inner_texts()
        home = a.locator(".items:not(.fila) .item")
        async def on_server(name):
            return await a.evaluate("(el, n) => el.hass.callWS({type: 'todo/item/list', entity_id: 'todo.casa'}).then((r) => r.items.filter((i) => i.summary === n).map((i) => [i.status, i.due || null]))", name)

        # ---- the server stops: a new item and a mark, in the list
        await goes("/lista/todo.casa"); await home.first.wait_for()
        procs["app"].terminate(); procs["app"].wait(5)
        check(await until(lambda: account(off, 1)), "the screen says there is no connection")
        await a.locator(".tab.add, .fab, .tab-add").first.click(); await sheet.locator("textarea").first.wait_for()
        await sheet.locator("textarea").first.fill("Comprar lâmpadas para a sala e para o corredor")
        await sheet.locator(".pick", has_text="Amanhã").first.click()
        t0 = time.time()
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await until(lambda: account(sheet, 0), 3) and time.time() - t0 < 3, "the window closes at once: nothing to wait for")
        check(await until(lambda: has(toast, "Vai quando a conexão voltar"), 3), "the toast says when it goes")
        check(await until(lambda: account(queue, 1), 3) and await rows() == ["Comprar lâmpadas para a sala e para o corredor"], f"the card in the list ({await rows()})")
        cloth = home.filter(has_text="Passar pano")
        await cloth.locator(".check").click()
        check(await until(lambda: account(toast.locator("button", has_text="Desfazer"), 1), 3) and await has(toast, "Vai quando a conexão voltar"), "the mark waits too, with Desfazer")
        await toast.locator("button", has_text="Desfazer").click()
        check(await until(lambda: account(queue.locator(".item"), 1), 3) and await until(lambda: account(home.filter(has_text="Passar pano").locator(".check:not(.on)"), 1), 3), "Desfazer: unmarked, nothing waits")
        await cloth.locator(".check").click()
        check(await until(lambda: account(queue.locator(".item"), 2), 3), "marked again: the two wait")
        await pg.screenshot(path=f"{SP}/shots/rvfl-lista-390-escuro.png")

        # ---- the same card in Agora and in Tarefas, with the name of the list
        for path, name in (("/", "agora"), ("/buscar", "tarefas")):
            await goes(path); await queue.first.wait_for(); await pg.wait_for_timeout(400)
            check(await rows() == ["Comprar lâmpadas para a sala e para o corredor", "Passar pano na casa"] and await account(queue.locator(".tag.list"), 2), f"{name}: the two, each with its list")
            for w, h, color in [(390, 844, "dark"), (320, 640, "light"), (1280, 860, "light"), (1280, 860, "dark"), (390, 844, "light")]:
                await pg.emulate_media(color_scheme=color); await pg.set_viewport_size({"width": w, "height": h}); await pg.wait_for_timeout(350)
                m = await a.evaluate(MEASURE_JS)
                check(m["fora"] <= 0 and not m["corta"] and m["vao"] in (18, None) and m["circulo"] == 0 and all(x[0] >= 40 and x[1] >= 40 and x[2] >= 0 for x in m["x"]), f"{name}, {w} px {color}: inside the card, in line with the others ({m})")
                await pg.screenshot(path=f"{SP}/shots/rvfl-{name}-{w}-{'claro' if color == 'light' else 'escuro'}.png")
        # the card folds with the others
        await goes("/"); await pg.wait_for_timeout(400)
        await a.locator("button", has_text="Fechar tudo").first.click()
        check(await until(lambda: account(a.locator(".fila.fechada"), 1), 3), "Fechar tudo folds it")
        await a.locator("button", has_text="Abrir tudo").first.click()
        check(await until(lambda: account(a.locator(".fila:not(.fechada)"), 1), 3), "Abrir tudo opens it")

        # ---- a tap opens the window of the new one; the X takes it out, with Desfazer
        await queue.locator(".it-text", has_text="Comprar lâmpadas").click(); await sheet.locator("textarea").first.wait_for()
        check(await sheet.locator("textarea").first.input_value() == "Comprar lâmpadas para a sala e para o corredor" and await sheet.locator(".pick.on", has_text="Amanhã").count() == 1, "the tap opens it, with everything")
        await sheet.locator("textarea").first.fill("Comprar lâmpadas")
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await until(lambda: account(sheet, 0), 3) and await until(lambda: has(queue.locator(".it-text"), "Comprar lâmpadas"), 3) and await account(queue.locator(".item"), 2), f"changed, in its place ({await rows()})")
        await queue.locator(".item", has_text="Comprar lâmpadas").locator(".icon-btn").click()
        check(await until(lambda: account(queue.locator(".item"), 1), 3), "the X takes it out")
        await toast.locator("button", has_text="Desfazer").click()
        check(await until(lambda: account(queue.locator(".item"), 2), 3), "Desfazer puts it back")

        # ---- the page opened again would lose nothing: it is on the device
        kept = await pg.evaluate("() => JSON.parse(localStorage.getItem('resolvia-fila')).map((e) => [e.tipo, e.nome])")
        check(sorted(kept) == [["feito", "Passar pano na casa"], ["novo", "Comprar lâmpadas"]], f"kept on the device ({kept})")

        # ---- the server is back: it all goes by itself, once
        procs["app"] = start_app()
        check(await until(lambda: account(queue, 0), 30), "the connection is back: the card empties by itself")
        check(await until(lambda: has(toast, "2 itens enviados"), 3), "one toast for the two")
        r = await on_server("Comprar lâmpadas")
        check(len(r) == 1 and r[0][1], f"the new one is there once, with the deadline ({r})")
        check((await on_server("Passar pano na casa"))[0][0] == "completed", "and the mark")

        # ---- the phone without signal: the device knows before the connection falls
        await goes("/lista/todo.casa"); await home.first.wait_for()
        name = (await home.locator(".it-text").first.inner_text()).strip()
        await ctx.set_offline(True)
        t0 = time.time()
        await home.first.locator(".check").click()
        check(await until(lambda: account(queue.locator(".item"), 1), 3) and time.time() - t0 < 3, "no signal: the mark waits at once")
        await ctx.set_offline(False)
        check(await until(lambda: account(queue, 0), 30) and (await on_server(name))[0][0] == "completed", "the signal is back: it goes")

        # ---- refused: a list that is gone. It stays with the reason, and asks for an action
        await pg.evaluate("""() => { const q = JSON.parse(localStorage.getItem('resolvia-fila') || '[]'), novo = {summary: 'Comprar gás', description: '', date: null, time: null};
          const dados = {points: 0, room: null, rooms: [], equips: [], ext: null, photos: []}, u = document.querySelector('resolvia-panel').hass.user;
          q.push({id: 'a'.repeat(20), quem: u.id || u.name || '', tipo: 'novo', lista: 'todo.antiga', nomeLista: 'Mercado', nome: 'Comprar gás', novo, dados, regra: null, erro: 'A lista não existe mais.'});
          localStorage.setItem('resolvia-fila', JSON.stringify(q)); }""")
        await pg.goto(URL); await a.locator("main").wait_for(); await goes("/"); await queue.first.wait_for(); await pg.wait_for_timeout(2500)  # the page opens again on the list it was
        check((await queue.locator("h2").inner_text()).strip() == "Não deu para mandar" and await has(queue.locator(".it-why"), "A lista não existe mais."), "opened again: it is there, with the reason")
        n = await a.evaluate("(el) => [el._nowAttention(), el._stuckQueue()]")
        check(n[1] == 1 and n[0] >= 1, f"it counts in the number of Agora ({n})")
        for w, h, color in [(390, 844, "light"), (390, 844, "dark"), (320, 640, "dark"), (1280, 860, "light")]:
            await pg.emulate_media(color_scheme=color); await pg.set_viewport_size({"width": w, "height": h}); await pg.wait_for_timeout(350)
            m = await a.evaluate(MEASURE_JS)
            bt = await queue.locator(".btn", has_text="Tentar de novo").evaluate("(e) => { const r = e.getBoundingClientRect(), c = e.closest('.panel').getBoundingClientRect(); return [Math.round(r.height), Math.round(r.left - c.left), Math.round(c.right - r.right), Math.round(c.bottom - r.bottom), Math.round(r.width)]; }")
            wide = bt[1] == bt[2] == 19 if w < 1000 else bt[2] == 19 and bt[4] == 280
            check(m["fora"] <= 0 and not m["corta"] and m["vao"] in (18, None) and bt[0] == 50 and wide and bt[3] >= 14, f"refused, {w} px {color}: the reason, and the button as wide as the card or 280 px at the right ({m} {bt})")
            check(await queue.locator(".tag").first.evaluate("(e) => getComputedStyle(e).borderTopColor") != "rgba(0, 0, 0, 0)", "the list that is gone still has its tag")
            await pg.screenshot(path=f"{SP}/shots/rvfl-recusado-{w}-{'claro' if color == 'light' else 'escuro'}.png")
        await pg.set_viewport_size({"width": 390, "height": 844})
        await queue.locator(".it-text").first.click(); await sheet.locator("textarea").first.wait_for()
        check(await sheet.locator("textarea").first.input_value() == "Comprar gás", "the tap opens it, to choose another list")
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await until(lambda: account(sheet, 0), 6) and await until(lambda: account(queue, 0), 4), "added in a list that exists: the card goes away")
        check(not errs, f"no page errors {errs[:3]}")
        await b.close()

try:
    asyncio.run(main())
finally:
    for pr in procs.values(): pr.kill()
print(f"{passed} checks passed" + (f", FAILED: {failed}" if failed else ""))
