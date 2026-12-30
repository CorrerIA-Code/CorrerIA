# CronologIA: Etiqueta de encostar on a routine and a medicine (Ler agora, Cancelar, Tirar with Desfazer, the touch that marks) and Levar para o
# médico (who, how far back, the prescriptions, the PDF). Invented data.
import os, sys, asyncio, datetime, json, urllib.request, urllib.parse
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

now = datetime.datetime.now()
today = datetime.date.today()
D = lambda n: (today + datetime.timedelta(days=n)).isoformat()
R, C = "calendar.remedios", "calendar.casa"
st = Stack("cret8", data={"app": {"people": {"Davi": {"cal": "calendar.pessoal"}}, "default_calendar": "calendar.pessoal"}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
def tags(): return st.stored().get("etiquetas", {})
def checks(): return st.stored().get("checks", {})
def tap(tag, src="dev_phone_davi"): st.fire("tag_scanned", {"tag_id": tag, "device_id": src})
def notes(p): return [n for n in st.notifications() if p(n)]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2, color_scheme="light", has_touch=True, accept_downloads=True)
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); errs = []
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(URL); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app"); sheet = a.locator(".sheet")
        etq = sheet.locator("[data-etiqueta]")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def did_close(): return await sheet.count() == 0
        async def label(): return await txt(etq.locator(".btn"))
        def label_e(q):
            async def look(): return await label() == q
            return look
        async def photo(name, loc=None):
            if loc is not None: await loc.scroll_into_view_if_needed()
            await A.wait_for_timeout(250); await A.screenshot(path=f"{SP}/shots/cret8-{name}.png")
        async def opens_new(kind):
            await a.locator(".tab.fab").click(); await A.wait_for_timeout(400)
            await sheet.locator(".model", has_text=kind).click(); await A.wait_for_timeout(400)
        async def fits():
            return await a.evaluate("(e) => { const s = e.renderRoot.querySelector('.sheet'); return s.scrollWidth <= s.clientWidth + 1; }")

        # a new routine for today, with a tag read before saving
        await opens_new("Rotina")
        await a.evaluate("(e, f) => e._setForm(f)", {"title": "Molhar a horta", "who": "Davi", "date": D(0), "period": ""})
        await A.wait_for_timeout(200)
        check(await label() == "Ler agora", f"the routine has the tag, unread ({await txt(etq)!r})")
        await photo("rotina", etq)
        await etq.locator(".btn").click()
        await wait_for(label_e("Cancelar"), "waiting for the touch")
        await photo("lendo", etq)
        await etq.locator(".btn").click(); await A.wait_for_timeout(300)
        check(await label() == "Ler agora", "Cancelar gives up")
        await etq.locator(".btn").click(); await A.wait_for_timeout(500)
        tap("tag-horta")
        await wait_for(label_e("Tirar"), "the touch is read")
        check(not checks() and not tags(), "reading marks nothing, and nothing is kept before Adicionar")
        await photo("ligada", etq)
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(did_close, "routine added")
        await wait_for(lambda: [v["nome"] for v in tags().values()] == ["Molhar a horta"], "the tag is kept with the routine")
        await A.wait_for_timeout(5500)  # the same touch read twice is not a new one
        tap("tag-horta")
        await wait_for(lambda: notes(lambda n: n["message"] == "Feita por Davi."), "the touch answers on the phone")
        await wait_for(lambda: any(c.get("by") == "Davi" for c in checks().values()), "and the routine is done by Davi")
        check({n["service"] for n in notes(lambda n: "Molhar a horta" in n["title"])} == {"mobile_app_celular_do_davi"}, "only on the phone that touched")

        # a medicine that exists: right away, without Salvar; the tag of the routine moves here
        await opens_new("Remédio")
        await a.evaluate("(e, f) => e._setForm(f)", {"title": "Gotas da noite", "dose": "10 ml", "who": "Davi", "date": D(0), "times": [f"{now:%H:%M}"], "cal": R})
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(did_close, "medicine added")
        await a.locator(".tab", has_text="Rotinas").click(); await A.wait_for_timeout(700)
        await photo("lista")
        row = a.locator("#cat-remedio .cat-row", has_text="Gotas da noite").first
        await row.click(); await A.wait_for_timeout(500)
        ed = sheet.locator(".btn", has_text="Editar")
        if await ed.count(): await ed.first.click(); await A.wait_for_timeout(500)
        check("a dose" in await txt(etq), f"the medicine says dose ({await txt(etq)!r})")
        await etq.locator(".btn").click(); await A.wait_for_timeout(500)
        tap("tag-horta")
        await wait_for(label_e("Tirar"), "read by the medicine")
        check("antes era de Molhar a horta" in await txt(a.locator(".toast")), f"says whose it was ({await txt(a.locator('.toast'))!r})")
        await wait_for(lambda: [v["nome"] for v in tags().values()] == ["Gotas da noite"], "one tag, one item, right away")
        await photo("remedio", etq)
        await etq.locator(".btn").click()
        await wait_for(lambda: not tags(), "Tirar")
        await a.locator(".toast button", has_text="Desfazer").click()
        await wait_for(lambda: list(tags()) == ["tag-horta"], "Desfazer puts it back")
        for w in (320, 1280):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(400)
            check(await fits(), f"{w}px: nothing past the width")
            await photo(f"remedio-{w}", etq)
        await A.set_viewport_size({"width": 390, "height": 844})
        await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(500)
        await wait_for(did_close, "closed: nothing else changed")

        # Levar para o médico, with a prescription in Anexos
        ev = next(e for e in st.events(R, f"{D(-1)}T00:00:00-03:00", f"{D(2)}T00:00:00-03:00", "Gotas"))
        q = urllib.parse.urlencode({"chave": f"{R}|{ev['uid']}", "tipo": "remedio", "rotulo": "receita", "titulo": "Gotas da noite"})
        urllib.request.urlopen(urllib.request.Request(f"{URL.rstrip('/')}/api/anexos?{q}", data=b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", headers={"x-file-name": "receita%20do%20xarope.pdf"}, method="POST")).read()
        bt = a.locator(".btn", has_text="Levar para o médico")
        await photo("botao", bt)
        await bt.click(); await A.wait_for_timeout(900)
        check(await txt(sheet.locator(".sheet-head")) == "Levar para o médico", "the window opens")
        check(await sheet.locator(".btn.primary").is_disabled(), "who first")
        await sheet.locator(".pick.person", has_text="Davi").click(); await A.wait_for_timeout(300)
        check("receita do xarope.pdf" in await txt(sheet), f"the prescription is there ({await txt(sheet)!r})")
        await photo("medico")
        await sheet.locator(".pick", has_text="Outro").click(); await A.wait_for_timeout(200)
        field = sheet.locator("input").first
        await field.fill("999"); await A.wait_for_timeout(200)
        check(await sheet.locator(".btn.primary").is_disabled(), "999 semanas is past the 10 years")
        await field.fill("3"); await A.wait_for_timeout(200)
        await photo("medico-outro")
        async with A.expect_download() as d:
            await sheet.locator("a.btn.primary").click()
        file = await d.value
        await file.save_as(f"{SP}/shots/cret8-folha.pdf")
        body = Path(f"{SP}/shots/cret8-folha.pdf").read_bytes()
        check(file.suggested_filename == f"remedios-davi-{D(0)}.pdf" and body.startswith(b"%PDF-") and b"Gotas da noite" in body, f"the PDF ({file.suggested_filename})")
        for w in (320, 1280):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(400)
            check(await fits(), f"{w}px: the window fits")
            await photo(f"medico-{w}")
        try:
            urllib.request.urlopen(f"{URL.rstrip('/')}/api/folha-medica.pdf?quem=Ninguem&dias=30"); check(False, "nobody has no sheet")
        except urllib.error.HTTPError as err: check(err.code == 404, "nobody has no sheet")
        # in the CorrerIA app for Android (a fake one): it reads and writes by itself, and the touch comes through the site
        await ctx.add_init_script("""window.asked = []; window.CorreriaNfc = { read: (d) => (window.asked.push(d), new Promise((ok) => (window.answer = ok))),
          cancel: () => window.asked.push('cancel'), openSettings: () => window.asked.push('settings') };""")
        await A.set_viewport_size({"width": 390, "height": 844}); await A.goto(URL); await A.wait_for_timeout(1500)
        await opens_new("Rotina")
        await a.evaluate("(e, f) => e._setForm(f)", {"title": "Varrer a varanda", "who": "Davi", "date": D(0), "period": ""})
        check(await label() == "Ler agora", f"in the app ({await txt(etq)!r})")
        await etq.locator(".btn").click(); await A.wait_for_timeout(200)
        for w in (320, 390):
            await A.set_viewport_size({"width": w, "height": 844})
            for state, buttons in (("outra", "Gravar por cima Cancelar"), ("desligado", "Ligar o NFC Cancelar")):
                await A.evaluate("(e) => window.answer({ estado: e })", state); await A.wait_for_timeout(300)
                spoken = " ".join([await txt(x) for x in await etq.locator(".btn").all()])
                check(spoken == buttons and await fits(), f"{w}px, {state}: {spoken!r}")
                await photo(f"app-{state}-{w}", etq)
                await etq.locator(".btn", has_text="Cancelar").click(); await A.wait_for_timeout(200)
                await etq.locator(".btn").click(); await A.wait_for_timeout(200)
        await A.evaluate("() => window.answer({ codigo: 'etiqueta-de-teste-000a' })")
        await wait_for(label_e("Tirar"), "the app wrote the tag")
        check("tag-horta" in (await A.evaluate("() => window.asked"))[0]["known"], "the app knows the tags of this house")
        await sheet.locator(".btn.primary", has_text="Adicionar").first.click()
        await wait_for(lambda: "etiqueta-de-teste-000a" in tags(), "kept with the routine")
        before = len(notes(lambda n: True))
        def pelo_app(n, age=0):
            body = json.dumps({"codigo": "etiqueta-de-teste-000a", "toque": f"toque-de-teste-000{n}", "idade_ms": age}).encode()
            return json.loads(urllib.request.urlopen(urllib.request.Request(f"{URL.rstrip('/')}/api/etiqueta/toque", data=body, headers={"content-type": "application/json"}, method="POST")).read())
        check(pelo_app(1) == {"conhece": True, "titulo": "✅ Varrer a varanda", "frase": "Feita por Davi."}, "the touch marks and answers")
        check(pelo_app(1) == {"conhece": True, "repetido": True}, "only once")
        check(len(notes(lambda n: True)) == before, "the answer is on the screen, not in an alert")
        check(not errs, f"no page errors {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
