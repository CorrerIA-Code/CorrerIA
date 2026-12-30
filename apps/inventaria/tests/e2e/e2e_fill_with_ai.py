"""Preencher com IA, no cadastro do item (Home Assistant de mentira): sem foto avisa; com foto, a IA lê a primeira foto
(com a dica e o cômodo) e preenche nome, detalhes, categoria, quantidade e valor; Desfazer; o que a pessoa escreveu
fica; a capa é a foto lida; o Colar mensagem, também com o cômodo e as datas; IA desligada esconde; IA que não lê fotos explica."""
import json
import os
import time

from e2e_lib import OVERFLOW, FakeHA, add, helpers, main

AI_ITEM = {"name": "Cafeteira Oster Primalatte", "details": "Cafeteira espresso inox com vaporizador de leite.", "cat": "cozinha",
           "qty": "1", "value": 520, "zone": "Bancada", "existing": "", "confidence": "alta"}
FIELDS = "(ids) => ids.map(i => document.getElementById(i).value)"
IDS = ["f-name", "f-details", "f-cat", "f-qty", "f-value"]


async def body(r, p):
    ha = FakeHA()
    r.start(search=False, mock_ai=False, ha=ha)
    ha.media_root = r.app.path("media")

    answer = {"items": [AI_ITEM]}

    def reply(kind, payload):
        time.sleep(1.2)  # dá para ver o "Lendo a foto…"
        return json.dumps(answer)
    ha.ai_reply = reply
    photos = [os.path.join(helpers.FIXTURE, "photos", n) for n in ("cozinha-1.jpg", "sala-2.jpg")]
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark", accent="laranja")
    sent = []
    pg.on("request", lambda q: sent.append(json.loads(q.post_data)) if q.url.endswith("api/ai/identify") else None)

    async def new_item(room="cozinha"):
        await r.open(pg, f"#/c/{room}", ".rhead")
        await add(pg)
        await pg.wait_for_selector("#f-name")

    async def upload(path):
        n = await pg.locator('[data-slot="photos"] .ph img').count()
        async with pg.expect_file_chooser() as fc:
            await pg.click('[data-ed="upload"]')
        await (await fc.value).set_files(path)
        await pg.wait_for_function(f"() => document.querySelectorAll('[data-slot=photos] .ph img').length > {n}", timeout=10000)

    async def run_ai():
        """Preencher com IA e espera terminar (o botão volta depois do "Lendo")."""
        await pg.click('[data-ed="ai"]')
        await pg.wait_for_selector(".aibox .spin", timeout=4000)
        await pg.wait_for_selector('[data-ed="ai"]', timeout=15000)
        await pg.wait_for_timeout(150)

    # -- sem foto: sem o quadro de dica e sem o botão de IA
    await new_item()
    r.eq(await pg.locator(".phs .ph-dica").count(), 0, "sem foto: sem o quadro de dica")
    r.check(await pg.evaluate("document.querySelector('.aibox').hidden"), "sem foto: sem o quadro de baixo")
    r.check(await pg.locator('[data-ed="ai"], [data-ed-hint]').count() == 0, "sem foto: sem o botão nem a dica")
    await r.shot(pg, "sem-foto")

    # -- com foto: o botão e a dica; Enter na dica já lê
    await upload(photos[0])
    r.eq((await pg.text_content('[data-ed="ai"]')).strip(), "Digitalizar com IA", "com foto: Digitalizar com IA")
    r.check(await pg.locator("[data-ed-hint]").count() == 1, "e a dica para a IA")
    # O quadro da IA dentro do campo das fotos, que se chama Fotos e IA e fecha junto
    ai_photos = pg.locator("dialog .field.foldable > .lbl", has_text="Fotos e IA")
    r.eq(await ai_photos.count(), 1, "o campo se chama Fotos e IA")
    r.check(await pg.evaluate("!!document.querySelector('dialog .field.foldable .aibox [data-ed-hint]')"), "o quadro da IA dentro do campo")
    await ai_photos.click(); await pg.wait_for_timeout(150)
    r.check(not await pg.locator(".aibox").is_visible() and await ai_photos.get_attribute("data-val") == "1 foto", "fechado, o quadro some junto e o título diz 1 foto")
    await ai_photos.click(); await pg.wait_for_timeout(150)
    await pg.fill("[data-ed-hint]", "é uma cafeteira Oster")
    await pg.press("[data-ed-hint]", "Enter")
    await pg.wait_for_selector(".aibox .spin", timeout=4000)
    r.check("Lendo a foto…" in await pg.text_content(".aibox") and await pg.is_disabled(".aibox .btn"), "Enter na dica lê a foto: Lendo, com o botão parado")
    await r.shot(pg, "lendo")
    await pg.wait_for_selector('[data-ed="ai"]', timeout=15000)
    await pg.wait_for_timeout(150)
    photo0 = sent[-1]["file"]
    r.eq({k: sent[-1][k] for k in ("mode", "room", "hint")}, {"mode": "single", "room": "cozinha", "hint": "é uma cafeteira Oster"}, "pede um item só, com o cômodo e a dica")
    call = ha.calls("POST", "/core/api/services/ai_task/generate_data")[-1]
    ins = call["body"]["instructions"]
    r.check("exatamente 1 item" in ins and "Cômodo: Cozinha." in ins and "Dica de quem está cadastrando: é uma cafeteira Oster" in ins, "a IA recebe o pedido de 1 item, o cômodo e a dica")
    r.eq(call.get("attachments_present"), [True], "a foto estava em /media enquanto a IA lia")
    left = os.listdir(r.app.path("media", "inventario", "ia-temp"))
    r.eq(left, [], "e sai de /media depois")
    r.eq(await pg.evaluate(FIELDS, IDS), ["Cafeteira Oster Primalatte", "Cafeteira espresso inox com vaporizador de leite.", "cozinha", "1", "520"],
         "preenche nome, detalhes, categoria, quantidade e valor")
    r.check(await pg.locator(".toast", has_text="Campos preenchidos pela IA. Confira antes de salvar.").locator("button", has_text="Desfazer").count() == 1,
            "aviso: Campos preenchidos pela IA, com Desfazer")
    r.check(await pg.evaluate(OVERFLOW), "sem rolagem para o lado")
    await r.shot(pg, "preenchido")
    await pg.locator(".toast button", has_text="Desfazer").click()
    await pg.wait_for_timeout(200)
    r.eq(await pg.evaluate(FIELDS, IDS), ["", "", "", "1", ""], "Desfazer volta os campos")
    await run_ai()
    await pg.click('[data-ed="save"]')
    await pg.wait_for_selector("#f-name", state="detached", timeout=8000)
    it = r.item_named("Cafeteira Oster Primalatte")
    r.check(it is not None and (it["value"], it["cat"], it["source"], it["photos"]) == (520, "cozinha", "ia", [photo0]), f"salva com o que a IA leu e a origem IA ({it and (it['value'], it['source'])})")
    await r.open(pg, f"#/i/{it['id']}", "dialog.sheet h1")
    r.check("Leitura por IA" in await pg.text_content("dialog.sheet .props"), "a ficha diz que veio da leitura por IA")

    # -- o que a pessoa escreveu fica
    r.api("PUT", "api/settings", {"zones": True})
    await new_item()
    await pg.fill("#f-details", "Comprada em 2022, com nota fiscal")
    await pg.fill("#f-value", "350")
    await pg.fill("#f-zone", "Armário")
    await upload(photos[0])
    await run_ai()
    vals = dict(zip(IDS + ["f-zone"], await pg.evaluate(FIELDS, IDS + ["f-zone"])))
    r.eq(vals["f-zone"], "Armário", "a zona escrita fica (a da IA não entra)")
    r.eq(vals["f-value"], "350", "o valor escrito fica")
    r.eq(vals["f-details"], "Comprada em 2022, com nota fiscal", "os detalhes escritos ficam")
    await pg.fill("#f-zone", "")
    await pg.dispatch_event("#f-zone", "input")
    await run_ai()
    r.eq(await pg.input_value("#f-zone"), "Bancada", "zona vazia: vem a da IA")
    await r.shot(pg, "escrito-fica")

    # -- a IA lê a primeira foto: usar outra como capa muda a foto lida
    await upload(photos[1])
    await pg.click('[data-ed="cover"][data-i="1"]')
    await run_ai()
    r.check(sent[-1]["file"] != sent[-2]["file"], "outra foto como capa: a IA lê a nova primeira foto")
    for _ in range(2):
        await pg.click('[data-ed="rmphoto"][data-i="0"]')
    r.check(await pg.evaluate("document.querySelector('.aibox').hidden"), "tirar as fotos: o quadro da IA some")
    await pg.click('[data-ed="cancel"]')
    await pg.click('[data-r="descartar"]')  # «Salvar as mudanças?» › Descartar
    await ctx.close()

    # --: editar um item que já tem foto, sem a caixa da IA (nem o Digitalizar, nem a Dica); o Buscar na internet fica, e o título continua Fotos e
    # IA
    ctx, pg = await r.page(b, "pc", "light", accent="azul")
    await r.open(pg, "#/i/sal-007", "dialog.sheet h1")
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-name")
    r.check(await pg.locator("dialog [data-slot=photos] .ph img").count() > 0, "o item tem foto")
    r.eq(await pg.locator('.aibox, [data-ed="ai"], [data-ed-hint]').count(), 0, "editar item com foto: sem a caixa, sem o Digitalizar com IA e sem a Dica")
    r.eq(await pg.locator('dialog [data-ed="web"]').count(), 1, "o Buscar na internet continua nas fotos")
    r.eq(await pg.locator("dialog .field.foldable > .lbl", has_text="Fotos e IA").count(), 1, "o título continua Fotos e IA (o Buscar na internet usa a IA)")
    await r.shot(pg, "editar-computador")
    await pg.click('[data-ed="cancel"]')
    await ctx.close()

    # -- o Colar mensagem: a janela, a leitura, os campos, o Desfazer e a mensagem que não tem um item. A IA de fotos não importa
    r.api("PUT", "api/settings", {"garantia": True, "zones": False, "ai_entity": "ai_task.texto_apenas"})
    ctx, pg = await r.page(b, "cel", "dark", accent="ouro")
    await new_item("quarto")
    more = ["f-name", "f-details", "f-cat", "f-value", "f-room"]
    paste = pg.locator('dialog [data-slot="photos"] [data-ed="paste"]')
    r.eq((await paste.text_content()).strip(), "Colar mensagem", "o Colar mensagem com as fotos, também sem nenhuma")

    async def read_message(text=None):
        await paste.click()
        await pg.wait_for_selector("#paste-text")
        if text is not None:
            await pg.fill("#paste-text", text)
        await pg.click("[data-paste-form] ~ .dlg-f [data-ok]")

    await read_message("")
    r.eq(await pg.get_attribute("#paste-text", "aria-invalid"), "true", "a mensagem vazia é recusada")
    await r.shot(pg, "colar")
    await pg.click('dialog[aria-label="Colar mensagem"] [data-x]')
    await pg.wait_for_selector("#paste-text", state="detached")
    answer = {"items": []}
    await read_message("bom dia, tudo bem?")
    await pg.wait_for_selector(".aibox .spin", timeout=4000)
    r.check("Lendo a mensagem…" in await pg.text_content(".aibox") and await paste.is_disabled(), "Lendo a mensagem, com o Colar parado")
    await pg.locator(".toast", has_text="Não achei um item nessa mensagem.").wait_for(timeout=15000)
    r.check(await pg.evaluate("document.querySelector('.aibox').hidden"), "sem foto, o quadro da IA some de novo")
    await paste.click()
    r.eq(await pg.input_value("#paste-text"), "bom dia, tudo bem?", "o texto fica, para mudar")
    answer = {"items": [{**AI_ITEM, "value": 350, "room": "cozinha", "arrived": r.app.today(), "warranty": "2032-10-31"}]}
    await pg.fill("#paste-text", "chegou a cafeteira, 350 reais, na cozinha, garantia até 31/10/2032")
    await pg.click("[data-paste-form] ~ .dlg-f [data-ok]")
    toast = pg.locator(".toast", has_text="Campos preenchidos pela IA. Confira antes de salvar.")
    await toast.wait_for(timeout=15000)
    r.eq(await pg.evaluate(FIELDS, more), ["Cafeteira Oster Primalatte", "Cafeteira espresso inox com vaporizador de leite.", "cozinha", "350", "cozinha"],
         "o nome, os detalhes, a categoria, o valor e o cômodo da mensagem")
    r.eq(await pg.get_attribute('#f-room-g [aria-pressed="true"]', "data-v"), "cozinha", "o botão do cômodo acompanha")
    r.check("Chegou em" in (await pg.get_attribute("#f-che-f > .lbl", "data-val") or ""), "o dia em que chegou, no campo fechado")
    r.eq(await pg.input_value("#f-warranty"), "31/10/2032", "a garantia que a mensagem diz")
    r.check(await pg.evaluate(OVERFLOW), "sem rolagem para o lado")
    await r.shot(pg, "mensagem")
    await toast.locator("button", has_text="Desfazer").click()
    await pg.wait_for_timeout(200)
    r.eq(await pg.evaluate(FIELDS, [*more, "f-warranty"]), ["", "", "", "", "quarto", ""], "Desfazer volta tudo, com o cômodo e as datas")
    await read_message("chegou a cafeteira, 350 reais, na cozinha")
    await toast.last.wait_for(timeout=15000)
    await pg.click('[data-ed="save"]')
    await pg.wait_for_selector("#f-name", state="detached", timeout=8000)
    it = next(i for i in r.data()["items"] if i["name"] == AI_ITEM["name"] and i["value"] == 350)
    r.eq((it["room"], it["cat"], it["source"], it.get("arrived")), ("cozinha", "cozinha", "ia", r.app.today()), "salva no cômodo da mensagem, com o dia em que chegou")
    await ctx.close()
    r.api("PUT", "api/settings", {"ai_entity": ""})

    # -- a IA escolhida não lê fotos: explica em vez de chamar
    n_calls = len(ha.calls("POST", "/core/api/services/ai_task/generate_data"))
    r.api("PUT", "api/settings", {"ai_entity": "ai_task.texto_apenas"})
    ctx, pg = await r.page(b, "cel", "light")
    await new_item("quarto")
    await upload(photos[0])
    await pg.click('[data-ed="ai"]')
    await pg.wait_for_selector('dialog[aria-label="Leitura por IA"]', timeout=8000)
    r.check("A IA escolhida não aceita fotos. Escolha outra para ler fotos." in await pg.text_content('dialog[aria-label="Leitura por IA"]'), "IA que não lê fotos: diz para escolher outra")
    await r.shot(pg, "ia-sem-fotos")
    await pg.click('dialog[aria-label="Leitura por IA"] button.primary[data-x]')
    r.eq(len(ha.calls("POST", "/core/api/services/ai_task/generate_data")), n_calls, "e não chama a IA")
    r.eq(await pg.input_value("#f-name"), "", "nem mexe nos campos")
    r.api("PUT", "api/settings", {"ai_entity": ""})
    await ctx.close()

    # -- Usar IA desligada: o editor não mostra nada de IA e o servidor recusa
    r.api("PUT", "api/settings", {"ai": False})
    ctx, pg = await r.page(b, "cel", "dark")
    await new_item()
    await upload(photos[0])
    r.eq(await pg.locator(".aibox, [data-ed='ai'], [data-ed='paste'], [data-ed-hint]").count(), 0, "IA desligada: com foto, nada de Preencher com IA")
    r.eq((await pg.locator("dialog .field.foldable > .lbl", has_text="Fotos").first.text_content()).strip(), "Fotos", "IA desligada: o campo se chama só Fotos")
    await r.shot(pg, "ia-desligada")
    st, _, out = r.app.post("api/ai/identify", {"file": photo0, "mode": "single"})
    r.eq((st, out.get("error")), (409, "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações."), "e o servidor recusa a leitura")
    r.eq(len(ha.calls("POST", "/core/api/services/ai_task/generate_data")), n_calls, "nenhuma chamada à IA com ela desligada")
    await ctx.close()
    await b.close()
    ha.stop()


main("preencher_ia", body)
