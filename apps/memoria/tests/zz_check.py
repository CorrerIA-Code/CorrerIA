import os, sys
from playwright.sync_api import sync_playwright
U = os.environ["MEMORIA_PREVIEW_URL"]
Q = """(el) => { const m = el.renderRoot.querySelector('main'), end = m.getBoundingClientRect().top + m.clientHeight, out = [];
 for (const e of m.querySelectorAll('*')) { const r = e.getBoundingClientRect(); if (r.bottom > end + 0.5) out.push(e.tagName + '.' + (e.className.baseVal ?? e.className) + ' ' + [r.top, r.bottom].map((x) => x.toFixed(1))); }
 const pad = m.querySelector('.pad'); return [m.scrollHeight, m.clientHeight, pad && pad.getAttribute('style'), pad && Math.round(pad.getBoundingClientRect().height), [...m.querySelector('.page').children].map((c) => c.className + ' ' + Math.round(c.getBoundingClientRect().height)), document.fonts.status, out.slice(0, 12)]; }"""
with sync_playwright() as p:
    for k in range(3):
        b = p.chromium.launch()
        for n in range(2):
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark", has_touch=True, is_mobile=True)
            pg = ctx.new_page(); pg.goto(U); a = pg.locator("memoria-app"); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(500)
            a.evaluate("async (el) => { const b = el._blocks()[0]; el._openPage(b.id); await el.updateComplete; }")
            for t in (30, 200, 700, 900):
                pg.wait_for_timeout(t); print(k, n, t, a.evaluate(Q))
            ctx.close()
        b.close()
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1150, "height": 800}); pg.goto(U); pg.wait_for_timeout(1000)
    a = pg.locator("memoria-app"); a.evaluate("(el) => el._go('/graficos')"); pg.wait_for_timeout(900)
    HE = "(el) => [...el.renderRoot.querySelectorAll('main .panel')].map((x) => [x.id || x.className, +x.getBoundingClientRect().height.toFixed(2)])"
    print("antes", a.evaluate(HE))
    heads = a.locator("main .more-head")
    print(heads.count())
    for i in range(heads.count()):
        heads.nth(i).click(); pg.wait_for_timeout(600); heads.nth(i).click(); pg.wait_for_timeout(600)
    print("depois", a.evaluate(HE))
    b.close()
