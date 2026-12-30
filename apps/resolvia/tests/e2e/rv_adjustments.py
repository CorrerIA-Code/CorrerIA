# What a window says when the name is missing, the new line of Revisar a lista, each thing said only once, and the card of what did not come, with the
# same space on the four sides. On the phone and on the computer.
import os as _os
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
import asyncio, os, re, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = RESOLVIA
HA_PORT = _os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = _os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvaj-data", f"{SP}/rvaj-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvaj_fake.log", "a") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_HA_EXTRA="1", TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvaj_app.log", "a") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{HA_PORT}/api", HA_TOKEN="test", BRASILAPI_URL="http://127.0.0.1:9", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.2)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
read_data = lambda t: " ".join(t.split())
# the hint of a field: [how far under the box, starts where the box starts, the color of the border, its own color]
MISSING = """(d) => { const t = d.closest('.field').querySelector('[aria-invalid=true]'), a = t.getBoundingClientRect(), b = d.getBoundingClientRect();
  return [Math.round(b.top - a.bottom), Math.round(b.left - a.left), getComputedStyle(t).borderTopColor === getComputedStyle(d).color, t.getAttribute('aria-describedby') === d.id]; }"""
# the card of what did not come: from its border to what it shows, on the four sides (the last line has no margin of its own)
SLACK = """(p) => { const c = p.getBoundingClientRect(), f = [...p.children].filter((x) => x.getClientRects().length).map((x) => x.getBoundingClientRect()), t = document.createRange(); t.selectNodeContents(p.querySelector('p'));
  const l = t.getBoundingClientRect(); return [l.left - c.left, l.top - c.top, c.bottom - Math.max(...f.map((r) => r.bottom))].map(Math.round); }"""

# the opening page: [the sentence, from the left edge, from the right edge, the contrast with the page]
OPENING = """(b) => { const l = document.createRange(); l.selectNodeContents(b); const r = l.getBoundingClientRect();
  const lum = (c) => { const [x, y, z] = c.match(/[\\d.]+/g).map((v) => { const k = v / 255; return k <= 0.03928 ? k / 12.92 : ((k + 0.055) / 1.055) ** 2.4; }); return 0.2126 * x + 0.7152 * y + 0.0722 * z; };
  const [a, c] = [lum(getComputedStyle(b).color), lum(getComputedStyle(document.body).backgroundColor)].sort((x, y) => y - x);
  return [b.textContent, Math.round(r.left), Math.round(innerWidth - r.right), (a + 0.05) / (c + 0.05)]; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for name, w, h, tap in (("phone", 390, 844, True), ("computer", 1280, 860, False)):
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, color_scheme="light", has_touch=tap, is_mobile=tap, timezone_id=TZ)
            await ctx.add_init_script("try{localStorage.setItem('resolvia-mais-detalhes','true')}catch(e){}")  # A Nova tarefa com o Mais detalhes aberto
            ctx.set_default_timeout(9000)
            pg = await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.locator("resolvia-panel .page-title").wait_for(); await pg.wait_for_timeout(600)
            a = pg.locator("resolvia-panel"); sheet = a.locator(".sheet")
            async def go(path): await a.evaluate("(el, p) => el._go(p)", path); await pg.wait_for_timeout(500)
            async def photo(n): await pg.screenshot(path=f"{SP}/shots/rvaj-{n}-{w}.png")

            # ---- RE-T35: the hello once: on the Agora, only on the notebook page; on the other screens, at the top
            top_edge, page = read_data(await a.locator(".brand-head").inner_text()).lower(), read_data(await a.locator(".hero").inner_text())
            check("olá" not in top_edge and re.search(r"(Bom dia|Boa tarde|Boa noite), Ana", page) is not None, f"{name}: the Agora says hello once, on the notebook page ({top_edge!r}, {page!r})")
            await photo("agora")
            await go("/buscar")
            check("olá, ana" in read_data(await a.locator(".brand-head").inner_text()).lower(), f"{name}: Tarefas keeps the hello at the top")
            await go("/listas")
            t = read_data(await a.locator("main .page").inner_text())
            check("todo." not in t and "Casa" in t, f"{name}: Mais › Listas without the code of a list ({t[:120]!r})")
            await photo("listas")

            # ---- RE-T24: the name is missing: the window says it under the field, until the person writes
            await go("/")
            for opens, field, sentence in (("_openAdd", "summary", "Escreva o nome da tarefa."), ("_newList", "name", "Escreva o nome da lista.")):
                await a.evaluate("(el, m) => el[m]()", opens); await pg.wait_for_timeout(500)
                hint = sheet.locator(f"#missing-{field}")
                check(await hint.count() == 0, f"{name}, {opens}: no message when the window opens")
                await sheet.locator(".sheet-actions .btn.primary").click(); await pg.wait_for_timeout(400)
                check(await sheet.count() == 1 and await hint.count() == 1 and read_data(await hint.inner_text()) == sentence and await hint.get_attribute("role") == "alert", f"{name}, {opens}: {sentence}")
                m = await hint.evaluate(MISSING)
                check(m == [10, 0, True, True], f"{name}, {opens}: right under the field, in the color of its border, and the field names it ({m})")
                await photo(f"falta-{field}")
                await sheet.locator(f"textarea[data-obrigatorio={field}]").fill("Chá"); await pg.wait_for_timeout(300)
                check(await hint.count() == 0 and await sheet.locator("textarea[aria-invalid=true]").count() == 0, f"{name}, {opens}: gone when the person writes")
                await a.evaluate("(el) => el._closeSheet()"); await pg.wait_for_timeout(400)

            # ---- The cursor does not arrive late: who already went to another field stays there, and writes there
            await a.evaluate("(el) => el._openAdd('todo.casa')")
            await sheet.locator(".notes-field textarea").click(); await pg.wait_for_timeout(700); await pg.keyboard.type("Lâmpada de 9 W")
            r = [await sheet.locator("textarea[data-obrigatorio=summary]").input_value(), await sheet.locator(".notes-field textarea").input_value()]
            check(r == ["", "Lâmpada de 9 W"], f"{name}: what the person writes goes to the field she touched, not to the name ({r})")
            await a.evaluate("(el) => el._closeSheet()"); await pg.wait_for_timeout(300)

            # ---- RE-T31: Adicionar linha in Revisar a lista: the new line says what to write; the keyboard only on the computer
            await a.evaluate("(el) => { el._openImport('todo.casa', 'text'); el._setForm({ step: 'review', items: [{ text: 'Trocar a lâmpada', on: true }] }); }"); await pg.wait_for_timeout(500)
            await sheet.get_by_role("button", name="Adicionar linha").click(); await pg.wait_for_timeout(500)
            r = await sheet.locator(".imp-row .imp-text").evaluate_all("(els) => els.map((e) => [e.value, e.placeholder, e.getRootNode().activeElement === e])")
            check(r == [["Trocar a lâmpada", "Nova tarefa", False], ["", "Nova tarefa", not tap]], f"{name}: the new line, {'without opening the keyboard' if tap else 'with the cursor in it'} ({r})")
            await photo("revisar")
            await a.evaluate("(el) => { el._setForm({ items: [] }); el._closeSheet(); }"); await pg.wait_for_timeout(400)

            # ---- RE-T36: what did not come: the sentence and Tentar de novo, 18 px from the four sides; in a window, no second frame
            await a.evaluate("(el) => { Object.defineProperty(el, '_loadUsage', { configurable: true, value: () => {} }); }"); await go("/config")
            await a.evaluate("(el) => { el._usage = null; el._usageErro = 'O ResolvIA não respondeu.'; el.requestUpdate(); }"); await pg.wait_for_timeout(400)
            usage = a.locator("#uso-ia"); await usage.scroll_into_view_if_needed()
            check(read_data(await usage.inner_text()).endswith("O ResolvIA não respondeu. Tentar de novo"), f"{name}: Uso da IA says the app did not answer ({read_data(await usage.inner_text())!r})")
            f = await usage.evaluate(SLACK)
            check(f[0] in (18, 19) and f[2] in (18, 19), f"{name}: the card with 18 px at the side and below the button ({f})")
            await usage.screenshot(path=f"{SP}/shots/rvaj-uso-{w}.png")
            await a.evaluate("(el) => { el.hass.resolvia.data.versions = () => Promise.reject(new TypeError('Failed to fetch')); el._openVersions(); }"); await pg.wait_for_timeout(500)
            v = sheet.locator(".did-not-come"); s = await v.evaluate("(e) => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopWidth, c.paddingLeft]; }")
            check(read_data(await v.inner_text()) == "Sem conexão com o Home Assistant. Tentar de novo" and s == ["rgba(0, 0, 0, 0)", "0px", "0px"], f"{name}: in the window, the sentence without a second frame ({s})")
            await photo("versoes")
            await a.evaluate("(el) => el._closeSheet()"); await pg.wait_for_timeout(300)
            check(not await a.evaluate("(el) => el.ownerDocument.documentElement.scrollWidth > el.ownerDocument.defaultView.innerWidth"), f"{name}: nothing wider than the screen")
            await ctx.close()

        # ---- RE-T36: the page that opens the app, without an answer: the sentence in the middle, far from the edges, easy to read
        ctx = await b.new_context(viewport={"width": 320, "height": 700}, device_scale_factor=2, color_scheme="light")
        await ctx.add_init_script("try{localStorage.setItem('resolvia-mais-detalhes','true')}catch(e){}")  # A Nova tarefa com o Mais detalhes aberto
        pg = await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script("window.WebSocket = class { constructor() { setTimeout(() => this.onclose && this.onclose({}), 30); } close() {} send() {} };")
        await pg.goto(URL); await pg.wait_for_timeout(900)
        for color in ("light", "dark"):
            await pg.emulate_media(color_scheme=color); await pg.wait_for_timeout(200)
            t, left, dir_, contrast = await pg.locator("#boot").evaluate(OPENING)
            check(t == "Sem conexão com o Home Assistant. Reconectando…" and min(left, dir_) >= 24 and abs(left - dir_) <= 1 and contrast >= 4.5, f"opening, {color}: the sentence in the middle, 24 px from the edges, contrast {contrast:.1f} ({t!r}, {left}, {dir_})")
            await pg.screenshot(path=f"{SP}/shots/rvaj-abertura-{color}.png")
        await ctx.close()
        await b.close()
        check(not errs, f"no page errors ({errs[:3]})")

try:
    asyncio.run(main())
finally:
    for x in (app, fake): x.terminate()
print(f"{passed} checks passed" if not failed else f"{len(failed)} FAILED, {passed} passed")
sys.exit(1 if failed else 0)
