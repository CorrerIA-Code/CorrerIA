# CronologIA: peso, pressão e febre: a opção, o cartão do Agora, o Anotar medida (com Editar, Apagar e Desfazer), a janela com o gráfico, a lista em
# Mais › Família e a folha do médico. Tudo inventado.
import os, sys, asyncio, datetime
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

P = "calendar.pessoal"
now = datetime.datetime.now(datetime.timezone.utc)
at = lambda days: (now - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:00.000Z")
ANA = [{"id": f"p{i}", "t": "peso", "v": round(64.2 - i * 0.31 + (0.4 if i % 3 == 0 else 0), 1), "em": at(84 - i * 7)} for i in range(12)]
ANA += [{"id": f"r{i}", "t": "pressao", "v": 124 + (i * 5) % 14, "w": 78 + (i * 3) % 9, "em": at(20 - i * 4), "de": "cel"} for i in range(5)]
st = Stack("crmedidas", data={"app": {"people": {"Davi": {"cal": P}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato"}, "Ana": {}}, "default_calendar": P}, "medidas": {"Ana": ANA}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"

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
        card, dashboard, options, dialog = a.locator("#medidas-agora"), a.locator("#medidas"), a.locator("#saude-familia"), a.locator(".sheet")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(600)
        async def photo(name, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crmedidas-{name}.png")
        src = lambda n: st.stored().get("medidas", {}).get(n) or []
        async def undoes(): await a.locator(".toast button", has_text="Desfazer").click()

        check(await card.count() == 0, "desligado: nada no Agora")
        await goes("/mais/avisos"); check(await dashboard.count() == 0, "desligado: nada em Família")
        await goes("/config/opcoes"); await options.wait_for()
        await options.locator("label.switch:has(input[aria-label='Peso, pressão e febre'])").click()
        await wait_for(lambda: (st.stored()["app"].get("medidas") or {}).get("on") is True, "ligado")
        await options.locator("label.switch:has(input[aria-label='Trazer do celular ou da balança'])").click()
        await wait_for(lambda: (st.stored()["app"].get("medidas") or {}).get("celular") is True, "e o celular")
        await wait_for(lambda: options.locator("ol.steps li").count(), "os passos")
        await photo("opcoes", options)

        # o Agora: anotar
        await goes("/"); await card.wait_for()
        t = await txt(card)
        check("Ana" in t and "kg" in t and "Davi" not in t, f"a última de cada um ({t!r})")
        await photo("agora", card)
        await card.locator("button", has_text="Anotar medida").click(); await dialog.wait_for()
        check(await dialog.locator(".pick.on", has_text="Davi").count() == 1, "a pessoa que usa já vem marcada")
        await photo("anotar")
        await dialog.locator(".btn.primary").click()
        check(await dialog.locator("#med-v[aria-invalid=true]").count() == 1 and not src("Davi"), "sem o número, não grava")
        await dialog.locator("#med-v").fill("82x,35"); check(await dialog.locator("#med-v").input_value() == "82,35", "só número no campo")
        await dialog.locator(".btn.primary").click()
        await wait_for(lambda: [m["v"] for m in src("Davi")] == [82.35], "o peso, guardado")
        await wait_for(lambda: card.locator(".bill", has_text="82,35").count(), "e no cartão")
        await undoes(); await wait_for(lambda: not src("Davi"), "e o Desfazer")
        await card.locator("button", has_text="Anotar medida").click(); await dialog.wait_for()
        await dialog.locator(".pick", has_text="Mimi").click(); await dialog.locator(".pick", has_text="Pressão").click()
        await dialog.locator("#med-v").fill("12"); await dialog.locator("#med-w").fill("8"); await photo("pressao")
        await dialog.locator(".btn.primary").click()
        await wait_for(lambda: [(m["v"], m["w"]) for m in src("Mimi")] == [(120, 80)], "12 por 8 vira 120/80")

        # a janela da Ana
        await card.locator(".bill", has_text="Ana").click(); await dialog.wait_for()
        await wait_for(lambda: dialog.locator(".med-graf svg").count(), "o gráfico")
        t = await txt(dialog)
        check("Pressão" in t and "5 medidas" in t and "hoje" not in t.split("Período")[0], f"abre na última medida ({t[:200]!r})")
        check(await dialog.locator(".med-traco").count() == 2, "a pressão tem duas linhas"); await photo("ana-pressao")
        await dialog.locator(".pick", has_text="Peso").click()
        await wait_for(lambda: dialog.locator(".med-traco").count(), "o peso")
        t = await txt(dialog); check("12 medidas" in t and "no período" in t, f"o peso e a diferença ({t[:260]!r})")
        check(await dialog.locator(".med-graf button, .med-graf a").count() == 0, "gráfico só mostra")
        await photo("ana-peso"); await dialog.locator(".med-lista").scroll_into_view_if_needed(); await photo("ana-lista")
        await dialog.locator(".pick", has_text="30 dias").click(); await A.wait_for_timeout(200)
        check("5 medidas" in await txt(dialog) or "4 medidas" in await txt(dialog), "o período corta a lista")
        await dialog.locator(".pick", has_text="Tudo").click()
        # editar, apagar e desfazer
        n = len(src("Ana"))
        await dialog.locator(".med-lista .row").first.click(); await dialog.locator("#med-v").wait_for(); await photo("editar")
        await dialog.locator("#med-v").fill("59,9")
        await dialog.locator(".btn.primary").click()
        await wait_for(lambda: len(src("Ana")) == n and any(m["v"] == 59.9 for m in src("Ana")), "editada, sem outra a mais")
        await wait_for(lambda: dialog.locator(".med-ultima", has_text="59,9").count(), "e a janela mostra")
        await dialog.locator(".med-lista .row").first.click(); await dialog.locator(".lixeira").click()
        await wait_for(lambda: len(src("Ana")) == n - 1, "apagada")
        await undoes(); await wait_for(lambda: any(m["v"] == 59.9 for m in src("Ana")), "e volta")
        # a folha
        await dialog.locator(".btn", has_text="Levar para o médico").click()
        await wait_for(lambda: dialog.locator("a.btn.primary", has_text="Baixar PDF").count(), "a folha, já da Ana"); await photo("folha")
        href = await dialog.locator("a.btn.primary").get_attribute("href")
        r = await A.request.get(href); pdf = await r.body()
        check(r.status == 200 and pdf[:4] == b"%PDF", f"o PDF ({r.status})")
        Path(f"{SP}/shots/crmedidas-folha.pdf").write_bytes(pdf)

        # Mais › Família
        await a.evaluate("e => e._closeSheet()"); await A.wait_for_timeout(400)
        await goes("/mais/avisos"); await dashboard.wait_for(); await photo("familia", dashboard)
        check("Nenhuma medida" in await txt(dashboard) and "59,9 kg" in (await txt(dashboard)).replace("\u00a0", " "), "a lista da família")
        check(not await A.evaluate(WIDE), "nada passa da largura")
        for w, h, theme_name in ((320, 640, "light"), (1280, 900, "dark")):
            B, c = await page(w, h, theme_name)
            await c.locator("#medidas-agora").wait_for(); await photo(f"agora-{w}", c.locator("#medidas-agora"), B)
            await c.locator("#medidas-agora .bill", has_text="Ana").click(); await wait_for(lambda: c.locator(".med-graf svg").count(), f"{w}: o gráfico")
            check(not await B.evaluate(WIDE), f"{w}: nada passa da largura"); await photo(f"ana-{w}", None, B)
            await c.locator(".sheet .btn", has_text="Anotar medida").click(); await c.locator("#med-v").wait_for(); await photo(f"anotar-{w}", None, B)
        check(errs == [], f"sem erros ({errs})")
        await b.close()

try: asyncio.run(main())
finally: st.stop()
summary()
