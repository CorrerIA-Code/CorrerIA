import os, sys
from playwright.sync_api import sync_playwright
U = os.environ["MEMORIA_PREVIEW_URL"]
LOG = """(el) => { window.__l = []; const s = (t) => window.__l.push(Math.round(performance.now()) + ' ' + t);
 for (const t of ['focusin','focusout','input','beforeinput','popstate','select']) addEventListener(t, (e) => { const x = e.composedPath()[0]; s(t + ' ' + (x.id || x.className || x.tagName) + ' v=' + x.value + ' d=' + e.data); }, true);
 }"""
ACT = "(el) => [el.renderRoot.activeElement && el.renderRoot.activeElement.id, document.activeElement.tagName, JSON.stringify(el._search)]"
with sync_playwright() as p:
    b = p.chromium.launch()
    for how in ("fill", "type", "blurfill", "fill2", "insert"):
      for w in (390, 1280):
        ctx = b.new_context(viewport={"width": w, "height": 844}, has_touch=w < 700, is_mobile=w < 700)
        pg = ctx.new_page()
        pg.goto(U)
        a = pg.locator("memoria-app"); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(500)
        a.evaluate("(el) => el._go('/categorias')"); pg.wait_for_timeout(600)
        f = a.locator("#search-cats")
        print(how, w, "antes", a.evaluate(ACT))
        if how == "fill": f.fill("trab")
        if how == "type": pg.keyboard.type("trab")
        if how == "blurfill": f.evaluate("(e) => e.blur()"); f.fill("trab")
        if how == "fill2": f.fill("trab"); print("   1", a.evaluate(ACT)); f.fill("trab")
        if how == "insert": f.focus(); pg.keyboard.insert_text("trab")
        pg.wait_for_timeout(400)
        print("   depois", repr(f.input_value()), a.evaluate(ACT))
        ctx.close()
    b.close()
