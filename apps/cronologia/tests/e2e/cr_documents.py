# CronologIA: os documentos que vencem: a opção em Opções › Família, a lista em Mais › Família, a janela da pessoa, o documento (o tipo, o ano numa
# lista, a foto, Não vence, apagar e desfazer), o cartão do Agora e a linha das Férias. Tudo inventado.
import os, sys, asyncio, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
br = lambda d: "/".join(reversed(d.split("-")))
st = Stack("crdocumentos", data={"app": {"people": {"Davi": {"docs": [{"id": "dseg1", "t": "seguro", "nome": "Seguro do carro", "vence": dia(-4)}]}, "Beto": {}, "Mimi": {"pet": True, "perfil": "gato"}}}})
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")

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
        cartao, painel, opcoes, janela = a.locator("#documentos-agora"), a.locator("#documentos"), a.locator("#saude-familia"), a.locator(".sheet")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def vai(rota): await a.evaluate("(e, r) => e._go(r)", rota); await A.wait_for_timeout(600)
        async def foto(nome, loc=None, pg=None):
            if loc: await loc.scroll_into_view_if_needed()
            await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crdocumentos-{nome}.png")
        docs = lambda n: (st.stored()["app"]["people"].get(n) or {}).get("docs") or []
        guardada = lambda: st.stored()["app"].get("documentos") or {}

        check(await cartao.count() == 0, "desligado: nada no Agora")
        await vai("/config/opcoes"); await opcoes.wait_for()
        await opcoes.locator("input[aria-label='Documentos que vencem']").locator("xpath=..").click()
        await wait_for(lambda: guardada().get("on") is True, "ligado")
        await opcoes.locator("input[aria-label='Avisar dos documentos no celular']").locator("xpath=..").click()
        await wait_for(lambda: guardada().get("avisar") is True, "com o aviso")
        await foto("opcoes", opcoes.locator(".row", has_text="Avisar dos documentos"))

        # Mais › Família
        await vai("/mais/avisos"); await painel.wait_for()
        t = await txt(painel)
        check(f"Davi Seguro do carro venceu em {br(dia(-4))}" in t and "Mimi Nenhum documento" in t, f"a lista da família ({t!r})")
        await foto("familia", painel)
        await painel.locator(".person-row", has_text="Davi").click(); await janela.wait_for(); await foto("davi")

        # um passaporte novo, para daqui a uns 10 anos: o ano numa lista
        await janela.locator("button", has_text="Novo documento").click(); await janela.locator("button", has_text="Passaporte").wait_for()
        await foto("novo-vazio")
        await janela.locator("button", has_text="Passaporte").click()
        await janela.locator("#doc-vence").click(); await janela.locator(".cal").wait_for()
        await janela.locator(".cal-title").click(); await janela.locator(".cal-title").click()
        ano = str(hoje.year + 9)
        await foto("anos")
        if not await janela.locator(".cal-month", has_text=ano).count(): await janela.locator("button[aria-label='Próximos anos']").click()
        await janela.locator(".cal-month", has_text=ano).click()
        await janela.locator(".cal-month", has_text="mai").click()
        await janela.locator(f".cal-day[data-d='{ano}-05-20']").click()
        await janela.locator("input[type=file]").first.set_input_files({"name": "passaporte-davi.png", "mimeType": "image/png", "buffer": PNG})
        await janela.locator(".anx-nome", has_text="passaporte-davi.png").wait_for()
        await janela.locator(".sheet-actions").scroll_into_view_if_needed(); await foto("novo")
        await janela.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: [d["vence"] for d in docs("Davi") if d["t"] == "passaporte"] == [f"{ano}-05-20"], "o passaporte, guardado")
        await janela.locator(".doc-row", has_text="Passaporte").wait_for(); await foto("lista")

        # o passaporte de novo: a foto está lá, sem a IA; muda a validade para daqui a 12 dias
        await janela.locator(".doc-row", has_text="Passaporte").click(); await janela.locator(".anx-nome", has_text="passaporte-davi.png").wait_for()
        t = await txt(janela)
        check("Baixar" in t and "Ler com a IA" not in t and "Gemini" not in t and "não vai para a IA" in t, f"a foto fica só aqui ({t!r})")
        await janela.locator(".sheet-actions").scroll_into_view_if_needed(); await foto("editar")
        await a.evaluate("(e, v) => e._setForm({ vence: v })", dia(12))
        await janela.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: dia(12) in [d["vence"] for d in docs("Davi")], "a validade nova")

        # um outro, sem o nome não entra; Não vence; apagar e desfazer
        await janela.locator("button", has_text="Novo documento").click(); await janela.locator("button", has_text="Outro").click()
        await janela.locator(".sheet-actions button", has_text="Salvar").click(); await A.wait_for_timeout(300)
        check(await janela.locator("#doc-nome").get_attribute("aria-invalid") == "true", "sem o nome, não entra"); await foto("outro")
        await janela.locator("#doc-nome").fill("Carteirinha do clube"); await janela.locator(".doc-nunca .switch").click()
        check(await janela.locator("#doc-vence").count() == 0, "Não vence: sem a data")
        await janela.locator(".sheet-actions button", has_text="Salvar").click()
        await wait_for(lambda: len(docs("Davi")) == 3, "a carteirinha")
        await janela.locator(".doc-row", has_text="Carteirinha").click(); await janela.locator(".lixeira").click()
        await wait_for(lambda: len(docs("Davi")) == 2, "apagada")
        await a.locator(".toast button", has_text="Desfazer").click(); await wait_for(lambda: len(docs("Davi")) == 3, "e o Desfazer")
        await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)

        # o Agora
        await vai("/agora"); await cartao.wait_for()
        t = await txt(cartao)
        check(f"Seguro do carro de Davi Venceu em {br(dia(-4))}" in t and "Passaporte de Davi Vence em 12 dias" in t and "Carteirinha" not in t, f"o cartão ({t!r})")
        # as Férias, com um voo depois da validade
        await a.evaluate("async (e, d) => { e._voos = await e.api.voosAdicionar({ codigo: 'LA3040', data: d[1], nota: '' }); await e._saveAppPrefs({ away: { from: d[0], to: d[2], ferias: true } }); }", [dia(18), dia(18), dia(25)])
        ferias = a.locator(".aw-doc"); await ferias.wait_for()
        t = await txt(ferias)
        check(f"Passaporte de Davi vence em {br(dia(12))}, antes do voo de {br(dia(18))[:5]}" in t, f"a linha das Férias ({t!r})")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            check(not await A.evaluate(LARGA), f"{w} px: nada passa da largura no Agora"); await foto(f"ferias-{w}", ferias); await foto(f"agora-{w}", cartao)
        await ferias.click(); await janela.wait_for(); await janela.locator(".doc-row", has_text="Seguro").click(); await A.wait_for_timeout(400)
        cortados = await janela.locator(".btn, .pick, .text-btn").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
        check(cortados == 0 and not await A.evaluate(LARGA), "320 px: a janela inteira, sem cortar"); await foto("janela-320")

        # o computador, no escuro
        B, a2 = await pagina(1280, 900, "dark")
        await a2.locator("#documentos-agora").wait_for(); await foto("pc", a2.locator("#documentos-agora"), B)
        await a2.locator("#documentos-agora .bill").first.click(); await a2.locator(".sheet .doc-row").first.click(); await B.wait_for_timeout(400); await foto("pc-janela", None, B)
        check(not await B.evaluate(LARGA), "1280 px: nada passa da largura")
        check(not errs, f"sem erros na página ({errs[:3]})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
