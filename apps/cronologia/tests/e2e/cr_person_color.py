# CronologIA: a cor de cada pessoa e pet em Mais › Família (o avatar e a janela da pessoa), no botão de pessoa (o avatar na cor; marcado, o fundo
# tingido e a borda na cor), no `pessoas` do share/cronologia/integracao.json, e o tema que não muda. A régua contra o outro botão de escolha da
# mesma janela, em 390 e 1280 px.
import os as _os
from pathlib import Path
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
import asyncio, json, os, subprocess, time, shutil
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crpc-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
# a Aurora tem o calendário dela (lilás); o Davi não; o Rex é um pet (inventados)
Path(f"{data}/cronologia.json").write_text(json.dumps({"app": {"people": {"Rex": {"pet": True}}, "score": {"enabled": True, "participants": ["Aurora", "Davi"], "period": "semana"}},
           "calendars": {"calendar.pessoal": {"name": "Pessoal (Aurora)", "color": "lilas"}}}))
procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)]
time.sleep(0.6)
env = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=env, stdout=exit_, stderr=subprocess.STDOUT))
time.sleep(1.3)

RULER = """((novo, ref) => {
  const acha = (s, r = document) => { const e = r.querySelector(s); if (e) return e;
    for (const h of r.querySelectorAll('*')) if (h.shadowRoot) { const x = acha(s, h.shadowRoot); if (x) return x; }
    return null; };
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'flex-direction'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); const i = e.querySelector('svg');
    o.icone = i ? Math.round(i.getBoundingClientRect().width) : 0; return o; };
  const a = acha(novo), b = acha(ref);
  if (!a || !b) return ['não achei ' + (a ? ref : novo)];
  const A = med(a), B = med(b);
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
})"""
WIDTH = """(() => {
  const W = document.documentElement.clientWidth, fora = [], cortados = [];
  const rola = (e) => { for (let p = e.parentElement; p; p = p.parentElement || p.getRootNode().host)
    if (/(auto|scroll|hidden)/.test(getComputedStyle(p).overflowX)) return true; return false; };
  const anda = (r) => { for (const e of r.querySelectorAll('*')) {
    if (e.shadowRoot) anda(e.shadowRoot);
    if (!e.getClientRects().length) continue;
    if (e.getBoundingClientRect().right > W + 1 && !rola(e)) fora.push(e.className || e.tagName);
    if (e.matches('button, .btn') && e.scrollWidth > e.clientWidth + 1) cortados.push(e.textContent.trim().slice(0, 30)); } };
  anda(document);
  return { passa: document.documentElement.scrollWidth > W, fora: fora.slice(0, 10), cortados };
})()"""
# o tema: a cor do app, o fundo da tela e o da janela (não mudam com a cor da pessoa)
THEME = """(el) => { const r = el.renderRoot, c = getComputedStyle(el), s = r.querySelector('.sheet');
  return [c.getPropertyValue('--rv-accent').trim(), getComputedStyle(r.querySelector('.app, main, .page') || el).backgroundColor, s ? getComputedStyle(s).backgroundColor : ''] }"""
INTEGRATION = f"{data}/share/cronologia/integracao.json"
def people_list():
    try:
        return {p["nome"]: p for p in json.loads(Path(INTEGRATION).read_text(encoding="utf-8")).get("pessoas", [])}
    except Exception:
        return {}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, schema in ((390, "light"), (1280, "dark")):
            pg = await b.new_page(viewport={"width": w, "height": 900}, device_scale_factor=1, color_scheme=schema)
            pg.set_default_timeout(8000)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/"); await pg.wait_for_timeout(1500)
            a = pg.locator("cronologia-app")
            go = lambda path: a.evaluate("(el, p) => el._go(p)", path)
            # ---- o integracao.json: todos, com a cor da paleta; a Aurora no lilás do calendário dela
            for _ in range(40):
                if "Aurora" in people_list(): break
                await pg.wait_for_timeout(250)
            ps = people_list()
            check(set(ps) >= {"Aurora", "Davi", "Rex"} and all(x["cor"] for x in ps.values()), f"{w}px: pessoas no integracao.json, com a cor ({ {k: v['cor'] for k, v in ps.items()} })")
            check(ps.get("Aurora", {}).get("cor") == "lilas" and ps.get("Rex", {}).get("pet") is True, f"{w}px: a Aurora no lilás do calendário; o Rex é pet")
            # ---- Mais › Família: o avatar na cor e o campo Cor da janela da pessoa
            await go("/mais/avisos"); await pg.wait_for_timeout(700)
            av = lambda n: a.locator(".person-row", has_text=n).locator(".avatar.pc").first
            bg_aurora = await av("Aurora").evaluate("(e) => getComputedStyle(e).backgroundColor")
            check(bg_aurora.replace(" ", "").startswith("rgba(185,155,255"), f"{w}px: o avatar da Aurora tingido de lilás ({bg_aurora})")
            theme0 = await a.evaluate(THEME)
            await a.locator(".person-row", has_text="Davi").click(); await pg.wait_for_timeout(400)
            check(await a.locator(".sheet .sheet-head h3", has_text="Editar Davi").count() == 1, f"{w}px: a janela Editar Davi (1.221.0)")
            check(await a.locator(".sheet .tag-swatches .tsw").count() == 12, f"{w}px: as 12 cores")
            await a.locator(".sheet .tsw", has_text="Rosa").click(); await pg.wait_for_timeout(200)
            await pg.screenshot(path=f"{SP}/shots/crpc-{w}-janela.png")
            await a.locator(".sheet .btn.primary", has_text="Salvar").click(); await pg.wait_for_timeout(900)
            bg_davi = await av("Davi").evaluate("(e) => getComputedStyle(e).backgroundColor")
            check(bg_davi.replace(" ", "").startswith("rgba(255,119,169"), f"{w}px: o avatar do Davi em rosa ({bg_davi})")
            for _ in range(40):
                if people_list().get("Davi", {}).get("cor") == "rosa": break
                await pg.wait_for_timeout(250)
            check(people_list().get("Davi", {}).get("cor") == "rosa", f"{w}px: o Davi em rosa no integracao.json")
            await pg.screenshot(path=f"{SP}/shots/crpc-{w}-familia.png", full_page=True)
            # ---- Quem toma, num remédio novo: o botão da pessoa na cor; marcado, o fundo tingido e a borda na cor
            await a.evaluate("(el) => el._openKindForm({ kind: 'remedio' })"); await pg.wait_for_timeout(600)
            davi = a.locator(".sheet .pick.person.list", has_text="Davi").first
            before = await davi.evaluate("(e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e.querySelector('.avatar')).backgroundColor]")
            check(before[0] in ("rgba(0, 0, 0, 0)", "transparent") and before[1].replace(" ", "").startswith("rgba(255,119,169"), f"{w}px: Davi sem marcar: o fundo do app, o avatar em rosa ({before})")
            rg = await pg.evaluate(RULER + "(%r, %r)" % (".sheet .pick.person.list:not(.on)", ".sheet .chip-row > .pick:not(.person):not(.on)"))
            # o avatar (22 px, como antes) fica no lugar do ícone: a régua sem o «icone», e o avatar medido à parte
            rg = [x for x in rg if not x.startswith("icone:")]
            check(rg == [], f"{w}px: a régua do botão de pessoa contra o outro botão de escolha da janela {rg}")
            side = await davi.evaluate("(e) => Math.round(e.querySelector('.avatar').getBoundingClientRect().width)")
            check(side == 22, f"{w}px: o avatar de 22 px no lugar do ícone ({side})")
            await davi.click(); await pg.wait_for_timeout(300)
            after = await davi.evaluate("(e) => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.color, e.className] }")
            check(after[0].replace(" ", "").startswith("rgba(255,119,169") and after[1].replace(" ", "") == "rgb(255,119,169)" and " on" in after[3], f"{w}px: Davi marcado: o fundo tingido e a borda em rosa ({after})")
            theme1 = await a.evaluate(THEME)
            check(theme0[0] == theme1[0] and theme0[1] == theme1[1], f"{w}px: o tema não muda ({theme0} → {theme1})")
            wid = await pg.evaluate(WIDTH)
            check(not wid["passa"] and not wid["cortados"], f"{w}px: nada passa da largura nem corta {wid}")
            await pg.screenshot(path=f"{SP}/shots/crpc-{w}-quem-toma.png")
            await a.evaluate("(el) => el._closeSheet && el._closeSheet()"); await pg.wait_for_timeout(300)
            check(not errs, f"{w}px: no page errors {errs}")
            await pg.close()
        await b.close()
try:
    asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
