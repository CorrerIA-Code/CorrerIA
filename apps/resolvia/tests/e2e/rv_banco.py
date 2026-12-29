# 2.201.0 (the banco SQLite): Mais › Configurações › Dados › Exportar with the line «Banco de dados (SQLite)» and its Baixar banco (only for who administers), the file that comes, and the card of when the data did not go into the banco.
import os as _os
from pathlib import Path
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
import json, os, shutil, sqlite3, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
from banco_lib import guardado
SP = _os.environ["E2E_TMP"]
REPO = RESOLVIA
HA_PORT = _os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = _os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvbc-data", f"{SP}/rvbc-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvbc_fake.log", "a") as saida:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(0.6)
def abre_app():
    global app
    with open(f"{SP}/rvbc_app.log", "a") as saida:
        app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{HA_PORT}/api", HA_TOKEN="test", BRASILAPI_URL="http://127.0.0.1:9", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT), stdout=saida, stderr=subprocess.STDOUT)
    for _ in range(100):  # numa máquina ocupada, o app leva mais de um segundo para abrir
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}/", timeout=2).close(); break
        except OSError: time.sleep(0.2)
    time.sleep(0.6)
# a house of before the banco
Path(f"{DATA}/resolvia.json").write_text(json.dumps({"version": 1, "prefs": {"lists": {}, "app": {"points_on": True}}, "rules": {}, "points": {"todo.casa": {"passar pano na casa": 7}}}))
abre_app()
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    print(("PASS " if c else "FAIL ") + label.replace("\n", " "), flush=True)
    if c: passed += 1
    else: failed.append(label)
# the buttons of Exportar: the same size, in the same place of the line, and nothing out of the card
BOTOES = """(el) => { const u = el.renderRoot.querySelector('#dados .opts'), p = u.closest('.panel').getBoundingClientRect();
  const r = [...u.querySelectorAll('.btn')].map((b) => b.getBoundingClientRect());
  return { n: r.length, iguais: new Set(r.map((x) => [x.left, x.width, x.height].map(Math.round).join())).size === 1,
    cabe: [...u.querySelectorAll('li, .ot, .ot b, .ot span, .btn')].every((x) => x.scrollWidth <= x.clientWidth + 1 || getComputedStyle(x).display === 'inline') && r.every((x) => x.right <= p.right && x.left >= p.left) }; }"""
AVISO = """(el) => { const d = el.renderRoot.querySelector('#dados'), c = d.querySelector('.dados-aviso');
  return d.firstElementChild === c && c.scrollWidth <= c.clientWidth + 1 && c.getBoundingClientRect().right <= innerWidth; }"""
FRASE = "Os dados não mudaram de lugar Não consegui passar os dados para o banco. Nada se perdeu: o ResolvIA continua com os arquivos de antes. Confira o espaço livre e reinicie o ResolvIA."

def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        def telas(faz):
            for w, h, tema in ((390, 844, "dark"), (320, 640, "light"), (1280, 860, "light")):
                fone = w < 700
                ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=tema, has_touch=fone, device_scale_factor=2 if fone else 1, timezone_id=TZ)
                ctx.set_default_timeout(9000)
                pg = ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(URL); a = pg.locator("resolvia-panel"); a.locator(".page-title").wait_for(); pg.wait_for_timeout(500)
                a.evaluate("(el) => el._go('/config/dados')"); a.locator("#dados .opts li").first.wait_for(); pg.wait_for_timeout(400)
                faz(pg, a, w)
                check(not errs, f"{w} px: no page errors {errs[:3]}")
                ctx.close()
        def certo(pg, a, w):
            linhas = a.locator("#dados .opts li"); ultima = linhas.last
            check(ultima.locator("b").inner_text().strip() == "Banco de dados (SQLite)" and ultima.locator("a.btn").inner_text().strip() == "Baixar banco", f"{w} px: Baixar banco is the last line of Exportar")
            check(ultima.locator(".ot span").inner_text().strip() == "Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.", f"{w} px: and says what it is for")
            r = a.evaluate(BOTOES)
            check(r == {"n": 4, "iguais": True, "cabe": True}, f"{w} px: the 4 buttons alike and lined up {r}")
            check(a.locator(".dados-aviso").count() == 0, f"{w} px: no warning")
            ultima.scroll_into_view_if_needed(); pg.screenshot(path=f"{SP}/shots/rvbc-exportar-{w}.png")
            if w == 1280:
                with pg.expect_download(timeout=30000) as dl: ultima.locator("a.btn").click()
                arq = f"{SP}/rvbc-baixado.db"; dl.value.save_as(arq)
                check(dl.value.suggested_filename.startswith("resolvia-") and dl.value.suggested_filename.endswith(".db"), f"the file ({dl.value.suggested_filename})")
                con = sqlite3.connect(arq)
                v = con.execute("SELECT lista, tarefa, pontos FROM v_tarefas").fetchall(); con.close()
                check(v == [("todo.casa", "passar pano na casa", 7)], f"it opens in another program, with the views ({v})")
        check(guardado(DATA)["points"] == {"todo.casa": {"passar pano na casa": 7}} and os.listdir(f"{DATA}/antes-do-sqlite") == ["resolvia.json"], "the file of before went into the banco and stays in antes-do-sqlite")
        telas(certo)

        # ---- the data did not go into the banco: the app keeps the files of before
        app.terminate(); app.wait()
        for f in os.listdir(DATA):
            if f.endswith(".db"): os.remove(f"{DATA}/{f}")
        shutil.move(f"{DATA}/antes-do-sqlite/resolvia.json", f"{DATA}/resolvia.json"); shutil.rmtree(f"{DATA}/antes-do-sqlite")
        os.makedirs(f"{DATA}/resolvia.db.montando/x")
        abre_app()
        def ruim(pg, a, w):
            aviso = a.locator("#dados .dados-aviso"); aviso.wait_for()
            t = " ".join(aviso.inner_text().split())
            check(t == FRASE, f"{w} px: the card says what happened and what to do ({t})")
            check(a.evaluate(AVISO), f"{w} px: the card is the first one, inside the screen")
            check(a.locator("#dados .opts a.btn").count() == 4 and a.locator(".offline").count() == 0, f"{w} px: Exportar goes on, without the red band")
            aviso.scroll_into_view_if_needed(); pg.wait_for_timeout(150); pg.screenshot(path=f"{SP}/shots/rvbc-aviso-{w}.png")
            a.evaluate("(el) => el._go('/')"); pg.wait_for_timeout(400)
            check(a.locator(".dados-aviso").count() == 0, f"{w} px: only in the tab Dados")
        telas(ruim)
        check(os.path.exists(f"{DATA}/resolvia.json") and not os.path.exists(f"{DATA}/resolvia.db"), "and the house stays in its file")
        b.close()
try:
    main()
finally:
    app.terminate(); fake.terminate()
print(f"\n{passed} passed, {len(failed)} failed")
for f in failed: print("  -", f)
sys.exit(1 if failed else 0)
