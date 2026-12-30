"""IN-R46 (o código da embalagem): o Ler código de barras do Novo e do Editar consumível, pelos números ou pela câmera. O EAN de sempre acha o
produto; o QR Code (GS1 Digital Link) e o DataMatrix trazem também a validade e o lote. O código de um consumível que a casa já tem abre o Editar
dele, também na leitura da Nota fiscal. A câmera, o leitor do navegador (BarcodeDetector) e a busca do produto são de mentira; os códigos, os
produtos e as datas, inventados."""
import asyncio
import json
import os
from datetime import date, timedelta

from e2e_lib import OVERFLOW, SIZES, helpers, main

SIZES.update(c390=(390, 844, True))
SAUCE, COFFEE, NOTHING, COFFEE2, SALT = "7890000000024", "7890000000017", "7890000000031", "7890000000048", "7890000000055"
TODAY = date.today()
DUE = TODAY + timedelta(days=400)
YYMMDD, BR, ISO = DUE.strftime("%y%m%d"), DUE.strftime("%d/%m/%Y"), DUE.isoformat()
GS = "\x1d"
LINK = f"https://id.gs1.org/01/0{SAUCE}/10/L77?17={YYMMDD}"
FIELDS = """() => { const f = document.querySelector('dialog.modal form'), v = (s) => f.querySelector(s)?.value ?? null;
  return { nome: v('#f-name'), detalhes: v('#f-details') ?? v('[name=details]'), cat: f.elements.cat.value, validade: v('#f-val'), lote: document.querySelector('#f-batch-f').hidden ? '' : v('#f-batch'), fotos: f.querySelectorAll('.pgrid .ph img, .photos img, [data-slot=photos] img').length }; }"""
# o leitor de mentira: devolve o que estiver em window.CODIGOS e conta as leituras; e guarda as câmeras abertas
FAKE = """window.CODIGOS = []; window.VEZES = 0; window.CAMERAS = [];
  window.BarcodeDetector = class { constructor(o) { window.FORMATOS = o.formats; } static async getSupportedFormats() { return ['aztec', 'data_matrix', 'ean_13', 'itf', 'qr_code']; }
    async detect() { window.VEZES += 1; if (window.QUADRO_RUIM) { window.QUADRO_RUIM = false; throw new Error('quadro ruim'); } return window.CODIGOS.map((rawValue) => ({ rawValue })); } };
  if (navigator.mediaDevices) { const abre = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (o) => { if (window.ERRO_CAMERA) throw new DOMException('x', window.ERRO_CAMERA); if (window.CAMERA_LENTA) await window.CAMERA_LENTA; const s = await abre(o); window.CAMERAS.push(s); return s; }; }"""
LOOSE_ITEMS = "() => window.CAMERAS.length > 0 && window.CAMERAS.every((s) => s.getTracks().every((t) => t.readyState === 'ended'))"


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})

    def cons(name, **more):
        return r.api("POST", "api/items", {"room": "consumiveis", "name": name, "cat": "c-outros", **more})["item"]["id"]

    def item(k):
        return next(i for i in r.data()["items"] if i["id"] == k)
    coffee = cons("Café moído", details=f"Torra média · EAN {COFFEE}", dur=20)
    with open(os.path.join(helpers.ROOT, "tests", "fixtures", "home", "photos", sorted(os.listdir(os.path.join(helpers.ROOT, "tests", "fixtures", "home", "photos")))[0]), "rb") as f:
        jpg = f.read()
    PRODUCTS_LIST = {SAUCE: {"nome": "Molho de tomate", "categoria": "c-despensa", "foto": True}}
    requests = []

    async def route_list(pg):
        async def ean(route):
            code_id = route.request.url.rsplit("/", 1)[1]
            requests.append(code_id)
            await route.fulfill(status=200, content_type="application/json", body=json.dumps({"ean": code_id, "nome": "", "categoria": "", "foto": False, **PRODUCTS_LIST.get(code_id, {})}))
        await pg.route("**/api/ean/*", ean)
        await pg.route("**/api/nfce/foto?ean=*", lambda route: route.fulfill(status=200, content_type="image/jpeg", body=jpg))

    async def new_item(pg):
        await r.open(pg, "#/consumiveis", ".mscreen.cons .ai-li")
        await r.add(pg, "consumivel")
        await pg.wait_for_selector("#f-name")

    async def notice(pg, text):
        await pg.locator(".toast", has_text=text).first.wait_for()

    async def types(pg, code):
        await pg.click('dialog.modal [data-ed="codigo"]')
        await pg.wait_for_selector("#code-txt")
        await pg.fill("#code-txt", code)
        await pg.click("dialog[open] [data-ok]")
        await pg.wait_for_selector("#code-txt", state="detached")

    b = await r.browser(p)

    # -- pelos números ou pelo link, num navegador sem o leitor
    for size, scheme in (("c390", "light"), ("estreito", "dark"), ("pc", "light")):
        tag = f"[{size} {scheme}]"
        ctx, pg = await r.page(b, size, scheme)
        await route_list(pg)
        await new_item(pg)
        await pg.click('dialog.modal [data-ed="codigo"]')
        await pg.wait_for_selector("#code-txt")
        r.eq([await pg.is_visible("[data-cod-cam]"), (await pg.text_content("[data-cod-msg]")).strip()], [False, "" if size == "pc" else "Este navegador não lê códigos pela câmera."], f"{tag} sem o leitor do navegador, só os números")
        await pg.click("dialog[open] [data-ok]")
        r.eq(await pg.text_content("#err-code-txt"), "Escreva os números ou cole o link do QR Code.", f"{tag} vazio")
        await pg.fill("#code-txt", "123")
        r.check(await pg.is_hidden("#err-code-txt"), f"{tag} escrevendo, o erro sai")
        await pg.keyboard.press("Enter")
        r.eq(await pg.text_content("#err-code-txt"), "Este código não é de um produto. Confira os números.", f"{tag} um número errado")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} a janela cabe")
        await r.shot(pg, f"numeros-{size}")
        await pg.fill("#code-txt", LINK)
        await pg.keyboard.press("Enter")
        await notice(pg, "Produto, validade e lote pelo código. Confira antes de salvar.")
        r.eq(await pg.evaluate(FIELDS), {"nome": "Molho de tomate", "detalhes": f"EAN {SAUCE}", "cat": "c-despensa", "validade": BR, "lote": "L77", "fotos": 1}, f"{tag} o link traz o produto, a validade e o lote")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} o Novo cabe")
        await r.shot(pg, f"novo-{size}")
        await ctx.close()

    # -- grava; de novo, o código abre o Editar do que a casa tem
    ctx, pg = await r.page(b, "c390", "dark")
    await route_list(pg)
    await new_item(pg)
    await types(pg, LINK)
    await notice(pg, "Produto, validade e lote")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")
    sauce = r.item_named("Molho de tomate")
    r.eq({k: sauce.get(k) for k in ("cat", "details", "validade", "lote")} | {"fotos": len(sauce["photos"])}, {"cat": "c-despensa", "details": f"EAN {SAUCE}", "validade": ISO, "lote": "L77", "fotos": 1}, "gravou")
    n = len(requests)
    await new_item(pg)
    await types(pg, f"(01)0{SAUCE}(17){(TODAY + timedelta(days=500)).strftime('%y%m%d')}(10)M1")
    await notice(pg, "Validade e lote pelo código. Confira antes de salvar.")
    c = await pg.evaluate(FIELDS)
    r.eq([(await pg.text_content("dialog.modal h2")).strip(), c["nome"], c["validade"], c["lote"], c["detalhes"]],
         ["Editar consumível", "Molho de tomate", (TODAY + timedelta(days=500)).strftime("%d/%m/%Y"), "M1", f"EAN {SAUCE}"], "o código de um que a casa tem abre o Editar, com a validade nova, sem repetir o EAN")
    r.eq(len(requests), n, "sem procurar o produto na internet")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")
    r.eq([item(sauce["id"])["lote"], sum(i["name"] == "Molho de tomate" for i in r.data()["items"])], ["M1", 1], "um só, com o lote novo")

    # a validade e o lote são da mesma embalagem: o código que troca só um tira o outro; o da mesma embalagem, lido de novo, não
    async def date_and_batch():
        x = await pg.evaluate(FIELDS)
        return [x["validade"], x["lote"]]
    await new_item(pg)
    await types(pg, f"(01)0{SAUCE}(10)Z9")
    await notice(pg, "Este código não traz a validade. Escolha a data.")
    r.eq(await date_and_batch(), ["", "Z9"], "outro lote, sem a validade: a data da antiga sai")
    await types(pg, f"(01)0{SAUCE}(17){YYMMDD}")
    await notice(pg, "Validade pelo código. Confira antes de salvar.")
    r.eq(await date_and_batch(), [BR, ""], "a validade entra, e o lote, que não veio com ela, sai")
    await types(pg, f"(01)0{SAUCE}(17){YYMMDD}(10)L77")
    await pg.wait_for_function("() => document.querySelector('#f-batch')?.value === 'L77'")
    await types(pg, f"(01)0{SAUCE}(17){YYMMDD}")
    await notice(pg, "Validade pelo código. Confira antes de salvar.")
    r.eq(await date_and_batch(), [BR, "L77"], "a mesma embalagem, por um código sem o lote: o lote fica")
    await types(pg, f"(01)0{SAUCE}(17){(TODAY + timedelta(days=450)).strftime('%y%m%d')}")
    await pg.wait_for_function("(v) => document.querySelector('#f-val')?.value === v", arg=(TODAY + timedelta(days=450)).strftime("%d/%m/%Y"))
    r.eq((await date_and_batch())[1], "", "outra validade, sem o lote: o da antiga sai")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")

    # o código do que foi juntado abre o que ficou; o do item da janela vale para ele, mesmo que outro também o tenha
    other = cons("Café 500 g", details=f"EAN {COFFEE2}")
    r.api("POST", "api/items/juntar", {"ids": [coffee, other], "fica": coffee})
    await new_item(pg)
    await types(pg, COFFEE2)
    await pg.wait_for_function("() => document.querySelector('#f-name')?.value === 'Café moído'")
    await pg.click('dialog.modal [data-ed="cancel"]')
    await pg.click('[data-r="descartar"]')
    await pg.wait_for_selector("dialog.modal", state="detached")
    cons("Sal fino", details=f"EAN {SALT}")
    reserve = cons("Sal da reserva", details=f"EAN {SALT}")
    await r.open(pg, f"#/i/{reserve}", '.btn.primary[data-act="item-edit"]')
    await pg.click('.btn.primary[data-act="item-edit"]')
    await pg.wait_for_selector("#f-name")
    await pg.click("#f-val-f .lbl")
    await types(pg, f"(01)0{SALT}(17){YYMMDD}(10)S1")
    await notice(pg, "Validade e lote pelo código. Confira antes de salvar.")
    r.eq(await date_and_batch(), [BR, "S1"], "dois com o mesmo código: vale para o da janela")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")

    # no Novo, os detalhes já com o código de um que a casa tem: pergunta, para não nascer um repetido
    await new_item(pg)
    await pg.evaluate("(t) => { const f = document.querySelector('#f-details'); f.value = t; f.dispatchEvent(new Event('input', { bubbles: true })); }", f"FPS 50 · EAN {SALT}")
    await types(pg, SALT)
    q = pg.locator("dialog[open]", has_text="Você já tem Sal")
    await q.wait_for()
    await q.locator('[data-r="0"]').first.click()
    await q.wait_for(state="detached")
    await pg.click('dialog.modal [data-ed="cancel"]')
    await pg.click('[data-r="descartar"]')
    await pg.wait_for_selector("dialog.modal", state="detached")

    # com algo já escrito no Novo, pergunta antes
    await new_item(pg)
    await pg.fill("#f-name", "Outra coisa")
    await types(pg, COFFEE)
    q = pg.locator("dialog[open]", has_text="Você já tem Café moído")
    await q.wait_for()
    await q.locator('[data-r="0"]').first.click()
    await q.wait_for(state="detached")
    r.eq((await pg.evaluate(FIELDS))["nome"], "Outra coisa", "Cancelar: o Novo fica como estava")
    await types(pg, COFFEE)
    await q.wait_for()
    await q.locator('[data-r="1"]').click()
    await pg.wait_for_function("() => document.querySelector('#f-name')?.value === 'Café moído'")
    await notice(pg, "Este código não traz a validade. Escolha a data.")
    r.check(not await pg.locator("#f-val-f.shut").count(), "só com o número do produto, a Validade aberta para escolher")
    # no Editar, o código de outro consumível não muda nada; um novo entra nos detalhes
    await types(pg, SAUCE)
    await notice(pg, "Este código é de Molho de tomate.")
    r.eq((await pg.evaluate(FIELDS))["detalhes"], f"Torra média · EAN {COFFEE}", "o código de outro consumível não entra")
    await types(pg, NOTHING)
    r.eq((await pg.evaluate(FIELDS))["detalhes"], f"Torra média · EAN {COFFEE} · EAN {NOTHING}", "o de uma embalagem nova entra nos detalhes")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")
    # sem o nome na internet
    r.api("DELETE", f"api/items/{sauce['id']}")
    await pg.route("**/api/ean/*", lambda route: route.abort())
    await new_item(pg)
    await types(pg, SAUCE)
    await notice(pg, "Não achei o nome deste produto. Escreva o nome.")
    r.eq([(await pg.evaluate(FIELDS))[k] for k in ("nome", "detalhes", "fotos")], ["", f"EAN {SAUCE}", 0], "sem resposta da busca: o código fica e o nome é da pessoa")
    r.check(await pg.is_enabled('dialog.modal [data-ed="codigo"]'), "o botão volta a valer")

    # a procura demora, e a pessoa já está no próximo: a resposta não entra nele
    release = asyncio.Event()

    async def slow(route):
        await release.wait()
        await route.fulfill(status=200, content_type="application/json", body=json.dumps({"ean": SAUCE, "nome": "Molho de tomate", "categoria": "c-despensa", "foto": True}))
    await pg.unroute("**/api/ean/*")
    await pg.route("**/api/ean/*", slow)
    await new_item(pg)
    await types(pg, SAUCE)
    await pg.wait_for_selector('dialog.modal [data-ed="codigo"][disabled]')
    await pg.fill("#f-name", "Molho da casa")
    await pg.click('dialog.modal [data-ed="again"]')
    await notice(pg, "Adicionado. Pode adicionar o próximo.")
    r.check(await pg.is_enabled('dialog.modal [data-ed="codigo"]') and "Ler código" in await pg.text_content('dialog.modal [data-ed="codigo"]'), "no próximo, o botão já vale")
    async with pg.expect_response("**/api/ean/*"):
        release.set()
    await pg.wait_for_timeout(400)
    r.eq([(await pg.evaluate(FIELDS))[k] for k in ("nome", "detalhes", "cat", "fotos")], ["", "", "", 0], "o próximo continua vazio")
    of_home = r.item_named("Molho da casa")
    r.eq(of_home["details"], f"EAN {SAUCE}", "o primeiro ficou com o código dele")
    r.api("DELETE", f"api/items/{of_home['id']}")
    await ctx.close()
    await b.close()

    # -- pela câmera
    b = await r.browser(p, camera=True)
    ctx, pg = await r.page(b, "c390", "light", perms=["camera"], init=FAKE)
    await route_list(pg)
    await new_item(pg)
    await pg.click('dialog.modal [data-ed="codigo"]')
    await pg.wait_for_selector("[data-cod-cam]:not([hidden])")
    r.eq((await pg.text_content("[data-cod-msg]")).strip(), "Aponte para o código de barras ou o QR Code da embalagem.", "a câmera aberta diz o que fazer")
    r.eq(await pg.evaluate("Math.round(document.querySelector('[data-cod-msg]').getBoundingClientRect().top - document.querySelector('[data-cod-cam]').getBoundingClientRect().bottom)"), 8, "a frase a 8 px da câmera")
    r.eq(sorted(await pg.evaluate("window.FORMATOS")), ["data_matrix", "ean_13", "qr_code"], "só os formatos de produto que o navegador lê")
    r.check(await pg.evaluate(OVERFLOW), "a janela com a câmera cabe")
    await pg.evaluate("() => { window.QUADRO_RUIM = true; window.CODIGOS = ['https://exemplo.com.br/promocao']; }")
    await pg.wait_for_function("() => document.querySelector('[data-cod-msg]').textContent === 'Este código não é de um produto.'")
    r.check(await pg.is_visible("#code-txt"), "um código qualquer: a janela continua, também depois de um quadro ruim")
    await pg.evaluate("(cs) => { window.VEZES = 0; window.CODIGOS = cs; }", [SAUCE])
    await pg.wait_for_function("() => window.VEZES > 0")
    await pg.evaluate("(cs) => { window.CODIGOS = cs; }", [SAUCE, f"010{SAUCE}17{YYMMDD}10L77{GS}21S1"])
    await notice(pg, "Produto, validade e lote pelo código.")
    c = await pg.evaluate(FIELDS)
    r.eq([c["nome"], c["validade"], c["lote"]], ["Molho de tomate", BR, "L77"], "o código de barras apareceu antes, e o DataMatrix ao lado deu a validade")
    r.check(await pg.evaluate(LOOSE_ITEMS), "a câmera foi solta")
    # só o código de barras: espera mais três olhadas e usa
    await new_item(pg)
    await pg.evaluate("(cs) => { window.VEZES = 0; window.CODIGOS = cs; }", [SAUCE])
    await pg.click('dialog.modal [data-ed="codigo"]')
    await notice(pg, "Produto pelo código. Confira antes de salvar.")
    r.eq([(await pg.evaluate(FIELDS))["validade"], await pg.evaluate("window.VEZES")], ["", 4], "só o EAN: o produto, sem inventar a validade")
    # a câmera bloqueada, a que não abre e a janela fechada enquanto ela abria
    for name, sentence in (("NotAllowedError", "A câmera está bloqueada. Libere nas permissões do app ou escreva os números."), ("NotReadableError", "Não consegui abrir a câmera. Escreva os números.")):
        await pg.evaluate("(e) => { window.ERRO_CAMERA = e; }", name)
        await pg.click('dialog.modal [data-ed="codigo"]')
        await pg.wait_for_function("(t) => document.querySelector('[data-cod-msg]')?.textContent === t", arg=sentence)
        r.check(await pg.is_hidden("[data-cod-cam]") and await pg.is_visible("#code-txt"), f"{name}: a frase e o campo dos números")
        await pg.locator("dialog[open]").last.locator("[data-x]").click()
        await pg.wait_for_selector("#code-txt", state="detached")
    await pg.evaluate("() => { window.ERRO_CAMERA = ''; window.CAMERAS = []; window.CAMERA_LENTA = new Promise((f) => { window.SOLTA = f; }); }")
    await pg.click('dialog.modal [data-ed="codigo"]')
    await pg.wait_for_selector("#code-txt")
    r.eq((await pg.text_content("[data-cod-msg]")).strip(), "Abrindo a câmera…", "enquanto a câmera abre")
    await pg.locator("dialog[open]").last.locator("[data-x]").click()
    await pg.wait_for_selector("#code-txt", state="detached")
    await pg.evaluate("() => { window.SOLTA(); window.CAMERA_LENTA = null; }")
    await pg.wait_for_function(LOOSE_ITEMS)
    r.check(True, "fechou antes de a câmera abrir: ela é solta")
    await ctx.close()

    # -- na Nota fiscal: um código de produto, escrito ou pela câmera, abre o consumível dele
    ctx, pg = await r.page(b, "c390", "dark", perms=["camera"], init=FAKE, without_csp=True)
    await route_list(pg)
    await r.on_the_inside(pg, "#/", "#view")

    async def note():
        await pg.evaluate("() => { window.CODIGOS = []; window.INV_T.openFiscalReceipt(); }")
        await pg.wait_for_selector("dialog[open] #nfce-file", state="attached")
    await note()
    await pg.wait_for_selector('dialog[open] [data-nfce="qr"]')
    await pg.click('dialog[open] [data-nfce="qr"]')
    await pg.wait_for_selector("#nfce-qr-vid")
    r.check("itf" in await pg.evaluate("window.FORMATOS"), "a leitura da nota continua com os formatos dela")
    await pg.evaluate("(cs) => { window.CODIGOS = cs; }", [COFFEE, f"010{COFFEE}17{YYMMDD}10C5"])
    await pg.wait_for_function("() => document.querySelector('#f-name')?.value === 'Café moído'")
    await notice(pg, "Validade e lote pelo código.")
    c = await pg.evaluate(FIELDS)
    r.eq([c["validade"], c["lote"], await pg.evaluate("document.querySelectorAll('dialog[open]').length")], [BR, "C5", 1], "pela câmera da Nota fiscal: o Editar do consumível no lugar da nota")
    r.check(await pg.evaluate(LOOSE_ITEMS), "a câmera da nota foi solta")
    await pg.click('dialog.modal [data-ed="save"]')
    await pg.wait_for_selector("dialog.modal", state="detached")
    r.eq([item(coffee)[k] for k in ("validade", "lote")], [ISO, "C5"], "gravou")
    # um QR Code que não é de produto é o da nota, também com um código de barras ao lado
    await note()
    await pg.click('dialog[open] [data-nfce="qr"]')
    await pg.wait_for_selector("#nfce-qr-vid")
    await pg.evaluate("(cs) => { window.CODIGOS = cs; }", [COFFEE, "https://nota.exemplo.gov.br/qrcode?p=1"])
    await pg.wait_for_selector("#nfce-qr-vid", state="detached")
    r.eq(await pg.evaluate("[document.querySelectorAll('#f-name').length, [...document.querySelectorAll('dialog[open] input')].some((i) => i.value.includes('nota.exemplo.gov.br'))]"), [0, True], "o link da nota fica no campo dela")
    await ctx.close()
    # com os consumíveis desligados
    r.api("PUT", "api/settings", {"consumiveis": False})
    ctx, pg = await r.page(b, "c390", "light", perms=["camera"], init=FAKE, without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    await note()
    await pg.click('dialog[open] [data-nfce="qr"]')
    await pg.wait_for_selector("#nfce-qr-vid")
    await pg.evaluate("(cs) => { window.CODIGOS = cs; }", [COFFEE])
    await pg.locator("dialog[open]", has_text="Este código é de um produto, e não de uma nota fiscal.").wait_for()
    r.check(True, "sem os consumíveis, a Nota fiscal diz o que o código é")
    await ctx.close()


if __name__ == "__main__":
    main("validade-codigo", body)
