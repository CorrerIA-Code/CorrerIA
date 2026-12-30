# EconomIA 0.19.0: Ler com IA, com o Home Assistant falso: Colar mensagem (itens, "Já na lista", quantidade, ajustar o
# nome e desmarcar antes de adicionar), Escolher fotos (miniaturas, tirar uma, anexos para a IA de fotos), erro da IA,
# Falar com o microfone falso do Chromium (fala para texto do HA → a IA separa os itens), o encarte ou print de preços
# na tela Ofertas (as ofertas entram) e os prints da carteira de cupons do app em Mais › Lojas.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, Err, FakeHA, open_more, category, check, waits, state, close_dialog, new_entry, page, code_png, summary

IMG = code_png("7891000100103", module=2, height=80, background=(400, 300))
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [], "categorias": [
    category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)]), category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 1.2)])]}


def read_list(body):
    t = body["instructions"]
    if body.get("attachments"):
        return {"itens": [{"produto": "Arroz Tio João 5 kg", "quantidade": "2"}]}
    if "quebrar" in t:
        return Err(500, "Internal Server Error")
    return {"itens": [{"produto": "leite integral", "quantidade": "2"}, {"produto": "Pinho Sol"}, {"produto": "Pão de forma"}]}


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.states["stt.home_assistant_cloud"] = state("stt.home_assistant_cloud", "unknown", friendly_name="Home Assistant Cloud")
    ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"}], "preferred_pipeline": "p1"}
    ha.ai_answers("foto ou mensagem", read_list)
    ha.ai_answers("lista de compras falada", {"itens": [{"produto": "Café 500 g", "quantidade": "2"}, {"produto": "Detergente"}]})
    ha.ai_answers(("Ler os encartes", "Mercado Solaris"), {"validade": None, "ofertas": [{"produto": "Café Pilão 500 g", "preco": 15.98}, {"produto": "Picanha kg", "preco": 59.9, "unidade": "kg"}],
                                              "lista": [{"item": 2, "precos": [{"preco": 15.98}]}]})
    ha.ai_answers("cupons de desconto", {"cupons": [{"loja": "Farmácia Azul", "beneficio": "20% em Colgate", "condicao": "Ativado no app", "valido_ate": "2099-01-31"},
                                             {"loja": "Loja Desconhecida", "codigo": "X10", "beneficio": "R$ 10 acima de R$ 80"}]})
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "ia": {"fotos": "ai_task.claude"},
           "lista": [{"produto": "Leite integral"}, {"produto": "Café Pilão 500 g"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p, args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"], permissions=["microphone", "camera"])
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            # ----- Colar mensagem (um dos quadrinhos da janela Novo item) -----
            await new_entry(pg)
            await pg.click("#text-btn")
            check(await pg.locator("#fotoTxt").is_visible() and await pg.locator("#photo-read").is_visible(), "Colar mensagem abre o campo")
            await pg.click("#photo-read")
            check(await pg.text_content("#photo-msg") == "Cole o texto da mensagem.", "sem texto: pede o texto")
            await pg.fill("#fotoTxt", "Amor, compra 2 leites, Pinho Sol e pão de forma. Bjs")
            await pg.click("#photo-read")
            check(await pg.text_content("#photo-msg") == "A IA está lendo…" and await pg.is_disabled("#photo-read"), "lendo")
            await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 3")
            check(await pg.text_content("#photo-msg") == "Achei 3 itens. Confira, ajuste o nome se precisar e adicione.", "achou 3 itens")
            milk = pg.locator("#photo-items li").nth(0)
            check((await milk.inner_text()).upper().count("JÁ NA LISTA") == 1 and await milk.locator("input[type=checkbox]").is_disabled(), "o leite já está na lista")
            check(await milk.locator(".quantity").count() == 0 and await pg.locator("#photo-items li .quantity b").all_inner_texts() == ["1", "1"], "1.144.0: o − e + só no que vai entrar")
            check('"""Amor, compra 2 leites, Pinho Sol e pão de forma. Bjs"""' in ha.ai_calls[-1]["instructions"], "o texto colado vai para a IA")
            await pg.locator("#photo-box").screenshot(path=SHOTS + "/ecia-mensagem.png")
            await pg.locator("#photo-items li").nth(1).locator("textarea").fill("Pinho Sol Original 500 ml")
            ta = pg.locator("#photo-items li").nth(0).locator("textarea")
            check(await ta.evaluate("(e) => e.scrollHeight <= e.clientHeight + 2"), "1.20.0: o nome do item à vista, inteiro (a caixa cresce com o texto)")
            await pg.locator("#photo-items li").nth(2).locator("input[type=checkbox]").uncheck()
            await pg.click("#photo-add")
            await pg.wait_for_timeout(800)
            check(await pg.text_content("#toast") == "1 item entrou na lista. Os preços aparecem depois da próxima busca." and await pg.locator("#window").is_hidden(), "adicionado; a janela fecha")
            names = [i["produto"] for i in app.saved_config()["lista"]]
            check("Pinho Sol Original 500 ml" in names and "Pão de forma" not in names and names.count("Leite integral") == 1, f"o nome ajustado entra, o desmarcado não ({names})")
            check(await pg.locator("#photo-box").is_hidden(), "a caixa fecha")
            # ----- Escolher fotos -----
            await new_entry(pg)
            await pg.set_input_files("#photo-file", [{"name": "a.png", "mimeType": "image/png", "buffer": IMG}, {"name": "b.png", "mimeType": "image/png", "buffer": IMG}])
            await waits(pg, "() => document.querySelectorAll('#photo-prev .photo-th').length === 2")
            check(await pg.text_content("#photo-msg") == "", "2 fotos escolhidas (sem aviso redundante)")
            await pg.click('#photo-prev .photo-rm[data-i="1"]')
            check(await pg.locator("#photo-prev .photo-th").count() == 1 and await pg.text_content("#photo-msg") == "", "tirar uma foto")
            await pg.locator("#photo-box").screenshot(path=SHOTS + "/ecia-fotos.png")
            await pg.click("#photo-read")
            await waits(pg, "() => /Arroz/.test(document.getElementById('photo-items').innerHTML)")
            c = ha.ai_calls[-1]
            check(c["entity_id"] == "ai_task.claude" and len(c["attachments"]) == 1 and c["attachments"][0]["media_content_type"] == "image/jpeg",
                  "a foto vai reduzida, em JPEG, para a IA de fotos")
            check("1 imagem(ns) em anexo" in c["instructions"], "o pedido diz quantas fotos")
            # A quantidade lida no − e +, e é ela que entra
            qt = pg.locator("#photo-items li .quantity")
            check(await qt.locator("b").inner_text() == "2", "a quantidade lida na foto")
            await qt.locator('[data-fq="1"]').click()
            await qt.locator('[data-fq="1"]').click()
            await qt.locator('[data-fq="-1"]').click()
            await pg.locator("#photo-box").screenshot(path=SHOTS + "/ecia-quantidade.png")
            await pg.click("#photo-add")
            await pg.wait_for_timeout(800)
            rice = [i for i in app.saved_config()["lista"] if i["produto"] == "Arroz Tio João 5 kg"]
            check(rice and rice[0].get("qtd") == 3, f"o item da foto entrou, com a quantidade da tela ({rice})")
            # ----- erro da IA -----
            await new_entry(pg)
            await pg.click("#text-btn")
            await pg.fill("#fotoTxt", "quebrar tudo")
            await pg.click("#photo-read")
            await waits(pg, "() => document.getElementById('photo-msg').classList.contains('err')")
            check(await pg.text_content("#photo-msg") == "A IA não respondeu. Tente de novo.", "erro da IA aparece")
            check(not await pg.is_disabled("#photo-read"), "dá para tentar de novo")
            await pg.click("#text-btn")  # O quadrinho fecha a caixa (sem o Fechar)
            check(await pg.locator("#photo-box").is_hidden(), "o Colar mensagem fecha no mesmo quadrinho")
            # ----- Falar -----
            await waits(pg, "() => !document.getElementById('speak-btn').hidden")
            check(await pg.locator(".header-top .mic-top.only-speech").is_visible(), "o microfone aparece no alto (o HA tem fala para texto)")
            # O Falar abre a janela Falar, como nos outros apps: o título com o ícone, o círculo e, embaixo, só o Pronto verde
            await pg.click("#speak-btn")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('speech-state').textContent)")
            dlg = await pg.evaluate("""() => [!document.getElementById('window').hidden, document.getElementById('window-heading-txt').textContent, document.querySelectorAll('#window-ic svg').length,
                !!document.querySelector('#window-body #speech-box'), [...document.querySelectorAll('#window-body button.btn, #window-body .ghost')].map((b) => b.textContent.trim()),
                getComputedStyle(document.getElementById('speech-ready')).backgroundColor, Math.round(document.getElementById('speech-ready').getBoundingClientRect().height)]""")
            check(dlg[:5] == [True, "Falar", 1, True, ["Pronto"]] and dlg[5] == "rgb(26, 127, 55)" and dlg[6] == 50, f"a janela Falar, com o ícone, o círculo e só o Pronto verde ({dlg})")
            check(await pg.locator("#speech-box .vz-ok").is_visible() and await pg.locator("#speech-box .vz-mic").is_hidden(), "gravando: o botão vira o de pronto")
            await pg.locator("#speech-box").screenshot(path=SHOTS + "/ecia-ouvindo.png")
            await pg.screenshot(path=SHOTS + "/ecia-falar-janela.png")
            # o Voltar gravando só para de gravar; o seguinte fecha a janela
            await pg.go_back()
            await waits(pg, "() => !/Ouvindo/.test(document.getElementById('speech-state').textContent)")
            check(not await pg.locator("#window").is_hidden(), "o Voltar gravando: para, e a janela fica")
            await pg.go_back()
            # Aberto do Novo item, ele volta (com a entrada dele no histórico)
            await waits(pg, "() => !document.getElementById('window').hidden && document.getElementById('window-heading-txt').textContent === 'Novo item'")
            check(await pg.evaluate("() => !!(history.state && history.state.janela && !history.state.gravando)") and await pg.locator("#photo-box #speech-box").count() == 1
                  and await pg.locator("#photo-box").is_hidden(), "o segundo Voltar fecha a janela Falar e o Novo item volta; o círculo volta para ele, com a caixa fechada")
            # o X gravando fecha a janela e tira as duas entradas do histórico (com o que já estava escrito no Item)
            await pg.fill("#new-item", "Granola")
            await pg.click("#speak-btn")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('speech-state').textContent)")
            await pg.click("#window-x")
            await waits(pg, "() => document.getElementById('window-heading-txt').textContent === 'Novo item'")
            await pg.wait_for_timeout(400)
            check(await pg.evaluate("() => !!(history.state && history.state.janela && !history.state.gravando)") and await pg.locator("#window").is_visible(),
                  "o X gravando: fecha o Falar, o Novo item volta, e não sobra entrada da gravação no histórico")
            check(await pg.input_value("#new-item") == "Granola", "o que já estava escrito no Item continua na volta do Falar")
            await pg.fill("#new-item", "")
            # o Pronto: fecha a janela, e o que foi dito vai para o Adicionar item
            await pg.click("#speak-btn")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('speech-state').textContent)")
            await pg.wait_for_timeout(1500)
            await pg.click("#speech-ready")
            await waits(pg, "() => document.getElementById('window-heading-txt').textContent === 'Novo item' && !!document.querySelector('#window-body #photo-box:not([hidden])')")
            await pg.wait_for_timeout(400)
            check(await pg.evaluate("() => !!(history.state && history.state.janela && !history.state.gravando)"), "o Pronto fecha o Falar; o Novo item volta com o que foi dito, sem sobrar entrada da gravação")
            await waits(pg, "() => !document.getElementById('speech-transcript').hidden")
            check(await pg.text_content("#speech-transcript span") == "“leite integral e café”", "mostra o que ouviu")
            await waits(pg, "() => /Detergente/.test(document.getElementById('photo-items').innerHTML)")
            stt = ha.requests_of("/api/stt/")[-1]
            check(stt[1] == "/api/stt/stt.home_assistant_cloud" and len(stt[3]) >= 16000 * 2 * 1 and "sample_rate=16000" in stt[2]["X-Speech-Content"],
                  f"o áudio PCM vai para a fala para texto do assistente preferido ({len(stt[3])} bytes)")
            check(ha.ai_calls[-1]["task_name"] == "EconomIA: Ler a lista de compras falada" and "leite integral e café" in ha.ai_calls[-1]["instructions"], "a IA separa os itens da fala")
            await pg.locator("#photo-box").screenshot(path=SHOTS + "/ecia-falar.png")
            await close_dialog(pg)
            # ----- encarte ou print de preços (Ofertas) -----
            await pg.click('.tabbar [data-view="ofertas"]')
            await pg.set_input_files("#flyer-file", [{"name": "enc.png", "mimeType": "image/png", "buffer": IMG}])
            await waits(pg, "() => !document.getElementById('flyer-box').hidden")
            check(await pg.text_content("#flyer-msg") == "1 foto. Diga de qual loja é e toque em Ler com IA.", "encarte escolhido")
            await pg.click("#flyer-read")
            check(await pg.text_content("#flyer-msg") == "Diga de qual loja é o encarte.", "pede a loja")
            # As lojas sugeridas no visual do app, logo abaixo do campo (nada de <datalist>, a lista do celular)
            check(await pg.evaluate("() => document.querySelectorAll('datalist, input[list]').length") == 0, "sem <datalist> na página")
            # no celular o app não põe o foco no campo sozinho (o teclado abriria): as sugestões vêm no toque
            await pg.locator("#flyer-store").tap()
            await waits(pg, "() => document.querySelector('#flyer-box .sug-box')")
            sug = [t.strip() for t in await pg.locator("#flyer-box .sug-op").all_inner_texts()]
            check("Mercado Sol" in sug and len(sug) <= 6, f"no campo, as lojas de mercado ({sug})")
            together = await pg.evaluate("() => [document.getElementById('flyer-store').getBoundingClientRect(), document.querySelector('#flyer-box .sug-box').getBoundingClientRect()].map((r) => [r.left, r.right, r.top, r.bottom])")
            check(0 <= together[1][2] - together[0][3] <= 12 and abs(together[1][0] - together[0][0]) < 2 and abs(together[1][1] - together[0][1]) < 2, f"embaixo do campo, da mesma largura ({together})")
            await pg.fill("#flyer-store", "xyz")
            check(await pg.locator("#flyer-box .sug-box").count() == 0, "nada combina: some")
            await pg.fill("#flyer-store", "SOL")
            check([t.strip() for t in await pg.locator("#flyer-box .sug-op").all_inner_texts()] == ["Mercado Sol"], "combina sem diferença de maiúsculas")
            await pg.locator("#flyer-box").screenshot(path=SHOTS + "/ecia-sugestoes.png")
            await pg.locator("#flyer-box .sug-op").first.tap()
            await pg.wait_for_timeout(400)
            check(await pg.input_value("#flyer-store") == "Mercado Sol" and await pg.locator("#flyer-box .sug-box").count() == 0, "tocar preenche o campo e fecha")
            check(await pg.text_content("#flyer-msg") == "Diga de qual loja é o encarte.", "o toque não cai no botão de baixo")
            await pg.fill("#flyer-store", "Mercado Solaris")
            await pg.click("#flyer-read")
            await waits(pg, "() => /Li 2 ofertas/.test(document.getElementById('flyer-msg').textContent)")
            check(await pg.text_content("#flyer-msg") == "Li 2 ofertas do Mercado Solaris. 1 item da sua lista ganhou preço: Café Pilão 500 g.", f"resultado do encarte ({await pg.text_content('#flyer-msg')})")
            await waits(pg, "() => /Picanha/.test(document.getElementById('deals').textContent)")
            check("Mercado Solaris" in await pg.text_content("#deals"), "a loja do encarte entra nas Ofertas")
            # Com uma loja só, o Filtros não pergunta qual (fica o Só o que está na lista)
            check(await pg.locator("#filters [data-loja]").count() == 0 and await pg.locator("#of-only-list").count() == 1, "com uma loja só, nenhum botão de loja no Filtros")
            await pg.locator("#v-ofertas").screenshot(path=SHOTS + "/ecia-encarte.png")
            # ----- prints da carteira de cupons -----
            await open_more(pg, "lojas")
            # O Tirar foto é a câmera do app, que fica aberta para o próximo print até o Pronto; ao lado, o Escolher prints
            sources = await pg.evaluate("() => [...document.querySelectorAll('#coupon-mine .coupon-sources > *')].map((b) => [b.textContent.trim(), !!b.querySelector('svg'), Math.round(b.getBoundingClientRect().height)])")
            check(sources == [["Tirar foto", True, 50], ["Escolher prints", True, 50]], f"o Tirar foto e o Escolher prints, com o ícone ({sources})")
            await pg.click("#coupon-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden && document.getElementById('barcode-video').readyState >= 2")
            check(await pg.locator("#barcode-cam-gal").is_hidden() and await pg.get_attribute("#barcode-cam-ui", "aria-label") == "Tirar foto", "a câmera do app, sem o Escolher foto do código")
            await pg.click("#barcode-cam-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ready').hidden")
            await pg.click("#barcode-cam-photo")
            await waits(pg, "() => /^2 fotos/.test(document.getElementById('barcode-cam-tip').textContent)")
            check(await pg.locator("#barcode-cam-ui").is_visible(), "a câmera fica aberta para o próximo print")
            await pg.click("#barcode-cam-ready")
            await waits(pg, "() => document.getElementById('barcode-cam-ui').hidden && document.querySelectorAll('#coupon-prev .photo-th').length === 2")
            check(await pg.text_content("#coupon-msg") == "2 prints. Junte todos e toque em Digitalizar com IA.", "as duas fotos nos prints, prontas para ler")
            document_hist = await pg.evaluate("() => !!(history.state && history.state.cam)")
            check(not document_hist, "o Pronto tira a entrada da câmera do histórico")
            await pg.click("#coupon-close")
            await pg.set_input_files("#coupon-file", [{"name": "cup.png", "mimeType": "image/png", "buffer": IMG}])
            await waits(pg, "() => !document.getElementById('coupon-box').hidden")
            await pg.click("#coupon-read")
            await waits(pg, "() => document.querySelectorAll('#coupon-items li').length === 2")
            check(await pg.text_content("#coupon-msg") == "Achei 2 cupons. Confira a loja de cada um e guarde.", "achou os cupons")
            rows = pg.locator("#coupon-items li")
            check(await rows.nth(0).locator("select").input_value() == "farm-farmacia-azul" and await rows.nth(0).locator("input[type=checkbox]").is_checked(), "a loja conhecida já vem marcada")
            check(await rows.nth(1).locator("select").input_value() == "" and not await rows.nth(1).locator("input[type=checkbox]").is_checked(), "a desconhecida pede a loja")
            await rows.nth(1).locator("select").select_option("merc-mercado-sol")
            check(await rows.nth(1).locator("input[type=checkbox]").is_checked(), "escolher a loja marca o cupom")
            await pg.locator("#coupon-mine").screenshot(path=SHOTS + "/ecia-cupons.png")
            await pg.click("#coupon-add")
            await pg.wait_for_timeout(800)
            mine_list = app.saved_config().get("cupons_meus") or []
            check(sorted((c["rede"], c["beneficio"], c.get("codigo")) for c in mine_list) == [("farm-farmacia-azul", "20% em Colgate", None), ("merc-mercado-sol", "R$ 10 acima de R$ 80", "X10")],
                  f"os cupons guardados ({mine_list})")
            check(await pg.locator("#coupon-list li").count() == 2, "aparecem na lista de cupons")
            # O Apagar do cupom era uma palavra sublinhada; agora, o botão vermelho da lixeira, com o Desfazer
            lix = pg.locator("#coupon-list .mem-del")
            med = await lix.evaluate_all("(bs) => bs.map((b) => { const r = b.getBoundingClientRect(), c = getComputedStyle(b); return [Math.round(r.width), Math.round(r.height), !!b.querySelector('svg'), c.borderTopColor === c.color || c.borderTopWidth, (b.getAttribute('aria-label') || '').indexOf('Apagar o cupom ') === 0]; })")
            check(len(med) == 2 and all(m[0] == 44 and m[1] == 44 and m[2] and m[4] for m in med), f"cada cupom com a lixeira de 44 px ({med})")
            await lix.nth(0).click()
            await pg.wait_for_timeout(700)
            check(len(app.saved_config().get("cupons_meus") or []) == 1 and "Cupom apagado" in await pg.text_content("#toast"), "apaga, com o aviso")
            await pg.click("#toast button")
            await waits(pg, "() => document.querySelectorAll('#coupon-list li').length === 2")
            for _ in range(40):  # a gravação, com o computador ocupado, pode levar mais que um instante
                if len(app.saved_config().get("cupons_meus") or []) == 2:
                    break
                await pg.wait_for_timeout(100)
            check(len(app.saved_config().get("cupons_meus") or []) == 2, f"o Desfazer traz o cupom de volta ({app.saved_config().get('cupons_meus')})")
            # o vencido no fim, em Vencidos (N), recolhido (antes, a lista abria por ele)
            c = app.api("GET", "/api/estado")["config"]
            app.api("PUT", "/api/config", dict(c, cupons_meus=c["cupons_meus"] + [{"id": "meu-velho", "rede": "merc-mercado-sol", "beneficio": "Brinde antigo", "codigo": None, "valido_ate": "2026-01-10"}]))
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await open_more(pg, "lojas")
            v = await pg.evaluate("() => { const d = document.querySelector('#coupon-due details'); return [document.getElementById('coupon-list').textContent.indexOf('Brinde antigo') < 0, !!d && !d.open && d.querySelector('summary').textContent.trim(), !!d && d.textContent.indexOf('Brinde antigo') > 0]; }")
            check(v == [True, "Vencidos (1)", True], f"o vencido no fim, em Vencidos (1), recolhido ({v})")
            # sem a IA (que lê os prints), os cupons guardados continuam ali, sem os botões dela; sem nenhum, o cartão some
            c = app.api("GET", "/api/estado")["config"]
            for stored in (c["cupons_meus"], []):
                c = app.api("GET", "/api/estado")["config"]
                app.api("PUT", "/api/config", dict(c, usar_ia=False, cupons_meus=stored))
                await pg.reload()
                await pg.wait_for_timeout(1000)
                await open_more(pg, "lojas")
                v = [await pg.locator("#cupSec").is_visible(), await pg.locator("#coupon-photo").is_visible(), await pg.locator("#coupon-list li").count()]
                check(v == ([True, False, 2] if stored else [False, False, 0]), f"sem a IA, com {len(stored)} guardados ({v})")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
