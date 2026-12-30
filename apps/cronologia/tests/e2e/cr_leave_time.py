# CronologIA: Hora de sair: the card in Integrações (without and with the EconomIA), the choice under the Local (the place Google found, Outro, the
# error), the countdown and the alert reaching the phone, the fact on the sheet, narrow and wide. Everything invented.
import os, sys, asyncio, datetime, json, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

P = "calendar.pessoal"
KEY = "k" * 40
minutes_count, requests = [35], []
class Economia(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["content-length"])))
        requests.append((self.path, self.headers.get("x-app"), self.headers.get("authorization") == f"Bearer {KEY}", d))
        st, r = (400, {"erro": "O Google não achou este lugar. Escreva o Local com a rua, o número e a cidade."}) if d["local"] == "perto" else (200, {"lugar": "Clínica Boa Vista", "endereco": "Rua das Flores, 120, Centro", "lat": -26.0, "lon": -48.0, **({} if d.get("so_lugar") else {"minutos": minutes_count[0], "sem_transito": 25, "km": 14.2})})
        b = json.dumps(r).encode()
        self.send_response(st); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
echo = ThreadingHTTPServer(("127.0.0.1", 0), Economia)
threading.Thread(target=echo.serve_forever, daemon=True).start()
st = Stack("crsair", data={"app": {"people": {"Davi": {"cal": P}}, "default_calendar": P}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
def economia():
    os.makedirs(f"{st.dir}/share/economia", exist_ok=True)
    Path(f"{st.dir}/share/economia/integracao.json").write_text(json.dumps({"app": "economia", "url": f"http://127.0.0.1:{echo.server_port}", "ip_url": "", "chave": KEY, "compras_de": [], "sair": "/api/integracao/sair"}))
def notes(t): return [n for n in st.notifications() if t in (n.get("title") or "")]
now = datetime.datetime.now()
def at(m): return (datetime.datetime.now() + datetime.timedelta(minutes=m)).replace(microsecond=0)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def page(w, h, theme_name="light"):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=theme_name, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            return A, A.locator("cronologia-app")
        A, a = await page(390, 844)
        sheet = a.locator(".sheet"); field = sheet.locator(".field[data-f=sair]"); card = a.locator("#sair"); local = sheet.locator("textarea[aria-label=Local]")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(500)
        async def photo(name, loc=None, pg=None):
            if loc is not None: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crsair-{name}.png")
        async def did_close(): return await sheet.count() == 0
        async def new_item(name, when):
            await a.locator(".tab.fab").click(); await A.wait_for_timeout(500)
            await sheet.locator(".ev-title-input").fill(name)
            end = when + datetime.timedelta(minutes=30)
            await a.evaluate("(e, f) => e._setForm(f)", {"date": f"{when:%Y-%m-%d}", "endDate": f"{end:%Y-%m-%d}" if end.date() > when.date() else "", "start": f"{when:%H:%M}", "end": f"{end:%H:%M}"}); await A.wait_for_timeout(300)

        # without the EconomIA sharing: the way there, no switch, no choice
        await goes("/config/integracoes"); await card.wait_for()
        check("O trânsito vem do EconomIA. Lá, ligue Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA." in await txt(card) and await card.locator("input").count() == 0, "without the EconomIA: the way there")
        await photo("sem-economia", card)
        economia(); await A.reload(); await A.wait_for_timeout(1500)
        st.create(P, {"summary": "Mercado", "dtstart": f"{at(300):%Y-%m-%dT%H:%M:%S}", "dtend": f"{at(330):%Y-%m-%dT%H:%M:%S}"})  # the index is made again
        await goes("/config/integracoes")
        await wait_for(lambda: card.locator("input").count(), "with it, the switch", tries=160)
        check(not await card.locator("input").is_checked(), "off from the start")
        await a.locator(".tab.fab").click(); await A.wait_for_timeout(500)
        check(await local.count() == 0 and await field.count() == 0, "off: nothing new in the window")
        await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await wait_for(did_close, "closed")
        await goes("/config/integracoes")
        await card.locator(".switch").click()
        await wait_for(lambda: st.stored()["app"].get("sair_on") is True, "turned on")
        await photo("cartao", card)

        # the window: Local, the choices, the place
        await goes("/calendario")
        dent = at(56)
        await new_item("Dentista", dent)
        check(await local.count() == 1 and await field.count() == 0, "on: the Local shows; the choice waits for a place")
        await local.fill("perto"); await field.wait_for()
        check(await txt(field.locator(".pick.on")) == "Não", "starts at Não")
        await field.locator(".pick", has_text="Na hora").click()
        await wait_for(lambda: field.locator("[data-lugar]", has_text="O Google não achou este lugar.").count(), "a place not found: says what to write")
        await photo("nao-achou", field)
        await local.fill("Clínica Boa Vista"); await local.blur()
        await wait_for(lambda: field.locator("[data-lugar]", has_text="Clínica Boa Vista · Rua das Flores, 120, Centro").count(), "the place Google found, to check")
        check("Chega no celular de Davi." in await txt(field), f"and who gets it ({await txt(field)!r})")
        check(requests[-1] == ("/api/integracao/sair", "CronologIA", True, {"local": "Clínica Boa Vista", "so_lugar": True}), f"only the Local goes ({requests[-1]})")
        await photo("campo", field)
        for w, rows in ((320, 2), (390, 2)):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            has = await field.locator(".pick").evaluate_all("(l) => new Set(l.map((x) => Math.round(x.getBoundingClientRect().top))).size")
            clipped = await field.locator(".pick span").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
            check(has == rows and clipped == 0 and await a.evaluate("(e) => { const s = e.renderRoot.querySelector('.sheet'); return s.scrollWidth <= s.clientWidth + 1; }"), f"{w}px: {has} lines, {clipped} cut")
            if w == 320: await photo("320", field)
        await sheet.locator(".btn.primary", has_text="Adicionar").click(); await wait_for(did_close, "added")
        uid = lambda n: st.events(P, f"{now:%Y-%m-%dT00:00:00-03:00}", f"{now + datetime.timedelta(days=3):%Y-%m-%dT00:00:00-03:00}", n)[0]["uid"]
        await wait_for(lambda: st.stored().get("sair", {}).get(f"{P}|{uid('Dentista')}", {}).get("min") == 0, "kept with the event")

        # leaving in about 20 minutes: the countdown on the locked screen
        await wait_for(lambda: notes("Saia às"), "the countdown arrives", tries=160)
        n = notes("Saia às")[0]; leaves = dent.replace(second=0) - datetime.timedelta(minutes=35)
        check(n["title"].endswith(f"🚗 Saia às {leaves:%H:%M}: Dentista") and n["message"] == "35 minutos até Clínica Boa Vista" and n["service"] == "mobile_app_celular_do_davi", f"the hour, the time and the phone ({n})")
        check(n["data"]["live_update"] is True and n["data"]["when"] == int(leaves.timestamp()), "counts down to the hour of leaving")
        await goes("/calendario"); await a.locator(".seg button", has_text="Lista").first.click(); await A.wait_for_timeout(900)
        await a.locator(".panel.agenda .ev-row", has_text="Dentista").first.click(); await A.wait_for_timeout(500)
        check(f"Saia às {leaves:%H:%M} · 35 minutos de carro" in await txt(sheet), f"on the sheet ({await txt(sheet)!r})")
        await photo("ficha")
        await sheet.locator(".btn", has_text="Editar").click(); await A.wait_for_timeout(500)
        check(await txt(field.locator(".pick.on")) == "Na hora" and "Rua das Flores, 120" in await txt(field), "Editar opens with it, and the place")
        # the traffic got worse: with 10 min antes, it is already the hour
        await field.locator(".pick", has_text="Outro").click(); await field.locator("input").fill("19"); await A.wait_for_timeout(300)
        await photo("outro", field)
        await sheet.locator(".btn.primary", has_text="Salvar").click(); await wait_for(did_close, "saved")
        await wait_for(lambda: notes("Hora de sair"), "the alert of the hour of leaving", tries=700)
        n = notes("Hora de sair")[0]
        arrives = dent.replace(second=0) - datetime.timedelta(minutes=19)
        check(n["message"] == f"35 minutos até Clínica Boa Vista, para chegar às {arrives:%H:%M}." and n["data"]["actions"][0]["uri"].startswith("https://www.google.com/maps/dir/"), f"with the way on the map ({n})")
        await wait_for(lambda: [x for x in st.notifications() if x["message"] == "clear_notification" and x["data"]["tag"].startswith("cronologia-saindo-")], "and the countdown leaves the screen")

        # the computer, dark
        B, a2 = await page(1280, 900, "dark")
        await a2.evaluate("(e) => e._go('/config/integracoes')"); await B.wait_for_timeout(600)
        await photo("pc-cartao", a2.locator("#sair"), B)
        await a2.evaluate("(e) => { e._openForm({}); e._setForm({title: 'Consulta', location: 'Clínica Boa Vista', sair: 120}); e._leaveChangedPlace(); }"); await B.wait_for_timeout(900)
        c2 = a2.locator(".sheet .field[data-f=sair]")
        check(await c2.locator(".pick").evaluate_all("(l) => new Set(l.map((x) => Math.round(x.getBoundingClientRect().top))).size") == 1, "1280px: one line")
        await photo("pc-campo", c2, B)
        check(not errs, f"no page errors {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop(); echo.shutdown()
summary()
