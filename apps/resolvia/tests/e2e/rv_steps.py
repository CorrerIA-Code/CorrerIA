# Os passos dentro da tarefa, com o navegador, no celular (390 e 320 px) e no computador: o campo na Nova tarefa e no Editar tarefa, a etiqueta da lista
# e a janela Passos.
import json, os, shutil, subprocess, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvpas-data", f"{SP}/rvpas-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(SHARE); os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvpas_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_PERSON_NO_PHONE="1", TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvpas_app.log", "w") as exit_:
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
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvpas-{name}-{w}.png")
    items = lambda item_list=HOME: (ws({"type": "todo/item/list", "entity_id": item_list}).get("result") or {}).get("items", [])
    finds = lambda name, item_list=HOME: next((i for i in items(item_list) if i["summary"] == name and i["status"] == "needs_action"), None)
    opens = lambda: (a.evaluate("(el) => el._openAdd('todo.casa')"), pg.wait_for_timeout(450))
    sheet = a.locator(".sheet")
    pg.goto(URL)
    a.locator(".page-title").first.wait_for()
    pg.wait_for_timeout(700)
    name = f"Pintar o quarto {w}"
    rows = a.locator(".instructions-field .imp-row")
    focus = lambda: a.evaluate("(el) => !!(el.shadowRoot.activeElement && el.shadowRoot.activeElement.matches('.instructions-field textarea'))")
    opens()
    sheet.locator("textarea[data-obrigatorio]").fill(name)
    if sheet.locator(".detail-line").get_attribute("aria-expanded") != "true":
        sheet.locator(".detail-line").click(); pg.wait_for_timeout(250)
    field = sheet.locator(".instructions-field")
    field.scroll_into_view_if_needed()
    check(field.locator(".flabel").inner_text().strip() == "Passos" and rows.count() == 0, f"{tag}: sem passos, só o título e o botão")
    field.locator(".add-row").click(); pg.wait_for_timeout(250)
    check(rows.count() == 1 and focus() == (not phone_num), f"{tag}: Adicionar passo põe uma linha; o teclado do celular não abre sozinho ({rows.count()}, {focus()}, {a.evaluate('(el) => (el.shadowRoot.activeElement || {}).className')!r})")
    field.locator(".imp-text").first.evaluate("""(t) => { const d = new DataTransfer(); d.setData('text/plain', '- Comprar a tinta\\n- Lixar a parede toda, com a lixa fina, até o rodapé e em volta das duas janelas\\n- Pintar');
      t.dispatchEvent(new ClipboardEvent('paste', {clipboardData: d, bubbles: true, cancelable: true, composed: true})); }""")
    pg.wait_for_timeout(300)
    check([t.input_value() for t in field.locator(".imp-text").all()][0] == "Comprar a tinta" and rows.count() == 3, f"{tag}: a lista colada vira uma linha para cada passo")
    field.locator(".imp-text").last.click(); pg.keyboard.press("End"); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    pg.keyboard.type("Guardar o que sobrou"); pg.wait_for_timeout(250)
    check(rows.count() == 4 and field.locator(".imp-text").last.input_value() == "Guardar o que sobrou", f"{tag}: o Enter passa para a linha de baixo ({[t.input_value() for t in field.locator('.imp-text').all()]}, {a.evaluate('(el) => (el.shadowRoot.activeElement || {}).ariaLabel')!r})")
    r = field.evaluate("""(f) => { const q = f.getBoundingClientRect(), l = f.querySelector('.imp-list').getBoundingClientRect(), t = [...f.querySelectorAll('.imp-text')], b = f.querySelector('.add-row').getBoundingClientRect();
      return {largura: Math.round(q.width - l.width), cortado: t.filter((x) => x.scrollHeight > x.clientHeight + 1 || x.scrollWidth > x.clientWidth).length, alvo: Math.round(b.height), sai: Math.round(Math.max(0, l.right - q.right))}; }""")
    check(r == {"largura": 0, "cortado": 0, "alvo": 50, "sai": 0}, f"{tag}: o quadro na largura do campo, nenhum passo cortado, o botão com 50 px ({r})")
    photo("novo")
    field.locator(".flabel").click(); pg.wait_for_timeout(250)
    check("· 4" in field.locator(".flabel").inner_text() and field.locator(".imp-row").first.is_hidden(), f"{tag}: fechado, o título diz quantos ({field.locator('.flabel').inner_text()!r})")
    photo("novo-fechado")
    field.locator(".flabel").click(); pg.wait_for_timeout(200)
    sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
    check(sheet.count() == 0 and bool(finds(name)), f"{tag}: salvo")

    a.evaluate("(el) => el._go('/lista/todo.casa')"); pg.wait_for_timeout(600)
    row = a.locator(".item", has_text=name).first
    row.scroll_into_view_if_needed()
    check(row.locator(".tag.instructions").inner_text().strip() == "0 de 4", f"{tag}: a tarefa diz quantos passos ({row.locator('.tag.instructions').inner_text()!r})")
    row.locator(".it-text").click(); pg.wait_for_timeout(500)
    check(sheet.locator("h3").inner_text() == "Passos" and sheet.locator(".confirm-text").inner_text() == name and sheet.locator(".step-l").count() == 4, f"{tag}: o toque na tarefa abre os passos")
    sheet.locator(".step-l").nth(0).click(); sheet.locator(".step-l").nth(1).click(); pg.wait_for_timeout(400)
    check(sheet.locator(".instructions-n").inner_text() == "2 de 4" and sheet.locator(".step-l[aria-checked=true]").count() == 2, f"{tag}: cada toque risca um")
    r = sheet.evaluate("""(s) => { const q = s.getBoundingClientRect(), p = [...s.querySelectorAll('.step-l')].map((x) => x.getBoundingClientRect()), b = [...s.querySelectorAll('.sheet-actions .btn')].map((x) => x.getBoundingClientRect());
      const l = s.querySelector('.instructions-list').getBoundingClientRect();
      return {baixo: Math.min(...p.map((x) => x.height)) >= 50, sai: p.some((x) => x.right > q.right), botoes: b.map((x) => Math.round(x.height)), junto: Math.round(b[0].top - b[1].top), vao: b[0].top - l.bottom >= 14, corta: [...s.querySelectorAll('.btn')].some((x) => x.scrollWidth > x.clientWidth)}; }""")
    check(r == {"baixo": True, "sai": False, "botoes": [50, 50], "junto": 0, "vao": True, "corta": False}, f"{tag}: linhas de 50 px ou mais, os dois botões lado a lado ({r})")
    photo("passos")
    sheet.locator(".btn", has_text="Editar tarefa").click(); pg.wait_for_timeout(500)
    check(sheet.locator("h3").inner_text() == "Editar tarefa" and rows.count() == 4 and field.locator(".check.on").count() == 2, f"{tag}: o Editar tarefa mostra os mesmos passos, com as marcas")
    pies = field.evaluate("""(c) => [...c.querySelectorAll('.imp-row')].map((l) => { const m = (e) => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; };
      const v = [...l.children].map(m); return Math.max(...v) - Math.min(...v); }).filter((d) => d > 1)""")
    check(pies == [], f"{tag}: o círculo, o texto e o X na mesma altura ({pies})")
    wide = field.evaluate("(c) => { const b = c.querySelector('.add-row').getBoundingClientRect(), l = c.querySelector('.imp-row').getBoundingClientRect(); return [Math.round(b.left - l.left), Math.round(b.right - l.right)]; }")
    check(wide == [0, 0], f"{tag}: o Adicionar passo na largura das linhas ({wide})")
    field.scroll_into_view_if_needed()
    photo("editar")
    rows.nth(0).locator(".icon-btn").click(); pg.wait_for_timeout(200)
    sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
    check(row.locator(".tag.instructions").inner_text().strip() == "1 de 3", f"{tag}: tirado um, a tarefa diz 1 de 3 ({row.locator('.tag.instructions').inner_text()!r})")
    photo("lista")
    row.locator(".it-text").click(); pg.wait_for_timeout(450)
    pg.go_back(); pg.wait_for_timeout(450)
    check(sheet.count() == 0 and a.locator(".item", has_text=name).count() >= 1, f"{tag}: o Voltar fecha a janela e fica na lista")
    row.locator(".it-text").click(); pg.wait_for_timeout(450)
    sheet.locator(".btn.primary", has_text="Concluir").click(); pg.wait_for_timeout(900)
    check(not finds(name) and any(i["summary"] == name for i in items()), f"{tag}: o Concluir da janela conclui a tarefa")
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
