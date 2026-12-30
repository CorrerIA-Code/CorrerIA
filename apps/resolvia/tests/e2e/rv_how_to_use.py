# ResolvIA: a Conversa responde com o que o manual diz e o Abrir leva à tela certa; todo caminho do manual existe na tela.
import contextlib
import os as _os
from pathlib import Path
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
GERENCIA = _os.environ.get("E2E_GERENCIA", "")
INVENTARIA = _os.environ.get("E2E_INVENTARIA", "")
FIX = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "fixtures")
import asyncio, json, os, subprocess, time, shutil
from playwright.async_api import async_playwright
from database_lib import kept
SP = _os.environ["E2E_TMP"]; REPO = RESOLVIA
DATA, SHARE = f"{SP}/rvcu-data", f"{SP}/rvcu-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(SHARE); os.makedirs(DATA)
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
with open(f"{SP}/rvcu_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT="8123", TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{SP}/rvcu-media"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvcu_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ="America/Sao_Paulo", RESOLVIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, MEDIA_DIR=f"{SP}/rvcu-media", PORT="8099"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.2)
def fake_log(): return Path(f"{SP}/rvcu_fake.log").read_text()
def stored(): return kept(DATA)
WS = """(msgs) => new Promise((res) => { const ws = new WebSocket(location.origin.replace('http','ws') + '/ws'); let n = 0; ws.onopen = () => msgs.forEach((m, k) => ws.send(JSON.stringify({id: k + 1, ...m}))); ws.onmessage = (e) => { if (JSON.parse(e.data).type === 'result' && ++n === msgs.length) { ws.close(); res(); } }; })"""
async def wait_for(fn, label, tries=40):
    for _ in range(tries):
        with contextlib.suppress(Exception):
            got = fn()
            if asyncio.iscoroutine(got): got = await got
            if got: return check(True, label)
        await asyncio.sleep(0.25)
    check(False, label)
    return None
HA_SCREENS = {"Pessoas", "Aplicativo complementar", "Dispositivos e serviços", "Sistema", "Assistentes de voz", "Áreas, etiquetas e zonas", "Aplicativos", "Tags"}
EVERYTHING = {"points_on": True, "repeat_on": True, "owners_on": True, "consertos_on": True, "tempo_on": True, "rever_on": True, "dividir_on": True, "correria_on": True}
def of_manual():
    r = subprocess.run(["node", "--input-type=module", "-e", "const { Manual } = await import(process.argv[1]); console.log(JSON.stringify(new Manual('ResolvIA').knownItems()))", "file:///" + f"{REPO}/rootfs/app/shared/manual.js".replace("\\", "/").lstrip("/")], capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for name, w, h, theme_name in (("cel", 390, 844, "dark"), ("estreito", 320, 700, "light"), ("pc", 1280, 860, "light")):
            ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=w < 1000, is_mobile=w < 1000)
            pg = await ctx.new_page(); pg.set_default_timeout(8000)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/"); await pg.wait_for_timeout(1800)
            if name == "cel":
                await pg.evaluate(WS, [{"type": "resolvia/prefs/set_app", "prefs": EVERYTHING}])
                await pg.reload(); await pg.wait_for_timeout(1800)
            a = pg.locator("resolvia-panel"); chat = a.locator(".sheet .chat")
            async def question(t):
                n = await chat.locator(".chat-msg.ai-mark .chat-bubble:not(.typing)").count()
                await chat.locator("textarea").click()
                await chat.locator("textarea").fill(t)
                await chat.locator(".chat-send").click()
                async def came(): return await chat.locator(".chat-msg.ai-mark .chat-bubble:not(.typing)").count() > n
                await wait_for(came, f"{name}: a resposta de «{t}»")
            await a.locator(".chat-top:visible").first.click(); await pg.wait_for_timeout(400)
            await question("Como faço para receber aviso no celular do que vence hoje?")
            txt = await chat.locator(".chat-msg.ai-mark .chat-bubble").last.inner_text()
            check(txt == "Ligue em Mais › Configurações › Opções › Prazos.", f"{name}: a resposta sai do manual, com o caminho ({txt})")
            row = chat.locator(".chat-act")
            check(await row.count() == 1 and (await row.inner_text()).split("\n") == ["Prazos", "Mais › Configurações › Opções", "Abrir"], f"{name}: a tela com o Abrir ({(await row.all_inner_texts())})")
            m = await row.evaluate("(x) => { const s = x.closest('.chat').getBoundingClientRect(), r = x.getBoundingClientRect(), b = x.querySelector('button').getBoundingClientRect(); return { dentro: r.left >= s.left - 1 && r.right <= s.right + 1 && b.right <= r.right, corta: [...x.querySelectorAll('*')].some((e) => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow === 'hidden') }; }")
            check(m["dentro"] and not m["corta"], f"{name}: nada passa da largura nem corta ({m})")
            check(await chat.locator(".chat-all").count() == 0, f"{name}: o Abrir não entra no Fazer todas")
            await pg.screenshot(path=f"{SP}/shots/rvcu-resposta-{name}.png")
            await row.locator("button").click(); await pg.wait_for_timeout(900)
            target = await a.evaluate("(e) => { const c = [...e.renderRoot.querySelectorAll('.panel .more-head')].find((x) => /^Prazos/.test(x.textContent.trim())); const r = c && c.getBoundingClientRect(); return { path: e._path, chat: !!e.renderRoot.querySelector('.sheet .chat'), aberto: c && (c.getAttribute('aria-expanded') || (c.querySelector('[aria-expanded]') || { getAttribute: () => '' }).getAttribute('aria-expanded')), vista: !!r && r.top >= 0 && r.top < innerHeight }; }")
            check(target["path"] == "/config/opcoes" and not target["chat"] and target["aberto"] != "false" and target["vista"], f"{name}: o Abrir leva ao cartão Prazos, aberto e à vista ({target})")
            await pg.screenshot(path=f"{SP}/shots/rvcu-abriu-{name}.png")
            await pg.go_back(); await pg.wait_for_timeout(500)
            check(await a.evaluate("(e) => e._path") in ("", "/"), f"{name}: o Voltar volta para onde a pessoa estava")
            if name == "cel":
                # a pergunta dos dados não leva o manual
                await a.locator(".chat-top:visible").first.click(); await pg.wait_for_timeout(400)
                await question("O que está atrasado?")
                check(await chat.locator(".chat-act").count() == 1, "a pergunta dos dados fica sem o Abrir")
                await a.evaluate("(e) => e._closeSheet()"); await pg.wait_for_timeout(300)
                # todo caminho que o manual escreve existe na tela, com tudo ligado (o Atalho no celular só aparece dentro do Home
                # Assistant, e as Tabelas, com alguma repetição em Somente dias úteis)
                bad = []
                for names in of_manual():
                    r = await a.evaluate("""async (e, n) => { const s = window.abreCaminho.sabe(n, e._screenMap()); if (!s) return "sem tela"; const el = await window.abreCaminho.ir(n, { ...e._screenMap(), espera: 500 });
                        const u = n[n.length - 1].normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); return !s.resto.length || (el && el.textContent.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().includes(u)) ? "" : "não achei " + n[n.length - 1]; }""", names)
                    if r and names[-1] not in ("Atalho no celular", "Tabelas") and not (r == "sem tela" and names[2:3] and names[2] in HA_SCREENS): bad.append(f"{' › '.join(names[1:])}: {r}")
                check(not bad, f"os caminhos do manual existem na tela ({bad})")
                # o CorrerIA manda abrir pelo endereço /ir/…
                # numa página dentro do Home Assistant: a de volta é outra janela, e só ela manda o endereço
                ha = await ctx.new_page(); await ha.add_init_script("window.parent = new MessageChannel().port1")
                await ha.goto(pg.url); await ha.wait_for_timeout(1800)
                await ha.evaluate("() => window.dispatchEvent(new MessageEvent('message', { data: { type: 'home-assistant/properties', route: { path: '/ir/Mais/Listas' } }, source: window.parent }))"); await ha.wait_for_timeout(1200)
                check(await ha.locator("resolvia-panel").evaluate("(e) => e._path") == "/listas", "o endereço /ir/Mais/Listas abre as Listas"); await ha.close()
            check(not errs, f"{name}: sem erro na página {errs[:2]}")
            await ctx.close()
        await b.close()
try:
    asyncio.run(main())
finally:
    app.kill(); fake.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
