# Quando o Home Assistant falha: a página do add-on com uma API de mentira (o fake_api.py, servida pelo próprio Chromium: nenhum servidor nem
# porta), primeiro sem conexão (cada pedido cai) e depois com a resposta de erro (500 com o motivo). Cada botão diz o que aconteceu, em português, e
# a página não quebra. Sem conexão, nada de «Failed to fetch» (o erro do navegador, em inglês) na tela. Nem de «Unexpected token», que aparecia
# quando o Home Assistant respondia uma página de erro no lugar da resposta. Com o app reiniciando (502) e com a sessão acabada (401), a frase é
# outra, a dos 8 apps: esperar um pouco, ou recarregar a página.
import asyncio

from playwright.async_api import async_playwright

from fake_api import open_addon
from base_e2e import open_actions, open_sources, open_more, check, close_dialog, new_entry, code_png, summary

SENTENCES = {"cai": ("Sem conexão com o Home Assistant.", "Tente de novo."), "pagina": ("O EconomIA não respondeu.", "Espere um pouco e tente de novo."),
          "sessao": ("A sessão do Home Assistant expirou. Recarregue a página.", "")}
REFUSAL = "O Home Assistant de teste recusou."
PHOTO = {"name": "foto.png", "mimeType": "image/png", "buffer": code_png("7891000100103", module=2, background=(300, 220))}
KEYS = {"shopee": {"app_id": "123", "tem_senha": True}, "aliexpress": {"app_key": "9", "tem_senha": True}, "google": {"tem_chave": True},
          "brave": {"tem_chave": True}, "instagram": {"tem_chave": True}, "ml": {"app_id": "5", "tem_senha": True}}
ENGLISH = ("Failed to fetch", "NetworkError", "Load failed", "undefined", "[object", "Unexpected", "JSON", "Bad Gateway")


async def main():
    async with async_playwright() as p:
        for mode in ("cai", "pagina", "sessao", "erro"):
            SHORT_WORDS = SENTENCES.get(mode, ("", ""))[0]
            WITHOUT = " ".join(SENTENCES.get(mode, ("", ""))).strip()
            notice = REFUSAL if mode == "erro" else WITHOUT
            b, pg, api = await open_addon(p, mode, open_items=True)
            api.responses["api/integracoes"] = (200, KEYS)
            seen_items = []

            async def sees(name, action, where, awaited, contains=True):
                """Faz a ação e espera o texto em onde (um seletor, ou #toast)."""
                await pg.evaluate("() => { const t = document.getElementById('toast'); t.hidden = true; t.textContent = ''; }")
                await action()
                js = "([s, t, c]) => { const e = document.querySelector(s); if (!e || (s === '#toast' && e.hidden)) return false; const x = e.textContent.trim(); return c ? x.includes(t) : x === t; }"
                try:
                    await pg.wait_for_function(js, arg=[where, awaited, contains], timeout=8000)
                    ok = True
                except Exception:  # noqa: BLE001 (o check diz o que apareceu)
                    ok = False
                txt = (await pg.evaluate("(s) => { const e = document.querySelector(s); return e ? e.textContent.trim() : ''; }", where))[:110]
                seen_items.append(txt)
                check(ok, f"{mode}: {name} → «{awaited}» ({txt})")

            def clicks(sel):
                return lambda: pg.click(sel)

            # ----- o Agora -----
            await sees("Buscar", clicks("#fetch"), "#search-msg", notice if mode == "erro" else WITHOUT)
            await pg.click('.tabbar [data-view="lista"]')
            # O erro da busca de um item fica no card dele
            await sees("Buscar de novo um item", clicks("#wish [data-buscapreco] >> nth=0"), "#wish .i-error", notice if mode == "erro" else WITHOUT)

            async def paste():
                await new_entry(pg)
                await pg.click("#text-btn")
                await pg.fill("#fotoTxt", "leite e pão de forma")
                await pg.click("#photo-read")
            await sees("Colar mensagem e Digitalizar", paste, "#photo-msg", notice)
            await pg.click("#text-btn")  # O quadrinho fecha a caixa (sem o Fechar)

            async def code():
                await new_entry(pg)
                await pg.click("#barcode-btn")
                await pg.fill("#barcode-num", "7891000100103")
                await pg.click("#barcode-find")
            await sees("o código de barras", code, "#barcode-msg", SHORT_WORDS if mode != "erro" else "Não achei esse código.")

            await close_dialog(pg)

            async def conversation():
                await pg.click('.header-top [data-acao="chat"]')
                await pg.fill("#chatTxt", "O que está acabando?")
                await pg.click("#chatEnv")
            await sees("a Conversa", conversation, ".chat-msg-body.error", notice)
            check(await pg.locator(".chat-msg-body.error button").count() == 1, f"{mode}: a Conversa oferece o Tentar de novo")
            await pg.click("#chat-close")
            await pg.wait_for_timeout(300)

            # ----- as Ofertas -----
            await pg.click('.tabbar [data-view="ofertas"]')
            await open_actions(pg.locator("#deals"))
            await sees("Comparar preço", clicks('#deals [data-act="comparar"] >> nth=0'), "#search-msg", notice if mode == "erro" else WITHOUT)

            async def circular():
                await pg.set_input_files("#flyer-file", PHOTO)
                await pg.wait_for_function("() => document.querySelectorAll('#flyer-prev img').length === 1")
                await pg.fill("#flyer-store", "Mercado Vale")
                await pg.click("#flyer-read")
            await sees("o encarte", circular, "#flyer-msg", notice)
            await pg.click("#flyer-close")

            # ----- Configurações › Casa e Lojas -----
            await open_more(pg, "casa")
            await sees("Encontrar lojas", clicks("#find-stores"), "#where-msg", WITHOUT if mode != "erro" else "Sem resposta.")
            # Os postos são a tela Mais › Combustíveis. Sem resposta, a tela diz o que houve, com o Tentar de novo
            await open_more(pg, "combustivel")
            await sees("os postos de combustível", clicks('#fuel-body [data-tenta="comb"]'), "#fuel-body .hint", SHORT_WORDS if mode != "erro" else "Não consegui abrir agora.")
            await open_more(pg, "lojas")
            await open_actions(pg.locator("#stores-cats"))
            await sees("Testar agora uma loja", clicks("[data-testar] >> nth=0"), "#toast", SHORT_WORDS if mode != "erro" else "Não consegui testar agora. Tente de novo.")
            await pg.locator("#stores-cats [data-have]").first.click()
            await sees("os Benefícios de uma loja", clicks('#window [data-have-part="benefits"]'), "#toast", WITHOUT if mode != "erro" else notice)
            await close_dialog(pg)

            async def coupons():
                await pg.set_input_files("#coupon-file", PHOTO)
                await pg.wait_for_function("() => document.querySelectorAll('#coupon-prev img').length === 1")
                await pg.click("#coupon-read")
            await sees("os cupons do app", coupons, "#coupon-msg", notice)

            # ----- Configurações -----
            await open_more(pg, "integracoes")
            await open_sources(pg)
            for k, name in (("sh", "Shopee"), ("al", "AliExpress"), ("sp", "SerpApi"), ("g", "Google"), ("b", "Brave"), ("ml", "Mercado Livre"), ("i", "Instagram")):
                await sees(f"Testar o {name}", clicks(f"#{k}-test"), f"#{k}St", SHORT_WORDS if mode != "erro" else "Sem resposta.")

            async def shopee():
                await pg.fill("#sh-app", "123")
                await pg.fill("#sh-password", "senha-de-teste")
                await pg.click("#sh-save")
            await sees("Salvar e testar a Shopee", shopee, "#shSt", SHORT_WORDS if mode != "erro" else "Sem resposta.")

            async def memoria():
                await pg.fill("#memTexto", "Ana prefere café sem açúcar")
                await pg.click("#mem-save")
            await sees("Adicionar na memória", memoria, "#toast", WITHOUT if mode != "erro" else notice)
            if mode != "erro":
                await sees("Verificar de novo a IA", clicks("#ai-test"), "#ai-search-st", WITHOUT)
                await sees("Verificar de novo o Falar", clicks("#speech-test"), "#speech-st", WITHOUT)
            await open_more(pg, "dados")
            await sees("Criar backup", clicks("#backup-create"), "#backup-msg", notice)
            # O erro do app também é um erro (a janela dizia que não havia nenhum), com o Tentar de novo embaixo
            OUT_MARK = SHORT_WORDS if mode != "erro" else "Não consegui abrir agora."
            for name, button, which, key, nothing_val in (("Ver versões", "#see-btn", "versoes", "api/versoes", "Nenhuma versão anterior."),
                                                   ("Ver backups", "#backup-see", "backups", "api/backups", "Nenhum backup. Toque em Criar backup.")):
                await sees(name, clicks(button), "#window-body", OUT_MARK + "Tentar de novo", contains=False)
                once_more = f'#window-body [data-tenta="{which}"]'
                await pg.click(once_more)
                await pg.wait_for_timeout(150)
                await sees(f"{name}, o Tentar de novo sem resposta", lambda: pg.wait_for_selector(once_more), "#window-body", OUT_MARK + "Tentar de novo", contains=False)
                gap = await pg.evaluate("(s) => { const b = document.querySelector(s).getBoundingClientRect(), t = document.querySelector('#window-body .hint').getBoundingClientRect(); return Math.round(b.top - t.bottom); }", once_more)
                check(gap == 18, f"{mode}: {name}, 18 px entre o aviso e o botão ({gap})")
                api.responses[key] = (200, {"disponivel": True, "backups": [], "versoes": []})
                await sees(f"{name}, o Tentar de novo com resposta", clicks(once_more), "#window-body", nothing_val)
                del api.responses[key]
                await pg.click("#window-x")
                await sees(f"{name}, de novo sem resposta", clicks(button), "#window-body", OUT_MARK + "Tentar de novo", contains=False)
                await pg.click("#window-x")

            async def reset():
                await pg.click("#zeroBtn")
                await pg.click("#zero-yes")
            await sees("Apagar tudo", reset, "#zeroMsg", notice)
            check(await pg.locator("#zeroBtn").is_visible(), f"{mode}: o Apagar tudo volta, e nada foi apagado")
            await open_more(pg, "aparencia")
            await sees("a cor do módulo", clicks('#mp-aparencia [data-v="azul"]'), "#toast", notice)

            english = [v for v in seen_items if any(x in v for x in ENGLISH)]
            check(english == [], f"{mode}: nenhum aviso em inglês ou quebrado na tela ({english})")
            check(pg.errors == [], f"{mode}: sem erros na página ({pg.errors})")
            await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
