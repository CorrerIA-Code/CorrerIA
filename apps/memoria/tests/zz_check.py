import os, sys
from playwright.sync_api import sync_playwright
H = """<!doctype html><meta name=viewport content='width=device-width'><style>select{pointer-events:none;width:200px;height:50px}body>*{display:block;margin:20px;width:220px;height:60px}.p{cursor:pointer}</style>
<label id=label_select><select><option>1</select></label><div id=div_select><select><option>1</select></div><label id=label_pointer class=p><select><option>1</select></label>
<label id=label_click onclick="1"><select><option>1</select></label><label id=label_input><input></label><div id=div_empty>x</div><label id=label_empty>x</label><div id=div_pointer class=p>x</div>
<label id=label_auto><select style='pointer-events:auto'><option>1</select></label><button id=button>x</button><label id=label_touch ontouchend="1"><select><option>1</select></label>"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for passive in (False, True):
        ctx = b.new_context(viewport={"width": 390, "height": 1100}, has_touch=True, is_mobile=True)
        pg = ctx.new_page(); pg.set_content(H)
        pg.evaluate("""(t) => { window.__l=[]; for (const t of ['mousedown','click','mouseup','touchend']) window.addEventListener(t, (e) => window.__l.push(t + ':' + e.target.tagName), true); if (t) addEventListener('touchend', () => {}, {passive:false, capture:true}); }""", passive)
        for i in pg.evaluate("() => [...document.querySelectorAll('[id]')].map((x) => x.id)"):
            pg.evaluate("() => { window.__l.length = 0; }")
            bx = pg.locator("#" + i).bounding_box(); pg.touchscreen.tap(bx["x"] + 80, bx["y"] + 25); pg.wait_for_timeout(450)
            print(passive, i, pg.evaluate("() => window.__l"))
        ctx.close()
    b.close()
