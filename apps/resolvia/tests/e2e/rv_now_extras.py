# «Quanto tempo você tem?» e «Ainda vale?», com o navegador, no celular (390 e 320 px) e no computador: as duas chaves, o palpite da IA de mentira, o
# campo na tarefa e a revisão das paradas, uma por uma. Tarefas inventadas.
import contextlib
import json, os, shutil, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from database_lib import kept as of_bank
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvago-data", f"{SP}/rvago-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
# as tarefas do Home Assistant de mentira (u1 a u10), na lista há 40 dias ou mais
os.makedirs(DATA)
now = int(time.time() * 1000)
Path(f"{DATA}/idades.json").write_text(json.dumps({"inicio": now - 200 * 86400000, "itens": {l: {f"u{k}": now - (40 + k * 9) * 86400000 for k in range(1, 11)} for l in ("todo.casa", "todo.notas_da_assistente_shopping_list", "todo.notas_da_assistente_to_do_list")}}))
with open(f"{SP}/rvago_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvago_app.log", "w") as exit_:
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
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvago-{name}-{w}.png")
    goes = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passes = lambda where: check(a.evaluate(PASSES) == [], f"{tag}: {where} não passa da largura ({a.evaluate(PASSES)})")
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        check(a.locator(".short-while, .recheck").count() == 0, "desligados de início: nenhum dos dois cartões")
        goes("/config/opcoes")
        for name, key in (("Tenho um tempinho", "tempo_on"), ("Rever as paradas", "rever_on")):
            sw = a.locator(f"#no-agora input[aria-label='{name}']")
            check(not sw.is_checked(), f"{name}: desligado de início")
            sw.evaluate("(x) => x.click()"); pg.wait_for_timeout(500)
            waits(lambda: kept()["prefs"]["app"].get(key) is True, f"{name}: ligou e gravou")
    else: # o que o tamanho de antes decidiu volta ao começo
        a.evaluate("async (e) => { await e.hass.callWS({ type: 'resolvia/prefs/set_app', prefs: { rever_em: null } }); const d = (await e.hass.callWS({ type: 'resolvia/tarefa/get' })).depois; for (const [l, m] of Object.entries(d)) await e.hass.callWS({ type: 'resolvia/tarefa/set', campo: 'depois', itens: Object.keys(m).map((s) => ({ entity_id: l, summary: s, valor: null })) }); }")
        goes("/config/opcoes")
    a.locator("#no-agora").scroll_into_view_if_needed(); pg.wait_for_timeout(200); photo("opcoes"); passes("a tela das Opções")
    # Quanto tempo você tem?
    goes("/agora"); pg.wait_for_timeout(500)
    card = a.locator(".short-while")
    photo("agora")
    card.locator(".pick", has_text="20 min").click()
    card.locator(".it-why").first.wait_for()
    waits(lambda: len(sum([list(m.values()) for m in kept()["tempos"].values()], [])) >= 5, f"{tag}: o tempo de cada tarefa, guardado")
    saying = [x.replace("\xa0", " ") for x in card.locator(".it-why").all_inner_texts()]
    check(0 < len(saying) <= 3 and all("10 min" in x or "25 min" in x or "5 min" in x for x in saying), f"{tag}: até três, só as que cabem ({saying})")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(200); photo("tempo"); passes("o Agora")
    heights = {round(x) for x in card.locator(".short-while-op .pick").evaluate_all("(l) => l.map((x) => x.getBoundingClientRect().height)")}
    check(heights == {50}, f"{tag}: os botões do tamanho dos outros ({heights})")
    card.locator(".pick", has_text="Outro").click()
    card.locator("input").fill("5"); pg.wait_for_timeout(300)
    check("Nada cabe em 5 min." in card.inner_text().replace("\xa0", " "), f"{tag}: Outro, com nada que caiba")
    photo("outro")
    # o tempo na tarefa: o palpite, e o certo no lugar dele
    a.evaluate("(e) => { const l = e._list('todo.casa'); e._openEdit(l, l.items.find((i) => i.summary === 'Passar pano na casa')); }"); pg.wait_for_timeout(500)
    field = dialog.locator(".field:has(.flabel:text-is('Quanto tempo leva'))")
    if n == 0: check("Palpite da IA" in field.inner_text(), f"{tag}: na tarefa, o palpite da IA")
    if field.locator("input").count() == 0: field.locator(".pick", has_text="Outro").click(); pg.wait_for_timeout(200)
    field.locator("input").fill("25"); pg.wait_for_timeout(200)
    field.scroll_into_view_if_needed(); photo("campo"); passes("a janela da tarefa")
    dialog.locator(".btn.primary").last.click()
    waits(lambda: kept()["tempos"][HOME]["passar pano na casa"] == {"m": 25}, f"{tag}: o tempo certo ficou no lugar do palpite")
    pg.wait_for_timeout(600)
    # Ainda vale?
    review_again = a.locator(".recheck")
    review_again.scroll_into_view_if_needed(); pg.wait_for_timeout(200); photo("cartao-rever")
    how_many_of = a.evaluate("(e) => e._stops().length")
    check(how_many_of >= 4 and f"{how_many_of} tarefas estão paradas" in review_again.inner_text(), f"{tag}: quantas estão paradas ({review_again.inner_text()!r})")
    review_again.locator(".btn", has_text="Rever").click(); pg.wait_for_timeout(500)
    check(f"1 de {how_many_of}" in dialog.inner_text(), f"{tag}: uma por vez ({dialog.inner_text()!r})")
    photo("rever"); passes("a janela Ainda vale?")
    name = dialog.locator(".recheck-name").inner_text()
    dialog.locator(".recheck-op", has_text="Não preciso mais").click(); pg.wait_for_timeout(700)
    check(f"2 de {how_many_of}" in dialog.inner_text() and name not in dialog.locator(".recheck-name").inner_text(), f"{tag}: saiu da lista, e veio a próxima")
    photo("rever-2")
    a.locator(".toast button", has_text="Desfazer").click(); pg.wait_for_timeout(900)
    check("1 de " in dialog.inner_text(), f"{tag}: Desfazer: a conta volta")
    for _ in range(12):
        if dialog.locator(".recheck-op").count() == 0: break
        dialog.locator(".recheck-op", has_text="Deixar para depois").click(); pg.wait_for_timeout(350)
    check("Tudo revisto" in dialog.inner_text(), f"{tag}: no fim, a conta ({dialog.inner_text()!r})")
    photo("fim")
    dialog.locator(".btn.primary").click(); pg.wait_for_timeout(500)
    check(a.locator(".recheck").count() == 0, f"{tag}: revisto: o cartão só volta no mês que vem")
    a.locator(".now-order").click(); pg.wait_for_timeout(400)
    check("Quanto tempo você tem?" in dialog.inner_text() and "Ainda vale?" in dialog.inner_text(), f"{tag}: os dois na Ordem dos cartões")
    check(not errs, f"{tag}: sem erros na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, theme_name) in enumerate([(390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")]): screen(b, w, h, theme_name, n)
        b.close()
finally:
    app.terminate(); fake.terminate()
print(f"{passed} ok, {len(failed)} falhas", flush=True)
for f in failed: print("  FALHOU:", f)
raise SystemExit(1 if failed else 0)
