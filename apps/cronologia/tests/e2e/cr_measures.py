# CronologIA: peso, pressão e febre: a opção, o cartão do Agora, o Anotar medida (com Editar, Apagar e Desfazer), a janela com o gráfico, a lista em
# Mais › Família e a folha do médico. Tudo inventado.
import os, sys, asyncio, datetime
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

P = "calendar.pessoal"
agora = datetime.datetime.now(datetime.timezone.utc)
em = lambda dias: (agora - datetime.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:00.000Z")
ANA = [{"id": f"p{i}", "t": "peso", "v": round(64.2 - i * 0.31 + (0.4 if i % 3 == 0 else 0), 1), "em": em(84 - i * 7)} for i in range(12)]
ANA += [{"id": f"r{i}", "t": "pressao", "v": 124 + (i * 5) % 14, "w": 78 + (i * 3) % 9, "em": em(20 - i * 4), "de": "cel"} for i in range(5)]
st = Stack("crmedidas", data={"app": {"people": {"Davi": {"cal": P}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato"}, "Ana": {}}, "default_calendar": P}, "medidas": {"Ana": ANA}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def pagina(w, h, tema="light"):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            return A, A.locator("cronologia-app")
        A, a = await pagina(390, 844)
        cartao, painel, opcoes, janela = a.locator("#medidas-agora"), a.locator("#medidas"), a.locator("#saude-familia"), a.locator(".sheet")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def vai(rota): await a.evaluate("(e, r) => e._go(r)", rota); await A.wait_for_timeout(600)
        async def foto(nome, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crmedidas-{nome}.png")
        de = lambda n: st.stored().get("medidas", {}).get(n) or []
        async def desfaz(): await a.locator(".toast button", has_text="Desfazer").click()

        check(await cartao.count() == 0, "desligado: nada no Agora")
        await vai("/mais/avisos"); check(await painel.count() == 0, "desligado: nada em Família")
        await vai("/config/opcoes"); await opcoes.wait_for()
        await opcoes.locator("label.switch:has(input[aria-label='Peso, pressão e febre'])").click()
        await wait_for(lambda: (st.stored()["app"].get("medidas") or {}).get("on") is True, "ligado")
        await opcoes.locator("label.switch:has(input[aria-label='Trazer do celular ou da balança'])").click()
        await wait_for(lambda: (st.stored()["app"].get("medidas") or {}).get("celular") is True, "e o celular")
        await wait_for(lambda: opcoes.locator("ol.steps li").count(), "os passos")
        await foto("opcoes", opcoes)

        # o Agora: anotar
        await vai("/"); await cartao.wait_for()
        t = await txt(cartao)
        check("Ana" in t and "kg" in t and "Davi" not in t, f"a última de cada um ({t!r})")
        await foto("agora", cartao)
        await cartao.locator("button", has_text="Anotar medida").click(); await janela.wait_for()
        check(await janela.locator(".pick.on", has_text="Davi").count() == 1, "a pessoa que usa já vem marcada")
        await foto("anotar")
        await janela.locator(".btn.primary").click()
        check(await janela.locator("#med-v[aria-invalid=true]").count() == 1 and not de("Davi"), "sem o número, não grava")
        await janela.locator("#med-v").fill("82x,35"); check(await janela.locator("#med-v").input_value() == "82,35", "só número no campo")
        await janela.locator(".btn.primary").click()
        await wait_for(lambda: [m["v"] for m in de("Davi")] == [82.35], "o peso, guardado")
        await wait_for(lambda: cartao.locator(".bill", has_text="82,35").count(), "e no cartão")
        await desfaz(); await wait_for(lambda: not de("Davi"), "e o Desfazer")
        await cartao.locator("button", has_text="Anotar medida").click(); await janela.wait_for()
        await janela.locator(".pick", has_text="Mimi").click(); await janela.locator(".pick", has_text="Pressão").click()
        await janela.locator("#med-v").fill("12"); await janela.locator("#med-w").fill("8"); await foto("pressao")
        await janela.locator(".btn.primary").click()
        await wait_for(lambda: [(m["v"], m["w"]) for m in de("Mimi")] == [(120, 80)], "12 por 8 vira 120/80")

        # a janela da Ana
        await cartao.locator(".bill", has_text="Ana").click(); await janela.wait_for()
        await wait_for(lambda: janela.locator(".med-graf svg").count(), "o gráfico")
        t = await txt(janela)
        check("Pressão" in t and "5 medidas" in t and "hoje" not in t.split("Período")[0], f"abre na última medida ({t[:200]!r})")
        check(await janela.locator(".med-traco").count() == 2, "a pressão tem duas linhas"); await foto("ana-pressao")
        await janela.locator(".pick", has_text="Peso").click()
        await wait_for(lambda: janela.locator(".med-traco").count(), "o peso")
        t = await txt(janela); check("12 medidas" in t and "no período" in t, f"o peso e a diferença ({t[:260]!r})")
        check(await janela.locator(".med-graf button, .med-graf a").count() == 0, "gráfico só mostra")
        await foto("ana-peso"); await janela.locator(".med-lista").scroll_into_view_if_needed(); await foto("ana-lista")
        await janela.locator(".pick", has_text="30 dias").click(); await A.wait_for_timeout(200)
        check("5 medidas" in await txt(janela) or "4 medidas" in await txt(janela), "o período corta a lista")
        await janela.locator(".pick", has_text="Tudo").click()
        # editar, apagar e desfazer
        n = len(de("Ana"))
        await janela.locator(".med-lista .row").first.click(); await janela.locator("#med-v").wait_for(); await foto("editar")
        await janela.locator("#med-v").fill("59,9")
        await janela.locator(".btn.primary").click()
        await wait_for(lambda: len(de("Ana")) == n and any(m["v"] == 59.9 for m in de("Ana")), "editada, sem outra a mais")
        await wait_for(lambda: janela.locator(".med-ultima", has_text="59,9").count(), "e a janela mostra")
        await janela.locator(".med-lista .row").first.click(); await janela.locator(".lixeira").click()
        await wait_for(lambda: len(de("Ana")) == n - 1, "apagada")
        await desfaz(); await wait_for(lambda: any(m["v"] == 59.9 for m in de("Ana")), "e volta")
        # a folha
        await janela.locator(".btn", has_text="Levar para o médico").click()
        await wait_for(lambda: janela.locator("a.btn.primary", has_text="Baixar PDF").count(), "a folha, já da Ana"); await foto("folha")
        href = await janela.locator("a.btn.primary").get_attribute("href")
        r = await A.request.get(href); pdf = await r.body()
        check(r.status == 200 and pdf[:4] == b"%PDF", f"o PDF ({r.status})")
        Path(f"{SP}/shots/crmedidas-folha.pdf").write_bytes(pdf)

        # Mais › Família
        await a.evaluate("e => e._closeSheet()"); await A.wait_for_timeout(400)
        await vai("/mais/avisos"); await painel.wait_for(); await foto("familia", painel)
        check("Nenhuma medida" in await txt(painel) and "59,9 kg" in (await txt(painel)).replace("\u00a0", " "), "a lista da família")
        check(not await A.evaluate(LARGA), "nada passa da largura")
        for w, h, tema in ((320, 640, "light"), (1280, 900, "dark")):
            B, c = await pagina(w, h, tema)
            await c.locator("#medidas-agora").wait_for(); await foto(f"agora-{w}", c.locator("#medidas-agora"), B)
            await c.locator("#medidas-agora .bill", has_text="Ana").click(); await wait_for(lambda: c.locator(".med-graf svg").count(), f"{w}: o gráfico")
            check(not await B.evaluate(LARGA), f"{w}: nada passa da largura"); await foto(f"ana-{w}", None, B)
            await c.locator(".sheet .btn", has_text="Anotar medida").click(); await c.locator("#med-v").wait_for(); await foto(f"anotar-{w}", None, B)
        check(errs == [], f"sem erros ({errs})")
        await b.close()

try: asyncio.run(main())
finally: st.stop()
summary()
