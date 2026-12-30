# Quem consertou, com o navegador, no celular (390 e 320 px) e no computador: a chave, a janela ao concluir um serviço externo, o gasto num GerencIA
# de mentira, quem chamar de novo e Mais › Consertos. Gente e valores inventados.
import contextlib
import json, os, shutil, subprocess, threading, time
from pathlib import Path
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
from database_lib import kept as of_bank
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvcon-data", f"{SP}/rvcon-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SHARE}/gerencia"); os.makedirs(f"{SP}/shots", exist_ok=True)
posted_items = []


class Gerencia(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def answers(self, o):
        b = json.dumps(o).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.answers({"contas": [], "categorias": [{"id": "c9", "nome": "Manutenção da casa"}]})
    def do_POST(self):
        posted_items.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        self.answers({"ok": True, "id": f"l{len(posted_items)}"})


ge = ThreadingHTTPServer(("127.0.0.1", 0), Gerencia)
threading.Thread(target=ge.serve_forever, daemon=True).start()
Path(f"{SHARE}/gerencia/integracao.json").write_text(json.dumps({"app": "GerencIA", "url": f"http://127.0.0.1:{ge.server_port}", "chave": "inventada", "recebimentos": "/api/integracao/nova"}))
with open(f"{SP}/rvcon_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvcon_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, FRONTEND_DIR=f"{REPO}/rootfs/app/public"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
HOME = "todo.casa"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
kept = lambda: of_bank(DATA)
def waits(fn, label, times=60):
    for _ in range(times):
        with contextlib.suppress(Exception):
            if fn(): return check(True, label)
        time.sleep(0.25)
    check(False, label)
    return None
day = lambda n: (datetime.now(ZoneInfo(TZ)) + timedelta(days=n)).strftime("%Y-%m-%d")
br = lambda d: f"{d[8:]}/{d[5:7]}" + ("" if d[:4] == day(0)[:4] else f"/{d[:4]}")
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
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvcon-{name}-{w}.png")
    goes = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    pg.goto(URL); pg.wait_for_timeout(1500)
    # a chave, embaixo dos Serviços externos; no Mais, só com ela ligada
    goes("/config/opcoes")
    key = a.locator("#quem-faz input[aria-label='Quem consertou']")
    if n == 0:
        check(not key.is_checked(), "Quem consertou: desligado de início")
        goes("/mais"); check(a.locator(".more-row", has_text="Consertos").count() == 0, "desligado: sem Consertos no Mais")
        goes("/config/opcoes")
        key.evaluate("(x) => x.click()"); pg.wait_for_timeout(600)
        waits(lambda: kept()["prefs"]["app"].get("consertos_on") is True, "ligou: gravado")
    a.locator("#quem-faz").scroll_into_view_if_needed(); photo("opcao")
    # uma tarefa de serviço externo, concluída: a pergunta
    goes(f"/lista/{HOME}")
    task = f"Trocar a torneira {n + 1}"
    a.evaluate("(e) => e._openAdd('todo.casa')"); pg.wait_for_timeout(400)
    dialog.locator("textarea").first.fill(task)
    field = dialog.locator(".field:has(.flabel:text-is('Quem faz'))")
    field.locator(".pick", has_text="Serviço externo").click(); pg.wait_for_timeout(200)
    if n: # quem já veio aparece embaixo do Quem?, e um toque o põe ali
        check(field.locator(".already-came .pick").count() >= 1, f"{tag}: na tarefa, os nomes de quem já veio")
        field.locator(".already-came .pick", has_text="Beto Encanador").click(); pg.wait_for_timeout(200)
        hint = field.locator(".repair-tip")
        check("Beto Encanador" in hint.inner_text() and "Na garantia até" in hint.inner_text(), f"{tag}: o conserto de antes, com a garantia ({hint.inner_text()!r})")
        check(hint.locator("a.zap").get_attribute("href") == "https://wa.me/5551999991234", f"{tag}: o WhatsApp de quem consertou")
        field.scroll_into_view_if_needed(); photo("na-tarefa")
        check(a.evaluate(PASSES) == [], f"{tag}: a janela do item não passa da largura ({a.evaluate(PASSES)})")
    else:
        field.locator("input").fill("Beto Encanador")
    dialog.locator(".btn.primary").last.click(); pg.wait_for_timeout(1200)
    row = a.locator(".page .item", has_text=task).first
    row.locator(".check, .it-check, button[role=checkbox], [role=checkbox]").first.click()
    a.locator(".sheet h3", has_text="Quem consertou").wait_for()
    fields = dialog.locator("input[type=text]")
    check(fields.nth(0).input_value() == "Beto Encanador" and dialog.locator("textarea").input_value() == task, f"{tag}: concluiu, e a janela já vem com quem fez e o quê")
    check(dialog.locator(".pick.on").all_inner_texts() == ["Hoje", "90 dias"], f"{tag}: hoje e os 90 dias da lei ({dialog.locator('.pick.on').all_inner_texts()})")
    if n: check(fields.nth(1).input_value() == "(51) 99999-1234", f"{tag}: o telefone da outra vez")
    else: fields.nth(1).fill("(51) 99999-1234")
    check(dialog.locator("input[aria-label='Lançar no GerencIA']").count() == 0, f"{tag}: sem o valor, nada a lançar")
    fields.nth(2).fill("250,5"); pg.wait_for_timeout(200)
    check(dialog.locator("input[aria-label='Lançar no GerencIA']").is_checked(), f"{tag}: com o valor, a chave do GerencIA")
    photo("janela")
    check(a.evaluate(PASSES) == [], f"{tag}: a janela não passa da largura ({a.evaluate(PASSES)})")
    heights = {round(x) for x in dialog.locator(".pick").evaluate_all("(l) => l.map((x) => x.getBoundingClientRect().height)")}
    check(max(heights) - min(heights) <= 1, f"{tag}: os botões do mesmo tamanho ({heights})")
    dialog.locator(".pick", has_text="6 meses").click(); pg.wait_for_timeout(200)
    dialog.locator(".pick", has_text="Outra data").last.click(); pg.wait_for_timeout(300)
    photo("calendario")
    check(dialog.locator(".cal, .month, [class*=cal]").count() > 0, f"{tag}: Outra data abre o mês")
    dialog.locator(".pick", has_text="6 meses").click(); pg.wait_for_timeout(200)
    before = len(posted_items)
    dialog.locator(".btn.primary").click()
    waits(lambda: len(posted_items) == before + 1, f"{tag}: o gasto chegou ao GerencIA")
    g = posted_items[-1]
    check((g["valor"], g["pago"], g["categoria"], g["vencimento"], g["descricao"]) == (250.5, True, "c9", day(0), f"{task} · Beto Encanador"), f"{tag}: pago, hoje, na categoria de manutenção ({g})")
    check("99999" not in json.dumps(g), f"{tag}: sem o telefone")
    waits(lambda: kept()["consertos"][0]["gasto"] == f"l{len(posted_items)}", f"{tag}: guardado com o lançamento dele")
    pg.wait_for_timeout(400)
    # Mais › Consertos
    goes("/mais")
    a.locator(".more-row", has_text="Consertos").click(); pg.wait_for_timeout(500)
    item = a.locator(".repairs .data-item").first
    check(task in item.inner_text() and "R$ 250,50" in item.inner_text().replace("\xa0", " ") and "Na garantia até" in item.inner_text(), f"{tag}: Consertos: o serviço, o valor e a garantia ({item.inner_text()!r})")
    photo("lista")
    check(a.evaluate(PASSES) == [], f"{tag}: a tela Consertos não passa da largura ({a.evaluate(PASSES)})")
    item.locator(".repair").click(); pg.wait_for_timeout(400)
    check(dialog.locator("h3").inner_text().strip() == "Editar conserto" and dialog.locator("input[aria-label='Lançar no GerencIA']").count() == 0, f"{tag}: Editar: o gasto não vai de novo")
    photo("editar")
    dialog.locator(".btn[aria-label='Apagar']").click(); pg.wait_for_timeout(700)
    check(len(kept()["consertos"]) == n, f"{tag}: apagado")
    a.locator(".toast button", has_text="Desfazer").click()
    waits(lambda: len(kept()["consertos"]) == n + 1 and kept()["consertos"][0]["gasto"], f"{tag}: Desfazer: voltou, com o lançamento")
    a.locator(".new-end .btn").click(); pg.wait_for_timeout(400)
    check(dialog.locator("h3").inner_text().strip() == "Novo conserto", f"{tag}: Novo conserto, no fim da lista")
    dialog.locator(".icon-btn[aria-label='Fechar']").click(); pg.wait_for_timeout(300)
    check(not errs, f"{tag}: sem erros na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, theme_name) in enumerate([(390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")]): screen(b, w, h, theme_name, n)
        b.close()
    integ = json.loads(Path(f"{SHARE}/resolvia/integracao.json").read_text(encoding="utf-8"))
    check(integ.get("consertos") == [], f"para os outros apps, só os consertos de um item do InventarIA ({integ.get('consertos')})")
finally:
    app.terminate(); fake.terminate(); ge.shutdown()
print(f"{passed} ok, {len(failed)} falhas", flush=True)
for f in failed: print("  FALHOU:", f)
raise SystemExit(1 if failed else 0)
