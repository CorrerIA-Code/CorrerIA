# Quando chegar em, com o navegador, no celular (390 e 320 px) e no computador: o campo na Nova tarefa e no Editar tarefa, a etiqueta da lista e o aviso
# de quem chega ao lugar. Casa inventada.
import json, os, shutil, subprocess, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvche-data", f"{SP}/rvche-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(SHARE); os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvche_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_PERSON_NO_PHONE="1", TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvche_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, RESOLVIA_BACKUP_MS="3600000", RESOLVIA_LIVRE="1e12"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
HOME = "todo.casa"
FAKE = f"http://127.0.0.1:{HA_PORT}"
notices = lambda: json.loads(urllib.request.urlopen(f"{FAKE}/dev/notifications").read())
def plays(action):
    urllib.request.urlopen(urllib.request.Request(f"{FAKE}/dev/fire", data=json.dumps({"event_type": "mobile_app_notification_action", "data": {"action": action}}).encode(), method="POST"))
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
WS = """(m) => new Promise((res) => { const ws = new WebSocket(location.origin.replace('http', 'ws') + '/ws'); ws.onopen = () => ws.send(JSON.stringify({ id: 1, ...m })); ws.onmessage = (e) => { const r = JSON.parse(e.data); if (r.type === 'result') { res(r); ws.close(); } }; })"""
day = lambda n: (datetime.now(ZoneInfo(TZ)) + timedelta(days=n)).strftime("%Y-%m-%d")
br = lambda d: f"{d[8:]}/{d[5:7]}/{d[:4]}"


def screen(b, w, h, theme_name):
    phone_num = w < 700
    tag = f"{w} px"
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, timezone_id=TZ)
    ctx.set_default_timeout(8000)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("resolvia-panel")
    ws = lambda m: pg.evaluate(WS, m)
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvche-{name}-{w}.png")
    items = lambda item_list=HOME: (ws({"type": "todo/item/list", "entity_id": item_list}).get("result") or {}).get("items", [])
    finds = lambda name, item_list=HOME: next((i for i in items(item_list) if i["summary"] == name and i["status"] == "needs_action"), None)
    opens = lambda: (a.evaluate("(el) => el._openAdd('todo.casa')"), pg.wait_for_timeout(450))
    sheet = a.locator(".sheet")
    pg.goto(URL)
    a.locator(".page-title").first.wait_for()
    pg.wait_for_timeout(700)
    name = f"Comprar pilhas {w}"
    field = a.locator(".arrive-field")
    place = lambda n: field.locator("button.pick", has_text=n)
    opens()
    sheet.locator("textarea[data-obrigatorio]").fill(name)
    if sheet.locator(".detail-line").get_attribute("aria-expanded") != "true":
        sheet.locator(".detail-line").click(); pg.wait_for_timeout(250)
    field.scroll_into_view_if_needed()
    check(field.locator(".flabel").inner_text().strip() == "Quando chegar em" and [t.strip() for t in field.locator("button.pick").all_inner_texts()] == ["Casa", "Mercado", "Trabalho"], f"{tag}: um botão para cada lugar do mapa, a Casa na frente ({field.locator('button.pick').all_inner_texts()})")
    check(field.locator(".field-hint").count() == 0, f"{tag}: sem lugar, nenhuma dica")
    place("Mercado").click(); pg.wait_for_timeout(400)
    check(place("Mercado").get_attribute("aria-pressed") == "true" and field.locator(".field-hint").all_inner_texts() == ["O aviso vai para o celular de quem chegar.", "Carla não recebe: falta a localização do celular no Home Assistant."], f"{tag}: marcado, diz quem recebe e de quem falta a localização ({field.locator('.field-hint').all_inner_texts()})")
    r = field.evaluate("""(f) => { const q = f.getBoundingClientRect(), b = [...f.querySelectorAll('button.pick')].map((x) => x.getBoundingClientRect()), l = f.querySelector('.flabel').getBoundingClientRect(), d = [...f.querySelectorAll('.field-hint')].map((x) => x.getBoundingClientRect());
      const s = [...f.querySelectorAll('button.pick')].map((x) => getComputedStyle(x));
      return {alto: [...new Set(b.map((x) => Math.round(x.height)))], letra: [...new Set(s.map((x) => x.fontSize))], cima: Math.round(b[0].top - l.bottom), dica: d[0].top - Math.max(...b.map((x) => x.bottom)) >= 6, entre: Math.round(d[1].top - d[0].bottom), sai: b.concat(d).some((x) => x.right > q.right + 1 || x.left < q.left - 1),
        corta: [...f.querySelectorAll('button.pick span')].some((x) => x.scrollWidth > x.clientWidth + 1), ic: [...new Set([...f.querySelectorAll('button.pick .i')].map((x) => Math.round(x.getBoundingClientRect().width)))]}; }""")
    ref = sheet.evaluate("""(s) => { const c = [...s.querySelectorAll('.field')].find((x) => !x.matches('.arrive-field') && x.querySelector(':scope > .chip-row .pick') && x.querySelector(':scope > .flabel') && x.getBoundingClientRect().height && x.querySelector('.pick').getBoundingClientRect().height);
      if (!c) return null; const p = c.querySelector('.pick').getBoundingClientRect(), l = c.querySelector('.flabel').getBoundingClientRect(); return {alto: Math.round(p.height), letra: getComputedStyle(c.querySelector('.pick')).fontSize, cima: Math.round(p.top - l.bottom)}; }""")
    check(r["alto"] == [50] and len(r["letra"]) == 1 and r["dica"] and 6 <= r["entre"] <= 14 and not r["sai"] and not r["corta"] and len(r["ic"]) <= 1, f"{tag}: botões de 50 px na largura do campo, nada cortado, a dica com espaço ({r})")
    check(ref is None or (r["letra"] == [ref["letra"]] and abs(r["cima"] - ref["cima"]) <= 1), f"{tag}: a mesma letra e o mesmo vão dos outros campos ({r}, {ref})")
    photo("novo")
    field.locator(".flabel").click(); pg.wait_for_timeout(250)
    check("· Mercado" in field.locator(".flabel").evaluate("(e) => getComputedStyle(e, '::before').content + ' ' + e.innerText + ' · ' + (e.getAttribute('data-val') || '')") and place("Mercado").is_hidden(), f"{tag}: fechado, o título diz o lugar")
    field.locator(".flabel").click(); pg.wait_for_timeout(200)
    sheet.locator(".detail-line").click(); pg.wait_for_timeout(250)
    check("Ao chegar em Mercado" in sheet.locator(".detail-line").inner_text(), f"{tag}: Mais detalhes fechado diz o lugar ({sheet.locator('.detail-line').inner_text()!r})")
    sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
    check(sheet.count() == 0 and bool(finds(name)), f"{tag}: salvo")

    a.evaluate("(el) => el._go('/lista/todo.casa')"); pg.wait_for_timeout(600)
    row = a.locator(".item", has_text=name).first
    row.scroll_into_view_if_needed()
    check(row.locator(".tag.arrive").inner_text().strip() == "Mercado" and row.locator(".tag.arrive .i").count() == 1, f"{tag}: a tarefa mostra o lugar ({row.locator('.tag.arrive').inner_text()!r})")
    photo("lista")

    def goes(who, where):
        urllib.request.urlopen(urllib.request.Request(f"{FAKE}/dev/state", data=json.dumps({"entity_id": who, "state": where}).encode(), method="POST")); pg.wait_for_timeout(350)
    dele = lambda: [n for n in notices() if n.get("message") == name]
    goes("person.beto", "not_home")
    check(dele() == [], f"{tag}: quem sai de casa não recebe")

    a.evaluate("(el, n) => el._openEdit(el._list('todo.casa'), (el._items.get('todo.casa') || []).find((i) => i.summary === n))", name); pg.wait_for_timeout(500)
    field.scroll_into_view_if_needed()
    check(sheet.locator("h3").inner_text() == "Editar tarefa" and place("Mercado").get_attribute("aria-pressed") == "true", f"{tag}: o Editar tarefa mostra o lugar marcado")
    place("Trabalho").click(); pg.wait_for_timeout(200)
    photo("editar")
    sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
    check(row.locator(".tag.arrive").inner_text().strip() == "Mercado ou Trabalho", f"{tag}: dois lugares ({row.locator('.tag.arrive').inner_text()!r})")
    if w == 390:  # o Beto chega ao mercado: recebe, e conclui no aviso (15 minutos entre duas chegadas: uma vez só no teste)
        goes("person.beto", "Mercado")
        n = dele()
        check(len(n) == 1 and n[0]["title"] == "ResolvIA · 📍 Mercado" and "celular_do_beto" in n[0]["service"] and [x["title"] for x in n[0]["data"]["actions"]] == ["Concluir", "Mais tarde (1 h)"], f"{tag}: quem chega recebe, com os dois botões ({n})")
        plays(n[0]["data"]["actions"][0]["action"]); pg.wait_for_timeout(800)
        check(not finds(name) and any(i["summary"] == name for i in items()), f"{tag}: o Concluir do aviso conclui a tarefa")
    else:  # tirar os dois lugares: a etiqueta sai
        a.evaluate("(el, n) => el._openEdit(el._list('todo.casa'), (el._items.get('todo.casa') || []).find((i) => i.summary === n))", name); pg.wait_for_timeout(500)
        place("Trabalho").click(); place("Mercado").click(); pg.wait_for_timeout(200)
        check(field.locator(".field-hint").count() == 0, f"{tag}: desmarcados, a dica sai")
        sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
        check(row.locator(".tag.arrive").count() == 0, f"{tag}: sem lugar, a etiqueta sai")
    check(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{tag}: nada passa da largura")
    check(not errs, f"{tag}: nenhum erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for t in ((390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")):
            screen(b, *t)
        b.close()
finally:
    for x in (app, fake):
        x.terminate()
print(f"{passed} ok, {len(failed)} com falha")
raise SystemExit(1 if failed else 0)
