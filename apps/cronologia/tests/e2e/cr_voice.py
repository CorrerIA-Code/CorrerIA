# CronologIA 1.21.0: Falar (the microphone at the top right: Home Assistant transcribes, the AI finds the events)
# and Buscar on Agora (the box opens the search of Calendário › Lista; "/" too).
import contextlib
import os as _os
from pathlib import Path
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
GERENCIA = _os.environ.get("E2E_GERENCIA", "")
INVENTARIA = _os.environ.get("E2E_INVENTARIA", "")
FIX = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "fixtures")
import asyncio, os, subprocess, time, shutil, re
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]; REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crv-data"; shutil.rmtree(data, ignore_errors=True); os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
def start(extra=None):
    with open(f"{data}/fake.log", "w") as exit_:
        f = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media", FAKE_STT_TEXT="Dentista quinta às 15 horas na Clínica Sorriso", **(extra or {})), stdout=exit_, stderr=subprocess.STDOUT)
    time.sleep(0.6)
    env = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
    with open(f"{data}/app.log", "w") as exit_:
        a = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=env, stdout=exit_, stderr=subprocess.STDOUT)
    time.sleep(1.3)
    return [f, a]
def fake_log(): return Path(f"{data}/fake.log").read_text()
procs = start()
async def wait_for(fn, label, tries=40):
    for _ in range(tries):
        with contextlib.suppress(Exception):
            if (await fn()) if asyncio.iscoroutinefunction(fn) else fn(): return check(True, label)
        await asyncio.sleep(0.25)
    check(False, label)
    return None
FOCUSED = "() => { const r = document.querySelector('cronologia-app').shadowRoot; const a = r.activeElement; return a ? (a.dataset.q || a.name || a.tagName) : null; }"
async def main():
    global procs
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark", timezone_id="America/Sao_Paulo", permissions=["microphone"])
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); errs = []
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto("http://127.0.0.1:8099/"); await A.wait_for_timeout(1800)
        a = A.locator("cronologia-app"); sheet = a.locator(".sheet")
        mic = a.locator(".mic-top:not(.chat-top):visible")
        check(await mic.count() == 1 and await mic.is_visible(), "Agora: the microphone at the top right")
        box = await mic.bounding_box()
        check(box and box["x"] > 300 and box["y"] < 120, f"top right ({box})")
        # not inside menus
        await a.locator(".tab.fab").click(); await A.wait_for_timeout(400)
        check("Falar" not in await sheet.inner_text(), "Novo: no Falar inside (it is at the top)")
        await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(300)
        # Falar
        await mic.click(); await A.wait_for_timeout(1500)
        st = await sheet.inner_text()
        check("Ouvindo" in st and await sheet.locator(".voice.on").count() == 1, f"the microphone opens: Ouvindo ({st[:60]!r})")
        await A.screenshot(path=f"{SP}/shots/crv-listening.png")
        await A.wait_for_timeout(1200)
        await sheet.locator(".btn.primary", has_text="Pronto").click()
        await wait_for(lambda: re.search(r"stt stt\.home_assistant_cloud (\d+) format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=pt-BR", fake_log()), "the audio goes to the speech-to-text of Home Assistant (16 kHz PCM, pt-BR)")
        m = re.search(r"stt stt\.home_assistant_cloud (\d+)", fake_log())
        check(m and int(m.group(1)) > 16000 * 2 * 1.5, f"about the seconds recorded ({m and m.group(1)} bytes)")
        await wait_for(lambda: "fake AI call" in fake_log(), "the text goes to the AI")
        async def review(): return "Revisar compromissos" in await sheet.inner_text()
        await wait_for(review, "the events to check")
        st = await sheet.inner_text()
        check("“Dentista quinta às 15 horas na Clínica Sorriso”" in st, "what was heard is shown")
        check(await sheet.locator(".rv-card").count() >= 1 and "Dentista quinta" in st, "the event from what was said")
        await A.screenshot(path=f"{SP}/shots/crv-review.png")
        await sheet.locator(".btn.primary", has_text="Adicionar").click()
        await wait_for(lambda: "event created" in fake_log() and "Dentista quinta" in fake_log().split("event created", 1)[1], "added to the calendar")
        # Rotinas (in place of Recompensas, off here) and the Calendário have it too
        await a.locator(".tab", has_text="Rotinas").click(); await A.wait_for_timeout(500)
        check(await a.locator(".mic-top:not(.chat-top):visible").count() == 1, "Rotinas: the microphone too")
        await a.locator(".tab", has_text="Calendário").click(); await A.wait_for_timeout(500)
        check(await a.locator(".mic-top:not(.chat-top):visible").count() == 1, "Calendário: the microphone too")
        box = await a.locator(".mic-top:not(.chat-top):visible").bounding_box()
        check(box and box["x"] + box["width"] > 360 and box["y"] < 120, f"Calendário: the microphone at the top right, like on the other screens ({box})")
        eb = await a.locator(".cal-page .head-row .eyebrow").evaluate("""(e) => { const end = e.getBoundingClientRect().bottom, middle = [...e.children].map((x) => { const r = x.getBoundingClientRect(); return [Math.round((r.top + r.bottom) / 2), r.bottom <= end]; });
          return { middle, one: middle.every(([y, seen]) => seen && Math.abs(y - middle[0][0]) < 8), text: e.textContent.trim() }; }""")
        check(eb["one"], f"Calendário: CronologIA · Olá, Davi in one line, all of it in sight ({eb})")
        # Buscar on Agora
        await a.locator(".tab", has_text="Agora").click(); await A.wait_for_timeout(600)
        hs = a.locator("form.home-search input")
        check(await hs.count() == 1 and await hs.get_attribute("placeholder") == "Procurar" and await hs.get_attribute("aria-label") == "Procurar nos compromissos", "Agora: Procurar nos compromissos (1.146.0: only Procurar inside)")
        await hs.click(); await A.keyboard.type("Pil"); await A.wait_for_timeout(700)
        check(await a.locator("input[data-q='buscar']").count() == 1, "typing opens the search of the Calendário (Lista)")
        await A.keyboard.type("ates"); await A.wait_for_timeout(500)
        check(await a.locator("input[data-q='buscar']").input_value() == "Pilates" and await A.evaluate(FOCUSED) == "buscar", "the typing goes on there")
        check("Pilates" in await a.locator(".page").first.inner_text(), "and it finds it")
        await A.screenshot(path=f"{SP}/shots/crv-search.png")
        check(not errs, f"no page errors {errs}")
        await ctx.close()
        # computer: "/" and the sidebar's Buscar
        ctx2 = await b.new_context(viewport={"width": 1200, "height": 800}, permissions=["microphone"])
        ctx2.set_default_timeout(8000)
        D = await ctx2.new_page(); D.on("pageerror", lambda e: errs.append(str(e)))
        await D.goto("http://127.0.0.1:8099/"); await D.wait_for_timeout(1500)
        d = D.locator("cronologia-app")
        # The sidebar without Buscar; the "/" still opens it (from the Procurar of Agora, with the first letter; from a screen without a Procurar, at
        # once)
        check(await d.locator(".side-link", has_text="Buscar").count() == 0, "sidebar: no Buscar (1.159.0)")
        await d.locator(".page-title").first.click(); await D.keyboard.press("/"); await D.wait_for_timeout(700)
        check(await D.evaluate(FOCUSED) == "q", "/ puts the cursor in the Procurar of Agora")
        await D.keyboard.type("d"); await D.wait_for_timeout(700)
        check(await D.evaluate(FOCUSED) == "buscar", "and the first letter opens the search with the cursor in it")
        await D.evaluate("() => { const c = document.querySelector('cronologia-app'); c._query = ''; c._go('/graficos'); }"); await D.wait_for_timeout(700)
        await d.locator(".page-title").first.click(); await D.keyboard.press("/"); await D.wait_for_timeout(700)
        check(await D.evaluate(FOCUSED) == "buscar", "/ opens the search from a screen without a Procurar")
        # Com um Procurar na tela, o cursor vai para ele; a dica «/» some com o cursor nele
        await d.locator(".side-link", has_text="Rotinas").click(); await D.wait_for_timeout(500)
        WHERE = """() => { const r = document.querySelector('cronologia-app').renderRoot, i = r.activeElement, k = [...r.querySelectorAll('.page .search-box kbd, .page .search-quick kbd')].find((x) => x.getClientRects().length);
            return [i && i.type, (i && i.dataset.q) || '', !!(i && i.closest('.page')), !!k]; }"""
        await d.locator(".page-title").first.click(); await D.evaluate("() => document.querySelector('cronologia-app').renderRoot.activeElement?.blur()"); await D.wait_for_timeout(150)
        before = await D.evaluate(WHERE); await D.keyboard.press("/"); await D.wait_for_timeout(300)
        check(before[3] and (await D.evaluate(WHERE)) == ["search", "", True, False], f"nas Rotinas, a tecla / põe o cursor no Procurar de lá ({before} {await D.evaluate(WHERE)})")
        # No computador, até 440 px, no meio
        await d.locator(".mic-top:not(.chat-top):visible").click(); await D.wait_for_timeout(1500)
        m = await d.locator(".sheet").evaluate("""(s) => { const r = s.getBoundingClientRect(); const m = s.getRootNode().querySelector('main'); const p = m ? m.getBoundingClientRect() : { left: 0, right: innerWidth }; return { w: Math.round(r.width), esq: Math.round(r.left - p.left), dir: Math.round(p.right - r.right), corta: s.scrollWidth > s.clientWidth + 1, falar: s.classList.contains('speak'), larga: s.classList.contains('is-wide') }; }""")
        check(m["falar"] and not m["larga"] and 300 <= m["w"] <= 440 and abs(m["esq"] - m["dir"]) <= 2 and not m["corta"], f"Falar no computador: até 440 px, no meio da área ao lado da barra, nada cortado ({m})")
        await D.screenshot(path=f"{SP}/shots/crv-falar-1200.png")
        await d.locator(".sheet .icon-btn[aria-label='Fechar']").first.click(); await D.wait_for_timeout(400)
        check(not errs, f"no page errors {errs}")
        await ctx2.close()
        await b.close()
    # a Home Assistant without speech-to-text: no microphone
    for pr in procs: pr.kill()
    time.sleep(0.5)
    procs = start({"FAKE_NO_STT": "1"})
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 390, "height": 844})
        pg.set_default_timeout(8000)
        await pg.goto("http://127.0.0.1:8099/"); await pg.wait_for_timeout(1800)
        check(await pg.locator("cronologia-app").locator(".mic-top:not(.chat-top):visible").count() == 0, "without speech-to-text in Home Assistant: no microphone")
        await b.close()
try: asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
