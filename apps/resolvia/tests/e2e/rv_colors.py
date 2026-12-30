# ResolvIA: a cor do cômodo (a do InventarIA, aqui um InventarIA simulado) e a da pessoa (a do pessoas do integracao.json da CronologIA) nos botões,
# no pontinho e na etiqueta; marcado, o fundo tingido e a borda; o tema igual. 390 px claro e 1280 px escuro.
import os as _os
from pathlib import Path
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
import asyncio, json, os, shutil, subprocess, threading, time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.async_api import async_playwright
from database_lib import kept

# a régua da skill padroes-tela (medidas.md), a mesma do rv_ui_basics.py: o elemento contra a referência do mesmo papel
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

SP = _os.environ["E2E_TMP"]
SHOTS = f"{SP}/shots"
REPO = RESOLVIA
DATA, SHARE = f"{SP}/rvc-data", f"{SP}/rvc-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(f"{SHARE}/inventario"); os.makedirs(f"{SHARE}/cronologia"); os.makedirs(SHOTS, exist_ok=True)

# o InventarIA simulado: Cozinha laranja, Quarto azul e o Escritório sem cor (um InventarIA antigo)
ROOMS = [{"id": "cozinha", "nome": "Cozinha", "itens": 0, "cor": "laranja"}, {"id": "quarto", "nome": "Quarto", "itens": 0, "cor": "azul"}, {"id": "escritorio", "nome": "Escritório", "itens": 0}]
class Inv(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.headers.get("authorization") != "Bearer chave-teste":
            self.send_response(401); self.end_headers(); return
        body = {"versao": "1.99.0", "comodos": ROOMS} if self.path.startswith("/api/integracao/comodos") else {"itens": []}
        raw = json.dumps(body).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
inv = ThreadingHTTPServer(("127.0.0.1", 8097), Inv)
threading.Thread(target=inv.serve_forever, daemon=True).start()
Path(f"{SHARE}/inventario/integracao.json").write_text(json.dumps({"app": "inventario", "url": "http://127.0.0.1:8097", "chave": "chave-teste"}))
# a CronologIA 1.213.0: as pessoas e os pets com a cor de cada um (Mais › Família de lá)
Path(f"{SHARE}/cronologia/integracao.json").write_text(json.dumps({"app": "cronologia", "versao": "1.213.0", "gravado_em": datetime.now(timezone.utc).isoformat(), "placar": {"ativo": False, "participantes": []},
           "pessoas": [{"nome": "Ana", "pet": False, "cor": "rosa"}, {"nome": "Beto", "pet": False, "cor": "menta"}, {"nome": "Rex", "pet": True, "cor": "ouro"}]}))

env = dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT="8123", TZ="America/Sao_Paulo")
with open(f"{SP}/rvc_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=env, stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
appenv = dict(os.environ, TZ="America/Sao_Paulo", RESOLVIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT="8099")
with open(f"{SP}/rvc_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=appenv, stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.2)
passed, failed = 0, []
def check(c, label):
    global passed
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
def stored(): return kept(DATA)
def presence(): return json.loads(Path(f"{SHARE}/resolvia/integracao.json").read_text())

ORANGE, BLUE, PINK, MINT = (255, 162, 62), (98, 181, 255), (255, 119, 169), (78, 211, 166)
INK_ORANGE = (163, 74, 7)
rgb = lambda c: f"rgb({c[0]}, {c[1]}, {c[2]})"
def tinted(c, dark): return f"rgba({c[0]}, {c[1]}, {c[2]}, 0.15)"  # Também no escuro (o contraste)
CSS = "(e, p) => getComputedStyle(e).getPropertyValue(p)"
# a cor de uma variável do tema, resolvida dentro do elemento
VAR = "(e, v) => { const t = document.createElement('span'); t.style.color = `var(${v})`; e.appendChild(t); const c = getComputedStyle(t).color; t.remove(); return c; }"

async def screen(b, w, dark):
    pg = await b.new_page(viewport={"width": w, "height": 900 if w > 800 else 844}, device_scale_factor=2, color_scheme="dark" if dark else "light")
    await pg.add_init_script("try{localStorage.setItem('resolvia-mais-detalhes','true')}catch(e){}")  # A Nova tarefa com o Mais detalhes aberto
    pg.set_default_timeout(8000)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto("http://127.0.0.1:8099/?aba=listas"); await pg.wait_for_timeout(1500)
    a = pg.locator("resolvia-panel"); sheet = a.locator(".sheet")
    await a.evaluate("(el) => el.hass.callWS({ type: 'resolvia/prefs/set_app', prefs: { rooms_on: true, owners_on: true } })")
    await pg.wait_for_timeout(1500)
    await pg.reload(); await pg.wait_for_timeout(1800)
    a = pg.locator("resolvia-panel"); sheet = a.locator(".sheet")
    theme_name = await a.evaluate("(el) => getComputedStyle(el).getPropertyValue('--rv-accent')")
    # ---------- o Cômodo do item
    await a.evaluate("(el) => el._openAdd('todo.casa')"); await pg.wait_for_timeout(500)
    coz, wed, esc = (sheet.locator(".pick.room", has_text=n) for n in ("Cozinha", "Quarto", "Escritório"))
    check(await coz.count() == 1 and "list" in (await coz.get_attribute("class")).split(), f"{w}px: Cozinha é um botão de cor (pick list)")
    check(await coz.locator(".dot").evaluate(CSS, "background-color") == rgb(ORANGE), f"{w}px: o pontinho da Cozinha em laranja")
    check(await wed.locator(".dot").evaluate(CSS, "background-color") == rgb(BLUE), f"{w}px: o pontinho do Quarto em azul")
    check(await esc.locator(".dot").count() == 0 and await esc.locator("svg").count() == 1, f"{w}px: o Escritório, sem cor, com a porta")
    neutral_background = await esc.evaluate(CSS, "background-color")
    check(await coz.evaluate(CSS, "background-color") == neutral_background, f"{w}px: desmarcado, o fundo de qualquer botão ({neutral_background})")
    r = await pg.evaluate(RULER + "(%r, %r)" % (".sheet .pick.room.list:not(.on)", ".sheet .pick.room:not(.list):not(.on):not(.all-rooms)"))
    r = [x for x in r if not x.startswith("icone:")]  # o pontinho no lugar do ícone, como os botões de lista
    check(r == [], f"{w}px: régua, o botão de cômodo com cor contra o sem cor: {r}")
    check(round(await coz.locator(".dot").evaluate("(e) => e.getBoundingClientRect().width")) == 10, f"{w}px: o pontinho de 10 px, como o das listas")
    btn = sheet.locator(".btn.primary").last
    before = (await btn.evaluate(CSS, "background-color"), await sheet.evaluate(CSS, "background-color"))
    await coz.click(); await pg.wait_for_timeout(200)
    coz = sheet.locator(".pick.room.list.on", has_text="Cozinha")
    check(await coz.count() == 1, f"{w}px: Cozinha marcada")
    check(await coz.evaluate(CSS, "background-color") == tinted(ORANGE, dark), f"{w}px: marcada, o fundo tingido de laranja ({await coz.evaluate(CSS, 'background-color')})")
    check(await coz.evaluate(CSS, "border-top-color") == rgb(ORANGE), f"{w}px: marcada, a borda laranja")
    check(await coz.evaluate(CSS, "color") == await sheet.evaluate(VAR, "--rv-text"), f"{w}px: o texto na cor do texto do tema, como a lista marcada")
    after = (await btn.evaluate(CSS, "background-color"), await sheet.evaluate(CSS, "background-color"))
    check(before == after, f"{w}px: a janela e o botão principal continuam na cor do app ({after})")
    await sheet.locator("textarea").first.fill(f"Lavar a louça {w}")
    await sheet.screenshot(path=f"{SHOTS}/rvc-{w}-comodo.png")
    await btn.click(); await pg.wait_for_timeout(1200)
    check(stored().get("rooms", {}).get("todo.casa", {}).get(f"lavar a louca {w}") == "cozinha", f"{w}px: guardada com a Cozinha")
    # ---------- a etiqueta na tarefa
    await a.evaluate("(el) => el.hass.callWS({ type: 'resolvia/rooms/set', entity_id: 'todo.casa', summary: 'Passar pano na casa', rooms: ['escritorio'] })")
    await a.evaluate("(el) => el._loadRooms()"); await pg.wait_for_timeout(500)
    await a.evaluate("(el) => el._go('/lista/todo.casa')"); await pg.wait_for_timeout(800)
    tag = a.locator(".item", has_text=f"Lavar a louça {w}").locator(".tag.room.color")
    check(await tag.count() == 1, f"{w}px: a etiqueta da Cozinha na cor dela")
    check(await tag.evaluate(CSS, "background-color") == tinted(ORANGE, dark), f"{w}px: o fundo da etiqueta tingido, como o da lista")
    check(await tag.evaluate(CSS, "color") == rgb(ORANGE if dark else INK_ORANGE), f"{w}px: o texto e a porta na tinta laranja")
    r = await pg.evaluate(RULER + "(%r, %r)" % (".item .tag.room.color", ".item .tag.room:not(.color)"))
    check(r == [], f"{w}px: régua, a etiqueta com cor contra a sem cor: {r}")
    await a.locator(".item", has_text=f"Lavar a louça {w}").screenshot(path=f"{SHOTS}/rvc-{w}-etiqueta.png")
    # ---------- Tarefas › Agrupar por › Cômodo
    await a.evaluate("(el) => { el._searchGroup = 'comodo'; el._go('/buscar'); }"); await pg.wait_for_timeout(800)
    t_kitchen = a.locator(".panel.search-list[data-group='comodo:cozinha'] > .grp-h .tile")
    t_esc = a.locator(".panel.search-list[data-group='comodo:escritorio'] > .grp-h .tile")
    check(await t_kitchen.evaluate(CSS, "background-color") == tinted(ORANGE, dark), f"{w}px: o grupo da Cozinha com o ícone em laranja")
    check(await t_esc.evaluate(CSS, "background-color") != tinted(ORANGE, dark) and await a.locator(".panel.search-list[data-group='comodo:escritorio']").get_attribute("style") in (None, ""), f"{w}px: o do Escritório na cor do app, e os itens sem a cor do cômodo")
    # ---------- Personalizar › De quem é
    await a.evaluate("(el) => el._loadPeople && el._loadPeople()"); await pg.wait_for_timeout(500)
    await a.evaluate("(el) => el._openCustomize(el._list('todo.casa'))"); await pg.wait_for_timeout(600)
    ana = sheet.locator(".owner-pick .pick", has_text="Ana"); beto = sheet.locator(".owner-pick .pick", has_text="Beto"); all_items = sheet.locator(".owner-pick .pick", has_text="Todos")
    check(await ana.locator(".dot").evaluate(CSS, "background-color") == rgb(PINK), f"{w}px: De quem é, a Ana em rosa")
    check(await beto.locator(".dot").evaluate(CSS, "background-color") == rgb(MINT), f"{w}px: o Beto em menta")
    check(await all_items.locator(".dot").count() == 0 and await all_items.locator("svg").count() == 1, f"{w}px: Todos neutro")
    await ana.click(); await pg.wait_for_timeout(200)
    ana = sheet.locator(".owner-pick .pick.on", has_text="Ana")
    # com a Ana marcada, o Beto (com cor) e o Todos (sem) estão desmarcados: o mesmo papel
    r = await pg.evaluate(RULER + "(%r, %r)" % (".sheet .owner-pick .pick.list:not(.on)", ".sheet .owner-pick .pick:not(.list):not(.on)"))
    r = [x for x in r if not x.startswith("icone:")]
    check(r == [], f"{w}px: régua, o botão de pessoa com cor contra o Todos: {r}")
    check(await ana.evaluate(CSS, "background-color") == tinted(PINK, dark) and await ana.evaluate(CSS, "border-top-color") == rgb(PINK), f"{w}px: marcada, o fundo tingido e a borda rosa")
    check(await a.evaluate("(el) => getComputedStyle(el).getPropertyValue('--rv-accent')") == theme_name, f"{w}px: o tema do app igual ({theme_name.strip()})")
    await sheet.screenshot(path=f"{SHOTS}/rvc-{w}-dequem.png")
    await a.evaluate("(el) => el._closeSheet()"); await pg.wait_for_timeout(300)
    check(not errs, f"{w}px: sem erros na página {errs[:2]}")
    await pg.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        await screen(b, 390, False)
        # o arquivo para a CronologIA: os cômodos com a cor (o Escritório, sem)
        item_list = (presence().get("comodos") or {}).get("lista") or []
        check([(c["id"], c.get("cor")) for c in item_list] == [("cozinha", "laranja"), ("quarto", "azul"), ("escritorio", None)], f"integracao.json: comodos.lista com a cor ({item_list})")
        await screen(b, 1280, True)
        await b.close()

try: asyncio.run(main())
finally:
    app.kill(); fake.kill(); inv.shutdown()
print(f"{passed} checks passed" + (f", FAILED: {failed}" if failed else ""))
