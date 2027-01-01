# CronologIA: vacinas em dia: a opção, a lista em Mais › Família, a janela de cada um (o nascimento, que se preenche no cadastro, marcar, desfazer, Já tomou todas, Pôr na agenda,
# Outra vacina, a caderneta lida) e o cartão do Agora. A IA é de mentira. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from pick_lib import pick_date
from playwright.async_api import async_playwright

P = "calendar.pessoal"
today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
# Davi faz 2 meses daqui a uma semana; a raiva da Mimi venceu há 5 dias
def subtract_months(d, n):
    t = d.year * 12 + d.month - 1 - n
    return datetime.date(t // 12, t % 12 + 1, min(d.day, 28))
BIRTH = subtract_months(today + datetime.timedelta(days=7), 2).isoformat()
st = Stack("crvacinas", data={"app": {"people": {"Davi": {"cal": P}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato", "vac": {"raiva": [subtract_months(today - datetime.timedelta(days=5), 12).isoformat()]}}}, "default_calendar": P}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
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
        card, dashboard, options, dialog = a.locator("#vacinas-agora"), a.locator("#vacinas"), a.locator("#saude-familia"), a.locator(".sheet")
        birth = dialog.locator("#person-nasc"); save = dialog.locator(".sheet-actions .btn.primary")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(600)
        async def photo(name, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crvacinas-{name}.png")
        person = lambda n: st.stored()["app"]["people"].get(n) or {}
        async def undoes(): await a.locator(".toast button", has_text="Desfazer").click()
        dose = lambda name, which="": dialog.locator(".vaccine-dose", has_text=name).filter(has_text=which).first

        check(await card.count() == 0, "desligado: nada no Agora")
        await goes("/mais/avisos"); check(await dashboard.count() == 0, "desligado: nada em Família")
        # o Nascimento do cadastro não depende das vacinas: o gato ganha a data, e depois fica sem ela
        await a.locator("#pessoas .person-row", has_text="Mimi").click(); await birth.wait_for()
        await pick_date(birth, day(-400)); await save.click()
        await wait_for(lambda: person("Mimi").get("nasc") == day(-400) and person("Mimi").get("perfil") == "gato", "o nascimento de um pet, com as vacinas desligadas")
        await a.locator("#pessoas .person-row", has_text="Mimi").click(); await birth.wait_for()
        check(await birth.get_attribute("data-value") == day(-400), "e a janela mostra a data guardada")
        await dialog.locator("date-pick button", has_text="Sem data").click(); await save.click()
        await wait_for(lambda: "nasc" not in person("Mimi") and person("Mimi").get("vac"), "limpar tira só a data")
        await goes("/config/opcoes"); await options.wait_for(); await photo("desligado", options)
        await options.locator(".switch").first.click()
        await wait_for(lambda: (st.stored()["app"].get("vacinas") or {}).get("on") is True, "ligado")
        await options.locator(".switch").nth(1).click()
        await wait_for(lambda: (st.stored()["app"].get("vacinas") or {}).get("avisar") is True, "com o aviso")
        await photo("opcoes", options)

        # Mais › Família
        await goes("/mais/avisos"); await dashboard.wait_for()
        t = await txt(dashboard)
        check("Davi Falta a data de nascimento" in t and "Mimi 1 para marcar" in t, f"a lista da família ({t!r})")
        await photo("familia", dashboard)
        await dashboard.locator(".person-row", has_text="Davi").click(); await dialog.wait_for()
        check("As vacinas do SUS aparecem pela data de nascimento." in await txt(dialog) and await dialog.locator(".vaccine-dose").count() == 0, "sem o nascimento, só ele")
        await photo("sem-nascimento")
        check(await dialog.locator("date-pick").count() == 0, "o campo não fica mais aqui")
        fills = dialog.locator("button", has_text="Preencher o nascimento")
        await fills.click(); await birth.wait_for()
        check("Editar Davi" in await txt(dialog), "o botão abre o cadastro")
        await birth.click(); tomorrow = dialog.locator(f".cal-day[data-d='{day(1)}']")
        check(await tomorrow.count() == 0 or await tomorrow.is_disabled(), "depois de hoje não dá"); await birth.click()
        await photo("cadastro"); check(not await A.evaluate(WIDE), "o cadastro cabe no celular")
        await dialog.locator("[aria-label='Fechar']").click(); await fills.wait_for()
        check("Vacinas de Davi" in await txt(dialog), "fechar sem mudar volta para as Vacinas")
        await fills.click(); await birth.wait_for(); await pick_date(birth, day(-400)); await dialog.locator("[aria-label='Fechar']").click()
        await a.get_by_role("button", name="Descartar").click(); await fills.wait_for()
        check("Vacinas de Davi" in await txt(dialog) and not person("Davi").get("nasc"), "o Descartar também volta para as Vacinas, e nada foi guardado")
        await fills.click(); await birth.wait_for(); await pick_date(birth, BIRTH); await save.click()
        await wait_for(lambda: person("Davi").get("nasc") == BIRTH and person("Davi").get("cal") == P, "o nascimento, guardado")
        check("Vacinas de Davi" in await txt(dialog) and await birth.count() == 0, "e o Salvar volta para as Vacinas")
        await wait_for(lambda: dialog.locator(".vaccine-dose").count(), "e as doses aparecem")
        t = await txt(dialog)
        check("Confira na caderneta" in t and "BCG" in t and "aos 2 meses" in t and "Penta" in t and "em 7 dias" in t and "Pelo calendário do SUS de outubro de 2026" in t, f"o que falta marcar e as próximas ({t[:400]!r})")
        await photo("davi")
        await dialog.locator(".vaccine-far").scroll_into_view_if_needed(); await photo("davi-longe")

        # marcar, desfazer, não precisa, sem o dia
        await dose("BCG").click(); await dialog.locator(".vaccine-opener").wait_for(); await photo("abrir-dose")
        await dialog.locator(".vaccine-opener button", has_text="Ontem").click()
        await wait_for(lambda: (person("Davi").get("vac") or {}).get("bcg:1") == day(-1), "tomou ontem")
        await wait_for(lambda: dialog.locator("h4", has_text="Tomadas").count(), "vai para as Tomadas")
        await undoes(); await wait_for(lambda: "vac" not in person("Davi"), "e o Desfazer")
        await dose("BCG").click(); await dialog.locator(".vaccine-opener button", has_text="Tomou, sem o dia").click()
        await wait_for(lambda: (person("Davi").get("vac") or {}).get("bcg:1") == "sim", "tomou, sem o dia")
        await dose("BCG").click(); await dialog.locator(".vaccine-opener button", has_text="Desmarcar").click()
        await wait_for(lambda: "vac" not in person("Davi"), "desmarcada")
        every_one = dialog.locator("button", has_text="Já tomou todas")
        if await every_one.count():
            await every_one.click()
            await wait_for(lambda: len(person("Davi").get("vac") or {}) >= 2, "Já tomou todas")
        else:
            await dose("BCG").click(); await dialog.locator(".vaccine-opener button", has_text="Hoje").click()
            await wait_for(lambda: (person("Davi").get("vac") or {}).get("bcg:1") == day(0), "tomou hoje")

        # a caderneta lida pela IA: confere antes de marcar
        await a.evaluate("""(e, d) => {
          e._ai = { ready: true, images: true };
          e.api.extract = async (p) => { window.pediu = p.tipo; return { item: { doses: [{ id: 'hbn:1', data: d }, { id: 'penta:1', data: d }], outras: [{ nome: 'VSR', data: d }] } }; };
          e.requestUpdate();
        }""", day(-2))
        await dialog.locator(".imp-tiles").wait_for(); await dialog.locator(".imp-tiles").scroll_into_view_if_needed(); await photo("caderneta")
        await a.locator("#cr-photos").set_input_files({"name": "caderneta.png", "mimeType": "image/png", "buffer": bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")})
        await dialog.locator("h4", has_text="Lidas na caderneta").wait_for()
        check(await A.evaluate("() => window.pediu") == "caderneta", "a IA sabe que é uma caderneta")
        t = await txt(dialog)
        check("Penta, 1ª dose" in t and "VSR" in t and "Marcar 3" in t, f"o que foi lido ({t[:300]!r})")
        await dialog.locator("[role=checkbox]", has_text="Penta").click()
        await dialog.locator("button", has_text="Marcar 2").wait_for(); await photo("lidas")
        await dialog.locator("button", has_text="Marcar 2").click()
        await wait_for(lambda: (person("Davi").get("vac") or {}).get("hbn:1") == day(-2) and [x["nome"] for x in person("Davi").get("vacx") or []] == ["VSR"], "só as marcadas, e a de fora da lista")
        check("penta:1" not in person("Davi")["vac"], "a desmarcada, não")

        # Pôr na agenda: o Novo compromisso já preenchido
        await dialog.locator(".vaccine-day button").first.click(); await A.wait_for_timeout(500)
        t = await a.evaluate("(e) => [e._sheet, e._form.title, e._form.date, e._form.notes]")
        check(t[0] == "form" and t[1] == "Vacina: Davi" and t[2] >= day(1) and "Penta" in t[3], f"o evento preenchido ({t})")
        await photo("agenda"); await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # a Mimi: a raiva, e uma de fora da lista que se repete
        await dashboard.locator(".person-row", has_text="Mimi").click(); await dialog.wait_for()
        await dose("Raiva").click(); await photo("mimi")
        await dialog.locator(".vaccine-opener button", has_text="Hoje").click()
        await wait_for(lambda: person("Mimi")["vac"]["raiva"][-1:] == [day(0)] and len(person("Mimi")["vac"]["raiva"]) == 2, "a raiva de hoje, com a do ano passado")
        await dialog.locator("button", has_text="Outra vacina").click(); await dialog.locator("#vaccine-name").wait_for()
        await dialog.locator("button", has_text="Adicionar").click(); await A.wait_for_timeout(300)
        check(await dialog.locator("#vaccine-name").get_attribute("aria-invalid") == "true", "sem o nome, não entra")
        await dialog.locator("#vaccine-name").fill("V4"); await dialog.locator("button", has_text="Outro").click(); await photo("outra")
        await dialog.locator("button", has_text="Todo ano").click(); await dialog.locator("button", has_text="Ontem").click()
        await dialog.locator(".sheet-actions button", has_text="Adicionar").click()
        await wait_for(lambda: person("Mimi").get("vacx") == [{"id": "x1", "nome": "V4", "datas": [day(-1)], "cada": {"n": 1, "unit": "anos"}}], "a V4, todo ano")
        await wait_for(lambda: dialog.locator(".vaccine-dose", has_text="V4").count(), "e volta para a janela da Mimi")
        await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # o Agora: o que vence em duas semanas, por pessoa
        await goes("/agora")
        await card.wait_for()
        t = await txt(card)
        check("Davi" in t and "Penta" in t and "em 7 dias" in t and "Mimi" not in t, f"o cartão ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(WIDE), f"{w} px: nada passa da largura no Agora"); await photo(f"agora-{w}", card)
        await card.locator(".vaccine-now").first.click(); await dialog.wait_for()
        clipped = await dialog.locator(".btn, .pick, .text-btn").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(clipped == 0 and not await A.evaluate(WIDE), "320 px: a janela inteira, sem cortar"); await photo("janela-320")
        await dose("Penta").click(); await dialog.locator(".vaccine-opener").wait_for(); await dialog.locator(".vaccine-opener").scroll_into_view_if_needed(); await photo("janela-320-dose")

        # o computador, no escuro
        B, a2 = await page(1280, 900, "dark")
        await a2.locator("#vacinas-agora").wait_for(); await photo("pc", a2.locator("#vacinas-agora"), B)
        await a2.locator("#vacinas-agora .vaccine-now").first.click(); await a2.locator(".sheet").wait_for(); await photo("pc-janela", None, B)
        check(not await B.evaluate(WIDE), "1280 px: nada passa da largura")
        check(not errs, f"nenhum erro na página {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
