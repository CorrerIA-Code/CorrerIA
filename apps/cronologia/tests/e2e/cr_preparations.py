# CronologIA: os preparativos da festa e da viagem: a chave em Integrações, o Preparar no compromisso, as tarefas na lista com o prazo contado para
# trás, o compromisso que muda de dia, o apagar com as tarefas e o Desfazer, e a pergunta no Agora. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
st = Stack("crpreparos", data={"app": {"resolvia_on": True, "todo_hidden": ["todo.problem_list"]}})
CAL = "calendar.pessoal"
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
        janela, cartao = a.locator(".sheet"), a.locator("#preparos-agora")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def vai(rota): await a.evaluate("(e, r) => e._go(r)", rota); await A.wait_for_timeout(600)
        async def foto(nome, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crpreparos-{nome}.png")
        feitos = lambda: st.stored().get("preparos", {}).get("feitos", {})
        tarefas = lambda: [t for e in feitos().values() for t in e["tarefas"]]
        lista = lambda: {i["summary"]: i for i in st._ws({"type": "todo/item/list", "entity_id": "todo.casa"})["result"]["items"]}
        async def abre(nome, el=None):
            await (el or a).evaluate("""async (e, nome) => {
              const [de, ate] = [new Date(Date.now() - 86400000), new Date(Date.now() + 60 * 86400000)];
              for (let i = 0; i < 40; i++) {
                e._store.ensure(de, ate);
                const ev = e._store.query(de, ate).find((x) => x.summary === nome);
                if (ev) return void e._openEvent(ev);
                await new Promise((r) => setTimeout(r, 200));
              }
              throw new Error('não achei ' + nome);
            }""", nome)
            await (el or a).locator(".sheet").wait_for()
        async def fecha(): await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
        quando = lambda n, h=15: f"{dia(n)}T{h:02d}:00:00"
        festa = lambda n: {"summary": "Aniversário do Davi", "dtstart": quando(n), "dtend": quando(n, 19)}
        st.create(CAL, festa(20))
        prep = janela.locator("#preparar")

        await abre("Aniversário do Davi")
        check(await prep.count() == 0, "desligado: sem o Preparar"); await fecha()
        await vai("/config/tarefas-resolvia")
        chave = a.locator("input[aria-label='Preparar festas e viagens']").locator("xpath=..")
        if not await chave.count(): await vai("/config")
        await chave.wait_for(); await foto("chave", chave); await chave.click()
        await wait_for(lambda: st.stored()["app"].get("preparar_on") is True, "ligado")

        await abre("Aniversário do Davi"); await prep.wait_for(); await foto("ficha-antes")
        await prep.click(); await janela.locator(".prep-item").first.wait_for()
        t = await txt(janela)
        check("Festa" in t and "Encomendar o bolo e os doces 7 dias antes" in t and "Buscar o bolo e os doces No dia" in t, f"o nome sugere a Festa ({t[:300]!r})")
        await foto("preparar")
        item = lambda nome: janela.locator(".prep-item", has_text=nome)
        await item("Comprar a decoração").locator(".chk").click()
        await item("Encomendar o bolo").locator(".prep-abre").click()
        await janela.locator(".prep-item.aberta .pick", has_text="Outro").click(); await janela.locator(".outro-row input").fill("10")
        await foto("tarefa-aberta", janela.locator(".prep-item.aberta"))
        await janela.locator("button.nova").click(); await janela.locator(".prep-item.aberta input").first.fill("Alugar as cadeiras")
        await janela.locator(".prep-item.aberta .pick", has_text="3 dias antes").click()
        await foto("nova", janela.locator(".prep-item.aberta")); await foto("fim", janela.locator(".sheet-actions"))
        cortados = await janela.locator(".btn, .pick").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(cortados == 0 and not await A.evaluate(LARGA), "390 px: sem cortar")
        casa = janela.locator(".pick.list", has_text="Casa")
        if await casa.count(): await casa.click()
        await janela.locator(".sheet-actions .primary").click()
        await wait_for(lambda: len(tarefas()) == 8 and all(t.get("uid") for t in tarefas()), "as 8 tarefas, na lista")
        l = lista()
        check(l["Encomendar o bolo e os doces"]["due"] == dia(10) and l["Alugar as cadeiras"]["due"] == dia(17) and l["Fazer a lista de convidados"]["due"] == dia(0), f"os prazos, contados para trás ({[(k, i.get('due')) for k, i in l.items()]})")
        check(l["Arrumar a casa"]["description"] == f"Para Aniversário do Davi, em {br(dia(20))}." and "Comprar a decoração" not in l, "a frase, e a que ficou de fora")
        m = st.stored()["preparos"]["modelos"]["festa"]["tarefas"]
        check({"nome": "Comprar a decoração", "dias": 10, "fora": True} in m and len(m) == 9, "o modelo Festa, guardado como ficou")

        # a ficha, com os preparativos
        await janela.locator("#preparativos .chore").first.wait_for()
        t = await txt(janela.locator("#preparativos")); check("0 de 8 feitas" in t and "Alugar as cadeiras" in t, f"os Preparativos na ficha ({t[:200]!r})")
        await janela.locator("#preparativos .chk").first.click()
        await wait_for(lambda: lista()["Fazer a lista de convidados"]["status"] == "completed", "concluir ali conclui lá")
        await wait_for(lambda: sum(1 for t in tarefas() if t.get("feita")) == 1, "e o app sabe"); await foto("ficha", janela.locator("#preparativos"))
        await janela.locator("#preparativos button", has_text="Adicionar tarefa").click(); await janela.locator(".prep-item.aberta input").first.fill("Comprar gelo")
        await foto("mais"); await janela.locator(".sheet-actions .primary").click()
        await wait_for(lambda: "Comprar gelo" in lista() and len(tarefas()) == 9, "mais uma tarefa"); await A.wait_for_timeout(400); await fecha()

        # a festa muda de dia (no próprio Home Assistant)
        [ev] = [e for e in st.events(CAL, dia(0) + "T00:00:00-03:00", dia(60) + "T00:00:00-03:00", "Aniversário do Davi")]
        assert st._ws({"type": "calendar/event/update", "entity_id": CAL, "uid": ev["uid"], "event": festa(27)})["success"]
        await wait_for(lambda: lista()["Encomendar o bolo e os doces"]["due"] == dia(17), "a festa mudou de dia: o prazo mudou junto", 160)
        await wait_for(lambda: [e["data"] for e in feitos().values()] == [dia(27)], "e o app guarda o dia novo")
        check(lista()["Fazer a lista de convidados"]["due"] == dia(0) and br(dia(27)) in lista()["Arrumar a casa"]["description"], "a feita fica como estava, e a frase muda")

        # apagar o compromisso com as tarefas, e desfazer
        await abre("Aniversário do Davi"); await janela.locator(".sheet-actions .lixeira[aria-label='Apagar']").click(); await janela.locator(".prep-apaga").wait_for()
        t = await txt(janela); check("Apagar também as 8 tarefas dos preparativos" in t, f"a pergunta ({t!r})"); await foto("apagar")
        await janela.locator(".sheet-actions .danger").click()
        await wait_for(lambda: "Arrumar a casa" not in lista() and "Fazer a lista de convidados" in lista(), "as abertas saíram com ele")
        await a.locator(".toast button", has_text="Desfazer").click()
        await wait_for(lambda: lista().get("Encomendar o bolo e os doces", {}).get("due") == dia(17), "o Desfazer traz o compromisso e as tarefas", 160)
        await wait_for(lambda: len(tarefas()) == 9 and all(t.get("uid") for t in tarefas()), "todas de novo", 160)

        # saiu por outro caminho: o Agora pergunta
        await a.evaluate("""async (e) => { const ev = e._store.query(new Date(), new Date(Date.now() + 60 * 86400000)).find((x) => x.summary === 'Aniversário do Davi'); await e.api.deleteEvent(ev.cal, ev.uid, { antes: ev.raw }); }""")
        await vai("/agora"); await cartao.wait_for()
        t = await txt(cartao); check("Aniversário do Davi saiu da agenda" in t and "8 tarefas continuam" in t, f"o cartão ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(LARGA), f"{w} px: nada passa da largura"); await foto(f"agora-{w}", cartao)

        # o computador, no escuro, com a viagem
        st.create(CAL, {"summary": "Viagem para a serra", "dtstart": quando(12), "dtend": quando(14)})
        B, a2 = await pagina(1280, 900, "dark")
        await a2.locator("#preparos-agora").wait_for(); await foto("pc-agora", a2.locator("#preparos-agora"), B)
        await abre("Viagem para a serra", a2); await a2.locator("#preparar").click(); await a2.locator(".prep-item").first.wait_for()
        await a2.locator(".prep-item", has_text="Arrumar as malas").locator(".prep-abre").click(); await foto("pc", None, B)
        await foto("pc-fim", a2.locator(".sheet .sheet-actions"), B)
        check(not await B.evaluate(LARGA), "1280 px: nada passa da largura")
        await cartao.locator(".danger").click()
        await wait_for(lambda: "Arrumar a casa" not in lista(), "Apagar as tarefas, no cartão"); await A.wait_for_timeout(500)
        check(await cartao.count() == 0, "e o cartão sai")

        # 320 px: a janela
        await abre("Viagem para a serra"); await prep.click(); await janela.locator(".prep-item").first.wait_for()
        await janela.locator(".pick", has_text="Novo modelo").click(); await foto("novo-modelo-320")
        await janela.locator(".prep-abre").first.click(); await janela.locator(".pick", has_text="Viagem").first.click()
        await janela.locator(".prep-abre").first.click(); await foto("viagem-320")
        cortados = await janela.locator(".btn, .pick").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(cortados == 0 and not await A.evaluate(LARGA), "320 px: sem cortar")
        check(not errs, f"sem erros na página ({errs[:3]})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
