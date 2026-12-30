# CronologIA: the same corners and the same switch as the other apps, light and dark: cards 20 px, buttons, choices and fields 12, the switch 50x30
# with the white knob of 24. And who does not administer the house does not see Importar, Versoes, Ver backups or Comecar do zero.
import os, sys, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, summary
from playwright.async_api import async_playwright

st = Stack("crcantos", data={})
st.create("calendar.casa", {"summary": "Churrasqueira impermeabilização anticongelamento", "dtstart": "2020-01-06", "dtend": "2020-01-07", "rrule": "FREQ=DAILY", "description": "#rotina"})
# names cut with "…" (one line that does not fit) on the screen
CLIPPED = """(e) => [...e.renderRoot.querySelectorAll('.page *')].filter((x) => x.children.length === 0 && /Churrasqueira/.test(x.textContent) && x.getClientRects().length && getComputedStyle(x).textOverflow === 'ellipsis' && x.scrollWidth > x.clientWidth + 1).map((x) => x.className || x.tagName)"""
MEASURE_JS = """(e) => { const r = e.renderRoot, raio = (s) => [...new Set([...r.querySelectorAll(s)].filter((x) => x.getClientRects().length).map((x) => getComputedStyle(x).borderTopLeftRadius))];
  const t = r.querySelector('.switch .track'), k = t && getComputedStyle(t, '::after');
  return { cartao: raio('.page .panel'), botao: raio('.page .btn, .sheet .btn'), campo: raio('.sheet .pick, .sheet .field input[type=text]'),
    chave: t && [Math.round(t.getBoundingClientRect().width), Math.round(t.getBoundingClientRect().height), k.width, k.backgroundColor] }; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); errs = []
        for w, color in ((390, "light"), (390, "dark"), (1280, "light"), (1280, "dark")):
            ctx = await b.new_context(viewport={"width": w, "height": 900}, timezone_id="America/Sao_Paulo", locale="pt-BR", color_scheme=color)
            pg = await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(1500)
            a = pg.locator("cronologia-app")
            async def goes(route):
                await a.evaluate("(e, r) => { e._go(r); }", route); await pg.wait_for_timeout(900)
            for route, screen in (("", "agora"), ("/config/opcoes", "config"), ("/config/dados", "dados")):
                await goes(route)
                m = await a.evaluate(MEASURE_JS)
                check(m["cartao"] in ([], ["20px"]) and m["botao"] in ([], ["12px"]), f"{w}px {color} {screen}: corners {m}")
                if m["chave"]:
                    check(m["chave"] == [50, 30, "24px", "rgb(255, 255, 255)"], f"{w}px {color} {screen}: switch {m['chave']}")
                await pg.screenshot(path=f"{SP}/shots/cantos-{w}-{color}-{screen}.png")
            await goes("")
            await a.evaluate("e => e._openKindForm({ kind: 'rotina' })"); await pg.wait_for_timeout(900)
            await a.locator(".sheet button", has_text="Depois de feita").first.click(); await pg.wait_for_timeout(600)
            m = await a.evaluate(MEASURE_JS)
            check(m["campo"] == ["12px"], f"{w}px {color} Adicionar: choices and fields {m['campo']}")
            await a.locator(".sheet .seg-grid").first.scroll_into_view_if_needed()
            await pg.screenshot(path=f"{SP}/shots/cantos-{w}-{color}-adicionar.png")
            await ctx.close()
        for w in (320, 360):
            ctx = await b.new_context(viewport={"width": w, "height": 900}, locale="pt-BR")
            pg = await ctx.new_page(); await pg.goto(URL); await pg.wait_for_timeout(1500)
            a = pg.locator("cronologia-app")
            await a.evaluate("e => { const s = document.createElement('style'); s.textContent = '* { letter-spacing: 0.3px !important }'; e.renderRoot.appendChild(s); }")
            for route, screen in (("", "agora"), ("/rotinas", "rotinas")):
                await a.evaluate("(e, r) => { e._go(r); }", route); await pg.wait_for_timeout(900)
                clipped = await a.evaluate(CLIPPED)
                check(not clipped, f"{w}px {screen}: the long name whole ({clipped})")
                await pg.screenshot(path=f"{SP}/shots/nomes-{w}-{screen}.png")
            await ctx.close()
        ctx = await b.new_context(viewport={"width": 390, "height": 900}, locale="pt-BR")
        pg = await ctx.new_page(); await pg.goto(URL); await pg.wait_for_timeout(1500)
        a = pg.locator("cronologia-app")
        await a.evaluate("e => { e._isAdmin = () => false; e._go('/config/dados'); }"); await pg.wait_for_timeout(1200)
        txt = await a.evaluate("e => e.renderRoot.querySelector('.page, main').textContent")
        check("Exportar" in txt and not any(x in txt for x in ("Importar", "Versões anteriores", "Ver backups", "Começar do zero")), "who does not administer does not see the four")
        check(not errs, f"no errors in the page ({errs[:3]})")
        summary()
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
