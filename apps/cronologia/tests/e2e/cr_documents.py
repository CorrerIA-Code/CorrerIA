# CronologIA: os documentos que vencem: a opção em Opções › Família, a lista em Mais › Família, a janela da pessoa, o documento (o tipo, o ano numa
# lista, a foto, Não vence, apagar e desfazer), o cartão do Agora e a linha das Férias. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
st = Stack("crdocumentos", data={"app": {"people": {"Davi": {"docs": [{"id": "dseg1", "t": "seguro", "nome": "Seguro do carro", "vence": day(-4)}]}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato"}}}})
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")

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
        card, dashboard, options, dialog = a.locator("#documentos-agora"), a.locator("#documentos"), a.locator("#saude-familia"), a.locator(".sheet")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(600)
        async def photo(name, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crdocumentos-{name}.png")
        docs = lambda n: (st.stored()["app"]["people"].get(n) or {}).get("docs") or []
        stored = lambda: st.stored()["app"].get("documentos") or {}

        check(await card.count() == 0, "desligado: nada no Agora")
        await goes("/config/opcoes"); await options.wait_for()
        await options.locator("input[aria-label='Documentos que vencem']").locator("xpath=..").click()
        await wait_for(lambda: stored().get("on") is True, "ligado")
        await options.locator("input[aria-label='Avisar dos documentos no celular']").locator("xpath=..").click()
        await wait_for(lambda: stored().get("avisar") is True, "com o aviso")
        await photo("opcoes", options.locator(".row", has_text="Avisar dos documentos"))

        # Mais › Família
        await goes("/mais/avisos"); await dashboard.wait_for()
        t = await txt(dashboard)
        check(f"Davi Seguro do carro venceu em {br(day(-4))}" in t and "Mimi Nenhum documento" in t, f"a lista da família ({t!r})")
        await photo("familia", dashboard)
        await dashboard.locator(".person-row", has_text="Davi").click(); await dialog.wait_for(); await photo("davi")

        # um passaporte novo, para daqui a uns 10 anos: o ano numa lista
        await dialog.locator("button", has_text="Novo documento").click(); await dialog.locator("button", has_text="Passaporte").wait_for()
        await photo("novo-vazio")
        await dialog.locator("button", has_text="Passaporte").click()
        await dialog.locator("#doc-vence").click(); await dialog.locator(".cal").wait_for()
        await dialog.locator(".cal-title").click(); await dialog.locator(".cal-title").click()
        year = str(today.year + 9)
        await photo("anos")
        if not await dialog.locator(".cal-month", has_text=year).count(): await dialog.locator("button[aria-label='Próximos anos']").click()
        await dialog.locator(".cal-month", has_text=year).click()
        await dialog.locator(".cal-month", has_text="mai").click()
        await dialog.locator(f".cal-day[data-d='{year}-05-20']").click()
        await dialog.locator("input[type=file]").first.set_input_files({"name": "passaporte-davi.png", "mimeType": "image/png", "buffer": PNG})
        await dialog.locator(".attachment-name", has_text="passaporte-davi.png").wait_for()
        await dialog.locator(".sheet-actions").scroll_into_view_if_needed(); await photo("novo")
        await dialog.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: [d["vence"] for d in docs("Davi") if d["t"] == "passaporte"] == [f"{year}-05-20"], "o passaporte, guardado")
        await dialog.locator(".doc-row", has_text="Passaporte").wait_for(); await photo("lista")

        # o passaporte de novo: a foto está lá, sem a IA; muda a validade para daqui a 12 dias
        await dialog.locator(".doc-row", has_text="Passaporte").click(); await dialog.locator(".attachment-name", has_text="passaporte-davi.png").wait_for()
        t = await txt(dialog)
        check("Baixar" in t and "Ler com a IA" not in t and "Gemini" not in t and "não vai para a IA" in t, f"a foto fica só aqui ({t!r})")
        await dialog.locator(".sheet-actions").scroll_into_view_if_needed(); await photo("editar")
        await a.evaluate("(e, v) => e._setForm({ vence: v })", day(12))
        await dialog.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: day(12) in [d["vence"] for d in docs("Davi")], "a validade nova")

        # um outro, sem o nome não entra; Não vence; apagar e desfazer
        await dialog.locator("button", has_text="Novo documento").click(); await dialog.locator("button", has_text="Outro").click()
        await dialog.locator(".sheet-actions button", has_text="Salvar").click(); await A.wait_for_timeout(300)
        check(await dialog.locator("#doc-name").get_attribute("aria-invalid") == "true", "sem o nome, não entra"); await photo("outro")
        await dialog.locator("#doc-name").fill("Carteirinha do clube"); await dialog.locator(".doc-never .switch").click()
        check(await dialog.locator("#doc-vence").count() == 0, "Não vence: sem a data")
        await dialog.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: len(docs("Davi")) == 3, "a carteirinha")
        await dialog.locator(".doc-row", has_text="Carteirinha").click(); await dialog.locator(".trash").click()
        await wait_for(lambda: len(docs("Davi")) == 2, "apagada")
        await a.locator(".toast button", has_text="Desfazer").click(); await wait_for(lambda: len(docs("Davi")) == 3, "e o Desfazer")
        await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # o Agora
        await goes("/agora"); await card.wait_for()
        t = await txt(card)
        check(f"Seguro do carro de Davi Venceu em {br(day(-4))}" in t and "Passaporte de Davi Vence em 12 dias" in t and "Carteirinha" not in t, f"o cartão ({t!r})")
        # as Férias, com um voo depois da validade
        await a.evaluate("async (e, d) => { e._voos = await e.api.voosAdicionar({ codigo: 'LA3040', data: d[1], nota: '' }); await e._saveAppPrefs({ away: { from: d[0], to: d[2], ferias: true } }); }", [day(18), day(18), day(25)])
        vacation = a.locator(".aw-doc"); await vacation.wait_for()
        t = await txt(vacation)
        check(f"Passaporte de Davi vence em {br(day(12))}, antes do voo de {br(day(18))[:5]}" in t, f"a linha das Férias ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(WIDE), f"{w} px: nada passa da largura no Agora"); await photo(f"ferias-{w}", vacation); await photo(f"agora-{w}", card)
        await vacation.click(); await dialog.wait_for(); await dialog.locator(".doc-row", has_text="Seguro").click(); await A.wait_for_timeout(400)
        clipped = await dialog.locator(".btn, .pick, .text-btn").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(clipped == 0 and not await A.evaluate(WIDE), "320 px: a janela inteira, sem cortar"); await photo("janela-320")

        # o computador, no escuro
        B, a2 = await page(1280, 900, "dark")
        await a2.locator("#documentos-agora").wait_for(); await photo("pc", a2.locator("#documentos-agora"), B)
        await a2.locator("#documentos-agora .bill").first.click(); await a2.locator(".sheet .doc-row").first.click(); await B.wait_for_timeout(400); await photo("pc-janela", None, B)
        check(not await B.evaluate(WIDE), "1280 px: nada passa da largura")
        check(not errs, f"sem erros na página ({errs[:3]})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
