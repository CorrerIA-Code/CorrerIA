# Opções › Quem abre este app, com o navegador e o servidor de verdade, em 390 px (claro e escuro), 320 e 1280: Todos da casa ou Só alguns, quem
# administra marcado e com o cadeado, o Desfazer, e a página de quem não pode. E o caminho /tarefa/<id> (o Procurar do CorrerIA), que abre a tarefa.
import json, os, shutil, subprocess, time
from urllib.parse import quote
from playwright.sync_api import sync_playwright
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvacesso-data", f"{SP}/rvacesso-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvacesso_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvacesso_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", RESOLVIA_HOST="a1b2c3d4-resolvia", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{HA_PORT}/api", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, MEDIA_DIR=f"{SP}/rvacesso-media", PORT=APP_PORT), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []


def check(c, label):
    global passed
    print(("PASS " if c else "FAIL ") + label.replace("\n", " "), flush=True)
    if c: passed += 1
    else: failed.append(label)


MEASURE_JS = """(el) => { const c = el.renderRoot.querySelector('#quem-abre'), r = (x) => x.getBoundingClientRect(), box = r(c), bs = [...c.querySelectorAll('.seg button, .pick')];
  const linhas = (x) => { const g = document.createRange(); g.selectNodeContents([...x.childNodes].filter((n) => n.nodeType === 3 && n.data.trim()).pop()); return g.getClientRects().length; };
  return { h: bs.map((b) => Math.round(r(b).height)), y: [...c.querySelectorAll('.pick')].map((b) => Math.round(r(b).y)), pe: Math.round(box.bottom - r(c.lastElementChild).bottom), dentro: bs.every((b) => r(b).left >= box.left && r(b).right <= box.right + 0.5),
    corta: [...c.querySelectorAll('.seg button, .pick span')].filter((x) => x.scrollWidth > x.clientWidth + 1).length, linhas: Math.max(...[...c.querySelectorAll('.seg button')].map(linhas)), sai: document.documentElement.scrollWidth > innerWidth }; }"""
ORDER = "(el) => [...el.renderRoot.querySelectorAll('[role=tabpanel] .more-head h2')].map((x) => x.textContent.trim())"
# o Home Assistant em volta: o painel do app passa o resto do endereço por mensagem
HOME = "<!doctype html><body style='margin:0'><iframe id=q src='./' style='position:fixed;inset:0;width:100%;height:100%;border:0'></iframe></body>"
PASSES = "(p) => document.getElementById('q').contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')"


def context(b, w, h, theme_name, **more):
    phone_num = w < 700
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, timezone_id=TZ, **more)
    ctx.set_default_timeout(8000)
    return ctx


def screen(b, w, h, theme_name):
    tag = f"{w} px, {theme_name}"
    ctx = context(b, w, h, theme_name)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("resolvia-panel")
    notice = lambda: " ".join(a.locator(".toast").inner_text().split())
    pg.goto(URL); pg.wait_for_timeout(1200)
    a.evaluate("(e) => e._go('/config/opcoes')")
    card = a.locator("#quem-abre")
    card.locator(".seg button").first.wait_for()
    check(a.evaluate(ORDER)[-2:] == ["Quem abre este módulo", "Atalho no celular"], f"{tag}: logo antes do Atalho no celular {a.evaluate(ORDER)}")
    marked_items = lambda: [x.strip() for x in card.locator("[aria-pressed=true]").all_inner_texts()]
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
    check(marked_items() == ["Todos da casa"] and card.locator(".pick").count() == 0, f"{tag}: a casa toda {marked_items()}")
    card.screenshot(path=f"{SP}/shots/rvacesso-todos-{theme_name}-{w}.png")
    card.locator(".seg button", has_text="Só alguns").click()
    card.locator(".pick").first.wait_for()
    ana = card.locator(".pick", has_text="Ana")
    check(marked_items() == ["Só alguns", "Ana"] and ana.is_disabled() and ana.evaluate("(x) => getComputedStyle(x).opacity") == "1", f"{tag}: quem administra, marcado e travado {marked_items()}")
    card.locator(".pick", has_text="Beto").click(); pg.wait_for_timeout(400)
    check(marked_items() == ["Só alguns", "Ana", "Beto"] and notice() == "Beto abre o ResolvIA Desfazer", f"{tag}: Beto marcado, com o aviso ({notice()})")
    m = a.evaluate(MEASURE_JS)
    check(min(m["h"]) >= 44 and 16 <= m["pe"] <= 20 and m["dentro"] and not m["corta"] and not m["sai"] and m["linhas"] == 1 and m["y"][0] == m["y"][1] and (m["y"][1] < m["y"][2]) == (w < 1000), f"{tag}: as medidas {m}")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
    pg.screenshot(path=f"{SP}/shots/rvacesso-tela-{theme_name}-{w}.png")
    a.locator(".toast button", has_text="Desfazer").click(); pg.wait_for_timeout(400)
    check(marked_items() == ["Só alguns", "Ana"], f"{tag}: Desfazer {marked_items()}")
    with open(f"{SHARE}/resolvia/acesso.json", encoding="utf-8") as f: d = json.load(f)
    check(d["todos"] is False and len(d["quem"]) == 1, f"{tag}: os outros apps leem {d}")
    pg.wait_for_timeout(300)
    # o tablet da sala, que não foi escolhido
    no = context(b, w, h, theme_name, extra_http_headers={"x-remote-user-id": "u-tablet"})
    t = no.new_page(); r = t.goto(URL)
    read_data = " ".join(t.locator("body").inner_text().split())
    check(r.status == 403 and read_data.startswith("ResolvIA Este módulo não está liberado para você.") and t.locator("resolvia-panel").count() == 0, f"{tag}: quem não pode vê só o aviso ({read_data})")
    t.screenshot(path=f"{SP}/shots/rvacesso-nao-{theme_name}-{w}.png")
    no.close()
    card.locator(".seg button", has_text="Todos da casa").click(); pg.wait_for_timeout(400)
    check(notice() == "Todos da casa abrem o ResolvIA Desfazer", f"{tag}: de volta para a casa toda ({notice()})")

    # ---- /tarefa/<id>
    ctx.route("**/casa.html", lambda route: route.fulfill(body=HOME, content_type="text/html"))
    uid, name = a.evaluate("(e) => { const i = e._list('todo.casa').items.find((x) => x.status !== 'completed'); return [i.uid || i.summary, i.summary]; }")
    pg.goto(URL + "casa.html"); pg.wait_for_timeout(1500)
    q = pg.frame_locator("#q").locator("resolvia-panel")
    pg.evaluate(PASSES, "/tarefa/" + quote(f"todo.casa:{uid}", safe=""))
    q.locator(".sheet").wait_for(); pg.wait_for_timeout(400)
    field = q.evaluate("(e) => e._form.summary")
    check(field == name, f"{tag}: /tarefa/<id> abre a tarefa ({field})")
    pg.screenshot(path=f"{SP}/shots/rvacesso-tarefa-{theme_name}-{w}.png")
    q.locator(".sheet [aria-label='Fechar']").first.click(); pg.wait_for_timeout(400)
    pg.evaluate(PASSES, "/tarefa/" + quote("todo.casa:nao-existe", safe="")); pg.wait_for_timeout(600)
    check(" ".join(q.locator(".toast").inner_text().split()) == "Esta tarefa não existe mais." and q.locator(".sheet").count() == 0, f"{tag}: a que não existe mais")
    check(not errs, f"{tag}: sem erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h, theme_name in ((390, 844, "light"), (390, 844, "dark"), (320, 640, "light"), (1280, 900, "dark")): screen(b, w, h, theme_name)
        b.close()
finally:
    for x in (app, fake): x.terminate()
print(f"{passed} passed, {len(failed)} failed")
raise SystemExit(1 if failed else 0)
