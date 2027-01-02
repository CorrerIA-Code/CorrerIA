import os, subprocess
print(subprocess.run('sudo apt-get install -y -qq pulseaudio >/dev/null 2>&1; pulseaudio --start --exit-idle-time=-1; pactl load-module module-null-sink; pactl info | tail -4', shell=True, capture_output=True, text=True))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
    for w in (390, 1280):
        cx = b.new_context(viewport={"width": w, "height": 844}, has_touch=w < 700, is_mobile=w < 700, permissions=["microphone"]); pg = cx.new_page()
        pg.on("console", lambda m: print("  CON", m.text[:200])); pg.on("pageerror", lambda e: print("  ERR", str(e)[:300]))
        cx.add_init_script("""{ const g = navigator.mediaDevices && navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices); if (g) navigator.mediaDevices.getUserMedia = async (c) => { console.log('pede', JSON.stringify(c)); try { const s = await g(c); console.log('veio'); return s; } catch (e) { console.log('falhou', String(e)); throw e; } };
          const S = AudioContext.prototype.createMediaStreamSource; AudioContext.prototype.createMediaStreamSource = function (s) { try { return S.call(this, s); } catch (e) { console.log('fonte', String(e)); throw e; } };
          const R = AudioContext.prototype.resume; AudioContext.prototype.resume = function () { console.log('resume', this.state); return R.call(this).then((x) => { console.log('andou', this.state); return x; }); }; }""")
        pg.goto(os.environ["MEMORIA_PREVIEW_URL"]); a = pg.locator("memoria-app"); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(600)
        print(w, a.locator("[aria-label='Falar: adicionar folha falando']").count())
        a.locator("[aria-label='Conversar com a IA']").first.click(); pg.wait_for_timeout(800)
        a.locator(".sheet .chat-mic").click()
        for _ in range(4):
            pg.wait_for_timeout(700); print("  ", a.evaluate("(el) => [el.renderRoot.querySelector('.chat-mic')?.className, el.renderRoot.querySelector('.toast')?.innerText, el.renderRoot.querySelector('.chat-foot, .chat-input')?.innerText]"))
    b.close()
