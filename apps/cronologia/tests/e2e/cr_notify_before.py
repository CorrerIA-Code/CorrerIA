# CronologIA: Avisar antes in the event window (the ready ones, Outro, whole day, who gets it), the alert reaching the phone, the fact on the sheet,
# Bate com, Avisar quando outra pessoa mudar in Opções and Tocar no silencioso in a medicine
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright
from more_lib import open_more

now = datetime.datetime.now()
today = datetime.date.today()
D = lambda n: (today + datetime.timedelta(days=n)).isoformat()
FREE = 4 if (today + datetime.timedelta(days=3)).weekday() == 3 else 3  # not a Thursday: the fake house has Dentista at 15:00 that day
T = lambda n, h, m=0: f"{D(n)}T{h:02d}:{m:02d}:00-03:00"
P, C = "calendar.pessoal", "calendar.casa"
st = Stack("crav7", data={"app": {"people": {"Davi": {"cal": P}, "Aurora": {"cal": False}}, "default_calendar": P}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-aurora", "CRONOLOGIA_DEV_USER_NAME": "Aurora"})
def notes(pred): return [n for n in st.notifications() if pred(n)]
def do(name): return st.events(P, T(-2, 0), T(40, 0), name)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2, color_scheme="light", has_touch=True)
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); errs = []
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(URL); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app"); sheet = a.locator(".sheet")
        field = sheet.locator(".field[data-f=avisar]")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def marked(): return await txt(field.locator(".pick.on"))
        async def did_close(): return await sheet.count() == 0
        async def new_item(name, **f):
            await a.locator(".tab.fab").click(); await A.wait_for_timeout(500)
            await sheet.locator(".ev-title-input").fill(name)
            if f: await a.evaluate("(e, f) => e._setForm(f)", f)
            await A.wait_for_timeout(300)
        async def save(button="Adicionar"):
            await sheet.locator(".btn.primary", has_text=button).click()

        # Opções: off at first; turned on here
        await a.locator(".tab", has_text="Mais").click(); await A.wait_for_timeout(400)
        await open_more(a, "Opções"); await A.wait_for_timeout(500)
        dashboard = a.locator("#avisos-agenda")
        key = dashboard.locator("input[type=checkbox]")
        check(not await key.is_checked(), "Avisar quando outra pessoa mudar starts off")
        await dashboard.scroll_into_view_if_needed()
        await dashboard.screenshot(path=f"{SP}/shots/crav7-opcoes.png")
        await dashboard.locator(".switch").click()
        await wait_for(lambda: st.stored()["app"].get("agenda_mudou") is True, "turned on")

        # a new event: no alert at first, 1 hora, who gets it
        await a.locator(".tab", has_text="Calendário").click(); await A.wait_for_timeout(500)
        await new_item("Consulta", date=D(FREE), start="15:00", end="16:00")
        check(await marked() == "Não", "starts with no alert")
        await field.locator(".pick", has_text="1 hora").click()
        check("Chega no celular de Davi." in await txt(field), f"says who gets it ({await txt(field)!r})")
        await field.scroll_into_view_if_needed()
        await A.screenshot(path=f"{SP}/shots/crav7-campo.png")
        wid = await field.locator(".pick").evaluate_all("(l) => l.map((x) => [Math.round(x.getBoundingClientRect().width), Math.round(x.getBoundingClientRect().height)])")
        queue = await field.evaluate("(e) => { const r = e.querySelector('.chip-row').getBoundingClientRect(); return [...e.querySelectorAll('.pick')].filter((x) => Math.abs(x.getBoundingClientRect().right - r.right) < 1.5).length; }")
        check({h for _, h in wid} == {50} and queue == 2, f"three and two, up to the edge of the field ({wid}, {queue})")
        await field.locator(".pick", has_text="Outro").click()
        await field.locator("input").fill("2"); await A.wait_for_timeout(200)
        check(await marked() == "Outro" and await field.locator("input").input_value() == "2", "Outro: 2 horas")
        await field.scroll_into_view_if_needed(); await A.screenshot(path=f"{SP}/shots/crav7-outro.png")
        await field.locator("input").fill("99"); await A.wait_for_timeout(200)
        check("De 1 a 72 horas" in await txt(field), "out of the range: says it")
        await save(); await A.wait_for_timeout(400)
        check(await sheet.count() == 1 and "Avisar antes: de 1 a 72 horas" in await txt(a.locator(".toast")), "and does not save")
        await field.locator("input").fill("2"); await save()
        await wait_for(did_close, "saved")
        uid = do("Consulta")[0]["uid"]
        await wait_for(lambda: st.stored().get("avisar", {}).get(f"{P}|{uid}", {}).get("min") == 120, "2 hours kept with the event")
        check("Avisar" not in (do("Consulta")[0].get("description") or ""), "nothing written in the event of the person")
        await wait_for(lambda: notes(lambda n: n["title"].endswith("Aurora adicionou Consulta")), "Davi is told: Aurora added it", tries=110)
        check({n["service"] for n in notes(lambda n: "adicionou Consulta" in n["title"])} == {"mobile_app_celular_do_davi"}, "only on Davi's phone")

        # the sheet says it; Editar opens marked; Bate com
        await a.locator(".seg.compact button", has_text="Lista").click(); await A.wait_for_timeout(900)
        await a.locator(".panel.agenda .ev-row", has_text="Consulta").first.click(); await A.wait_for_timeout(500)
        check("Avisa 2 horas antes" in await txt(sheet), f"on the sheet ({await txt(sheet)!r})")
        await A.screenshot(path=f"{SP}/shots/crav7-ficha.png")
        await sheet.locator(".btn", has_text="Editar").click(); await A.wait_for_timeout(500)
        check(await marked() == "Outro" and await field.locator("input").input_value() == "2", "Editar opens with it")
        await field.locator(".pick", has_text="1 dia").click()
        await save("Salvar"); await wait_for(did_close, "saved again")
        await wait_for(lambda: st.stored()["avisar"][f"{P}|{uid}"]["min"] == 1440, "now one day before")
        await new_item("Natação", date=D(FREE), start="15:30", end="16:30"); await A.wait_for_timeout(900)
        matches = sheet.locator("[data-bate]")
        await wait_for(lambda: matches.count(), "the hint is there")
        check(await txt(matches) == "Bate com Consulta, 15:00", f"Bate com ({await txt(matches)!r})")
        await matches.scroll_into_view_if_needed(); await A.screenshot(path=f"{SP}/shots/crav7-bate.png")
        # whole day: No dia, 1 dia, Outro
        await field.locator(".pick", has_text="10 minutos").click()
        await sheet.locator(".switch", has=A.locator("[aria-label='Dia todo']")).click(); await A.wait_for_timeout(300)
        check(await marked() == "No dia" and "Chega às 9h no celular de Davi." in await txt(field), f"whole day ({await txt(field)!r})")
        check(await matches.count() == 0, "a whole day does not clash")
        await field.scroll_into_view_if_needed(); await A.screenshot(path=f"{SP}/shots/crav7-dia.png")
        await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(500)
        leave = a.locator(".leave-backdrop button", has_text="Descartar")
        if await leave.count(): await leave.first.click()
        await wait_for(did_close, "closed without saving")

        # the alert itself: an event 11 minutes from now, 10 minutes before
        when = (datetime.datetime.now() + datetime.timedelta(minutes=11, seconds=5))
        if when.date() == today and (when + datetime.timedelta(minutes=40)).date() == today:
            end = when + datetime.timedelta(minutes=30)
            await new_item("Dentista", date=D(0), start=f"{when:%H:%M}", end=f"{end:%H:%M}", location="Clínica Boa Vista", avisar=10)
            await save(); await wait_for(did_close, "Dentista added")
            await wait_for(lambda: notes(lambda n: n["title"].endswith("📅 Dentista")), "10 minutes before, the phone gets it", tries=400)
            n = notes(lambda n: n["title"].endswith("📅 Dentista"))
            check([x["service"] for x in n] == ["mobile_app_celular_do_davi"] and n[0]["message"] == f"Hoje às {when:%H:%M} · Clínica Boa Vista", f"once, with the hour and the place ({n})")

        # a medicine: Tocar no silencioso in Opções
        await a.locator(".tab.fab").click(); await A.wait_for_timeout(400)
        await sheet.locator(".model", has_text="Remédio").click(); await A.wait_for_timeout(400)
        op = sheet.locator(".field[data-f=opcoes]")
        await op.scroll_into_view_if_needed()
        await op.locator(".switch").first.click(); await A.wait_for_timeout(300)
        check(await op.locator("input[type=checkbox]").first.is_checked() and await a.evaluate("(e) => e._form.alto === true"), "Tocar no silencioso turned on")
        await op.scroll_into_view_if_needed(); await A.screenshot(path=f"{SP}/shots/crav7-remedio.png")
        # narrow and wide
        await sheet.locator(".model", has_text="Compromisso").click(); await A.wait_for_timeout(300)
        for w in (320, 1280):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(await a.evaluate("(e) => { const s = e.renderRoot.querySelector('.sheet'); return s.scrollWidth <= s.clientWidth + 1; }"), f"{w}px: nothing past the width")
            rows = await field.locator(".pick").evaluate_all("(l) => new Set(l.map((x) => Math.round(x.getBoundingClientRect().top))).size")
            check(rows == (3 if w == 320 else 1), f"{w}px: {rows} line(s) of buttons")
            await field.scroll_into_view_if_needed(); await A.screenshot(path=f"{SP}/shots/crav7-{w}.png")
        check(not errs, f"no page errors {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
