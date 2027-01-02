import os, sys
from playwright.sync_api import sync_playwright
U = os.environ["MEMORIA_PREVIEW_URL"]
with sync_playwright() as p:
    b = p.chromium.launch()
    # A. o toque numa caixa de seleção
    ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    ctx.add_init_script("""window.__l=[]; for (const t of ['touchstart','touchend','touchcancel','pointerdown','pointerup','pointercancel','mousedown','mouseup','click']) window.addEventListener(t, (e) => { const x = e.composedPath()[0]; window.__l.push(t + ' ' + x.tagName + '.' + (x.className.baseVal ?? x.className) + ' ' + Math.round(e.clientX) + ',' + Math.round(e.clientY) + ' ' + e.cancelable); }, true)""")
    pg = ctx.new_page(); pg.goto(U); pg.wait_for_timeout(1200)
    a = pg.locator("memoria-app"); a.evaluate("(el) => el._go('/config')"); pg.wait_for_timeout(900)
    s = a.locator("#leitura-ia select").first
    s.evaluate("(e) => e.scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)
    bx = s.bounding_box()
    for how in ("tap", "mouse", "tap-pointer"):
        pg.evaluate("() => { window.__l.length = 0; }")
        if how == "tap-pointer": s.evaluate("(e) => { e.parentElement.style.cursor = 'pointer'; }")
        x, y = bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2
        (pg.mouse.click if how == "mouse" else pg.touchscreen.tap)(x, y); pg.wait_for_timeout(600)
        print(how, bx, pg.locator(".ss-wrap").count(), pg.evaluate("() => window.__l"), s.evaluate("(e) => [e.parentElement.outerHTML.slice(0,160), getComputedStyle(e).pointerEvents]"))
        if pg.locator(".ss-wrap").count(): pg.keyboard.press("Escape"); pg.wait_for_timeout(700)
    ctx.close()
    # B. a tela do bloco que rola 5 px
    for scheme, w, h in (("dark", 390, 844), ("light", 390, 844), ("dark", 320, 600)):
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, color_scheme=scheme, has_touch=True, is_mobile=True)
        pg = ctx.new_page(); pg.goto(U); a = pg.locator("memoria-app"); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(500)
        a.evaluate("async (el) => { const b = el._blocks()[0]; el._openPage(b.id); await el.updateComplete; }"); pg.wait_for_timeout(700)
        for _ in range(3):
            print(scheme, w, h, a.evaluate("""(el) => { const m = el.renderRoot.querySelector('main'), end = m.getBoundingClientRect().top + m.clientHeight, out = [];
              for (const e of m.querySelectorAll('*')) { const r = e.getBoundingClientRect(); if (r.bottom > end + 0.5) out.push(e.tagName + '.' + (e.className.baseVal ?? e.className) + ' ' + [r.top, r.bottom].map((x) => x.toFixed(1)) + ' sh' + e.scrollHeight + ' ch' + e.clientHeight); }
              return [m.scrollHeight, m.clientHeight, end, innerHeight, out.slice(0, 12)]; }"""))
            pg.wait_for_timeout(700)
        ctx.close()
    # C. a Tela cheia e D. o título parado
    ctx = b.new_context(viewport={"width": 1660, "height": 1000}); pg = ctx.new_page(); pg.goto(U); pg.wait_for_timeout(1200)
    pg.evaluate("() => addEventListener('click', () => document.documentElement.requestFullscreen().then(() => window.__f = 'ok', (e) => window.__f = String(e)))")
    pg.mouse.click(800, 500); pg.wait_for_timeout(900)
    print("tela cheia", pg.evaluate("() => [window.__f, innerWidth, innerHeight, screen.width, screen.height, !!document.fullscreenElement]"))
    # E. o microfone e a câmera
    ctx = b.new_context(permissions=["microphone", "camera"]); pg = ctx.new_page(); pg.goto(U)
    print("microfone", pg.evaluate("""async () => { const r = []; for (const k of [{audio:true},{video:true}]) try { const s = await Promise.race([navigator.mediaDevices.getUserMedia(k), new Promise((_, n) => setTimeout(() => n('parado'), 3000))]); r.push(s.getTracks().map((t) => t.label)); } catch (e) { r.push(String(e)); } r.push(!!window.MediaRecorder, !!(window.SpeechRecognition || window.webkitSpeechRecognition)); return r; }"""))
    b.close()
