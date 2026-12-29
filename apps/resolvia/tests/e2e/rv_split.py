# «Dividir as tarefas», com o navegador, no celular (390 e 320 px) e no computador: a chave em Opções, o Selecionar › Dividir, a parte de cada
# pessoa, quem não faz, o aviso no celular de mentira, a etiqueta, os Filtros, o Editar item e o Desfazer. Pessoas e tarefas inventadas.
import contextlib
import json, os, shutil, subprocess, time, urllib.request
from playwright.sync_api import sync_playwright
from database_lib import guardado as do_banco
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvdiv-data", f"{SP}/rvdiv-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvdiv_fake.log", "w") as saida:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_PERSON_NO_PHONE="1", TZ=TZ), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvdiv_app.log", "w") as saida:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, FRONTEND_DIR=f"{REPO}/rootfs/app/public"), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
guardado = lambda: do_banco(DATA)
def espera(fn, label, vezes=60):
    for _ in range(vezes):
        with contextlib.suppress(Exception):
            if fn(): return check(True, label)
        time.sleep(0.25)
    check(False, label)
    return None
avisos = lambda: [n for n in json.load(urllib.request.urlopen(f"http://127.0.0.1:{HA_PORT}/dev/notifications")) if "A sua parte" in n["title"]]
donos = lambda: sum([list(m.values()) for m in guardado().get("quem", {}).values()], [])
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
    foto = lambda nome: pg.screenshot(path=f"{SP}/shots/rvdiv-{nome}-{w}.png")
    vai = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passa = lambda onde: check(a.evaluate(PASSA) == [], f"{tag}: {onde} não passa da largura ({a.evaluate(PASSA)})")
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        vai("/buscar")
        a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
        check(a.locator(".sel-bar .btn").all_inner_texts() == ["Apagar", "Alterar"], "desligado de início: sem o Dividir")
        vai("/config/opcoes")
        sw = a.locator("#quem-faz input[aria-label='Dividir as tarefas']")
        check(not sw.is_checked(), "a chave em Quem faz, desligada")
        sw.evaluate("(x) => x.click()")
        espera(lambda: guardado()["prefs"]["app"].get("dividir_on") is True, "ligou e gravou")
        a.evaluate("(e) => e._saveAppPrefs({ tempo_on: true })"); pg.wait_for_timeout(400)
        a.locator("#quem-faz").scroll_into_view_if_needed(); foto("opcoes"); passa("a tela das Opções")
    # Selecionar › Dividir
    vai("/buscar")
    a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
    dividir = a.locator(".sel-bar .btn", has_text="Dividir")
    check(dividir.is_disabled(), f"{tag}: sem duas tarefas marcadas, o Dividir espera")
    linhas = a.locator(".search-list .item")
    for k in range(6): linhas.nth(k).click()
    pg.wait_for_timeout(200)
    check(a.locator(".sel-bar .btn").all_inner_texts() == ["Apagar", "Dividir", "Alterar"], f"{tag}: Apagar, Dividir e Alterar lado a lado")
    foto("selecionar"); passa("o Selecionar")
    antes = len(avisos())
    dividir.click(); janela.locator(".div-parte").first.wait_for()
    check("Dividir 6 tarefas" in janela.locator("h3").inner_text(), f"{tag}: a janela diz quantas")
    nomes = lambda: [x.strip() for x in janela.locator(".div-quem > span:not(.dot)").all_inner_texts()]
    check(nomes() == ["Ana", "Beto", "Carla"], f"{tag}: já dividido entre quem está em casa ({nomes()})")
    check([janela.locator(".div-parte").nth(k).locator(".div-item").count() for k in range(3)] == [2, 2, 2], f"{tag}: duas para cada uma")
    check("Sem celular no Home Assistant: Carla" in janela.inner_text(), f"{tag}: diz quem não tem celular")
    foto("janela"); passa("a janela")
    # alguém não faz; a tarefa passa adiante
    um = janela.locator(".div-parte").nth(0).locator(".div-item").first
    tarefa = um.locator("b").inner_text()
    um.locator(".div-linha").click(); pg.wait_for_timeout(150)
    foto("trocar"); passa("a troca")
    if n == 0:
        janela.get_by_role("button", name="Ana não faz isso").click()
        espera(lambda: ["Ana"] in sum([list(m.values()) for m in guardado()["nao_faz"].values()], []), "Ana não faz isso: guardado")
        pg.wait_for_timeout(300)
        check(tarefa not in janela.locator(".div-parte").nth(0).inner_text(), "e a tarefa foi para outra pessoa")
        janela.get_by_role("button", name="Ana não faz isso").click()
        espera(lambda: not guardado()["nao_faz"], "o mesmo botão tira")
    else:
        janela.locator(".div-parte").nth(0).get_by_role("radio", name="Beto").click(); pg.wait_for_timeout(200)
        check(tarefa in janela.locator(".div-parte").nth(1).inner_text(), f"{tag}: passou para o Beto com um toque")
    # sem a Carla, e pelo tempo (com o palpite da IA de mentira)
    janela.get_by_role("checkbox", name="Carla").click(); pg.wait_for_timeout(200)
    check(nomes() == ["Ana", "Beto"], f"{tag}: sem a Carla, entre dois")
    janela.get_by_role("radio", name="Tempo").click()
    espera(lambda: "Vendo quanto tempo" not in janela.inner_text() and "sem o tempo dito" not in janela.inner_text(), f"{tag}: a IA diz o tempo das que faltavam")
    foto("tempo"); passa("a divisão pelo tempo")
    janela.locator(".sheet-actions .btn.primary").click()
    espera(lambda: len(donos()) == 6 and set(donos()) == {"Ana", "Beto"}, f"{tag}: guardou de quem é cada uma")
    espera(lambda: len(avisos()) == antes + 2, f"{tag}: cada uma recebeu a sua parte no celular")
    check(a.locator(".sel-bar").count() == 0 and not janela.is_visible(), f"{tag}: a janela e o Selecionar fecharam")
    pg.wait_for_timeout(300)
    check(a.locator(".tag.dono").count() == 6, f"{tag}: a etiqueta em cada tarefa ({a.locator('.tag.dono').count()})")
    foto("lista"); passa("a lista")
    # os Filtros por pessoa, e o campo no Editar item
    if a.locator("#incluir").get_attribute("aria-expanded") == "false": a.locator("#incluir").click()
    a.locator(".who-filter").get_by_role("radio", name="Ana").click(); pg.wait_for_timeout(300)
    check("Beto" not in a.locator(".grp-cols[data-resultados]").inner_text() and a.locator(".tag.dono").count() == donos().count("Ana"), f"{tag}: o filtro De quem é mostra as da Ana e as de todos")
    foto("filtro")
    a.locator(".who-filter").get_by_role("radio", name="Todos").click(); pg.wait_for_timeout(300)
    a.locator(".item", has=pg.locator(".tag.dono")).first.locator("[data-abre]").click(); janela.wait_for(); pg.wait_for_timeout(300)
    campo = janela.locator(".field", has=pg.locator(".flabel", has_text="De quem é"))
    campo.scroll_into_view_if_needed(); foto("editar"); passa("o Editar item")
    if "shut" in (campo.get_attribute("class") or ""): campo.locator(".flabel").click()
    campo.get_by_role("radio", name="Todos").click()
    janela.get_by_role("button", name="Salvar").click()
    espera(lambda: len(donos()) == 5, f"{tag}: Todos tira a pessoa da tarefa")
    a.evaluate("async (e) => { const q = (await e.hass.callWS({ type: 'resolvia/tarefa/get' })).quem; for (const [l, m] of Object.entries(q)) await e.hass.callWS({ type: 'resolvia/tarefa/set', campo: 'quem', itens: Object.keys(m).map((s) => ({ entity_id: l, summary: s, valor: null })) }); }")
    espera(lambda: a.locator(".tag.dono").count() == 0, f"{tag}: o que muda noutro lugar chega à tela aberta")
    # numa lista: Apagar, Mover, Dividir e Alterar
    vai("/lista/todo.casa")
    a.get_by_role("button", name="Selecionar").click(); pg.wait_for_timeout(300)
    bts = a.locator(".sel-bar .btn")
    check(bts.all_inner_texts() == ["Apagar", "Mover", "Dividir", "Alterar"], f"{tag}: na lista, o Dividir ao lado do Mover ({bts.all_inner_texts()})")
    ys = {round(bts.nth(k).bounding_box()["y"]) for k in range(4)}
    check(len(ys) == (2 if fone else 1), f"{tag}: os quatro em {len(ys)} linha(s)")
    foto("na-lista"); passa("a lista com o Selecionar")
    check(not errs, f"{tag}: sem erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, tema) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))): tela(b, w, h, tema, n)
        b.close()
finally:
    for x in (app, fake): x.terminate()
print(f"{passed} passed, {len(failed)} failed")
raise SystemExit(1 if failed else 0)
