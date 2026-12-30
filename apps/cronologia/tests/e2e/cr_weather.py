# CronologIA: Integrações › Tempo (the two switches, the state and the region), the rain and the temperature on the appointments (Agora, Calendário,
# the sheet), the INMET and Defesa Civil strips on top of Agora and the alerts on the phones.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, HA, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
tomorrow = today + datetime.timedelta(days=1)
P = "calendar.pessoal"
st = Stack("crtempo", data={"app": {"people": {"Davi": {"cal": P}}, "default_calendar": P}}, fake_env={"FAKE_TEMPO": "1"},
           app_env={"INMET_URL": f"{HA}/dev/inmet", "CIVIL_DEFENSE_URL": f"{HA}/dev/alertas", "IBGE_URL": f"{HA}/dev/ibge", "CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
def app(k): return st.stored().get("app", {}).get(k)
def inmet(): return [n for n in st.notifications() if "INMET" in n.get("message", "")]
def civil(): return [n for n in st.notifications() if "Defesa Civil" in n.get("title", "")]
as_ = lambda d, h: f"{d.isoformat()}T{h:02d}:00:00"
st.create(P, {"summary": "Churrasco da turma", "location": "Parque das Águas", "dtstart": as_(tomorrow, 14), "dtend": as_(tomorrow, 18)})
st.create(P, {"summary": "Reunião da escola", "location": "https://meet.google.com/abc", "dtstart": as_(tomorrow, 17), "dtend": as_(tomorrow, 18)})

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        async def page(w, h, dark_tone=False):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme="dark" if dark_tone else "light", has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            return A, A.locator("cronologia-app")
        errs = []
        A, a = await page(390, 844)
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(500)
        async def photo(P_, name, loc=None):
            if loc is not None: await loc.scroll_into_view_if_needed()
            await P_.wait_for_timeout(300); await P_.screenshot(path=f"{SP}/shots/crtempo-{name}.png")
        async def fits(P_): return await P_.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        card = a.locator("#tempo")

        # off: nothing on the screen, nothing asked
        check(await a.locator(".ev-weather, .time-notice").count() == 0, "off from the start: no weather on the screen")
        await goes("/config/integracoes")
        await card.wait_for()
        await photo(A, "cartao-0", card)
        check(await card.locator("select").count() == 1, "only the state is asked first")
        await card.locator("label.switch").nth(0).click()
        await wait_for(lambda: app("tempo_on") is True, "Mostrar o tempo is kept")
        await card.locator("label.switch").nth(1).click()
        await wait_for(lambda: app("chuva_vespera") is True, "Avisar na véspera is kept")
        await card.get_by_label("Estado").select_option("GO")
        await A.wait_for_timeout(200)
        check(app("inmet") is None, "the state alone turns nothing on")
        await card.get_by_label("Região").select_option("Norte Goiano")
        await wait_for(lambda: app("inmet") == "Norte Goiano", "the region is kept")
        await photo(A, "cartao", card)

        # the phones: each one of the house, once for each warning, without the potential one
        await wait_for(lambda: len(inmet()) == 4, "the two warnings on the two phones")
        n = inmet()
        check({x["service"] for x in n} == {"mobile_app_celular_do_davi", "mobile_app_celular_da_aurora"}, "Davi's phone and Aurora's")
        check({x["title"] for x in n} == {"CronologIA · ⚠️ Tempestade: perigo", "CronologIA · ⚠️ Acumulado de Chuva: grande perigo"}, f"the titles ({ {x['title'] for x in n} })")
        check(all(x["data"]["url"].startswith("https://avisos.inmet.gov.br/10") for x in n), "a tap opens the warning at INMET")

        # Agora: the strips on top
        await goes("/agora")
        bands = a.locator(".time-notice")
        async def two_of(): return await bands.count() == 2
        await wait_for(two_of, "the two strips on Agora")
        check("Acumulado de Chuva: grande perigo" in await txt(bands.nth(0)), "the worst first")
        await photo(A, "agora")
        await bands.nth(1).locator("summary").click()
        check(await bands.nth(1).locator("a").get_attribute("href") == "https://avisos.inmet.gov.br/101", "open: the text and the link")
        await photo(A, "agora-aberta")
        check(await fits(A), "390: nothing wider than the screen")

        # Defesa Civil: the cities of the region, the alert of this one only, on the phones and on Agora
        await goes("/config/integracoes")
        city = card.get_by_label("Cidade")
        await city.locator("option", has_text="Uruaçu").wait_for(state="attached")
        check(" ".join(await city.locator("option").all_inner_texts()) == "Desligados Porangatu Uruaçu", "only the cities of the region")
        await city.select_option(label="Uruaçu")
        await wait_for(lambda: (app("defesa") or {}).get("nome") == "Uruaçu", "the city is kept")
        await wait_for(lambda: len(civil()) == 2, "the alert on the two phones")
        check({x["title"] for x in civil()} == {"CronologIA · ⚠️ Vendaval: alerta da Defesa Civil"}, "only the one of this city")
        await photo(A, "cartao-cidade", card)
        await goes("/agora")
        async def three_items(): return await bands.count() == 3
        await wait_for(three_items, "the third strip on Agora")
        defesa = a.locator(".time-notice", has_text="Defesa Civil")
        await defesa.locator("summary").click()
        check("Emergência: ligue 199 ou 193. Fonte: Defesa Civil Estadual de Goiás." in await txt(defesa), "what to do and who sent it")
        await photo(A, "agora-defesa", defesa)
        check(await fits(A), "390: the alert fits")

        # Calendário: the rain on the line and in the sheet
        async def item_list(P_, app_):
            await app_.evaluate("(e) => e._go('/calendario')"); await P_.wait_for_timeout(500)
            await app_.locator(".seg button", has_text="Lista").click(); await P_.wait_for_timeout(600)
        await item_list(A, a)
        row = a.locator(".ev-row", has_text="Churrasco da turma").first
        await row.wait_for()
        check("Chuva às 16h · 27° · Parque das Águas" in await txt(row), f"the line ({await txt(row)!r})")
        meeting = a.locator(".ev-row", has_text="Reunião da escola").first
        check("°" not in await txt(meeting), "an online meeting has no weather")
        await photo(A, "lista", row)
        await row.click(); await A.wait_for_timeout(500)
        info_card = a.locator(".sheet")
        check("Chuva às 16h · 27° · 75% de chance" in await txt(info_card), "the sheet, with the chance")
        await photo(A, "ficha")

        # 320, dark and the computer
        for name, w, h, esc in (("320", 320, 700, False), ("escuro", 390, 844, True), ("pc", 1280, 900, False)):
            B, bb = await page(w, h, esc)
            await bb.locator(".time-notice").first.wait_for()
            await photo(B, f"agora-{name}")
            check(await fits(B), f"{name}: Agora fits")
            await item_list(B, bb)
            await photo(B, f"lista-{name}", bb.locator(".ev-row", has_text="Churrasco da turma").first)
            await bb.evaluate("(e) => e._go('/config/integracoes')"); await B.wait_for_timeout(700)
            await photo(B, f"cartao-{name}", bb.locator("#tempo"))
            check(await fits(B), f"{name}: the card fits")

        # Desligados: the strips go, and nothing else arrives
        await a.evaluate("(e) => e._closeSheet && e._closeSheet()"); await A.wait_for_timeout(300)
        await goes("/config/integracoes")
        await card.get_by_label("Estado").select_option("")
        await wait_for(lambda: app("inmet") is None and app("defesa") is None, "Desligados forgets the region and the city")
        await goes("/agora")
        async def none_found(): return await bands.count() == 0
        await wait_for(none_found, "the strips go away")
        check(len(inmet()) == 4, "no more alerts")
        check(errs == [], f"no page errors ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
