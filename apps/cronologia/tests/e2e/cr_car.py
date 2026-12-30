# CronologIA: o carro pelos quilômetros, com o navegador, no celular (390 e 320 px) e no computador: a chave, o carro novo, a manutenção que vence
# pelo que vier primeiro, a leitura que muda o dia, o Feito que pergunta o painel e o Agora. Tudo inventado.
import os, sys, json, asyncio, datetime
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
CAL = "calendar.casa"
# o carro da Ana, com 2.000 km por mês e a última leitura de 40 dias atrás; o Solaris, sem leitura
CARS = [{"id": "ana", "nome": "Carro da Ana", "sensor": "", "por_mes": 1000, "leituras": [{"em": day(-100), "km": 40000}, {"em": day(-40), "km": 44000}]}]
st = Stack("crcarro", data={"app": {"people": {"Ana": {}}}, "carros": CARS}, fake_env={"FAKE_CARRO": "1"})
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"
note = lambda last, done: f"#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nFeito em: {"/".join(reversed(last.split("-")))}\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: {done} km"
evs = lambda name: st.events(CAL, day(-30), day(800), name)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, theme_name) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=theme_name, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); dialog = a.locator(".sheet"); notice = a.locator(".toast")
            async def photo(name, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(350); await A.screenshot(path=f"{SP}/shots/crcarro-{name}-{w}.png")
                check(not await A.evaluate(WIDE), f"{w} px: {name} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            if n == 0:
                await a.evaluate("(e) => e._go('/config/opcoes')"); await A.wait_for_timeout(700)
                sw = a.locator("input[aria-label='Carro pelos quilômetros']")
                check(not await sw.is_checked(), "desligado de início")
                await photo("opcoes", sw); await sw.locator("xpath=..").click()
                await wait_for(lambda: st.stored()["app"].get("carros_on") is True, "ligado")
                st.create(CAL, {"summary": "Troca de óleo", "dtstart": day(265), "dtend": day(266), "description": note(day(-100), "40.000")})
            # Mais › Família › Carros e a janela do carro
            await a.evaluate("(e) => e._go('/mais/avisos')"); await A.wait_for_timeout(700)
            row = a.locator("#carros .person-row", has_text="Carro da Ana"); await row.wait_for()
            await photo("familia", a.locator("#carros"))
            await row.click(); await dialog.wait_for(); await A.wait_for_timeout(300)
            t = await txt(dialog)
            check("Troca de óleo" in t and "km por mês" in t, f"{w} px: o ritmo e a manutenção do carro ({t[:200]})")
            await photo("carro")
            if n == 0:
                field = dialog.locator("#carro-km")
                await field.fill("100"); await dialog.get_by_role("button", name="Anotar").click(); await A.wait_for_timeout(300)
                check("o painel marcava" in await txt(notice), "o número menor que o de antes é recusado, dizendo o de antes")
                await photo("recusa")
                await field.fill("49.500"); await dialog.get_by_role("button", name="Anotar").click()
                await wait_for(lambda: len(st.stored()["carros"][0]["leituras"]) == 3, "a leitura guardada")
                await A.wait_for_timeout(900)
                e = evs("Troca de óleo")[0]
                check(e["start"][:10] < day(20), f"com 49.500 km, a troca vem para os próximos dias ({e['start']})")
                await photo("anotado", dialog.locator("[data-leitura]").last)
                check("Troca de óleo" in await txt(notice), f"o aviso diz a manutenção que mudou ({await txt(notice)})")
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # o carro novo, com o Outro e o sensor do Home Assistant
            await a.locator("#carros .add-line").click(); await dialog.locator("#carro-nome").wait_for(); await A.wait_for_timeout(500)
            await dialog.locator("#carro-nome").fill(f"Solaris {w}")
            await dialog.get_by_role("radio", name="Outro").click(); await A.wait_for_timeout(200)
            await photo("novo"); await photo("novo-fim", dialog.locator(".sheet-actions"))
            if n == 0:
                await dialog.get_by_role("button", name="Salvar").click(); await A.wait_for_timeout(300)
                check("Escreva os quilômetros do painel" in await txt(notice), "sem os quilômetros não salva")
                await dialog.get_by_role("radio", name="Odometer").click(); await A.wait_for_timeout(200)
                check(await dialog.locator("#carro-novo-km").count() == 0, "ligado ao Home Assistant, não pede o número")
                await dialog.get_by_role("button", name="Salvar").click()
                await wait_for(lambda: any(c["leituras"] and c["leituras"][0]["km"] == 18250 for c in st.stored()["carros"]), "o carro lê o painel sozinho")
                await A.wait_for_timeout(500)
            else: await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # a manutenção nova: o Quilômetros, o carro e o dia que vem primeiro
            await a.evaluate("(e) => e._openKindForm({ kind: 'manutencao' })"); await dialog.wait_for(); await A.wait_for_timeout(400)
            group = dialog.get_by_role("radiogroup", name="Quilômetros")
            await photo("form", group)
            await group.get_by_role("radio", name="10.000").click(); await A.wait_for_timeout(200)
            await dialog.get_by_role("radiogroup", name="Carro").get_by_role("radio", name="Carro da Ana").click(); await A.wait_for_timeout(300)
            await photo("form-km", dialog.locator("#kf-kmfeita"))
            check("pelos quilômetros" in await txt(dialog), f"{w} px: diz que vence pelos quilômetros")
            await group.get_by_role("radio", name="Outro").click(); await A.wait_for_timeout(300)
            await photo("form-outro", group)
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # o Agora: a manutenção perto, com os quilômetros; e a leitura velha pede outra
            await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(700)
            card = a.locator(".maint", has_text="Troca de óleo").first; await card.wait_for()
            check("faltam" in await txt(card), f"{w} px: quantos quilômetros faltam ({await txt(card)})")
            await photo("agora", card)
            await card.locator(".maint-main").click(); await dialog.wait_for(); await A.wait_for_timeout(500)
            check("Última leitura do painel" in await txt(dialog), f"{w} px: a ficha diz de quando é a leitura")
            await photo("ficha", dialog.locator(".fact", has_text="Última leitura"))
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            if w == 1280:
                await card.get_by_role("button", name="Feito").click(); await dialog.locator("#kmfeito-km").wait_for(); await photo("feito")
                await dialog.locator("#kmfeito-km").fill("49.900"); await dialog.get_by_role("button", name="Feito").click()
                await wait_for(lambda: "Feita com: 49.900 km" in evs("Troca de óleo")[0].get("description", ""), "o Feito guarda os quilômetros")
                e = evs("Troca de óleo")[0]
                check(day(60) < e["start"][:10] < day(330), f"a próxima vem pelos quilômetros, antes de um ano ({e['start']})")
                await a.get_by_role("button", name="Desfazer").click()
                await wait_for(lambda: "Feita com: 40.000 km" in evs("Troca de óleo")[0].get("description", ""), "o Desfazer devolve")
                pub = json.loads(Path(f"{st.dir}/share/cronologia/integracao.json").read_text())
                check(any(c["nome"] == "Carro da Ana" and c["km"] == 49900 for c in pub.get("carros", [])), "o InventarIA lê os quilômetros do carro")
            elif w == 390:
                await card.get_by_role("button", name="Feito").click(); await dialog.locator("#kmfeito-km").wait_for(); await photo("feito")
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
                await a.evaluate("(e) => { const ix = e._home; e._home = { ...ix, carros: ix.carros.map((c) => ({ ...c, pede: true, em: '2026-10-01' })) }; }"); await A.wait_for_timeout(300)
                asks = a.locator(".maint", has_text="Quantos quilômetros tem").first
                check(await asks.count() == 1, "a leitura velha pede outra no Agora"); await photo("pede", asks)
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
