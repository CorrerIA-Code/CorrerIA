# «Como se faz», com o navegador, no celular (390 e 320 px) e no computador: a chave em Integrações, a folha escolhida na tarefa, o botão na linha e
# na janela Passos, e o caminho que abre o MemorIA. O MemorIA é de mentira; folhas e tarefas inventadas.
import contextlib
import http.server, json, os, shutil, subprocess, threading, time
from playwright.sync_api import sync_playwright
from database_lib import guardado as do_banco
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvcomo-data", f"{SP}/rvcomo-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
FOLHAS = [{"id": f"folha{k}", "titulo": t, "bloco": b} for k, (t, b) in enumerate((
    ("Limpar o filtro do ar", "Casa"), ("Regar a horta sem encharcar", "Jardim"), ("Ligar a máquina de lavar", "Casa"), ("Dar banho na Mimi", "Bichos"), ("Passar pano no piso de madeira sem deixar mancha", "Casa"),
    ("Podar a roseira", "Jardim"), ("Trocar o saco do aspirador", "Casa"), ("Bolo de cenoura", "Receitas")))]
RESPONDE = {"sim": True}


class MemorIA(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        corpo = json.dumps({"versao": "1.140.0", "folhas": FOLHAS}).encode()
        self.send_response(200 if RESPONDE["sim"] and self.headers.get("Authorization") == "Bearer inventada" else 503)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(corpo))); self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a): pass


mem = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MemorIA)
threading.Thread(target=mem.serve_forever, daemon=True).start()
with open(f"{SP}/rvcomo_fake.log", "w") as saida:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvcomo_app.log", "w") as saida:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", SUPERVISOR_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, HOST="127.0.0.1"), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
def guardado():
    return do_banco(DATA)
def espera(fn, label, vezes=60):
    for _ in range(vezes):
        with contextlib.suppress(Exception):
            if fn(): return check(True, label)
        time.sleep(0.25)
    check(False, label)
    return None
folhas = lambda: sum([list(m.values()) for m in guardado().get("folhas", {}).values()], [])
PASSA = """(el) => { const r = el.shadowRoot; const w = document.documentElement.clientWidth; const fora = [...r.querySelectorAll('.sheet *, .page *')].filter((x) => { const b = x.getBoundingClientRect(); return b.width && (b.right > w + 1 || b.left < -1) && !x.closest('.time-box, [hidden]') && getComputedStyle(x).position !== 'absolute'; }); return fora.slice(0, 3).map((x) => x.className || x.tagName); }"""


def tela(b, w, h, tema, n):
    fone = w < 700
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=tema, has_touch=fone, is_mobile=fone, device_scale_factor=2 if fone else 1, timezone_id=TZ)
    ctx.set_default_timeout(8000)
    ctx.add_init_script("try{localStorage.setItem('resolvia-mais-detalhes','true')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("resolvia-panel")
    janela = a.locator(".sheet")
    tag = f"{w} px"
    foto = lambda nome: pg.screenshot(path=f"{SP}/shots/rvcomo-{nome}-{w}.png")
    vai = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passa = lambda onde: check(a.evaluate(PASSA) == [], f"{tag}: {onde} não passa da largura ({a.evaluate(PASSA)})")
    if n == 0:
        pg.goto(URL); pg.wait_for_timeout(1500)
        vai("/config")
        sw = a.locator("#memoria-app input[aria-label='Como se faz']")
        check(sw.is_disabled() and "1.140.0 ou mais novo" in a.locator("#memoria-app").inner_text(), "sem o MemorIA, a chave presa diz o que falta")
        os.makedirs(f"{SHARE}/memoria", exist_ok=True)
        with open(f"{SHARE}/memoria/integracao.json", "w", encoding="utf-8") as f:
            json.dump({"url": f"http://127.0.0.1:{mem.server_address[1]}", "chave": "inventada", "versao": "1.140.0", "painel": "/app/a1b2c3d4_memoria", "folhas": "/api/integracao/folhas", "abre_folha": "/folha/"}, f)
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        vai("/config")
        sw = a.locator("#memoria-app input[aria-label='Como se faz']")
        check(not sw.is_checked() and not sw.is_disabled(), "com ele, desligada de início")
        sw.evaluate("(x) => x.click()")
        espera(lambda: guardado()["prefs"]["app"].get("folhas_on") is True, "ligou e gravou")
    else: vai("/config")
    a.locator("#memoria-app").scroll_into_view_if_needed(); pg.wait_for_timeout(300); foto("integracoes"); passa("as Integrações")
    # escolher a folha no Editar item
    vai("/lista/todo.casa")
    a.locator(".item [data-abre]").first.click(); janela.wait_for(); pg.wait_for_timeout(500)
    campo = janela.locator(".folha-campo")
    if "shut" in (campo.get_attribute("class") or ""): campo.locator(".flabel").click()
    campo.locator(".eq-row").first.wait_for()
    check(campo.locator(".eq-row").count() == 6 and "Ver mais (2)" in campo.inner_text(), f"{tag}: seis folhas e o Ver mais")
    campo.scroll_into_view_if_needed(); pg.wait_for_timeout(200); foto("escolher"); passa("a escolha da folha")
    campo.get_by_role("searchbox").fill("piso madeira"); pg.wait_for_timeout(200)
    check(campo.locator(".eq-row").count() == 1, f"{tag}: a busca acha pelas palavras")
    campo.locator(".eq-row").click(); pg.wait_for_timeout(200)
    check("Passar pano no piso" in campo.locator(".eq-sel").inner_text(), f"{tag}: escolhida, com o X")
    campo.scroll_into_view_if_needed(); foto("escolhida"); passa("a folha escolhida")
    janela.get_by_role("button", name="Salvar").click()
    espera(lambda: [x["id"] for x in folhas()] == ["folha4"], f"{tag}: gravou a folha da tarefa")
    # a linha
    b_ = a.locator(".item button.como")
    espera(lambda: b_.count() == 1, f"{tag}: o Como se faz na linha")
    linha = a.locator(".item", has=pg.locator("button.como"))
    cx = b_.bounding_box(); lx = linha.bounding_box()
    check(cx["x"] >= lx["x"] and cx["x"] + cx["width"] <= lx["x"] + lx["width"] and cx["height"] >= 24, f"{tag}: o botão cabe na linha ({cx})")
    b_.scroll_into_view_if_needed(); pg.wait_for_timeout(200); foto("lista"); passa("a lista")
    a.evaluate("(e) => { e.foi = []; e._abreNoHA = (p) => e.foi.push(p); }")
    b_.click(); pg.wait_for_timeout(200)
    check(a.evaluate("(e) => e.foi") == ["/app/a1b2c3d4_memoria/folha/folha4"] and not janela.is_visible(), f"{tag}: o toque abre a folha no MemorIA, e não a tarefa")
    # com passos, na janela deles
    nome = linha.locator(".it-text").inner_text().split("\n")[0].strip()
    a.evaluate("async (e, nome) => { await e.hass.callWS({ type: 'resolvia/passos/set', entity_id: 'todo.casa', summary: nome, passos: [{ t: 'Varrer antes', f: false }, { t: 'Torcer bem o pano', f: false }] }); await e._loadPassos(); }", nome)
    pg.wait_for_timeout(300)
    linha.locator("[data-abre]").click(); janela.wait_for(); pg.wait_for_timeout(300)
    check(janela.locator(".como-btn").inner_text().strip() == "Como se faz", f"{tag}: o botão na janela Passos")
    foto("passos"); passa("a janela Passos")
    janela.locator("[aria-label='Fechar']").click(); pg.wait_for_timeout(300)
    a.evaluate("async (e, nome) => { await e.hass.callWS({ type: 'resolvia/passos/set', entity_id: 'todo.casa', summary: nome, passos: [] }); await e._loadPassos(); }", nome)
    # tira
    pg.wait_for_timeout(200)
    linha.locator("[data-abre]").click(); janela.wait_for(); pg.wait_for_timeout(400)
    if "shut" in (campo.get_attribute("class") or ""): campo.locator(".flabel").click()
    campo.locator(".eq-sel .icon-btn").click(); pg.wait_for_timeout(200)
    janela.get_by_role("button", name="Salvar").click()
    espera(lambda: folhas() == [] and a.locator(".item button.como").count() == 0, f"{tag}: tirou a folha, e o botão saiu")
    if n == 2:  # o MemorIA parou
        RESPONDE["sim"] = False
        pg.goto(URL); pg.wait_for_timeout(21000)
        vai("/lista/todo.casa")
        a.locator(".item [data-abre]").first.click(); janela.wait_for(); pg.wait_for_timeout(1000)
        if "shut" in (campo.get_attribute("class") or ""): campo.locator(".flabel").click()
        check("O MemorIA não respondeu" in campo.inner_text(), "sem resposta, diz o que houve")
        RESPONDE["sim"] = True
        campo.get_by_role("button", name="Tentar de novo").click()
        espera(lambda: campo.locator(".eq-row").count() == 6, "o Tentar de novo traz as folhas")
    check(not errs, f"{tag}: sem erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, tema) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))): tela(b, w, h, tema, n)
        b.close()
finally:
    for x in (app, fake): x.terminate()
    mem.shutdown()
print(f"{passed} passed, {len(failed)} failed")
raise SystemExit(1 if failed else 0)
