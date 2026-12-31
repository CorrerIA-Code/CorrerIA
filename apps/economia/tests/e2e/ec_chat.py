# EconomIA 0.20.0: a Conversa com a IA, com o Home Assistant falso. O balão ao lado do microfone abre a conversa (de baixo no
# celular, na lateral direita, da altura da tela, no computador); sugestões da tela; a resposta da IA com as ações para confirmar (pôr na lista,
# comprei hoje, tirar da lista, abrir uma tela); o que foi feito fica marcado e vai junto na próxima pergunta; a tela
# aberta vai para a IA; erro com Tentar de novo; a conversa continua depois de recarregar; Nova conversa; Enter envia e
# Shift+Enter quebra a linha; o microfone da conversa põe a fala na caixa; com a IA desligada, o balão some.
import asyncio
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, Err, FakeHA, open_actions, category, check, waits, state, page, summary

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date().isoformat()
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-mercado-lua", "Mercado Lua", 1.4)],
              offers=[{"id": "g1", "rede": "merc-mercado-sol", "produto": "Picanha kg", "preco_normal": 89.9, "preco_oferta": 59.9, "tipo": "promo"}])],
    "lista": [{"produto": "Café Pilão 500 g", "precos": {"merc-mercado-sol": 19.9, "merc-mercado-lua": 21.5}}]}
ITEM_LIST = [{"produto": "Café Pilão 500 g", "compras": []}, {"produto": "Leite integral", "compras": []}, {"produto": "Detergente Ypê 500 ml", "compras": []}]


def last_question(body):
    t = body["instructions"]
    return t[t.rindex("\nPessoa: ") + 9:]


def answers(body):
    p = last_question(body).lower()
    if "quebra" in p:
        return Err(500, "Internal Server Error")
    if p.startswith("vale a pena?"):
        return {"resposta": "Vale a pena. Nota 4,7 de quem comprou, e R$ 59,90 está bem abaixo do preço de costume.", "acoes": []}
    if "churrasco" in p:
        return {"resposta": "Para o churrasco:\n• Picanha em oferta no Mercado Sol por R$ 59,90\n**Dica**: compre o café junto.",
                "acoes": [{"tipo": "por_na_lista", "produto": "Picanha kg"}, {"tipo": "comprei", "produto": "café pilão"},
                          {"tipo": "tirar_da_lista", "produto": "Detergente Ypê 500 ml"}, {"tipo": "abrir", "tela": "ofertas"},
                          {"tipo": "buscar", "produto": "Não está na lista"}]}
    return "O café está mais barato no Mercado Sol: R$ 19,90."


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.task_ai("ai_task.busca", "Busca")
    ha.states["stt.home_assistant_cloud"] = state("stt.home_assistant_cloud", "unknown", friendly_name="Home Assistant Cloud")
    ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"}], "preferred_pipeline": "p1"}
    ha.stt = (200, {"result": "success", "text": "tem cerveja em oferta"})
    ha.ai_answers("Conversa", answers)
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "ia": {"conversa": "ai_task.claude", "fotos": "ai_task.claude", "busca": "ai_task.busca"}, "lista": ITEM_LIST}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p, args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"], permissions=["microphone"])
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            bubble = pg.locator('.header-top [data-acao="chat"]')
            check(await bubble.is_visible(), "o balão da conversa aparece no alto")
            await waits(pg, "() => !document.querySelector('.header-top .mic-top.only-speech').hidden")
            box_b, box_m = await bubble.bounding_box(), await pg.locator(".header-top .mic-top.only-speech").bounding_box()
            check(abs(box_b["y"] - box_m["y"]) < 1 and abs(box_b["width"] - box_m["width"]) < 1 and box_b["x"] < box_m["x"],
                  "ao lado do microfone, do mesmo tamanho e alinhado")
            await bubble.click()
            check(await pg.locator("#chat").is_visible() and await pg.locator("#chat-backdrop").is_visible(), "abre a conversa por cima")
            check(await bubble.get_attribute("aria-expanded") == "true", "o balão diz que a conversa está aberta")
            box = await pg.locator("#chat").bounding_box()
            check(box["x"] == 0 and box["width"] == 390 and abs(box["y"] + box["height"] - 844) < 1 and box["height"] < 844 * 0.9,
                  f"no celular, sobe de baixo ({box})")
            check(await pg.text_content(".chat-blank") == "Pergunte sobre a lista, as ofertas ou o que quiser. A IA sugere; você confirma.", "o texto da conversa vazia")
            sug = await pg.locator("#chatSug [data-chat-sug]").all_text_contents()
            check(sug == ["Onde a compra fica mais barata?", "O que está acabando?", "Monte uma lista para receber visitas", "Quanto vai dar a compra da lista?", "Quais ofertas valem a pena para mim?", "Tem cupom bom agora?"], f"1.43.0: as 6 sugestões da Minha lista ({sug})")
            # Em linhas, quebrando (nada de rolar de lado), cada uma com o ✨, dentro da largura
            speakers = [await b.bounding_box() for b in await pg.locator("#chatSug [data-chat-sug]").all()]
            check(len({round(c["y"]) for c in speakers}) >= 2 and all(c["x"] >= 0 and c["x"] + c["width"] <= 391 for c in speakers), f"as perguntas em linhas, na largura ({speakers})")
            # No meio, uma por linha, como no CorrerIA e nos outros apps
            check(len({round(c["y"]) for c in speakers}) == len(speakers) and all(abs(c["x"] + c["width"] / 2 - 195) <= 1.5 for c in speakers), f"1.46.0: uma por linha, no meio ({[(round(c['x']), round(c['width'])) for c in speakers]})")
            vz = await pg.locator(".chat-blank").evaluate("(e) => getComputedStyle(e).textAlign")
            ed = await pg.locator("#chatSug .chat-ed-show").bounding_box()
            check(vz == "center" and abs(ed["x"] + ed["width"] / 2 - 195) <= 1.5, f"1.46.0: o texto de cima e o Editar perguntas também no meio ({vz}, {ed})")
            check(await pg.locator("#chatSug [data-chat-sug] svg").count() == 6, "cada uma com o ✨")
            check(await pg.evaluate("() => { const l = document.querySelector('#chatSug .chat-sug-l'); return l.scrollWidth <= l.clientWidth + 1; }"), "sem rolar de lado")
            # Como nos outros apps, sem conversa não há o Nova conversa; o título com o ícone, o X sem fundo e o microfone sem o círculo
            check(await pg.locator("#chat-new").is_hidden(), "sem conversa: sem o Nova conversa")
            hdr = await pg.evaluate("""() => [document.querySelectorAll('#chatTit .h-ic svg').length, getComputedStyle(document.getElementById('chat-close')).backgroundColor,
                getComputedStyle(document.getElementById('chatMic')).backgroundColor]""")
            check(hdr == [1, "rgba(0, 0, 0, 0)", "rgba(0, 0, 0, 0)"], f"o ícone no título, o X e o microfone sem fundo ({hdr})")
            check(await pg.locator("#chatMic").is_visible() and await pg.locator("#chatEnv").is_hidden(), "1.38.0: com a caixa vazia, o microfone no lugar do Enviar")
            await pg.fill("#chatTxt", "oi")
            check(await pg.locator("#chatEnv").is_visible() and await pg.locator("#chatMic").is_hidden(), "escrevendo, o Enviar no lugar do microfone")
            await pg.fill("#chatTxt", "")
            check(await pg.locator("#chatSug .chat-ed-show").is_visible(), "1.38.0: Editar perguntas embaixo das perguntas")
            await pg.locator("#chat").screenshot(path=SHOTS + "/ecchat-vazia.png")
            # ----- uma sugestão e a resposta em texto solto -----
            await pg.fill("#chatTxt", "e o leite?")
            await pg.click("#chatSug [data-chat-sug] >> nth=0")
            check(await pg.input_value("#chatTxt") == "e o leite?", "a pergunta pronta não apaga o que estava escrito")
            await pg.fill("#chatTxt", "")
            check(await pg.locator(".chat-msg-body.from-me").last.text_content() == "Onde a compra fica mais barata?", "a sugestão vira a pergunta")
            check(await pg.locator(".chat-msg-body.thinking").count() == 1 or await pg.locator(".chat-msg-body.ai-mark").count() == 1, "espera a IA")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 1")
            check(await pg.locator(".chat-msg-body.ai-mark").last.text_content() == "O café está mais barato no Mercado Sol: R$ 19,90.", "a resposta da IA")
            check(await pg.locator("#chatSug").is_hidden(), "as sugestões saem depois da primeira pergunta")
            # ----- As perguntas prontas a qualquer momento (✨), editáveis e guardadas no aparelho -----
            check(await pg.locator("#chatQ").is_visible(), "com a conversa andando, o ✨ ao lado da caixa")
            await pg.click("#chatQ")
            check(await pg.locator("#chatSug.is-open").is_visible() and await pg.get_attribute("#chatQ", "aria-expanded") == "true", "o ✨ abre as perguntas")
            await pg.click("#chatSug .chat-ed-show")
            # Fechar e abrir a Conversa de novo começa no chat, sem o Editar perguntas que ficou aberto
            await pg.click("#chat-close"); await pg.wait_for_timeout(300)
            await bubble.click(); await pg.wait_for_timeout(300)
            check(await pg.locator('#chatSug [data-chat-ed="por"]').count() == 0, "a Conversa abre no chat")
            await pg.click("#chatQ")
            await pg.click("#chatSug .chat-ed-show")
            mods = [t.strip() for t in await pg.locator('#chatSug [data-chat-ed="por"]').all_text_contents()]
            check(len(mods) == 20 and not set(mods) & set(sug), f"1.43.0: mais 20 modelos em Editar perguntas ({len(mods)})")
            check((await pg.text_content("#chatSug .chat-ed-more")).strip() == "Mais perguntas (20)", "com a contagem")
            await pg.click('#chatSug [data-chat-ed="por"] >> nth=0')
            check(await pg.locator('#chatSug [data-chat-ed="por"]').count() == 19, "um toque põe o modelo na lista")
            await pg.click('#chatSug [data-chat-ed="tirar"] >> nth=6')
            await pg.click('#chatSug [data-chat-ed="tirar"] >> nth=0')
            await pg.fill("#chatEdTxt", "Tem cupom de café?")
            await pg.click('#chatSug [data-chat-ed="add"]')
            check(await pg.input_value("#chatEdTxt") == "", "Adicionar limpa a caixa")
            wid = await pg.evaluate("[...document.querySelectorAll('.chat-ed-bts button')].map(b => Math.round(b.getBoundingClientRect().width))")
            check(len(set(wid)) == 1, f"Padrão e Pronto do mesmo tamanho ({wid})")
            # Um toque numa pergunta muda o texto; Perguntas prontas e Mais perguntas fecham pelo título
            txt = pg.locator("#chatSug [data-ed-q]").first
            await txt.fill("O que está acabando em casa?")
            await txt.press("Enter")
            check(await txt.input_value() == "O que está acabando em casa?", "uma pergunta mudada (o Enter não quebra a linha)")
            heads = [t.strip() for t in await pg.locator('#chatSug [data-chat-ed="dobra"]').all_text_contents()]
            check(heads == ["Perguntas prontas (6)", "Mais perguntas (20)"], f"os dois títulos, com a contagem ({heads})")
            await pg.click('#chatSug [data-chat-ed="dobra"][data-k="mais"]')
            check(await pg.locator('#chatSug [data-chat-ed="por"]').count() == 0, "Mais perguntas fecha")
            await pg.click('#chatSug [data-chat-ed="dobra"][data-k="prontas"]')
            check(await pg.locator("#chatSug [data-ed-q]").count() == 0 and await pg.locator("#chatEdTxt").count() == 0, "Perguntas prontas fecha")
            check(sorted(await pg.evaluate("JSON.parse(localStorage.getItem('ofertas-bairro:perguntas-fechadas'))")) == ["mais", "prontas"], "o aparelho lembra")
            await pg.click('#chatSug [data-chat-ed="dobra"][data-k="prontas"]')
            await pg.click('#chatSug [data-chat-ed="dobra"][data-k="mais"]')
            check(await pg.locator("#chatSug [data-ed-q]").first.input_value() == "O que está acabando em casa?", "fechar e abrir não perde o que mudou")
            await pg.locator("#chat").screenshot(path=SHOTS + "/ecchat-perguntas.png")
            await pg.click('#chatSug [data-chat-ed="pronto"]')
            new_list = await pg.locator("#chatSug [data-chat-sug]").all_text_contents()
            check(new_list == ["O que está acabando em casa?", "Monte uma lista para receber visitas", "Quanto vai dar a compra da lista?", "Quais ofertas valem a pena para mim?", "Tem cupom bom agora?"] + ["Tem cupom de café?"], f"Pronto: as perguntas novas, a mudada também ({new_list})")
            check(await pg.evaluate("JSON.parse(localStorage.getItem('ofertas-bairro:perguntas'))") == new_list, "guardadas no aparelho")
            await pg.click("#chatQ")
            check(await pg.locator("#chatSug").is_hidden(), "o mesmo botão fecha")
            # ----- O clipe: Tirar foto, Escolher fotos e Escolher arquivo; o arquivo vai junto -----
            await pg.click("#chatClip")
            ops = [t.strip() for t in await pg.locator("#chatMenu .chat-op").all_text_contents()]
            check(ops == ["Tirar foto", "Escolher fotos", "Escolher arquivo"], f"o menu do clipe ({ops})")
            await pg.locator("#chat").screenshot(path=SHOTS + "/ecchat-clipe.png")
            await pg.go_back()
            await pg.wait_for_timeout(400)
            check(await pg.locator("#chatMenu").is_hidden() and await pg.locator("#chat").is_visible() and await pg.evaluate("!!(history.state && history.state.chat)"),
                  "o Voltar fecha só o menu do clipe; a Conversa continua, com a entrada dela")
            await pg.click("#chatClip")
            # Tirar foto é a câmera do app (o app do Home Assistant no Android ignora o capture e abria a galeria)
            await pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = 320; c.height = 240; const g = c.getContext('2d');
                setInterval(() => { g.fillStyle = '#c33'; g.fillRect(0, 0, 320, 240); }, 50); navigator.mediaDevices.getUserMedia = async () => c.captureStream(10); }""")
            await pg.click('#chatMenu [data-chat-op="camera"]')
            await waits(pg, "() => !document.querySelector('#barcode-cam-ui').hidden")
            check(await pg.get_attribute("#barcode-cam-ui", "aria-label") == "Tirar foto" and await pg.locator("#barcode-cam-gal").is_hidden() and await pg.locator(".cam-guide").is_hidden(),
                  "Tirar foto: a câmera do app, sem a guia nem o Escolher foto do código de barras")
            await waits(pg, "() => document.querySelector('#barcode-video').videoWidth > 0")
            await pg.click("#barcode-cam-photo")
            await waits(pg, "() => document.querySelectorAll('#chat-files .chat-attached').length === 1")
            # A câmera fica aberta para a próxima foto; o Pronto fecha
            check(await pg.locator("#barcode-cam-ui").is_visible() and await pg.text_content("#barcode-cam-tip") == "1 foto. Tire outra ou toque em Pronto.", "a foto vai para a conversa; a câmera fica, com quantas")
            await pg.click("#barcode-cam-ready")
            await waits(pg, "() => document.querySelector('#barcode-cam-ui').hidden")
            # O Falar ao lado do Enviar
            check(await pg.locator("#chatMic.chat-speak-2").is_visible() and await pg.locator("#chatEnv").is_visible() and await pg.get_attribute("#chatMic", "aria-label") == "Falar: junto com os arquivos",
                  "com arquivo e a caixa vazia: o Falar ao lado do Enviar")
            check(await pg.locator("#chat-files [data-chat-mais]").is_visible() and await pg.locator("#chatQ").is_hidden(), "o Adicionar mais; com arquivo, sem as perguntas prontas")
            await pg.click("#chatClip")
            async with pg.expect_file_chooser() as fc:
                await pg.click('#chatMenu [data-chat-op="arquivo"]')
            esc = await fc.value
            check(esc.is_multiple(), "1.89.0: Escolher arquivo, vários de uma vez")
            await esc.set_files(files=[{"name": "encarte.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 encarte"}])
            await waits(pg, "() => document.querySelectorAll('#chat-files .chat-attached').length === 2")
            check(await pg.locator("#chatMenu").is_hidden() and await pg.locator("#chatEnv").is_visible(), "escolher fecha o menu; o PDF junto com a foto")
            async with pg.expect_file_chooser() as fc:
                await pg.click("#chat-files [data-chat-mais]")
            check(await (await fc.value).element.get_attribute("accept") == "image/*,application/pdf", "o Adicionar mais abre os arquivos de novo")
            await (await fc.value).set_files(files=[])
            await pg.fill("#chatTxt", "o que vale a pena aqui?")
            await pg.click("#chatEnv")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 2")
            body = ha.ai_calls[-1]
            check([x["media_content_type"] for x in body.get("attachments") or []] == ["image/jpeg", "application/pdf"], "a foto e o PDF foram juntos para a IA")
            check(await pg.locator(".chat-msg-body.from-me .chat-msg-file").last.text_content() == "encarte.pdf" and await pg.locator("#chat-files").is_hidden(), "os nomes na pergunta; a caixa limpa")
            c = ha.ai_calls[-1]
            check(c["task_name"] == "EconomIA: Conversa por chat" and c.get("entity_id") == "ai_task.claude", "com o PDF, vai para a tarefa de IA Para ler fotos e PDFs")
            t = c["instructions"]
            check("Tela aberta no EconomIA: Agora." in t and "- Café Pilão 500 g; mais barato no Mercado Sol por R$ 19,90" in t and "Picanha kg, no Mercado Sol" in t,
                  "a IA recebe a tela, a lista com os preços e as ofertas")
            check(ha.requests_of("/services/conversation/process") == [], "nunca um assistente de conversa")
            # -----
            paste = """async tipos => {
              const c = document.createElement('canvas'); c.width = c.height = 8; c.getContext('2d').fillRect(0, 0, 8, 8);
              const jpg = await new Promise(r => c.toBlob(r, 'image/jpeg'));
              const dt = new DataTransfer();
              for (const t of tipos) {
                if (t === 'texto') dt.setData('text/plain', 'oi');
                else dt.items.add(t === 'pdf' ? new File(['%PDF-1.4 x'], 'nota.pdf', {type: 'application/pdf'}) : new File([jpg], 'image.jpg', {type: 'image/jpeg'}));
              }
              const ev = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true});
              document.getElementById('chatTxt').dispatchEvent(ev);
              return ev.defaultPrevented;
            }"""
            check(not await pg.evaluate(paste, ["texto"]) and await pg.locator("#chat-files .chat-attached").count() == 0, "colar só texto: vai para a caixa")
            check(await pg.evaluate(paste, ["foto", "pdf"]), "colar uma foto e um PDF: o app pega")
            await waits(pg, "() => document.querySelectorAll('#chat-files .chat-attached').length === 2")
            check(await pg.locator("#chat-files .chat-attached .chat-pdf").count() == 1 and await pg.locator("#chat-files [data-chat-mais]").is_visible(), "a foto e o PDF colados, com o Adicionar mais")
            while await pg.locator("#chat-files [data-chat-arq-rm]").count():
                await pg.click("#chat-files [data-chat-arq-rm] >> nth=0")
            # ----- No celular (o teclado da tela), o Enter é uma linha nova e quem envia é o botão -----
            # (a tela do teste é a de um celular, com o dedo: vale o que o aparelho diz)
            before = await pg.locator(".chat-msg-body").count()
            # No celular, o foco num campo só vem do toque nele (o calm_keyboard): a pessoa toca e escreve
            await pg.click("#chatTxt")
            await pg.fill("#chatTxt", "linha um")
            await pg.press("#chatTxt", "Enter")
            await pg.wait_for_timeout(200)
            check(await pg.input_value("#chatTxt") == "linha um\n" and await pg.locator(".chat-msg-body").count() == before, "no celular, o Enter vai para a próxima linha e nada é enviado")
            # com teclado de verdade (um computador), o Enter envia
            await pg.evaluate('() => { window.__mm = window.__mm || window.matchMedia.bind(window); window.matchMedia = (q) => (q === "(hover: none) and (pointer: coarse)" ? { matches: false } : window.__mm(q)); }')
            await pg.fill("#chatTxt", "")
            # ----- Enter envia, Shift+Enter quebra a linha -----
            await pg.click("#chatTxt")
            await pg.keyboard.type("Monte um")
            await pg.keyboard.press("Shift+Enter")
            await pg.keyboard.type("churrasco")
            check(await pg.input_value("#chatTxt") == "Monte um\nchurrasco" and not await pg.is_disabled("#chatEnv"), "Shift+Enter quebra a linha")
            await pg.keyboard.press("Enter")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-action').length === 4")
            check(await pg.input_value("#chatTxt") == "", "a caixa esvazia")
            ia = pg.locator(".chat-msg-body.ai-mark").last
            check(await ia.locator("b").text_content() == "Dica" and await ia.locator("br").count() == 2 and "**" not in await ia.text_content(),
                  "negrito e linhas na resposta")
            actions = await pg.locator(".chat-msg-action").all_text_contents()
            check(actions == ["Pôr na lista: Picanha kg", "Comprei hoje: Café Pilão 500 g", "Tirar da lista: Detergente Ypê 500 ml", "Abrir Ofertas"],
                  f"as ações conferidas com a lista ({actions})")
            check([i["produto"] for i in app.saved_config()["lista"]] == [i["produto"] for i in ITEM_LIST], "nada muda sem o toque")
            await pg.locator("#chat").screenshot(path=SHOTS + "/ecchat-acoes.png")
            # ----- confirmar -----
            await pg.click(".chat-msg-action >> nth=0")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-action:disabled').length === 1")
            await pg.wait_for_timeout(600)
            names = [i["produto"] for i in app.saved_config()["lista"]]
            check("Picanha kg" in names, f"Pôr na lista: entrou ({names})")
            check(await pg.locator(".chat-msg-action >> nth=0").text_content() == "Na lista: Picanha kg", "o botão fica marcado")
            toast = await pg.locator("#toast").bounding_box()
            check(await pg.locator("#toast").is_visible() and toast["y"] < 100, f"o aviso aparece no alto, por cima da conversa ({toast})")
            await pg.click(".chat-msg-action >> nth=1")
            await pg.wait_for_timeout(600)
            coffee = [i for i in app.saved_config()["lista"] if i["produto"] == "Café Pilão 500 g"][0]
            check(coffee["compras"] == [TODAY], f"Comprei hoje: a compra de hoje ({coffee})")
            check(await pg.locator(".chat-msg-action >> nth=1").text_content() == "Compra registrada: Café Pilão 500 g", "marcado")
            await pg.click(".chat-msg-action >> nth=2")
            await pg.wait_for_timeout(600)
            was_saved = app.saved_config()
            check("Detergente Ypê 500 ml" not in [i["produto"] for i in was_saved["lista"]] and "Detergente Ypê 500 ml" in [h["produto"] for h in was_saved["historico"]],
                  "Tirar da lista: vai para o histórico")
            check(await pg.locator(".chat-msg-action:disabled").count() == 3, "três feitas")
            await pg.click(".chat-msg-action:disabled >> nth=0", force=True)
            await pg.wait_for_timeout(300)
            check([i["produto"] for i in app.saved_config()["lista"]].count("Picanha kg") == 1, "tocar de novo não faz de novo")
            check(await pg.locator("#v-lista").is_visible() and "Picanha kg" in await pg.text_content("#v-lista"), "a lista atrás já mostra a picanha")
            # ----- Abrir Ofertas: fecha a conversa no celular -----
            await pg.click(".chat-msg-action >> nth=3")
            await pg.wait_for_timeout(400)
            check(await pg.locator("#chat").is_hidden() and await pg.text_content("#screenTitle") == "Ofertas", "Abrir Ofertas fecha a conversa e abre a tela")
            # O Voltar do celular fecha só a Conversa, como nos outros apps (a tela de baixo continua)
            hist = await pg.evaluate("history.length")
            await bubble.click()
            check(await pg.evaluate("history.state && history.state.chat") is True, "aberta, a Conversa ocupa uma entrada no histórico")
            await pg.go_back()
            await pg.wait_for_timeout(400)
            check(await pg.locator("#chat").is_hidden() and await pg.text_content("#screenTitle") == "Ofertas", "o Voltar do celular fecha a Conversa e fica em Ofertas")
            await bubble.click()
            await pg.click("#chat-close")
            await pg.wait_for_timeout(400)
            check(await pg.locator("#chat").is_hidden() and not await pg.evaluate("!!(history.state && history.state.chat)") and await pg.evaluate("history.length") <= hist + 2,
                  "o X fecha e desfaz a entrada")
            # ----- a próxima pergunta leva o que foi feito e a tela -----
            await bubble.click()
            check(await pg.locator(".chat-msg-action").count() == 4 and await pg.is_enabled(".chat-msg-action >> nth=3"), "a conversa continua; Abrir fica sempre ativo")
            await pg.fill("#chatTxt", "e o café?")
            await pg.click("#chatEnv")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 4")
            t = ha.ai_calls[-1]["instructions"]
            check("Tela aberta no EconomIA: Ofertas." in t, "a tela aberta vai para a IA")
            check("(Sugeri: Pôr na lista: Picanha kg, feito; Comprei hoje: Café Pilão 500 g, feito; Tirar da lista: Detergente Ypê 500 ml, feito; Abrir Ofertas, feito)" in t,
                  "o que a IA sugeriu e o que foi feito vão junto")
            check("Pessoa: Monte um\nchurrasco" in t, "a pergunta com a quebra de linha")
            # ----- erro e Tentar de novo -----
            await pg.fill("#chatTxt", "quebra tudo")
            await pg.click("#chatEnv")
            await waits(pg, "() => document.querySelector('.chat-msg-body.error')")
            check(await pg.locator(".chat-msg-body.error").text_content() == "A IA não respondeu. Tente de novo. Tentar de novo", "o erro da IA aparece")
            await pg.locator("#chat").screenshot(path=SHOTS + "/ecchat-erro.png")
            ha.ai_rules.insert(0, {"quando": lambda body: "quebra" in last_question(body), "resp": {"resposta": "Agora foi.", "acoes": []}, "vezes": 1})
            await pg.click(".chat-msg-body.error .link")
            await waits(pg, "() => !document.querySelector('.chat-msg-body.error') && /Agora foi/.test(document.getElementById('chatMsgs').textContent)")
            check(await pg.locator(".chat-msg-body.from-me").count() == 5, "Tentar de novo não repete a pergunta")
            # ----- recarregar: a conversa continua -----
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.locator('.header-top [data-acao="chat"]').click()
            check(await pg.locator(".chat-msg-body.from-me").count() == 5 and await pg.locator(".chat-msg-action:disabled").count() == 3 and await pg.locator(".chat-msg-body.from-me .chat-msg-file").count() == 2, "depois de recarregar, a conversa, o nome dos arquivos e o que foi feito continuam")
            # ----- Ouvindo, dá para cancelar (o clipe dá lugar ao Cancelar): nada vai para a caixa -----
            check(await pg.locator("#chatMicX").is_hidden() and await pg.locator("#chatClip").is_visible(), "sem ouvir: o clipe, sem o Cancelar")
            await pg.click("#chatMic")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('chat-listening').textContent)")
            check(await pg.locator("#chatMicX").is_visible() and await pg.locator("#chatClip").is_hidden(), "ouvindo: o Cancelar no lugar do clipe")
            check(await pg.get_attribute("#chatMicX", "aria-label") == "Cancelar: não enviar o que falei", "com o nome")
            sides = await pg.evaluate("['chatMicX', 'chatMic'].map(i => { const b = document.getElementById(i).getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; })")
            check(sides[0] == sides[1], f"o Cancelar e o Pronto do mesmo tamanho ({sides})")
            await pg.wait_for_timeout(700)
            await pg.locator(".chat-form").screenshot(path=SHOTS + "/ecchat-cancelar.png")
            n_ia = len(ha.ai_calls)
            await pg.click("#chatMicX")
            await pg.wait_for_timeout(900)
            check(await pg.input_value("#chatTxt") == "" and await pg.locator("#chat-listening").is_hidden() and await pg.locator("#chatMic.on").count() == 0, "cancelado: nada na caixa, o microfone desligado")
            check(await pg.locator("#chatMicX").is_hidden() and await pg.locator("#chatClip").is_visible() and len(ha.ai_calls) == n_ia, "o clipe volta, e nada foi para a IA")
            # -----
            await pg.click("#chatMic")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('chat-listening').textContent)")
            check(await pg.evaluate("!!(history.state && history.state.gravando)"), "gravando: uma entrada no histórico")
            await pg.go_back()
            await pg.wait_for_timeout(500)
            check(await pg.locator("#chatMic.on").count() == 0 and await pg.locator("#chat").is_visible() and await pg.input_value("#chatTxt") == "",
                  "o Voltar do celular só para a gravação: a Conversa continua aberta e nada vai para a caixa")
            # ----- microfone da conversa -----
            await pg.click("#chatMic")
            await waits(pg, "() => /Ouvindo/.test(document.getElementById('chat-listening').textContent)")
            check(await pg.locator("#chatMic.on").count() == 1, "gravando: o microfone fica vermelho")
            await pg.locator(".chat-form").screenshot(path=SHOTS + "/ecchat-ouvindo.png")
            await pg.wait_for_timeout(1200)
            await pg.click("#chatMic")
            await waits(pg, "() => document.getElementById('chatTxt').value === 'tem cerveja em oferta'")
            check(await pg.locator("#chat-listening").is_hidden() and await pg.is_enabled("#chatEnv"), "a fala vira texto na caixa, para conferir e enviar")
            check(ha.ai_calls[-1]["instructions"].count("tem cerveja") == 0, "não envia sozinho")
            # ----- Nova conversa -----
            await pg.click("#chat-new")
            check(await pg.locator(".chat-msg-body").count() == 0 and await pg.locator(".chat-blank").is_visible(), "Nova conversa limpa")
            sug = await pg.locator("#chatSug [data-chat-sug]").all_text_contents()
            check(sug[0] == "O que está acabando em casa?", f"editadas, as perguntas valem em todas as telas ({sug})")
            await pg.click("#chat-backdrop", position={"x": 200, "y": 40})
            check(await pg.locator("#chat").is_hidden(), "tocar fora fecha")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()

            # ----- computador: janela no canto, a página continua usável -----
            b, pg = await page(p, width=1280, height=860, tap=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator('.header-top [data-acao="chat"]').is_hidden() and await pg.locator('.top-acts [data-acao="chat"]').is_visible(),
                  "no computador, o balão fica nas ações do alto")
            await pg.click('.top-acts [data-acao="chat"]')
            # Na lateral direita, da altura da tela, com o X dela para fechar
            box = await pg.locator("#chat").bounding_box()
            vw, vh = await pg.evaluate("[innerWidth, innerHeight]")
            check(abs(box["x"] + box["width"] - vw) <= 1 and box["width"] <= 480 and box["y"] <= 1 and abs(box["height"] - vh) <= 1, f"na lateral direita, da altura da tela ({box})")
            check(await pg.locator("#chat-close").is_visible(), "o X da Conversa fecha")
            check(await pg.locator("#chat-backdrop").is_hidden(), "sem fundo escuro")
            check(await pg.evaluate("document.activeElement.id") == "chatTxt", "o cursor já fica na caixa")
            await pg.click('#sidebar [data-lado="lista"]')
            check(await pg.text_content("#screenTitle") == "Agora" and await pg.locator("#chat").is_visible(), "dá para usar a página com a conversa aberta")
            await pg.fill("#chatTxt", "churrasco de novo")
            await pg.keyboard.press("Enter")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-action').length >= 2")
            await pg.screenshot(path=SHOTS + "/ecchat-computador.png")
            await pg.click('.chat-msg-action:has-text("Abrir Ofertas")')
            check(await pg.text_content("#screenTitle") == "Ofertas" and await pg.locator("#chat").is_visible(), "no computador, Abrir não fecha a conversa")
            await pg.keyboard.press("Escape")
            check(await pg.locator("#chat").is_hidden(), "Esc fecha")
            # ----- Vale a pena? numa oferta: a conversa abre e a IA de busca (com a busca na web) avalia -----
            await pg.click('#sidebar [data-lado="ofertas"]')
            await open_actions(pg.locator("#deals .deal", has_text="Picanha kg"))
            await pg.locator('#deals .deal', has_text="Picanha kg").locator('[data-act="avaliar"]').click()
            check(await pg.locator("#chat").is_visible(), "Vale a pena? abre a conversa")
            question = (await pg.locator(".chat-msg-body.from-me").last.text_content()).replace("\xa0", " ")
            check(question == "Vale a pena? Picanha kg, R$ 59,90 (era R$ 89,90) no Mercado Sol.", f"a pergunta com o produto, o preço e a loja ({question})")
            await waits(pg, "() => /Nota 4,7/.test(document.getElementById('chatMsgs').textContent)")
            c = ha.ai_calls[-1]
            check(c["entity_id"] == "ai_task.busca" and "Para avaliar um produto" in c["instructions"], "vai para a IA de busca, com o pedido de avaliação")
            await pg.screenshot(path=SHOTS + "/ecchat-vale-a-pena.png")
            await pg.fill("#chatTxt", "e o café?")
            await pg.keyboard.press("Enter")
            await waits(pg, "() => /19,90/.test(document.querySelector('.chat-msg-body.ai-mark:last-child') ? document.querySelector('.chat-msg-body.ai-mark:last-child').textContent : '')")
            check(ha.ai_calls[-1].get("entity_id") == "ai_task.claude", "a pergunta seguinte, escrita, volta para a IA da conversa")
            await pg.keyboard.press("Escape")
            await pg.evaluate("localStorage.setItem('ofertas-bairro:ui', JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('ofertas-bairro:ui') || '{}'), {tema: 'claro'})))")
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click('.top-acts [data-acao="chat"]')
            await pg.screenshot(path=SHOTS + "/ecchat-computador-claro.png")
            # ----- IA desligada: o balão some -----
            st = app.api("GET", "/api/estado")
            app.api("PUT", "/api/config", dict(st["config"], usar_ia=False))
            await pg.reload()
            await pg.wait_for_timeout(1200)
            check(await pg.locator('[data-acao="chat"]:visible').count() == 0, "IA desligada: o balão some")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
