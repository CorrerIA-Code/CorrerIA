# «Quanto tempo você tem?» e «Ainda vale?», com o navegador, no celular (390 e 320 px) e no computador: as duas chaves, o palpite da IA de mentira, o
# campo na tarefa e a revisão das paradas, uma por uma. Tarefas inventadas.
import contextlib
import json, os, shutil, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from banco_lib import guardado as do_banco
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
agora = int(time.time() * 1000)
Path(f"{DATA}/idades.json").write_text(json.dumps({"inicio": agora - 200 * 86400000, "itens": {l: {f"u{k}": agora - (40 + k * 9) * 86400000 for k in range(1, 11)} for l in ("todo.casa", "todo.notas_e_rotinas_do_alexa_shopping_list", "todo.notas_e_rotinas_do_alexa_to_do_list")}}))
with open(f"{SP}/rvago_fake.log", "w") as saida:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvago_app.log", "w") as saida:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", RESOLVIA_DEV_USER_NAME="Ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, FRONTEND_DIR=f"{REPO}/rootfs/app/public"), stdout=saida, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
CASA = "todo.casa"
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
    foto = lambda nome: pg.screenshot(path=f"{SP}/shots/rvago-{nome}-{w}.png")
    vai = lambda c: (a.evaluate("(e, c) => e._go(c)", c), pg.wait_for_timeout(500))
    passa = lambda onde: check(a.evaluate(PASSA) == [], f"{tag}: {onde} não passa da largura ({a.evaluate(PASSA)})")
    pg.goto(URL); pg.wait_for_timeout(1500)
    if n == 0:
        check(a.locator(".tempinho, .rever").count() == 0, "desligados de início: nenhum dos dois cartões")
        vai("/config/opcoes")
        for nome, chave in (("Tenho um tempinho", "tempo_on"), ("Rever as paradas", "rever_on")):
            sw = a.locator(f"#no-agora input[aria-label='{nome}']")
            check(not sw.is_checked(), f"{nome}: desligado de início")
            sw.evaluate("(x) => x.click()"); pg.wait_for_timeout(500)
            espera(lambda: guardado()["prefs"]["app"].get(chave) is True, f"{nome}: ligou e gravou")
    else: # o que o tamanho de antes decidiu volta ao começo
        a.evaluate("async (e) => { await e.hass.callWS({ type: 'resolvia/prefs/set_app', prefs: { rever_em: null } }); const d = (await e.hass.callWS({ type: 'resolvia/tarefa/get' })).depois; for (const [l, m] of Object.entries(d)) await e.hass.callWS({ type: 'resolvia/tarefa/set', campo: 'depois', itens: Object.keys(m).map((s) => ({ entity_id: l, summary: s, valor: null })) }); }")
        vai("/config/opcoes")
    a.locator("#no-agora").scroll_into_view_if_needed(); pg.wait_for_timeout(200); foto("opcoes"); passa("a tela das Opções")
    # Quanto tempo você tem?
    vai("/agora"); pg.wait_for_timeout(500)
    cartao = a.locator(".tempinho")
    foto("agora")
    cartao.locator(".pick", has_text="20 min").click()
    cartao.locator(".it-why").first.wait_for()
    espera(lambda: len(sum([list(m.values()) for m in guardado()["tempos"].values()], [])) >= 5, f"{tag}: o tempo de cada tarefa, guardado")
    dizem = [x.replace("\xa0", " ") for x in cartao.locator(".it-why").all_inner_texts()]
    check(0 < len(dizem) <= 3 and all("10 min" in x or "25 min" in x or "5 min" in x for x in dizem), f"{tag}: até três, só as que cabem ({dizem})")
    cartao.scroll_into_view_if_needed(); pg.wait_for_timeout(200); foto("tempo"); passa("o Agora")
    alturas = {round(x) for x in cartao.locator(".tempinho-op .pick").evaluate_all("(l) => l.map((x) => x.getBoundingClientRect().height)")}
    check(alturas == {50}, f"{tag}: os botões do tamanho dos outros ({alturas})")
    cartao.locator(".pick", has_text="Outro").click()
    cartao.locator("input").fill("5"); pg.wait_for_timeout(300)
    check("Nada cabe em 5 min." in cartao.inner_text().replace("\xa0", " "), f"{tag}: Outro, com nada que caiba")
    foto("outro")
    # o tempo na tarefa: o palpite, e o certo no lugar dele
    a.evaluate("(e) => { const l = e._list('todo.casa'); e._openEdit(l, l.items.find((i) => i.summary === 'Passar pano na casa')); }"); pg.wait_for_timeout(500)
    campo = janela.locator(".field:has(.flabel:text-is('Quanto tempo leva'))")
    if n == 0: check("Palpite da IA" in campo.inner_text(), f"{tag}: na tarefa, o palpite da IA")
    if campo.locator("input").count() == 0: campo.locator(".pick", has_text="Outro").click(); pg.wait_for_timeout(200)
    campo.locator("input").fill("25"); pg.wait_for_timeout(200)
    campo.scroll_into_view_if_needed(); foto("campo"); passa("a janela da tarefa")
    janela.locator(".btn.primary").last.click()
    espera(lambda: guardado()["tempos"][CASA]["passar pano na casa"] == {"m": 25}, f"{tag}: o tempo certo ficou no lugar do palpite")
    pg.wait_for_timeout(600)
    # Ainda vale?
    rever = a.locator(".rever")
    rever.scroll_into_view_if_needed(); pg.wait_for_timeout(200); foto("cartao-rever")
    quantas = a.evaluate("(e) => e._paradas().length")
    check(quantas >= 4 and f"{quantas} tarefas estão paradas" in rever.inner_text(), f"{tag}: quantas estão paradas ({rever.inner_text()!r})")
    rever.locator(".btn", has_text="Rever").click(); pg.wait_for_timeout(500)
    check(f"1 de {quantas}" in janela.inner_text(), f"{tag}: uma por vez ({janela.inner_text()!r})")
    foto("rever"); passa("a janela Ainda vale?")
    nome = janela.locator(".rever-nome").inner_text()
    janela.locator(".rever-op", has_text="Não preciso mais").click(); pg.wait_for_timeout(700)
    check(f"2 de {quantas}" in janela.inner_text() and nome not in janela.locator(".rever-nome").inner_text(), f"{tag}: saiu da lista, e veio a próxima")
    foto("rever-2")
    a.locator(".toast button", has_text="Desfazer").click(); pg.wait_for_timeout(900)
    check("1 de " in janela.inner_text(), f"{tag}: Desfazer: a conta volta")
    for _ in range(12):
        if janela.locator(".rever-op").count() == 0: break
        janela.locator(".rever-op", has_text="Deixar para depois").click(); pg.wait_for_timeout(350)
    check("Tudo revisto" in janela.inner_text(), f"{tag}: no fim, a conta ({janela.inner_text()!r})")
    foto("fim")
    janela.locator(".btn.primary").click(); pg.wait_for_timeout(500)
    check(a.locator(".rever").count() == 0, f"{tag}: revisto: o cartão só volta no mês que vem")
    a.locator(".now-order").click(); pg.wait_for_timeout(400)
    check("Quanto tempo você tem?" in janela.inner_text() and "Ainda vale?" in janela.inner_text(), f"{tag}: os dois na Ordem dos cartões")
    check(not errs, f"{tag}: sem erros na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for n, (w, h, tema) in enumerate([(390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")]): tela(b, w, h, tema, n)
        b.close()
finally:
    app.terminate(); fake.terminate()
print(f"{passed} ok, {len(failed)} falhas", flush=True)
for f in failed: print("  FALHOU:", f)
raise SystemExit(1 if failed else 0)
