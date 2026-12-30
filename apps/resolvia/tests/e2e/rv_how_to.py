# «Como se faz», com o navegador, no celular (390 e 320 px) e no computador: a chave em Integrações, a folha escolhida na tarefa, o botão na linha e
# na janela Passos, e o caminho que abre o MemorIA. O MemorIA é de mentira; folhas e tarefas inventadas.
import contextlib
import http.server, json, os, shutil, subprocess, threading, time
from playwright.sync_api import sync_playwright
from database_lib import kept as of_bank
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvcomo-data", f"{SP}/rvcomo-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
SHEETS = [{"id": f"folha{k}", "titulo": t, "bloco": b} for k, (t, b) in enumerate((
    ("Limpar o filtro do ar", "Casa"), ("Regar a horta sem encharcar", "Jardim"), ("Ligar a máquina de lavar", "Casa"), ("Dar banho na Mimi", "Bichos"), ("Passar pano no piso de madeira sem deixar mancha", "Casa"),
    ("Podar a roseira", "Jardim"), ("Trocar o saco do aspirador", "Casa"), ("Bolo de cenoura", "Receitas")))]
ANSWERS = {"sim": True}


class MemorIA(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"versao": "1.140.0", "folhas": SHEETS}).encode()
        self.send_response(200 if ANSWERS["sim"] and self.headers.get("Authorization") == "Bearer inventada" else 503)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a): pass


mem = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MemorIA)
threading.Thread(target=mem.serve_forever, daemon=True).start()
with open(f"{SP}/rvcomo_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvcomo_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", SUPERVISOR_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, HOST="127.0.0.1"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
def kept():
    return of_bank(DATA)
def waits(fn, label, times=60):
    for _ in range(times):
        with contextlib.suppress(Exception):
            if fn(): return check(True, label)
        time.sleep(0.25)
    check(False, label)
    return None
sheets = lambda: sum([list(m.values()) for m in kept().get("folhas", {}).values()], [])
PASSES = """(el) => { const r = el.shadowRoot; const w = document.documentElement.clientWidth; const fora = [...r.querySelectorAll('.sheet *, .page *')].filter((x) => { const b = x.getBoundingClientRect(); return b.width && (b.right > w + 1 || b.left < -1) && !x.closest('.time-box, [hidden]') && getComputedStyle(x).position !== 'absolute'; }); return fora.slice(0, 3).map((x) => x.className || x.tagName); }"""


def screen(b, w, h, theme_name, n):
    phone_num = w < 700
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, timezone_id=TZ)
    ctx.set_default_timeout(8000)
    ctx.add_init_script("try{localStorage.setItem('resolvia-mais-detalhes','true')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("resolvia-panel")
    dialog = a.locator(".sheet")
    tag = f"{w} px"
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvcomo-{name}-{w}.png")
    goes = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passes = lambda where: check(a.evaluate(PASSES) == [], f"{tag}: {where} não passa da largura ({a.evaluate(PASSES)})")
    if n == 0:
        pg.goto(URL); pg.wait_for_timeout(1500)
        goes("/config")
        sw = a.locator("#memoria-app input[aria-label='Como se faz']")
        check(sw.is_disabled() and "1.140.0 ou mais novo" in a.locator("#memoria-app").inner_text(), "sem o MemorIA, a chave presa diz o que falta")
        os.makedirs(f"{SHARE}/memoria", exist_ok=True)
        with open(f"{SHARE}/memoria/integracao.json", "w", encoding="utf-8") as f:
            json.dump({"url": f"http://127.0.0.1:{mem.server_address[1]}", "chave": "inventada", "versao": "1.140.0", "painel": "/app/a1b2c3d4_memoria", "folhas": "/api/integracao/folhas", "abre_folha": "/folha/"}, f)
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        goes("/config")
        sw = a.locator("#memoria-app input[aria-label='Como se faz']")
        check(not sw.is_checked() and not sw.is_disabled(), "com ele, desligada de início")
        sw.evaluate("(x) => x.click()")
        waits(lambda: kept()["prefs"]["app"].get("folhas_on") is True, "ligou e gravou")
    else: goes("/config")
    a.locator("#memoria-app").scroll_into_view_if_needed(); pg.wait_for_timeout(300); photo("integracoes"); passes("as Integrações")
    # escolher a folha no Editar tarefa
    goes("/lista/todo.casa")
    a.locator(".item [data-abre]").first.click(); dialog.wait_for(); pg.wait_for_timeout(500)
    field = dialog.locator(".dialog-field")
    if "shut" in (field.get_attribute("class") or ""): field.locator(".flabel").click()
    field.locator(".eq-row").first.wait_for()
    check(field.locator(".eq-row").count() == 6 and "Ver mais (2)" in field.inner_text(), f"{tag}: seis folhas e o Ver mais")
    field.scroll_into_view_if_needed(); pg.wait_for_timeout(200); photo("escolher"); passes("a escolha da folha")
    field.get_by_role("searchbox").fill("piso madeira"); pg.wait_for_timeout(200)
    check(field.locator(".eq-row").count() == 1, f"{tag}: a busca acha pelas palavras")
    field.locator(".eq-row").click(); pg.wait_for_timeout(200)
    check("Passar pano no piso" in field.locator(".eq-sel").inner_text(), f"{tag}: escolhida, com o X")
    field.scroll_into_view_if_needed(); photo("escolhida"); passes("a folha escolhida")
    dialog.get_by_role("button", name="Salvar").click()
    waits(lambda: [x["id"] for x in sheets()] == ["folha4"], f"{tag}: gravou a folha da tarefa")
    # a linha
    b_ = a.locator(".item button.how-to")
    waits(lambda: b_.count() == 1, f"{tag}: o Como se faz na linha")
    row = a.locator(".item", has=pg.locator("button.how-to"))
    cx = b_.bounding_box(); lx = row.bounding_box()
    check(cx["x"] >= lx["x"] and cx["x"] + cx["width"] <= lx["x"] + lx["width"] and cx["height"] >= 24, f"{tag}: o botão cabe na linha ({cx})")
    b_.scroll_into_view_if_needed(); pg.wait_for_timeout(200); photo("lista"); passes("a lista")
    a.evaluate("(e) => { e.foi = []; e._openHAPath = (p) => e.foi.push(p); }")
    b_.click(); pg.wait_for_timeout(200)
    check(a.evaluate("(e) => e.foi") == ["/app/a1b2c3d4_memoria/folha/folha4"] and not dialog.is_visible(), f"{tag}: o toque abre a folha no MemorIA, e não a tarefa")
    # com passos, na janela deles
    name = row.locator(".it-text").inner_text().split("\n")[0].strip()
    a.evaluate("async (e, nome) => { await e.hass.callWS({ type: 'resolvia/passos/set', entity_id: 'todo.casa', summary: nome, passos: [{ t: 'Varrer antes', f: false }, { t: 'Torcer bem o pano', f: false }] }); await e._loadSteps(); }", name)
    pg.wait_for_timeout(300)
    row.locator("[data-abre]").click(); dialog.wait_for(); pg.wait_for_timeout(300)
    check(dialog.locator(".how-to-btn").inner_text().strip() == "Como se faz", f"{tag}: o botão na janela Passos")
    photo("passos"); passes("a janela Passos")
    dialog.locator("[aria-label='Fechar']").click(); pg.wait_for_timeout(300)
    a.evaluate("async (e, nome) => { await e.hass.callWS({ type: 'resolvia/passos/set', entity_id: 'todo.casa', summary: nome, passos: [] }); await e._loadSteps(); }", name)
    # tira
    pg.wait_for_timeout(200)
    row.locator("[data-abre]").click(); dialog.wait_for(); pg.wait_for_timeout(400)
    if "shut" in (field.get_attribute("class") or ""): field.locator(".flabel").click()
    field.locator(".eq-sel .icon-btn").click(); pg.wait_for_timeout(200)
    dialog.get_by_role("button", name="Salvar").click()
    waits(lambda: sheets() == [] and a.locator(".item button.how-to").count() == 0, f"{tag}: tirou a folha, e o botão saiu")
    if n == 2:  # o MemorIA parou
        ANSWERS["sim"] = False
        pg.goto(URL); pg.wait_for_timeout(21000)
        goes("/lista/todo.casa")
        a.locator(".item [data-abre]").first.click(); dialog.wait_for(); pg.wait_for_timeout(1000)
        if "shut" in (field.get_attribute("class") or ""): field.locator(".flabel").click()
        check("O MemorIA não respondeu" in field.inner_text(), "sem resposta, diz o que houve")
        ANSWERS["sim"] = True
        field.get_by_role("button", name="Tentar de novo").click()
        waits(lambda: field.locator(".eq-row").count() == 6, "o Tentar de novo traz as folhas")
    check(not errs, f"{tag}: sem erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, theme_name) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))): screen(b, w, h, theme_name, n)
        b.close()
finally:
    for x in (app, fake): x.terminate()
    mem.shutdown()
print(f"{passed} passed, {len(failed)} failed")
raise SystemExit(1 if failed else 0)
