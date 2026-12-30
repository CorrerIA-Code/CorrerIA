# «Dividir as tarefas», com o navegador, no celular (390 e 320 px) e no computador: a chave em Opções, o Selecionar › Dividir, a parte de cada
# pessoa, quem não faz, o aviso no celular de mentira, a etiqueta, os Filtros, o Editar tarefa e o Desfazer. Pessoas e tarefas inventadas.
import contextlib
import json, os, shutil, subprocess, time, urllib.request
from playwright.sync_api import sync_playwright
from database_lib import kept as of_bank
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvdiv-data", f"{SP}/rvdiv-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvdiv_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_PERSON_NO_PHONE="1", TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvdiv_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, FRONTEND_DIR=f"{REPO}/rootfs/app/public"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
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
notices = lambda: [n for n in json.load(urllib.request.urlopen(f"http://127.0.0.1:{HA_PORT}/dev/notifications")) if "A sua parte" in n["title"]]
owners = lambda: sum([list(m.values()) for m in kept().get("quem", {}).values()], [])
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
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvdiv-{name}-{w}.png")
    goes = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passes = lambda where: check(a.evaluate(PASSES) == [], f"{tag}: {where} não passa da largura ({a.evaluate(PASSES)})")
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        goes("/buscar")
        a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
        check(a.locator(".sel-bar .btn").all_inner_texts() == ["Apagar", "Alterar"], "desligado de início: sem o Dividir")
        goes("/config/opcoes")
        sw = a.locator("#quem-faz input[aria-label='Dividir as tarefas']")
        check(not sw.is_checked(), "a chave em Quem faz, desligada")
        sw.evaluate("(x) => x.click()")
        waits(lambda: kept()["prefs"]["app"].get("dividir_on") is True, "ligou e gravou")
        a.evaluate("(e) => e._saveAppPrefs({ tempo_on: true })"); pg.wait_for_timeout(400)
        a.locator("#quem-faz").scroll_into_view_if_needed(); photo("opcoes"); passes("a tela das Opções")
    # Selecionar › Dividir
    goes("/buscar")
    a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
    split = a.locator(".sel-bar .btn", has_text="Dividir")
    check(split.is_disabled(), f"{tag}: sem duas tarefas marcadas, o Dividir espera")
    rows = a.locator(".search-list .item")
    for k in range(6): rows.nth(k).click()
    pg.wait_for_timeout(200)
    check(a.locator(".sel-bar .btn").all_inner_texts() == ["Apagar", "Dividir", "Alterar"], f"{tag}: Apagar, Dividir e Alterar lado a lado")
    photo("selecionar"); passes("o Selecionar")
    before = len(notices())
    split.click(); dialog.locator(".div-parte").first.wait_for()
    check("Dividir 6 tarefas" in dialog.locator("h3").inner_text(), f"{tag}: a janela diz quantas")
    names = lambda: [x.strip() for x in dialog.locator(".div-quem > span:not(.dot)").all_inner_texts()]
    check(names() == ["Ana", "Beto", "Carla"], f"{tag}: já dividido entre quem está em casa ({names()})")
    check([dialog.locator(".div-parte").nth(k).locator(".div-item").count() for k in range(3)] == [2, 2, 2], f"{tag}: duas para cada uma")
    check("Sem celular no Home Assistant: Carla" in dialog.inner_text(), f"{tag}: diz quem não tem celular")
    photo("janela"); passes("a janela")
    # alguém não faz; a tarefa passa adiante
    one = dialog.locator(".div-parte").nth(0).locator(".div-item").first
    task = one.locator("b").inner_text()
    one.locator(".div-linha").click(); pg.wait_for_timeout(150)
    photo("trocar"); passes("a troca")
    if n == 0:
        dialog.get_by_role("button", name="Ana não faz isso").click()
        waits(lambda: ["Ana"] in sum([list(m.values()) for m in kept()["nao_faz"].values()], []), "Ana não faz isso: guardado")
        pg.wait_for_timeout(300)
        check(task not in dialog.locator(".div-parte").nth(0).inner_text(), "e a tarefa foi para outra pessoa")
        dialog.get_by_role("button", name="Ana não faz isso").click()
        waits(lambda: not kept()["nao_faz"], "o mesmo botão tira")
    else:
        dialog.locator(".div-parte").nth(0).get_by_role("radio", name="Beto").click(); pg.wait_for_timeout(200)
        check(task in dialog.locator(".div-parte").nth(1).inner_text(), f"{tag}: passou para o Beto com um toque")
    # sem a Carla, e pelo tempo (com o palpite da IA de mentira)
    dialog.get_by_role("checkbox", name="Carla").click(); pg.wait_for_timeout(200)
    check(names() == ["Ana", "Beto"], f"{tag}: sem a Carla, entre dois")
    dialog.get_by_role("radio", name="Tempo").click()
    waits(lambda: "Vendo quanto tempo" not in dialog.inner_text() and "sem tempo" not in dialog.inner_text(), f"{tag}: a IA diz o tempo das que faltavam")
    photo("tempo"); passes("a divisão pelo tempo")
    dialog.locator(".sheet-actions .btn.primary").click()
    waits(lambda: len(owners()) == 6 and set(owners()) == {"Ana", "Beto"}, f"{tag}: guardou de quem é cada uma")
    waits(lambda: len(notices()) == before + 2, f"{tag}: cada uma recebeu a sua parte no celular")
    check(a.locator(".sel-bar").count() == 0 and not dialog.is_visible(), f"{tag}: a janela e o Selecionar fecharam")
    pg.wait_for_timeout(300)
    check(a.locator(".tag.dono").count() == 6, f"{tag}: a etiqueta em cada tarefa ({a.locator('.tag.dono').count()})")
    photo("lista"); passes("a lista")
    # os Filtros por pessoa, e o campo no Editar tarefa
    if a.locator("#incluir").get_attribute("aria-expanded") == "false": a.locator("#incluir").click()
    a.locator(".who-filter").get_by_role("radio", name="Ana").click(); pg.wait_for_timeout(300)
    check("Beto" not in a.locator(".grp-cols[data-resultados]").inner_text() and a.locator(".tag.dono").count() == owners().count("Ana"), f"{tag}: o filtro De quem é mostra as da Ana e as de todos")
    photo("filtro")
    a.locator(".who-filter").get_by_role("radio", name="Todos").click(); pg.wait_for_timeout(300)
    a.locator(".item", has=pg.locator(".tag.dono")).first.locator("[data-abre]").click(); dialog.wait_for(); pg.wait_for_timeout(300)
    field = dialog.locator(".field", has=pg.locator(".flabel", has_text="De quem é"))
    field.scroll_into_view_if_needed(); photo("editar"); passes("o Editar tarefa")
    if "shut" in (field.get_attribute("class") or ""): field.locator(".flabel").click()
    field.get_by_role("radio", name="Todos").click()
    dialog.get_by_role("button", name="Salvar").click()
    waits(lambda: len(owners()) == 5, f"{tag}: Todos tira a pessoa da tarefa")
    a.evaluate("async (e) => { const q = (await e.hass.callWS({ type: 'resolvia/tarefa/get' })).quem; for (const [l, m] of Object.entries(q)) await e.hass.callWS({ type: 'resolvia/tarefa/set', campo: 'quem', itens: Object.keys(m).map((s) => ({ entity_id: l, summary: s, valor: null })) }); }")
    waits(lambda: a.locator(".tag.dono").count() == 0, f"{tag}: o que muda noutro lugar chega à tela aberta")
    # numa lista: Apagar, Mover, Dividir e Alterar
    goes("/lista/todo.casa")
    a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
    bts = a.locator(".sel-bar .btn")
    check(bts.all_inner_texts() == ["Apagar", "Mover", "Dividir", "Alterar"], f"{tag}: na lista, o Dividir ao lado do Mover ({bts.all_inner_texts()})")
    ys = {round(bts.nth(k).bounding_box()["y"]) for k in range(4)}
    check(len(ys) == (2 if phone_num else 1), f"{tag}: os quatro em {len(ys)} linha(s)")
    photo("na-lista"); passes("a lista com o Selecionar")
    check(not errs, f"{tag}: sem erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, theme_name) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))): screen(b, w, h, theme_name, n)
        b.close()
finally:
    for x in (app, fake): x.terminate()
print(f"{passed} passed, {len(failed)} failed")
raise SystemExit(1 if failed else 0)
