# CronologIA 1.221.0: two people editing the same event: Salvar asks when another one changed or deleted it meanwhile, the Back of the phone goes back to what was typed, and nothing is asked when nothing changed.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
D = lambda n: (today + datetime.timedelta(days=n)).isoformat()
T = lambda n, h, m=0: f"{D(n)}T{h:02d}:{m:02d}:00-03:00"
P, C = "calendar.pessoal", "calendar.casa"
st = Stack("crmu")
def evs(cal, name, a=-20, z=40): return st.events(cal, T(a, 0), T(z, 0), name)
def another(cal, ev, **change):
    """Another person changes the event, straight in Home Assistant."""
    new_item = {"summary": ev["summary"], "dtstart": ev["start"], "dtend": ev["end"], "description": ev.get("description", ""), "location": ev.get("location", ""), **change}
    m = st._ws({"type": "calendar/event/update", "entity_id": cal, "uid": ev["uid"], "event": new_item})
    assert m.get("success"), m

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2, color_scheme="light", has_touch=True)
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); errs = []
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(URL); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app"); sheet = a.locator(".sheet"); title = sheet.locator(".ev-title-input")
        opts = sheet.locator(".imp-opt")
        async def hdr(): return " ".join((await sheet.locator(".sheet-head h3").inner_text()).split()) if await sheet.count() else ""
        async def did_close(): return await sheet.count() == 0
        async def question(): return "mudou" in await hdr() or "saiu do" in await hdr()
        rows = lambda name: a.locator(".panel.agenda .ev-row", has_text=name)
        async def edit(name):
            await rows(name).first.click(); await A.wait_for_timeout(400)
            await sheet.locator(".btn", has_text="Editar").click(); await A.wait_for_timeout(400)
        async def save():
            await sheet.locator(".btn.primary", has_text="Salvar").click(); await A.wait_for_timeout(700)
        await a.locator(".tab", has_text="Calendário").click(); await A.wait_for_timeout(400)
        await a.locator(".seg.compact button", has_text="Lista").click(); await A.wait_for_timeout(900)

        # nothing changed meanwhile: nothing is asked (one with an hour, one of all day, one that repeats, and one of each model)
        for name in ["Cinema", "Aniversário da Ana", "Corrida no parque", "Conta de luz", "Trocar o filtro de água"]:
            if not await rows(name).count():
                check(False, f"{name} on the list"); continue
            await edit(name); await save()
            check(not await question(), f"{name}: saved with nothing changed, no question ({await hdr()!r})")
            if await sheet.count():  # one that repeats asks which ones
                await opts.first.click()
            await wait_for(did_close, f"{name}: the window closed")
            await A.wait_for_timeout(400)

        # another person changed it: the question says what; Back goes to the form with what was typed
        cinema = evs(P, "Cinema")[0]
        await edit("Cinema"); await title.fill("Cinema às 21h")
        another(P, cinema, summary="Cinema (Ana comprou)", location="Shopping Sul")
        await save()
        check(await hdr() == "Este compromisso mudou" and "Outra pessoa mudou o nome e o local com a sua janela aberta." in await sheet.inner_text(), f"asks ({await hdr()!r})")
        await A.screenshot(path=f"{SP}/shots/crmu-mudou.png")
        check(evs(P, "Cinema")[0]["summary"] == "Cinema (Ana comprou)", "nothing saved yet")
        await A.go_back(); await A.wait_for_timeout(500)
        check(await title.input_value() == "Cinema às 21h", "the Back of the phone: the form, with what was typed")
        await save(); await sheet.locator(".icon-btn[aria-label='Voltar']").click(); await A.wait_for_timeout(500)
        check(await title.input_value() == "Cinema às 21h", "the arrow too")
        await save(); await opts.filter(has_text="Salvar o meu").click()
        await wait_for(lambda: [e["summary"] for e in evs(P, "Cinema")] == ["Cinema às 21h"], "Salvar o meu: mine is saved")
        await wait_for(did_close, "and the window closes")
        await A.wait_for_timeout(500)
        check(not await A.evaluate("() => !!(history.state && (history.state.rvSheet || history.state.rvSub))"), "no entry of a window left in the history")

        # Ver o novo: the window of the event as it is now
        await A.wait_for_timeout(600)
        cinema = evs(P, "Cinema")[0]
        await edit("Cinema"); await title.fill("Cinema às 22h")
        another(P, cinema, summary="Cinema na sexta")
        await save(); await opts.filter(has_text="Ver o novo").click(); await A.wait_for_timeout(500)
        check(await title.input_value() == "Cinema na sexta", "Ver o novo: the new one in the window")
        await A.go_back()
        await wait_for(did_close, "Back closes it, with nothing to lose")
        check(await a.locator(".panel.agenda").count() == 1 and evs(P, "Cinema")[0]["summary"] == "Cinema na sexta", "still on the calendar, the new one kept")

        # one that repeats: first the question, then which ones
        pill_el = [e for e in evs(P, "Pilates") if e["start"][:10] == D(0)][0]
        await A.wait_for_timeout(500)
        await edit("Pilates"); await title.fill("Pilates com o Beto")
        another(P, pill_el, dtstart=T(-14, 9), dtend=T(-14, 10), rrule="FREQ=WEEKLY", location="Studio novo")
        await save()
        check(await question(), "one that repeats: asks too")
        await opts.filter(has_text="Salvar o meu").click(); await A.wait_for_timeout(500)
        check((await hdr()).startswith("Mudar compromisso"), f"then which ones ({await hdr()!r})")
        await opts.first.dblclick()
        await wait_for(lambda: [e["start"][:10] for e in evs(P, "Pilates com o Beto")] == [D(0)], "Só este: only today's, once, even with two taps")
        await wait_for(did_close, "and the window closes")

        # deleted meanwhile: add it again, or see the day
        await A.wait_for_timeout(600)
        cinema = evs(P, "Cinema")[0]
        await edit("Cinema"); await title.fill("Cinema de novo")
        st._ws({"type": "calendar/event/delete", "entity_id": P, "uid": cinema["uid"]})
        await save()
        check(await hdr() == "Este compromisso saiu do calendário", f"deleted by another person ({await hdr()!r})")
        await A.screenshot(path=f"{SP}/shots/crmu-saiu.png")
        await opts.filter(has_text="Adicionar de novo").click()
        await wait_for(lambda: [e["summary"] for e in evs(P, "Cinema")] == ["Cinema de novo"], "Adicionar de novo: created with what was typed")
        await wait_for(did_close, "and the window closes")
        # the app of the other person on the Google calendar deletes and creates: another uid, and it is still the same event
        await A.wait_for_timeout(600)
        def redoes(cal, ev, **change):
            st._ws({"type": "calendar/event/delete", "entity_id": cal, "uid": ev["uid"]})
            new_item = {"summary": ev["summary"], "dtstart": ev["start"], "dtend": ev["end"], "description": ev.get("description", ""), "location": ev.get("location", ""), **change}
            m = st._ws({"type": "calendar/event/create", "entity_id": cal, "event": new_item})
            assert m.get("success"), m
        cinema = evs(P, "Cinema")[0]
        await edit("Cinema"); await title.fill("Cinema às 20h")
        redoes(P, cinema, summary="Cinema de novo (Beto leva)")
        await save()
        check(await hdr() == "Este compromisso mudou" and "Agora é “Cinema de novo (Beto leva)”" in await sheet.inner_text(), f"deleted and created again: it changed, it is not gone ({await hdr()!r})")
        await opts.filter(has_text="Salvar o meu").click()
        await wait_for(lambda: [e["summary"] for e in evs(P, "Cinema")] == ["Cinema às 20h"], "Salvar o meu: only mine is left")
        await wait_for(did_close, "and the window closes")

        # only one day of one that repeats, deleted meanwhile: add it again makes only that day
        await A.wait_for_timeout(600)
        days = lambda: sorted(e["start"][:10] for e in evs(P, "Corrida no parque", 0))
        before = days()
        await rows("Corrida no parque").nth(1).click(); await A.wait_for_timeout(400)  # the first one is on its own since the beginning
        await sheet.locator(".btn", has_text="Editar").click(); await A.wait_for_timeout(400)
        await title.fill("Corrida no parque com o Beto")
        its = await a.evaluate("(el) => [el._form.uid, el._form.rid, el._form.date]")
        check(bool(its[1]) and its[2] in before, f"the window of one day of it ({its})")
        st._ws({"type": "calendar/event/delete", "entity_id": P, "uid": its[0], "recurrence_id": its[1]})
        await save()
        check(await hdr() == "Este compromisso saiu do calendário" and "Cria só este dia" in await sheet.inner_text(), f"only that day is gone ({await hdr()!r})")
        await opts.filter(has_text="Adicionar de novo").click()
        await wait_for(lambda: [(e["start"][:10], bool(e.get("rrule"))) for e in evs(P, "Corrida no parque com o Beto")] == [(its[2], False)], "Adicionar de novo: only that day, with no repetition")
        check(days() == before and len(set(before)) == len(before) >= 4, f"every day once, as before ({len(before)})")
        await wait_for(did_close, "and the window closes")
        check(not errs, f"no page errors {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
