# CronologIA: Aparelho on a routine: the list of the house, Marcar sozinha (the gate opens, the routine is done with no points), Lembrar depois
# (hidden until the tap turns off, the notice with Feito), Desfazer. Invented data.
import os, sys, asyncio, datetime, json, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, HA, SP, check, wait_for, summary
from playwright.async_api import async_playwright

D = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
st = Stack("crapa", data={"app": {"people": {"Davi": {"cal": "calendar.pessoal"}}, "default_calendar": "calendar.pessoal"}}, fake_env={"FAKE_APARELHOS": "1"}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
def guardados(): return st.stored().get("aparelhos", {})
def checks(): return st.stored().get("checks", {})
def muda(ei, state):
    urllib.request.urlopen(urllib.request.Request(f"{HA}/dev/sono", data=json.dumps({"entity_id": ei, "state": state}).encode(), headers={"content-type": "application/json"}, method="POST")).read()
def notes(q): return [n for n in st.notifications() if q in n["title"]]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2, color_scheme="light", has_touch=True)
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); errs = []
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(URL); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app"); sheet = a.locator(".sheet")
        apa = sheet.locator("[data-aparelho]")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def fechou(): return await sheet.count() == 0
        async def foto(nome, loc=None):
            if loc is not None: await loc.scroll_into_view_if_needed()
            await A.wait_for_timeout(250); await A.screenshot(path=f"{SP}/shots/crapa-{nome}.png")
        async def cabe():
            return await a.evaluate("(e) => { const s = e.renderRoot.querySelector('.sheet'); return s.scrollWidth <= s.clientWidth + 1 && ![...s.querySelectorAll('.pick span, .btn span')].some((x) => x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).display !== 'inline'); }")
        async def nova(titulo):
            await a.locator(".tab.fab").click(); await A.wait_for_timeout(400)
            await sheet.locator(".model", has_text="Rotina").click(); await A.wait_for_timeout(400)
            await a.evaluate("(e, f) => e._setForm(f)", {"title": titulo, "who": "Davi", "date": D(0), "period": "", "points": 5})
            await A.wait_for_timeout(200)
        async def hoje(): return await a.evaluate("(e) => e._home.routines.filter((r) => !r.done).map((r) => r.summary)")
        async def tem(q): return q in await hoje()

        # Marcar sozinha, chosen before saving
        await nova("Fechar a garagem")
        dobra = sheet.locator("button", has_text="Opções").last
        if not await apa.is_visible(): await dobra.click(); await A.wait_for_timeout(300)
        check("O robô ou a lavadora marca Feito" in await txt(apa), f"the routine has the device, unchosen ({await txt(apa)!r})")
        await foto("rotina", apa)
        await apa.locator(".btn").click()
        await wait_for(lambda: _tem(sheet, "Portão da garagem"), "the devices of the house")
        t = await txt(sheet)
        check("Robô aspirador Termina · Sala" in t and "Portão da garagem Abre · Garagem" in t and "Torneira do jardim Desliga · Jardim" in t, f"each one says what it does ({t!r})")
        await sheet.locator(".btn.primary").click(); await A.wait_for_timeout(300)
        check("Escolha o aparelho" in await txt(a.locator(".toast")), "Salvar asks for the device")
        await foto("janela")
        for w in (320, 1280):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(400)
            check(await cabe(), f"{w}px: nothing past the width")
            await foto(f"janela-{w}")
        await A.set_viewport_size({"width": 390, "height": 844}); await A.wait_for_timeout(300)
        await sheet.locator(".pick", has_text="Portão da garagem").click()
        await sheet.locator(".btn.primary").click(); await A.wait_for_timeout(500)
        check("Quando Portão da garagem abre, marca Feito." in await txt(apa), f"back in the routine ({await txt(apa)!r})")
        check(not guardados(), "nothing is kept before Adicionar")
        await foto("ligado", apa)
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(fechou, "routine added")
        await wait_for(lambda: [(v["nome"], v["id"], v["modo"]) for v in guardados().values()] == [("Fechar a garagem", "cover.portao", "marca")], "kept with the routine")
        await wait_for(lambda: tem("Fechar a garagem"), "to do today")
        muda("cover.portao", "open")
        await wait_for(lambda: [c.get("by") for c in checks().values()] == ["Portão da garagem"], "the gate opened: done by it")
        check(not st.stored().get("score", {}).get("log"), "no points for anyone")

        # a machine with words of its own: the states it has had, and the one that means it is over
        await nova("Dobrar a roupa")
        if not await apa.is_visible(): await dobra.click(); await A.wait_for_timeout(300)
        await apa.locator(".btn").click()
        await wait_for(lambda: _tem(sheet, "Portão da garagem"), "the devices again")
        check("Secadora" not in await txt(sheet), "the dryer is not among the known ones")
        await sheet.locator("button", has_text="Outro aparelho").click()
        await sheet.locator(".pick", has_text="Secadora").click()
        await sheet.locator(".pick", has_text="Roupa seca").click()
        await foto("outro")
        for w in (320, 1280):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(await cabe(), f"{w}px, the states: nothing past the width")
        await A.set_viewport_size({"width": 390, "height": 844}); await A.wait_for_timeout(300)
        await sheet.locator(".btn.primary").click(); await A.wait_for_timeout(500)
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(fechou, "the routine of the dryer added")
        await wait_for(lambda: [v.get("estados") for v in guardados().values() if v["nome"] == "Dobrar a roupa"] == [["Roupa seca"]], "the state is kept")

        # Lembrar depois, on a routine that exists: right away, with Desfazer
        await nova("Recolher a mangueira")
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(fechou, "second routine added")
        await wait_for(lambda: tem("Recolher a mangueira"), "to do today")
        muda("switch.torneira", "on")
        await a.locator(".tab", has_text="Rotinas").click(); await A.wait_for_timeout(700)
        await a.locator(".cat-row", has_text="Recolher a mangueira").first.click(); await A.wait_for_timeout(500)
        ed = sheet.locator(".btn", has_text="Editar")
        if await ed.count(): await ed.first.click(); await A.wait_for_timeout(500)
        if not await apa.is_visible(): await sheet.locator("button", has_text="Opções").last.click(); await A.wait_for_timeout(300)
        await apa.locator(".btn").click()
        await wait_for(lambda: _tem(sheet, "Torneira do jardim"), "the list again")
        await sheet.locator(".pick", has_text="Lembrar depois").click()
        await sheet.locator(".pick", has_text="Torneira do jardim").click(); await A.wait_for_timeout(200)
        await foto("lembrar")
        await sheet.locator(".btn.primary").click(); await A.wait_for_timeout(500)
        await wait_for(lambda: any(v["modo"] == "lembra" for v in guardados().values()), "kept right away")
        check("Quando Torneira do jardim desliga, a rotina aparece." in await txt(apa), "says it")
        async def sumiu(): return not await tem("Recolher a mangueira")
        await wait_for(sumiu, "it leaves the day until the tap turns off")
        await a.locator(".toast button", has_text="Desfazer").click()
        await wait_for(lambda: not any(v["modo"] == "lembra" for v in guardados().values()), "Desfazer")
        await apa.locator(".btn").click(); await A.wait_for_timeout(700)
        await sheet.locator(".pick", has_text="Lembrar depois").click()
        await sheet.locator(".pick", has_text="Torneira do jardim").click()
        await sheet.locator(".btn.primary").click(); await A.wait_for_timeout(500)
        await wait_for(lambda: any(v["modo"] == "lembra" for v in guardados().values()), "chosen again")
        await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(500)
        muda("switch.torneira", "on"); await A.wait_for_timeout(200)
        muda("switch.torneira", "off")
        await wait_for(lambda: tem("Recolher a mangueira"), "the tap turned off: it is to do")
        await wait_for(lambda: [n["message"] for n in notes("Recolher a mangueira")] == ["Torneira do jardim desligou."], "the notice on the phone of Davi")
        ac = (notes("Recolher a mangueira")[0].get("data") or {}).get("actions") or []
        check([x["title"] for x in ac] == ["Feito"], f"with Feito ({ac})")
        st.fire("mobile_app_notification_action", {"action": ac[0]["action"], "device_id": "dev_phone_davi"})
        await wait_for(lambda: "Davi" in [c.get("by") for c in checks().values()], "Feito from the phone, by Davi")
        await a.locator(".cat-row", has_text="Fechar a garagem").first.click(); await A.wait_for_timeout(500)
        check("Marca sozinha quando Portão da garagem abre" in await txt(sheet), f"the event says it ({await txt(sheet)!r})")
        await foto("evento")
        check(not errs, f"no page errors {errs}")
        await b.close()

async def _tem(loc, q): return q in await loc.inner_text()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
