# CronologIA 1.250.0: o Achar um horário livre e o Mandar, com o navegador, no celular (390 e 320 px) e no computador: as chaves nas Opções, os três
# horários, o evento preenchido, a mensagem do WhatsApp e as observações. Tudo inventado.
import os, re, sys, asyncio, datetime, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
quando = lambda n, h=15: f"{dia(n)}T{h:02d}:00:00"
CAL = "calendar.pessoal"
# a pessoa Ana, com o calendário dela
st = Stack("crcombinar", data={"app": {"people": {"Ana": {"cal": CAL}}}})
st.create(CAL, {"summary": "Aniversário do Davi", "dtstart": quando(20), "dtend": quando(20, 19), "location": "Rua das Flores, 12", "description": "Levar roupa de banho"})
for n in range(1, 15): st.create(CAL, {"summary": "Curso", "dtstart": quando(n, 18), "dtend": quando(n, 20)})
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, tema) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); janela = a.locator(".sheet")
            async def foto(nome, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(300); await A.screenshot(path=f"{SP}/shots/crcombinar-{nome}-{w}.png")
                check(not await A.evaluate(LARGA), f"{w} px: {nome} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            if n == 0:
                await a.evaluate("(e) => e._go('/config/opcoes')"); await A.wait_for_timeout(700)
                for nome, chave in (("Achar um horário livre", "horario_livre"), ("Mandar para quem é de fora", "mandar_on")):
                    sw = a.locator(f"input[aria-label='{nome}']")
                    check(not await sw.is_checked(), f"{nome}: desligado de início")
                    await sw.locator("xpath=..").click()
                    await wait_for(lambda: st.stored()["app"].get(chave) is True, f"{nome}: ligado")
                await foto("opcoes", a.locator("input[aria-label='Achar um horário livre']"))
            # o Adicionar: o botão no Horário, a janela, os três horários e a volta
            await a.evaluate("(e) => e._openForm({})"); await janela.wait_for(); await A.wait_for_timeout(400)
            await janela.locator(".ev-title-input").fill("Jantar")
            bt = janela.locator("#horario-livre")
            await foto("evento", bt); await bt.click()
            ops = janela.locator(".livre-op"); await ops.first.wait_for()
            check("Ana" in await txt(janela) and await ops.count() == 3, f"{w} px: três horários")
            await janela.get_by_role("radio", name="2 horas").click()
            await janela.get_by_role("radio", name="Semana que vem").click()
            await janela.get_by_role("radio", name="Noite").click(); await A.wait_for_timeout(500)
            t = await txt(ops.first)
            check("20:00 – 22:00" in t, f"{w} px: depois do Curso ({t})")
            await foto("livre")
            await foto("livre-fim", janela.locator(".livre-lista .field-hint").last)
            await janela.get_by_role("radio", name="Outra semana").click(); await A.wait_for_timeout(300)
            await foto("livre-outra", janela.locator("date-pick"))
            await janela.get_by_role("radio", name="Semana que vem").click(); await A.wait_for_timeout(400)
            await ops.first.click(); await A.wait_for_timeout(500)
            f = await a.evaluate("(e) => [e._sheet, e._form.start, e._form.end, e._form.title]")
            check(f == ["form", "20:00", "22:00", "Jantar"], f"{w} px: o evento volta preenchido ({f})")
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # o Mandar
            await a.evaluate("""async (e) => { const [de, ate] = [new Date(), new Date(Date.now() + 40 * 86400000)];
              for (let i = 0; i < 40; i++) { e._store.ensure(de, ate); const ev = e._store.query(de, ate).find((x) => x.summary === 'Aniversário do Davi'); if (ev) return void e._openEvent(ev); await new Promise((r) => setTimeout(r, 200)); } }""")
            await janela.locator("#mandar").wait_for(); await foto("ficha", janela.locator("#mandar"))
            await janela.locator("#mandar").click(); zap = janela.locator("a.btn", has_text="WhatsApp"); await zap.wait_for()
            async def msg(): return urllib.parse.unquote((await zap.get_attribute("href")).split("?text=")[1])
            check("*Aniversário do Davi*" in await msg() and "Rua das Flores, 12" in await msg() and re.search(r"calendar\.google\.com", await msg()), f"{w} px: a mensagem no link do WhatsApp")
            check("Levar roupa" not in await msg(), f"{w} px: sem as observações")
            await janela.locator("input[aria-label='Com as observações']").locator("xpath=..").click(); await A.wait_for_timeout(200)
            check("Levar roupa de banho" in await msg(), f"{w} px: com as observações, quando a pessoa marca")
            await foto("mandar")
            ys = [round((await x.bounding_box())["y"]) for x in await janela.locator(".sheet-actions .btn").all()]
            check(len(ys) == 2 and len(set(ys)) == 1, f"{w} px: o Copiar e o WhatsApp lado a lado ({ys})")
            await janela.get_by_role("button", name="Voltar").click(); await A.wait_for_timeout(500)
            check(await a.evaluate("(e) => e._sheet") == "event", f"{w} px: o Voltar volta para o evento")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
