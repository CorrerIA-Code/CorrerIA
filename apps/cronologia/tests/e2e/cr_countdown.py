# CronologIA: os dias que faltam, com o navegador, no celular (390 e 320 px) e no computador: a chave nas Opções, a janela das figuras de dentro do
# compromisso, o cartão do Agora, o dia da festa, a Tela cheia e o Parar com o Desfazer. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
CAL = "calendar.pessoal"
st = Stack("crcontagem", data={"app": {}})
st.create(CAL, {"summary": "Viagem para a praia com a família toda", "dtstart": day(12), "dtend": day(19)})
st.create(CAL, {"summary": "Aniversário do Davi", "dtstart": f"{day(0)}T23:30:00", "dtend": f"{day(0)}T23:50:00"})
st.create(CAL, {"summary": "Show na praça", "dtstart": f"{day(45)}T20:00:00", "dtend": f"{day(45)}T22:00:00"})
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"
OPENS = """async (e, nome) => { const [de, ate] = [new Date(), new Date(Date.now() + 60 * 86400000)];
  for (let i = 0; i < 40; i++) { e._store.ensure(de, ate); const ev = e._store.query(de, ate).find((x) => x.summary === nome); if (ev) return void e._openEvent(ev); await new Promise((r) => setTimeout(r, 100)); } }"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, theme_name) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"), (1280, 800, "dark"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=theme_name, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            await ctx.add_init_script("Element.prototype.requestFullscreen = () => Promise.resolve();")
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); dialog = a.locator(".sheet")
            async def photo(name, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(300); await A.screenshot(path=f"{SP}/shots/crcontagem-{name}-{w}-{theme_name}.png")
                check(not await A.evaluate(WIDE), f"{w} px: {name} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            if n == 0:
                await a.evaluate(OPENS, "Viagem para a praia com a família toda"); await dialog.wait_for()
                check(await dialog.locator("#contar").count() == 0, "desligado, sem o botão")
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
                await a.evaluate("(e) => e._go('/config/opcoes')"); await A.wait_for_timeout(700)
                sw = a.locator("input[aria-label='Contar os dias']")
                check(not await sw.is_checked(), "a chave desligada de início")
                await sw.locator("xpath=..").click()
                await wait_for(lambda: st.stored()["app"].get("contagem_on") is True, "a chave ligada")
                await photo("opcoes", sw)
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(500)
                for name, fig in (("Viagem para a praia com a família toda", "Praia"), ("Aniversário do Davi", "Aniversário"), ("Show na praça", "Show")):
                    await a.evaluate(OPENS, name); await dialog.locator("#contar").wait_for()
                    if fig == "Praia": await photo("ficha-antes", dialog.locator("#contar"))
                    await dialog.locator("#contar").click()
                    is_marked = dialog.locator("[role='radio'][aria-checked='true']"); await is_marked.wait_for()
                    check(await txt(is_marked) == fig, f"{name}: a figura do nome ({await txt(is_marked)})")
                    if fig == "Praia":
                        await photo("figuras"); await photo("figuras-fim", dialog.get_by_role("button", name="Contar os dias"))
                    await dialog.get_by_role("button", name="Contar os dias").click()
                    await wait_for(lambda: any(x["nome"] == name for x in st.stored()["contagens"].values()), f"{name}: contando")
                    await A.wait_for_timeout(500)
                    if fig == "Praia":
                        check("Mudar a contagem" in await txt(dialog), "a ficha mostra que conta"); await photo("ficha")
                    await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
            else:
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(700)
            c = a.locator("#contagem-agora"); await c.wait_for()
            rows = c.locator(".conta-linha")
            ts = [await txt(x) for x in await rows.all()]
            check(len(ts) == 3 and ts[0].endswith("É hoje!") and ts[1].endswith("12 dias") and ts[2].endswith("45 dias"), f"{w} px: da mais perto para a mais longe ({ts})")
            cx = [await x.bounding_box() for x in await c.locator(".conta-n").all()]
            check(len({round(x["x"] + x["width"]) for x in cx}) == 1, f"{w} px: os números alinhados à direita ({[round(x['x'] + x['width']) for x in cx]})")
            check(all([await x.evaluate("(e) => e.scrollWidth <= e.clientWidth + 1") for x in await rows.all()]), f"{w} px: nada cortado na linha")
            await photo("agora", rows.last)
            if w >= 1100:
                await a.evaluate("(e) => e._setFull(true)"); await A.wait_for_timeout(900)
                pn = a.locator("#contagem-painel"); await pn.wait_for()
                cs = [await x.bounding_box() for x in await pn.locator(".pn-conta").all()]
                check(len(cs) == 3 and len({round(x["y"]) for x in cs}) == 1 and len({round(x["height"]) for x in cs}) == 1, f"{theme_name}: a faixa da Tela cheia numa linha, na mesma altura ({cs})")
                await photo("cheia")
                await a.evaluate("(e) => e._setFull(false)"); await A.wait_for_timeout(500)
            # o toque abre o compromisso; no último, o Parar e o Desfazer
            await a.locator("#contagem-agora .conta-linha").nth(2).click(); await dialog.wait_for(); await A.wait_for_timeout(400)
            check("Show na praça" in await txt(dialog), f"{w} px: o toque abre o compromisso")
            if n == 3:
                await dialog.locator("#contar").click(); await A.wait_for_timeout(400)
                ys = [round((await x.bounding_box())["y"]) for x in await dialog.locator(".sheet-actions .btn").all()]
                check(len(ys) == 2 and len(set(ys)) == 1, f"a lixeira e o Salvar lado a lado ({ys})")
                await photo("mudar")
                await dialog.get_by_role("button", name="Parar de contar").click()
                await wait_for(lambda: len(st.stored()["contagens"]) == 2, "parou")
                await a.get_by_role("button", name="Desfazer").click()
                await wait_for(lambda: len(st.stored()["contagens"]) == 3, "o Desfazer traz de volta")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
