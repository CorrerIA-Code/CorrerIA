# CronologIA: os preparativos da festa e da viagem: a chave em Integrações, o Preparar no compromisso, as tarefas na lista com o prazo contado para
# trás, o compromisso que muda de dia, o apagar com as tarefas e o Desfazer, e a pergunta no Agora. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
st = Stack("crpreparos", data={"app": {"resolvia_on": True, "todo_hidden": ["todo.problem_list"]}})
CAL = "calendar.pessoal"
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
        dialog, card = a.locator(".sheet"), a.locator("#preparos-agora")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route): await a.evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(600)
        async def photo(name, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crpreparos-{name}.png")
        done = lambda: st.stored().get("preparos", {}).get("feitos", {})
        tasks = lambda: [t for e in done().values() for t in e["tarefas"]]
        item_list = lambda: {i["summary"]: i for i in st._ws({"type": "todo/item/list", "entity_id": "todo.casa"})["result"]["items"]}
        async def opens(name, el=None):
            await (el or a).evaluate("""async (e, nome) => {
              const [de, ate] = [new Date(Date.now() - 86400000), new Date(Date.now() + 60 * 86400000)];
              for (let i = 0; i < 40; i++) {
                e._store.ensure(de, ate);
                const ev = e._store.query(de, ate).find((x) => x.summary === nome);
                if (ev) return void e._openEvent(ev);
                await new Promise((r) => setTimeout(r, 200));
              }
              throw new Error('não achei ' + nome);
            }""", name)
            await (el or a).locator(".sheet").wait_for()
        async def closes(): await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
        when = lambda n, h=15: f"{day(n)}T{h:02d}:00:00"
        party = lambda n: {"summary": "Aniversário do Davi", "dtstart": when(n), "dtend": when(n, 19)}
        st.create(CAL, party(20))
        prep = dialog.locator("#prepare")

        await opens("Aniversário do Davi")
        check(await prep.count() == 0, "desligado: sem o Preparar"); await closes()
        await goes("/config/tarefas-resolvia")
        key = a.locator("input[aria-label='Preparar festas e viagens']").locator("xpath=..")
        if not await key.count(): await goes("/config")
        await key.wait_for(); await photo("chave", key); await key.click()
        await wait_for(lambda: st.stored()["app"].get("preparar_on") is True, "ligado")

        await opens("Aniversário do Davi"); await prep.wait_for(); await photo("ficha-antes")
        await prep.click(); await dialog.locator(".prep-item").first.wait_for()
        t = await txt(dialog)
        check("Festa" in t and "Encomendar o bolo e os doces 7 dias antes" in t and "Buscar o bolo e os doces No dia" in t, f"o nome sugere a Festa ({t[:300]!r})")
        await photo("preparar")
        item = lambda name: dialog.locator(".prep-item", has_text=name)
        await item("Comprar a decoração").locator(".chk").click()
        await item("Encomendar o bolo").locator(".prep-opener").click()
        await dialog.locator(".prep-item.is-open .pick", has_text="Outro").click(); await dialog.locator(".other-row input").fill("10")
        await photo("tarefa-aberta", dialog.locator(".prep-item.is-open"))
        await dialog.locator("button.new-button").click(); await dialog.locator(".prep-item.is-open input").first.fill("Alugar as cadeiras")
        await dialog.locator(".prep-item.is-open .pick", has_text="3 dias antes").click()
        await photo("nova", dialog.locator(".prep-item.is-open")); await photo("fim", dialog.locator(".sheet-actions"))
        clipped = await dialog.locator(".btn, .pick").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(clipped == 0 and not await A.evaluate(WIDE), "390 px: sem cortar")
        home = dialog.locator(".pick.list", has_text="Casa")
        if await home.count(): await home.click()
        await dialog.locator(".sheet-actions .primary").click()
        await wait_for(lambda: len(tasks()) == 8 and all(t.get("uid") for t in tasks()), "as 8 tarefas, na lista")
        l = item_list()
        check(l["Encomendar o bolo e os doces"]["due"] == day(10) and l["Alugar as cadeiras"]["due"] == day(17) and l["Fazer a lista de convidados"]["due"] == day(0), f"os prazos, contados para trás ({[(k, i.get('due')) for k, i in l.items()]})")
        check(l["Arrumar a casa"]["description"] == f"Para Aniversário do Davi, em {br(day(20))}." and "Comprar a decoração" not in l, "a frase, e a que ficou de fora")
        m = st.stored()["preparos"]["modelos"]["festa"]["tarefas"]
        check({"nome": "Comprar a decoração", "dias": 10, "fora": True} in m and len(m) == 9, "o modelo Festa, guardado como ficou")

        # a ficha, com os preparativos
        await dialog.locator("#preparations .chore").first.wait_for()
        t = await txt(dialog.locator("#preparations")); check("0 de 8 feitas" in t and "Alugar as cadeiras" in t, f"os Preparativos na ficha ({t[:200]!r})")
        await dialog.locator("#preparations .chk").first.click()
        await wait_for(lambda: item_list()["Fazer a lista de convidados"]["status"] == "completed", "concluir ali conclui lá")
        await wait_for(lambda: sum(1 for t in tasks() if t.get("feita")) == 1, "e o app sabe"); await photo("ficha", dialog.locator("#preparations"))
        await dialog.locator("#preparations button", has_text="Adicionar tarefa").click(); await dialog.locator(".prep-item.is-open input").first.fill("Comprar gelo")
        await photo("mais"); await dialog.locator(".sheet-actions .primary").click()
        await wait_for(lambda: "Comprar gelo" in item_list() and len(tasks()) == 9, "mais uma tarefa"); await A.wait_for_timeout(400); await closes()

        # a festa muda de dia (no próprio Home Assistant)
        [ev] = [e for e in st.events(CAL, day(0) + "T00:00:00-03:00", day(60) + "T00:00:00-03:00", "Aniversário do Davi")]
        assert st._ws({"type": "calendar/event/update", "entity_id": CAL, "uid": ev["uid"], "event": party(27)})["success"]
        await wait_for(lambda: item_list()["Encomendar o bolo e os doces"]["due"] == day(17), "a festa mudou de dia: o prazo mudou junto", 160)
        await wait_for(lambda: [e["data"] for e in done().values()] == [day(27)], "e o app guarda o dia novo")
        check(item_list()["Fazer a lista de convidados"]["due"] == day(0) and br(day(27)) in item_list()["Arrumar a casa"]["description"], "a feita fica como estava, e a frase muda")

        # apagar o compromisso com as tarefas, e desfazer
        await opens("Aniversário do Davi"); await dialog.locator(".sheet-actions .trash[aria-label='Apagar']").click(); await dialog.locator(".prep-deletes").wait_for()
        t = await txt(dialog); check("Apagar também as 8 tarefas dos preparativos" in t, f"a pergunta ({t!r})"); await photo("apagar")
        await dialog.locator(".sheet-actions .danger").click()
        await wait_for(lambda: "Arrumar a casa" not in item_list() and "Fazer a lista de convidados" in item_list(), "as abertas saíram com ele")
        await a.locator(".toast button", has_text="Desfazer").click()
        await wait_for(lambda: item_list().get("Encomendar o bolo e os doces", {}).get("due") == day(17), "o Desfazer traz o compromisso e as tarefas", 160)
        await wait_for(lambda: len(tasks()) == 9 and all(t.get("uid") for t in tasks()), "todas de novo", 160)

        # saiu por outro caminho: o Agora pergunta
        await a.evaluate("""async (e) => { const ev = e._store.query(new Date(), new Date(Date.now() + 60 * 86400000)).find((x) => x.summary === 'Aniversário do Davi'); await e.api.deleteEvent(ev.cal, ev.uid, { antes: ev.raw }); }""")
        await goes("/agora"); await card.wait_for()
        t = await txt(card); check("Aniversário do Davi saiu da agenda" in t and "8 tarefas continuam" in t, f"o cartão ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(WIDE), f"{w} px: nada passa da largura"); await photo(f"agora-{w}", card)

        # o computador, no escuro, com a viagem
        st.create(CAL, {"summary": "Viagem para a serra", "dtstart": when(12), "dtend": when(14)})
        B, a2 = await page(1280, 900, "dark")
        await a2.locator("#preparos-agora").wait_for(); await photo("pc-agora", a2.locator("#preparos-agora"), B)
        await opens("Viagem para a serra", a2); await a2.locator("#prepare").click(); await a2.locator(".prep-item").first.wait_for()
        await a2.locator(".prep-item", has_text="Arrumar as malas").locator(".prep-opener").click(); await photo("pc", None, B)
        await photo("pc-fim", a2.locator(".sheet .sheet-actions"), B)
        check(not await B.evaluate(WIDE), "1280 px: nada passa da largura")
        await card.locator(".danger").click()
        await wait_for(lambda: "Arrumar a casa" not in item_list(), "Apagar as tarefas, no cartão"); await A.wait_for_timeout(500)
        check(await card.count() == 0, "e o cartão sai")

        # 320 px: a janela
        await opens("Viagem para a serra"); await prep.click(); await dialog.locator(".prep-item").first.wait_for()
        await dialog.locator(".pick", has_text="Novo modelo").click(); await photo("novo-modelo-320")
        await dialog.locator(".prep-opener").first.click(); await dialog.locator(".pick", has_text="Viagem").first.click()
        await dialog.locator(".prep-opener").first.click(); await photo("viagem-320")
        clipped = await dialog.locator(".btn, .pick").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(clipped == 0 and not await A.evaluate(WIDE), "320 px: sem cortar")
        check(not errs, f"sem erros na página ({errs[:3]})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
