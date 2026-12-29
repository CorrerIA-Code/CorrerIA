# CronologIA: vacinas em dia: a opção, a lista em Mais › Família, a janela de cada um (o nascimento, marcar, desfazer, Já tomou todas, Pôr na agenda,
# Outra vacina, a caderneta lida) e o cartão do Agora. A IA é de mentira. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

P = "calendar.pessoal"
hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
# Davi faz 2 meses daqui a uma semana; a raiva da Mimi venceu há 5 dias
def menos_meses(d, n):
    t = d.year * 12 + d.month - 1 - n
    return datetime.date(t // 12, t % 12 + 1, min(d.day, 28))
NASC = menos_meses(hoje + datetime.timedelta(days=7), 2).isoformat()
st = Stack("crvacinas", data={"app": {"people": {"Davi": {"cal": P}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato", "vac": {"raiva": [menos_meses(hoje - datetime.timedelta(days=5), 12).isoformat()]}}}, "default_calendar": P}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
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
        cartao, painel, opcoes, janela = a.locator("#vacinas-agora"), a.locator("#vacinas"), a.locator("#saude-familia"), a.locator(".sheet")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def vai(rota): await a.evaluate("(e, r) => e._go(r)", rota); await A.wait_for_timeout(600)
        async def foto(nome, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crvacinas-{nome}.png")
        pessoa = lambda n: st.stored()["app"]["people"].get(n) or {}
        async def desfaz(): await a.locator(".toast button", has_text="Desfazer").click()
        dose = lambda nome, qual="": janela.locator(".vac-dose", has_text=nome).filter(has_text=qual).first

        check(await cartao.count() == 0, "desligado: nada no Agora")
        await vai("/mais/avisos"); check(await painel.count() == 0, "desligado: nada em Família")
        await vai("/config/opcoes"); await opcoes.wait_for(); await foto("desligado", opcoes)
        await opcoes.locator(".switch").first.click()
        await wait_for(lambda: (st.stored()["app"].get("vacinas") or {}).get("on") is True, "ligado")
        await opcoes.locator(".switch").nth(1).click()
        await wait_for(lambda: (st.stored()["app"].get("vacinas") or {}).get("avisar") is True, "com o aviso")
        await foto("opcoes", opcoes)

        # Mais › Família
        await vai("/mais/avisos"); await painel.wait_for()
        t = await txt(painel)
        check("Davi Falta a data de nascimento" in t and "Mimi 1 para marcar" in t, f"a lista da família ({t!r})")
        await foto("familia", painel)
        await painel.locator(".person-row", has_text="Davi").click(); await janela.wait_for()
        check("As vacinas do SUS aparecem pela data de nascimento." in await txt(janela) and await janela.locator(".vac-dose").count() == 0, "sem o nascimento, só ele")
        await foto("sem-nascimento")
        await a.evaluate("(e, v) => e._vacGrava('Davi', { nasc: v })", NASC)
        await wait_for(lambda: pessoa("Davi").get("nasc") == NASC, "o nascimento, guardado")
        await wait_for(lambda: janela.locator(".vac-dose").count(), "e as doses aparecem")
        t = await txt(janela)
        check("Confira na caderneta" in t and "BCG" in t and "aos 2 meses" in t and "Penta" in t and "em 7 dias" in t and "Pelo calendário do SUS de outubro de 2026" in t, f"o que falta marcar e as próximas ({t[:400]!r})")
        await foto("davi")
        await janela.locator(".vac-longe").scroll_into_view_if_needed(); await foto("davi-longe")

        # marcar, desfazer, não precisa, sem o dia
        await dose("BCG").click(); await janela.locator(".vac-abre").wait_for(); await foto("abrir-dose")
        await janela.locator(".vac-abre button", has_text="Ontem").click()
        await wait_for(lambda: (pessoa("Davi").get("vac") or {}).get("bcg:1") == dia(-1), "tomou ontem")
        await wait_for(lambda: janela.locator("h4", has_text="Tomadas").count(), "vai para as Tomadas")
        await desfaz(); await wait_for(lambda: "vac" not in pessoa("Davi"), "e o Desfazer")
        await dose("BCG").click(); await janela.locator(".vac-abre button", has_text="Tomou, sem o dia").click()
        await wait_for(lambda: (pessoa("Davi").get("vac") or {}).get("bcg:1") == "sim", "tomou, sem o dia")
        await dose("BCG").click(); await janela.locator(".vac-abre button", has_text="Desmarcar").click()
        await wait_for(lambda: "vac" not in pessoa("Davi"), "desmarcada")
        todas = janela.locator("button", has_text="Já tomou todas")
        if await todas.count():
            await todas.click()
            await wait_for(lambda: len(pessoa("Davi").get("vac") or {}) >= 2, "Já tomou todas")
        else:
            await dose("BCG").click(); await janela.locator(".vac-abre button", has_text="Hoje").click()
            await wait_for(lambda: (pessoa("Davi").get("vac") or {}).get("bcg:1") == dia(0), "tomou hoje")

        # a caderneta lida pela IA: confere antes de marcar
        await a.evaluate("""(e, d) => {
          e._ai = { ready: true, images: true };
          e.api.extract = async (p) => { window.pediu = p.tipo; return { item: { doses: [{ id: 'hbn:1', data: d }, { id: 'penta:1', data: d }], outras: [{ nome: 'VSR', data: d }] } }; };
          e.requestUpdate();
        }""", dia(-2))
        await janela.locator(".imp-tiles").wait_for(); await janela.locator(".imp-tiles").scroll_into_view_if_needed(); await foto("caderneta")
        await a.locator("#cr-photos").set_input_files({"name": "caderneta.png", "mimeType": "image/png", "buffer": bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")})
        await janela.locator("h4", has_text="Lidas na caderneta").wait_for()
        check(await A.evaluate("() => window.pediu") == "caderneta", "a IA sabe que é uma caderneta")
        t = await txt(janela)
        check("Penta, 1ª dose" in t and "VSR" in t and "Marcar 3" in t, f"o que foi lido ({t[:300]!r})")
        await janela.locator("[role=checkbox]", has_text="Penta").click()
        await janela.locator("button", has_text="Marcar 2").wait_for(); await foto("lidas")
        await janela.locator("button", has_text="Marcar 2").click()
        await wait_for(lambda: (pessoa("Davi").get("vac") or {}).get("hbn:1") == dia(-2) and [x["nome"] for x in pessoa("Davi").get("vacx") or []] == ["VSR"], "só as marcadas, e a de fora da lista")
        check("penta:1" not in pessoa("Davi")["vac"], "a desmarcada, não")

        # Pôr na agenda: o Novo evento já preenchido
        await janela.locator(".vac-dia button").first.click(); await A.wait_for_timeout(500)
        t = await a.evaluate("(e) => [e._sheet, e._form.title, e._form.date, e._form.notes]")
        check(t[0] == "form" and t[1] == "Vacina: Davi" and t[2] >= dia(1) and "Penta" in t[3], f"o evento preenchido ({t})")
        await foto("agenda"); await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # a Mimi: a raiva, e uma de fora da lista que se repete
        await painel.locator(".person-row", has_text="Mimi").click(); await janela.wait_for()
        await dose("Raiva").click(); await foto("mimi")
        await janela.locator(".vac-abre button", has_text="Hoje").click()
        await wait_for(lambda: pessoa("Mimi")["vac"]["raiva"][-1:] == [dia(0)] and len(pessoa("Mimi")["vac"]["raiva"]) == 2, "a raiva de hoje, com a do ano passado")
        await janela.locator("button", has_text="Outra vacina").click(); await janela.locator("#vac-nome").wait_for()
        await janela.locator("button", has_text="Adicionar").click(); await A.wait_for_timeout(300)
        check(await janela.locator("#vac-nome").get_attribute("aria-invalid") == "true", "sem o nome, não entra")
        await janela.locator("#vac-nome").fill("V4"); await janela.locator("button", has_text="Outro").click(); await foto("outra")
        await janela.locator("button", has_text="Todo ano").click(); await janela.locator("button", has_text="Ontem").click()
        await janela.locator(".sheet-actions button", has_text="Adicionar").click()
        await wait_for(lambda: pessoa("Mimi").get("vacx") == [{"id": "x1", "nome": "V4", "datas": [dia(-1)], "cada": {"n": 1, "unit": "anos"}}], "a V4, todo ano")
        await wait_for(lambda: janela.locator(".vac-dose", has_text="V4").count(), "e volta para a janela da Mimi")
        await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # o Agora: o que vence em duas semanas, por pessoa
        await vai("/agora")
        await cartao.wait_for()
        t = await txt(cartao)
        check("Davi" in t and "Penta" in t and "em 7 dias" in t and "Mimi" not in t, f"o cartão ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(LARGA), f"{w} px: nada passa da largura no Agora"); await foto(f"agora-{w}", cartao)
        await cartao.locator(".vac-agora").first.click(); await janela.wait_for()
        cortados = await janela.locator(".btn, .pick, .text-btn").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(cortados == 0 and not await A.evaluate(LARGA), "320 px: a janela inteira, sem cortar"); await foto("janela-320")
        await dose("Penta").click(); await janela.locator(".vac-abre").wait_for(); await janela.locator(".vac-abre").scroll_into_view_if_needed(); await foto("janela-320-dose")

        # o computador, no escuro
        B, a2 = await pagina(1280, 900, "dark")
        await a2.locator("#vacinas-agora").wait_for(); await foto("pc", a2.locator("#vacinas-agora"), B)
        await a2.locator("#vacinas-agora .vac-agora").first.click(); await a2.locator(".sheet").wait_for(); await foto("pc-janela", None, B)
        check(not await B.evaluate(LARGA), "1280 px: nada passa da largura")
        check(not errs, f"nenhum erro na página {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop()
summary()
