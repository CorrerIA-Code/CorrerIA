import os, sys
from playwright.sync_api import sync_playwright
U = os.environ["MEMORIA_PREVIEW_URL"]
LOG = """(el) => { window.__l = []; const s = (t) => window.__l.push(Math.round(performance.now()) + ' ' + t);
 for (const t of ['focusin','focusout','input','beforeinput','popstate','select']) addEventListener(t, (e) => { const x = e.composedPath()[0]; s(t + ' ' + (x.id || x.className || x.tagName) + ' v=' + x.value + ' d=' + e.data); }, true);
 }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for back in (False, True):
        ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: print("ERR", e))
        pg.on("console", lambda m: print("CON", m.text[:200]))
        pg.goto(U)
        a = pg.locator("memoria-app"); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(500)
        a.evaluate("(el) => el._go('/categorias')"); pg.wait_for_timeout(600)
        if back:
            a.locator("nav .tab", has_text="Mais").click(); pg.wait_for_timeout(400)
            a.locator(".more-row", has_text="Relatório").click(); pg.wait_for_timeout(500)
            pg.go_back(); pg.wait_for_timeout(500)
            a.locator(".more-row", has_text="Categorias").click(); pg.wait_for_timeout(600)
        a.evaluate(LOG)
        f = a.locator("#search-cats"); f.fill("trab"); pg.wait_for_timeout(500)
        print("back", back, "value", f.input_value(), a.evaluate("(el) => [JSON.stringify(el._search), el.renderRoot.activeElement && el.renderRoot.activeElement.id, document.hasFocus(), navigator.userAgent]"), a.locator(".cat-row").count())
        print("\n".join("  " + x for x in pg.evaluate("() => window.__l")))
        f.click(); pg.keyboard.type("z"); pg.wait_for_timeout(300)
        print("  digitado:", f.input_value(), a.evaluate("(el) => JSON.stringify(el._search)"))
        ctx.close()
    b.close()
