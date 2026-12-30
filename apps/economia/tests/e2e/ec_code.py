# EconomIA 0.19.0: Minha lista › código de barras: foto (leitor próprio, sem o do navegador) ou números,
# o produto pela loja ou pelo Open Food Facts, código de balança, número errado e o item na lista com o código.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, ean13, new_entry, page, code_png, prod, summary, shot

EAN_DRUMSTICK = ean13("789000000001")
EAN_OFF = "7896004000855"


def prepares(stores):
    stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, "Açougue/Aves", "kg", 1, EAN_DRUMSTICK)]
    stores.off[EAN_OFF] = {"product_name_pt": "Biscoito Recheado Chocolate", "brands": "Bauducco", "quantity": "140 g"}


PHOTOS = [  # (nome, png, código esperado)
    ("limpa", lambda: code_png(EAN_DRUMSTICK), EAN_DRUMSTICK),
    ("de-pe", lambda: code_png(EAN_DRUMSTICK, rotate=90, background=(640, 900)), EAN_DRUMSTICK),
    ("de-ponta-cabeca", lambda: code_png(EAN_DRUMSTICK, rotate=180), EAN_DRUMSTICK),
    ("borrada", lambda: code_png(EAN_DRUMSTICK, blur=2), EAN_DRUMSTICK),
    ("com-ruido", lambda: code_png(EAN_DRUMSTICK, noise=0.02, seed=7), EAN_DRUMSTICK),
    ("pequena", lambda: code_png(EAN_DRUMSTICK, module=2, height=80, background=(1600, 900)), EAN_DRUMSTICK),
    ("ean8", lambda: code_png("78912342"), "78912342"),
    ("upc-a", lambda: code_png("0036000291452", blur=1), "0036000291452"),
]


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados"], "lista": [{"produto": "Leite integral", "compras": []}],
           "historico": [{"produto": "Sabão Coral", "compras": [], "saiu": "2026-10-25"}]}  # O quadrinho do Histórico só com itens
    with App(cfg, fetch=False, prepare=prepares) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            await new_entry(pg)  # O Código de barras é um dos quadrinhos da janela Novo item
            check(await pg.locator("#barcode-box").is_hidden(), "painel do código fechado no começo")
            await pg.click("#barcode-btn")
            check(await pg.locator("#barcode-box").is_visible() and await pg.get_attribute("#barcode-btn", "aria-expanded") == "true", "botão abre o painel")
            # o histórico e o código não ficam abertos juntos
            await pg.click("#histBtn")
            check(await pg.locator("#barcode-box").is_hidden(), "abrir o histórico fecha o código")
            await pg.click("#barcode-btn")
            check(await pg.locator("#histBox").is_hidden(), "abrir o código fecha o histórico")
            await shot(pg, "ecc-aberto")
            # leitor próprio (o Chromium de teste não tem o BarcodeDetector)
            check(not await pg.evaluate("'BarcodeDetector' in window"), "sem BarcodeDetector: testa o leitor próprio")
            for name, generates, awaited in PHOTOS:
                await pg.fill("#barcode-num", "")
                await pg.evaluate("document.getElementById('barcode-msg').textContent = ''")
                await pg.set_input_files("#barcode-file", files=[{"name": name + ".png", "mimeType": "image/png", "buffer": generates()}])
                await pg.wait_for_function("() => /Achei|Não achei|Não consegui|balança|já está|Procurando/.test(document.getElementById('barcode-msg').textContent) && !/Lendo/.test(document.getElementById('barcode-msg').textContent)", timeout=15000)
                read_data = await pg.input_value("#barcode-num")
                check(read_data == awaited, f"foto {name}: leu {read_data or 'nada'}")
            # foto sem código
            await pg.fill("#barcode-num", "")
            await pg.evaluate("document.getElementById('barcode-msg').textContent = ''")  # a mensagem da foto anterior não conta
            await pg.set_input_files("#barcode-file", files=[{"name": "nada.png", "mimeType": "image/png", "buffer": code_png(EAN_DRUMSTICK, height=0)}])
            await pg.wait_for_function("() => /Não consegui|Achei|Não achei/.test(document.getElementById('barcode-msg').textContent)", timeout=15000)
            check("Não consegui ler" in await pg.text_content("#barcode-msg") and await pg.input_value("#barcode-num") == "", "foto sem código: avisa e não inventa número")
            # produto na loja
            await pg.fill("#barcode-num", EAN_DRUMSTICK)
            await pg.click("#barcode-find")
            await pg.wait_for_selector("#barcode-result:not([hidden])")
            msg = (await pg.text_content("#barcode-msg")).replace("\xa0", " ")
            check("Achei no Giassi, por R$ 21,90" in msg, f"achou na loja com o preço ({msg})")
            check(await pg.input_value("#barcode-name") == "Coxinha da Asa de Frango Resfriada Kg", "nome do produto preenchido")
            await shot(pg, "ecc-achou-loja")
            # Open Food Facts
            await pg.fill("#barcode-num", EAN_OFF)
            await pg.press("#barcode-num", "Enter")
            await pg.wait_for_function("() => /Open Food Facts/.test(document.getElementById('barcode-msg').textContent)")
            check(await pg.input_value("#barcode-name") == "Biscoito Recheado Chocolate Bauducco 140 g", "nome pelo Open Food Facts, com marca e tamanho")
            # código de balança e número errado
            await pg.fill("#barcode-num", ean13("200012300001"))
            await pg.click("#barcode-find")
            await pg.wait_for_function("() => /balança/.test(document.getElementById('barcode-msg').textContent)")
            check(True, "código de balança: avisa que só vale na loja")
            await pg.fill("#barcode-num", "7891000100104")
            await pg.click("#barcode-find")
            await pg.wait_for_timeout(300)
            check("não é um código de barras válido" in await pg.text_content("#barcode-msg") and await pg.locator("#barcode-result").is_hidden(), "dígito verificador errado")
            # não achado: escreve o nome e o código fica no item
            await pg.fill("#barcode-num", "7891000100103")
            await pg.click("#barcode-find")
            await pg.wait_for_selector("#barcode-result:not([hidden])")
            check("Não achei" in await pg.text_content("#barcode-msg"), "código válido não achado: pede o nome")
            await pg.click("#barcode-by")
            check("Escreva o nome" in await pg.text_content("#barcode-msg"), "sem nome não põe na lista")
            await pg.fill("#barcode-name", "Leite em pó Ninho 380 g")
            await pg.click("#barcode-by")
            await pg.wait_for_timeout(1500)
            check("entrou na lista com o código de barras" in await pg.text_content("#toast"), "item entrou com o código (o aviso de baixo)")
            check(await pg.locator("#barcode-box").is_hidden() and await pg.locator("#window").is_hidden(), "o painel e a janela fecham")
            item_list = app.saved_config().get("lista") or []
            new_item = next((i for i in item_list if i.get("produto") == "Leite em pó Ninho 380 g"), {})
            check(new_item.get("ean") == "7891000100103", f"código gravado na config ({new_item})")
            # o mesmo código de novo: já está na lista
            await new_entry(pg)
            await pg.click("#barcode-btn")
            await pg.fill("#barcode-num", "7891000100103")
            await pg.click("#barcode-find")
            await pg.wait_for_timeout(300)
            check('Já está na lista: "Leite em pó Ninho 380 g"' in await pg.text_content("#barcode-msg"), "código repetido: aponta o item")
            # código para um item que já existe pelo nome: guarda no item
            await pg.fill("#barcode-num", EAN_DRUMSTICK)
            await pg.click("#barcode-find")
            await pg.wait_for_selector("#barcode-result:not([hidden])")
            await pg.fill("#barcode-name", "Leite integral")
            await pg.click("#barcode-by")
            await pg.wait_for_timeout(1200)
            milk = next((i for i in app.saved_config().get("lista") or [] if i.get("produto") == "Leite integral"), {})
            check(milk.get("ean") == EAN_DRUMSTICK and "ficou guardado" in await pg.text_content("#toast"), "nome repetido: o código vai para o item que existe")
            await shot(pg, "ecc-na-lista")
            # o código vai junto para o histórico e volta
            await pg.locator("#wish li.item", has_text="Leite em pó Ninho").locator("button.rm").click()
            await pg.wait_for_timeout(1200)
            cfg2 = app.saved_config()
            h = next((x for x in cfg2.get("historico") or [] if x.get("produto") == "Leite em pó Ninho 380 g"), {})
            check(h.get("ean") == "7891000100103", "removido: o código fica no histórico")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
