# A página sozinha, sem o add-on (o modo exemplo, como na demonstração): o api/estado não responde e a página mostra o
# exemplo embutido, com o aviso no alto; a leitura de uma mensagem, o Falar e a Conversa fingem a IA, sem servidor.
# A página é a montada (app/www/index.html), servida pelo próprio Chromium: nenhum servidor nem porta.
import asyncio
import os

from playwright.async_api import async_playwright

from base_e2e import HERE, SHOTS, open_actions, open_have, open_sources, open_more, check, waits, close_dialog, new_entry, page, code_png, summary

PAGE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "app", "www", "index.html")
URL = "http://exemplo.test/"


async def open_(p, **kw):
    """A página do add-on num endereço de mentira; tudo o que ela pede (api/*, fontes) volta 404."""
    with open(PAGE, "rb") as f:  # os bytes do arquivo, como o servidor manda (o mesmo script para a cobertura)
        html = f.read()
    b, pg = await page(p, **kw)

    async def serve(route):
        if route.request.url.split("#")[0].rstrip("/") == URL.rstrip("/"):
            await route.fulfill(body=html, content_type="text/html")
        else:
            await route.fulfill(status=404, body="")
    await pg.context.route(URL + "**", serve)
    await pg.goto(URL)
    await waits(pg, "() => !document.getElementById('banner').hidden")
    return b, pg


DAY_COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa"]
# o que o script do <head> pinta antes de a página existir (sem o #banner ainda): o tema e a cor guardados no aparelho
WRITES = """(ui) => { try { if (ui !== null) localStorage.setItem('ofertas-bairro:ui', ui); } catch (e) {}
  window.__pinta = []; new MutationObserver((ms) => ms.forEach((m) => m.target === document.documentElement && window.__pinta.push([m.attributeName,
    document.documentElement.getAttribute(m.attributeName), !!document.getElementById('banner')])))
    .observe(document, {attributes: true, subtree: true, attributeFilter: ['data-theme', 'data-color']}); }"""


async def first_paint(p, ui):
    """O tema e a cor que o <head> põe antes do resto da página, com o ui guardado no aparelho (texto ou None)."""
    b, pg = await page(p)
    await pg.context.add_init_script(script="(" + WRITES + ")(" + ("null" if ui is None else repr(ui)) + ")")
    with open(PAGE, "rb") as f:
        html = f.read()
    await pg.context.route(URL + "**", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.url.rstrip("/") == URL.rstrip("/") else r.fulfill(status=404, body=""))
    await pg.goto(URL)
    await waits(pg, "() => !document.getElementById('banner').hidden")
    before = {a: v for a, v, after in await pg.evaluate("window.__pinta") if not after}
    day = await pg.evaluate("(() => { const d = new Date(); return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5); })()")
    await b.close()
    return before, DAY_COLORS[day % 11]


async def main():
    async with async_playwright() as p:
        # ----- o script do <head>: o tema e a cor do aparelho antes de a página desenhar (sem piscar) -----
        before, today = await first_paint(p, '{"tema":"claro","cor":"amarelo","corDia":false}')
        check(before == {"data-theme": "light", "data-color": "ouro"}, f"o tema claro e a cor de antes (amarelo vira ouro) já no começo ({before})")
        before, today = await first_paint(p, '{"tema":"escuro","cor":"bege","corDia":false}')
        check(before == {"data-theme": "dark", "data-color": "verde"}, f"o tema escuro; uma cor fora da paleta vira o verde ({before})")
        before, today = await first_paint(p, '{"cor":"grafite","corDia":false}')
        check(before == {"data-color": "grafite"}, f"o tema do sistema (nada marcado) e o grafite ({before})")
        before, today = await first_paint(p, None)
        check(before == {"data-color": today}, f"sem nada guardado, a Cor do dia ({before}, hoje {today})")
        before, today = await first_paint(p, "{quebrado")
        check(before == {}, f"o que está guardado não se lê: o <head> não pinta nada e a página segue ({before})")

        b, pg = await open_(p)
        # ----- o exemplo no alto -----
        check((await pg.text_content("#banner")).startswith("Exemplo."), "sem o add-on, o aviso «Exemplo.» no alto")
        check(await pg.text_content("#screenTitle") == "Agora", "abre no Agora")
        check(await pg.locator("#wish li.item").count() > 0, f"a lista do exemplo ({await pg.locator('#wish li.item').count()} itens)")
        check("Cupom de economia" in await pg.text_content("#receipt"), "o cupom de economia do exemplo")
        await pg.screenshot(path=os.path.join(SHOTS, "ecexemplo-agora.png"))

        # ----- Colar mensagem: no exemplo, a página separa os itens sozinha (na janela Novo item) -----
        await new_entry(pg)
        await pg.click("#text-btn")
        check(await pg.locator("#fotoTxt").is_visible(), "Colar mensagem abre a caixa de texto")
        await pg.click("#photo-read")
        check(await pg.text_content("#photo-msg") == "Cole o texto da mensagem.", "vazio, pede o texto")
        await pg.fill("#fotoTxt", "Oi\ncompra 2 pacotes de café, pão de forma e - Desinfetante lavanda\nObrigado")
        await pg.click("#photo-read")
        check(await pg.text_content("#photo-msg") == "A IA está lendo…", "lendo")
        await waits(pg, "() => document.querySelectorAll('#photo-items li').length > 0")
        names = await pg.locator("#photo-items textarea").evaluate_all("(ts) => ts.map((t) => t.value)")
        check(names == ["Café", "Pão de forma", "Desinfetante lavanda"], f"os itens da mensagem, sem o oi e o obrigado ({names})")
        lin = await pg.evaluate("""() => [...document.querySelectorAll('#photo-items li')].map((l) => { const q = l.querySelector('.quantity b'), c = l.querySelector('.chip'); return q ? Number(q.textContent) : c && c.textContent; })""")
        check(lin == [2, 1, "Já na lista"], f"a quantidade no − e + e o que já está na lista ({lin})")
        check("No Home Assistant, a sua IA lê a foto de verdade." in await pg.text_content("#photo-msg"), "o aviso do exemplo")
        before = await pg.locator("#wish li.item").count()
        await pg.locator("#photo-items [data-same='two']").click()  # já há Café 500 g no exemplo
        await pg.click("#photo-add")
        await pg.wait_for_timeout(300)
        item_list = await pg.evaluate("() => JSON.parse(localStorage.getItem('ofertas-bairro:v3')).lista.map((x) => x.produto)")
        qs = await pg.evaluate("() => JSON.parse(localStorage.getItem('ofertas-bairro:v3')).lista.filter((x) => ['Café', 'Pão de forma'].includes(x.produto)).map((x) => x.qtd || 1)")
        check(qs == [2, 1], f"1.144.0: e com a quantidade lida ({qs})")
        check(await pg.locator("#wish li.item").count() == before + 2 and "Café" in item_list and "Pão de forma" in item_list,
              f"Adicionar à lista põe os dois que faltavam ({before} → {await pg.locator('#wish li.item').count()})")

        # ----- Falar: no exemplo, sem microfone (http), a gravação é de mentira e a fala volta pronta -----
        await new_entry(pg)
        await pg.click("#speak-btn")
        await waits(pg, "() => document.getElementById('speech-mic-button').getAttribute('aria-label') === 'Pronto: enviar o que falei'")
        check("Ouvindo…" in await pg.text_content("#speech-state"), "o Falar já começa ouvindo")
        # No celular, a janela do Falar tem a largura da tela, como antes (só no computador ela é menor)
        wid = await pg.evaluate("() => [Math.round(document.querySelector('#window .window').getBoundingClientRect().width), document.documentElement.clientWidth]")
        check(wid[0] == wid[1], f"celular: o Falar com a largura da tela ({wid})")
        await pg.wait_for_timeout(500)
        await pg.click("#speech-mic-button")
        await waits(pg, "() => !document.getElementById('speech-transcript').hidden")
        check(await pg.text_content("#speech-transcript span") == "“Leite integral, 2 pacotes de café 500 g e detergente”", "mostra o que ouviu")
        await waits(pg, "() => document.getElementById('speech-box').hidden && document.querySelectorAll('#photo-items li').length > 0")
        names = await pg.locator("#photo-items textarea").evaluate_all("(ts) => ts.map((t) => t.value)")
        check(names == ["Leite integral", "Café 500 g", "Detergente"], f"separa os itens falados ({names})")
        check("o seu assistente de voz transcreve" in await pg.text_content("#photo-msg"), "o aviso do exemplo no Falar")
        await close_dialog(pg)

        # ----- a Conversa finge a IA -----
        await pg.click('.header-top [data-acao="chat"]')
        await pg.fill("#chatTxt", "O que comprar hoje?")
        await pg.click("#chatEnv")
        await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 1")
        txt = await pg.locator(".chat-msg-body.ai-mark").last.text_content()
        check(txt.startswith("No Home Assistant, a sua IA responde aqui"), f"a resposta do exemplo ({txt[:60]})")
        actions = await pg.locator(".chat-msg-body.ai-mark button").all_text_contents()
        check(any("Detergente 500 ml" in a for a in actions) and any("Ofertas" in a for a in actions), f"as ações sugeridas ({actions})")
        await pg.click("#chat-close")
        await pg.wait_for_timeout(300)

        # ----- Integrações: o Uso da IA do exemplo, com o site de cada IA em uso -----
        await open_more(pg, "integracoes")
        await waits(pg, "() => document.querySelectorAll('#usage-chart .usage-bar').length === 7")
        # O número de hoje aparece uma vez só, no quadrinho
        today = " ".join((await pg.inner_text("#usage-tiles .usage-tile")).split())
        check(today.upper().startswith("HOJE 6") and await pg.locator("#usage-cap").is_hidden(), f"o Uso da IA do exemplo ({today})")
        check(await pg.text_content("#usage-prov-notes") == "Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage. O saldo fica em Billing.", "o site da IA em uso (Gemini)")
        check("Em 7 dias" not in await pg.text_content("#usage-body"), "sem o Em 7 dias")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()

        # ----- o que só o Home Assistant faz: no exemplo, cada botão diz o que faria lá -----
        b, pg = await open_(p)

        async def notifies(click_tap, text, where="#toast"):
            await pg.click(click_tap)
            try:
                await pg.wait_for_function("([o, t]) => { const e = document.querySelector(o); return !!e && !e.hidden && e.textContent.includes(t); }",
                                           arg=[where, text], timeout=8000)
                ok = True
            except Exception:  # noqa: BLE001 (o check diz o que apareceu)
                ok = False
            check(ok, f"{click_tap}: «{text}» ({await pg.text_content(where)})")

        await notifies("#fetch", "No Home Assistant, este botão busca as ofertas do seu CEP na hora.")
        await pg.locator("#wish details.i-actions-detail >> nth=0").evaluate("d => { d.open = true; }")  # Nas Ações
        await notifies("#wish [data-buscapreco] >> nth=0", "No Home Assistant, este botão procura o preço só deste item.")
        await new_entry(pg)
        await pg.click("#barcode-btn")
        await pg.fill("#barcode-num", "7891000100103")
        await notifies("#barcode-find", "No Home Assistant, o EconomIA procura o nome do produto; aqui, escreva o nome.", "#barcode-msg")
        check(await pg.locator("#barcode-result").is_visible(), "o campo do nome para pôr na lista")
        await close_dialog(pg)
        await pg.click('.tabbar [data-view="ofertas"]')
        await open_actions(pg.locator("#deals"))
        await notifies('#deals [data-act="comparar"] >> nth=0', "No Home Assistant, este botão procura o mesmo produto nas outras lojas.")
        await open_more(pg, "lojas")
        await notifies("#find-stores-2", "No Home Assistant, este botão registra as lojas perto de casa pelo mapa.")
        await open_more(pg, "dados")
        await notifies("#backup-create", "No Home Assistant, este botão grava o backup na pasta share/economia.")
        await notifies("#export-xlsx", "No Home Assistant, este botão baixa o arquivo da sua lista.")
        await pg.click("#backup-see")
        await waits(pg, "() => !document.getElementById('window').hidden")
        check(await pg.text_content("#window-heading-txt") == "Backups" and "aparecem os backups da pasta share/economia" in await pg.text_content("#window-body"),
              "Ver backups abre a janela com o aviso do exemplo")
        await pg.click("#window-x")
        await pg.click("#see-btn")
        await waits(pg, "() => !document.getElementById('window').hidden && document.getElementById('window-heading-txt').textContent === 'Versões anteriores'")
        check("No Home Assistant, aqui aparecem as cópias." in await pg.text_content("#window-body"), "Ver versões abre a janela com o aviso do exemplo")
        await pg.click("#window-x")
        n = await pg.locator("#wish li.item").count()
        await pg.click("#zeroBtn")
        await notifies("#zero-yes", "No Home Assistant, este botão apaga tudo (com uma cópia em Versões anteriores).")
        check(await pg.locator("#zeroBtn").is_visible() and await pg.locator("#zero-confirm").is_hidden(), "a confirmação fecha e nada é apagado")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await pg.click('.tabbar [data-view="lista"]')
        check(await pg.locator("#wish li.item").count() == n, "a lista continua igual")

        # ----- Integrações, Opções, Casa e Lojas no exemplo -----
        await open_more(pg, "integracoes")
        await open_sources(pg)
        sources = await pg.evaluate("() => [...document.querySelectorAll('#sources > .source')].filter((l) => l.getClientRects().length).map((l) => l.querySelector('.grouping-l').textContent.trim())")
        check(sources == [n + "· Desligado" for n in ("Shopee", "AliExpress", "SerpApi", "TomTom", "Google Places", "Brave Search", "Instagram")], f"1.153.0: o Mais fontes de preço do exemplo ({sources})")
        for k, name in (("sh", "a loja com as chaves dela"), ("al", "a loja com as chaves dela"), ("sp", "a Amazon, o Google Shopping e o Mercado Livre com a chave do SerpApi"),
                        ("g", "o Google Maps com a chave"), ("b", "o Brave com a chave"), ("i", "o Instagram com a chave da Meta")):
            check(await pg.text_content(f"#{k}St") == f"No Home Assistant, aqui você liga {name}.", f"{k}: o que a integração liga no Home Assistant")
            await notifies(f"#{k}-save", "Só no Home Assistant")
        check(await pg.text_content("#speech-st") == "Pronto para ouvir · Transcreve com Home Assistant Cloud.", "o Falar do exemplo, pelo Home Assistant Cloud")
        await pg.select_option("#ai-speech", "stt.google_generative_ai_stt")
        await waits(pg, "() => document.getElementById('speech-st').textContent.includes('Google Generative AI STT')")
        check(True, "escolher outra fala para texto muda o cartão")
        await open_more(pg, "opcoes")
        check(await pg.text_content("#option-direct-st") == "No Home Assistant, aqui aparece qual loja de cada mercado atende o seu CEP.", "a busca direta no exemplo")
        await pg.click("#option-rep-cron")
        await open_more(pg, "casa")
        await notifies("#find-stores", "No Home Assistant, este botão registra as lojas perto de casa pelo mapa.")
        # O Combustível é a tela Mais › Combustíveis (um cartão por combustível)
        await open_more(pg, "combustivel")
        await pg.click("#fuel-search-button")
        await waits(pg, "() => document.querySelectorAll('#fuel-body .fuel-card').length > 0")
        check((await pg.text_content("#fuel-hint")).startswith("Postos a até"), f"os postos do exemplo ({await pg.text_content('#fuel-hint')})")
        await open_more(pg, "lojas")
        await notifies("#benefit-all", "No Home Assistant, a IA procura os benefícios do clube de todas as lojas.")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")

        # ----- o campo de texto aumenta puxando o canto, e o tamanho fica guardado no aparelho (text-areas.js) -----
        await pg.click('.tabbar [data-view="lista"]')
        await new_entry(pg)
        await pg.click("#text-btn")
        await pg.locator("#fotoTxt").evaluate("(t) => t.scrollIntoView({block: 'center'})")
        cx = await pg.locator("#fotoTxt").bounding_box()
        await pg.mouse.move(cx["x"] + cx["width"] - 3, cx["y"] + cx["height"] - 3)
        await pg.mouse.down()
        await pg.mouse.move(cx["x"] + cx["width"] - 3, cx["y"] + cx["height"] + 77, steps=5)
        await pg.mouse.up()
        await waits(pg, "() => Object.keys(localStorage).some((k) => k.startsWith('textareas:') && k.endsWith(':fotoTxt'))")
        top_edge = (await pg.locator("#fotoTxt").bounding_box())["height"]
        check(top_edge > cx["height"] + 60, f"puxar o canto aumenta o campo ({round(cx['height'])} → {round(top_edge)} px)")
        await pg.reload()
        await waits(pg, "() => !document.getElementById('banner').hidden")
        await new_entry(pg)
        await pg.click("#text-btn")
        once_more = (await pg.locator("#fotoTxt").bounding_box())["height"]
        check(abs(once_more - top_edge) < 2, f"aberto de novo, o campo volta do tamanho que ficou ({round(once_more)} px)")
        await close_dialog(pg)

        # ----- o encarte e os cupons do app pelos prints: no exemplo, a leitura é de mentira -----
        photo = {"name": "encarte.png", "mimeType": "image/png", "buffer": code_png("7891000100103", module=2, background=(300, 220))}
        await pg.click('.tabbar [data-view="ofertas"]')
        await pg.set_input_files("#flyer-file", photo)
        await waits(pg, "() => !document.getElementById('flyer-box').hidden && document.querySelectorAll('#flyer-prev img').length === 1")
        check(await pg.text_content("#flyer-msg") == "1 foto. Diga de qual loja é e toque em Ler com IA.", "o encarte: a foto e o que falta")
        await pg.fill("#flyer-store", "Mercado Vale")
        await pg.click("#flyer-read")
        await waits(pg, "() => document.getElementById('flyer-msg').textContent.startsWith('No Home Assistant')")
        check(await pg.text_content("#flyer-msg") == "No Home Assistant, a IA lê o encarte do Mercado Vale e os preços entram nas ofertas e na sua lista.",
              "Ler com IA no exemplo diz o que faria com o encarte")
        await pg.click("#flyer-close")
        check(await pg.locator("#flyer-prev img").count() == 0 and await pg.input_value("#flyer-store") == "", "Fechar tira a foto e a loja")

        await open_more(pg, "lojas")
        await pg.set_input_files("#coupon-file", [dict(photo, name="cupom1.png"), dict(photo, name="cupom2.png")])
        await waits(pg, "() => document.querySelectorAll('#coupon-prev img').length === 2")
        check(await pg.text_content("#coupon-msg") == "2 prints. Junte todos e toque em Digitalizar com IA.", "os cupons do app: dois prints")
        await pg.click("#coupon-prev .photo-rm >> nth=1")
        check(await pg.locator("#coupon-prev img").count() == 1 and (await pg.text_content("#coupon-msg")).startswith("1 print."), "o × tira um print")
        await pg.click("#coupon-read")
        await waits(pg, "() => document.querySelectorAll('#coupon-items li').length === 2")
        check((await pg.text_content("#coupon-msg")).startswith("Achei 2 cupons.") and "No Home Assistant, a IA lê seus prints de verdade." in await pg.text_content("#coupon-msg"),
              "Digitalizar com IA no exemplo: dois cupons de mentira")
        marked_items = await pg.locator("#coupon-items li input[type=checkbox]").evaluate_all("(cs) => cs.map((c) => c.checked)")
        check(marked_items == [True, True], f"as duas lojas reconhecidas pelo nome, marcadas ({marked_items})")
        await pg.click("#coupon-add")
        await pg.wait_for_timeout(300)
        mine_list = await pg.evaluate("() => JSON.parse(localStorage.getItem('ofertas-bairro:v3')).cupons_meus.map((c) => c.rede + ':' + c.beneficio + ':' + (c.codigo || ''))")
        check("estrela:R$ 10 acima de R$ 150:ESTRELA10" in mine_list and "drogalua:15% em vitamina C:" in mine_list, f"Guardar guarda os dois cupons, com o código ({mine_list})")
        await open_actions(pg.locator("#mp-lojas li.row", has=pg.locator('input[data-rede="azul"]')))
        await notifies('[data-testar="azul"]', "No Home Assistant, este botão testa o preço desta loja na hora.")
        await open_have(pg, "azul")
        await notifies('#window [data-have-part="benefits"]', "No Home Assistant, a IA procura os benefícios do clube desta loja.")
        await close_dialog(pg)

        # ----- a Memória da IA, o Testar a IA, a cor, a planilha e a Conversa falada no exemplo -----
        await open_more(pg, "integracoes")
        await waits(pg, "() => document.querySelectorAll('#mem-list [data-mem]').length === 1")
        check("O café é sempre o da marca azul" in await pg.text_content("#mem-list"), "a Memória da IA do exemplo")
        await pg.fill("#memTexto", "oi")
        await notifies("#mem-save", "Escreva o que é para lembrar.")
        await pg.fill("#memTexto", "Ana não come glúten")
        await pg.click("#mem-save")
        await waits(pg, "() => document.querySelectorAll('#mem-list [data-mem]').length === 2")
        check("Ana não come glúten" in await pg.text_content("#mem-list") and await pg.input_value("#memTexto") == "", "Adicionar na memória põe a frase e limpa o campo")
        await pg.click("#mem-list [data-mem] >> nth=0")
        await waits(pg, "() => document.querySelectorAll('#mem-list [data-mem]').length === 1")
        check("O café é sempre" not in await pg.text_content("#mem-list"), "a lixeira apaga a frase")
        await pg.click("#ai-test")
        await waits(pg, "() => document.getElementById('ai-search-st').textContent === 'Pronta para buscar ofertas.'")
        check(await pg.text_content("#ai-photos-st") == "Pronta para ler fotos.", "Verificar de novo testa a IA de fotos e a de busca")
        await open_more(pg, "aparencia")
        await pg.click('#mp-aparencia [data-v="azul"]')
        await waits(pg, "() => document.documentElement.getAttribute('data-color') === 'azul'")
        check(await pg.evaluate("() => JSON.parse(localStorage.getItem('ofertas-bairro:v3')).cor") == "azul", "escolher o Azul pinta o app e fica guardado no exemplo")
        await open_more(pg, "dados")
        await pg.set_input_files("#imp-file", {"name": "lista.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "buffer": b"PK\x03\x04"})
        await waits(pg, "() => document.getElementById('impMsg').textContent !== ''")
        check(await pg.text_content("#impMsg") == "No Home Assistant, a planilha do Exportar volta para a lista.", "a planilha no Importar diz o que faria")
        await pg.click('.header-top [data-acao="chat"]')
        await pg.click("#chatMic")
        await waits(pg, "() => document.getElementById('chatMicN') && document.getElementById('chatMicN').textContent === 'Pronto'")
        await pg.wait_for_timeout(600)
        await pg.click("#chatMic")
        await waits(pg, "() => document.getElementById('chatTxt').value === 'Onde a compra fica mais barata?'")
        check(await pg.locator("#chatEnv").is_visible(), "falar na Conversa: a fala de mentira vai para a caixa, pronta para enviar")
        await pg.click("#chatEnv")
        await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length >= 1")
        check((await pg.locator(".chat-msg-body.from-me").last.text_content()) == "Onde a compra fica mais barata?", "e o Enviar manda a pergunta, que a IA do exemplo responde")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")

        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
