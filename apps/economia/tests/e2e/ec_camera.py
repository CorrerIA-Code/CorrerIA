# EconomIA 1.11.0: Minha lista › código de barras › Tirar foto abre a câmera do próprio app, em tela cheia (o seletor de arquivo do celular, no app
# do Home Assistant, abria a galeria): o leitor do navegador lê o código sozinho quando ele entra no quadro; o botão do meio tira a foto e lê pelo
# leitor próprio; o X, o Voltar do celular e o Esc fecham; sem a câmera (http), abre a escolha da foto, sem aviso. A câmera de teste do Chromium (sem
# código nela). O código novo das embalagens (o QR Code e o DataMatrix da GS1), na câmera, na foto e escrito no campo; o QR Code de propaganda não
# conta.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, ean13, waits, new_entry, page, code_png, prod, summary, shot

EAN = ean13("789000000001")
PROMO = "https://exemplo.com.br/promocao"
GS1 = f"https://exemplo.com.br/01/0{EAN}/10/L1?17=270131"
CAMERA = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
# o leitor do navegador, de mentira: acha o código quando a página pede (window.__acha)
DETECTOR = """window.__acha = null; window.BarcodeDetector = class { constructor(o) { this.o = o; }
  detect() { window.__vezes = (window.__vezes || 0) + 1; window.__formatos = this.o.formats;
    return Promise.resolve([].concat(window.__acha || []).map((t) => ({ rawValue: t }))); } };"""
NO_CAMERA = "Object.defineProperty(navigator, 'mediaDevices', { value: undefined });"


def prepares(stores):
    stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, "Açougue/Aves", "kg", 1, EAN)]


async def open_code(pg, app):
    await pg.goto(app.url)
    await pg.wait_for_timeout(1200)
    await pg.click('.tabbar [data-view="lista"]')
    await pg.wait_for_timeout(300)
    await new_entry(pg)  # O Código de barras na janela Novo item
    await pg.click("#barcode-btn")
    await pg.wait_for_timeout(200)


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados"], "lista": [{"produto": "Leite integral", "compras": []}]}
    with App(cfg, fetch=False, prepare=prepares) as app:
        async with async_playwright() as p:
            b, pg = await page(p, args=CAMERA, permissions=["camera"])
            await pg.add_init_script(DETECTOR)
            await open_code(pg, app)
            check(await pg.locator("#barcode-by-photo").inner_text() == "Tirar foto" and await pg.locator('#barcode-file[capture]').count() == 0,
                  "Tirar foto é um botão (nada de seletor de arquivo com capture, que abre a galeria)")
            await pg.click("#barcode-by-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden && document.getElementById('barcode-video').readyState >= 2")
            ui = await pg.locator("#barcode-cam-ui").bounding_box()
            check(ui["width"] == 390 and ui["height"] == 844, f"a câmera em tela cheia ({ui})")
            check(await pg.evaluate("history.state && history.state.cam") is True, "uma entrada no histórico, para o Voltar")
            await shot(pg, "camera-codigo")
            # o Voltar do celular fecha só a câmera
            await pg.go_back()
            await pg.wait_for_timeout(400)
            check(await pg.locator("#barcode-cam-ui").is_hidden() and await pg.evaluate("document.getElementById('barcode-video').srcObject") is None,
                  "o Voltar fecha a câmera e desliga")
            check(await pg.locator("#barcode-box").is_visible(), "o painel do código continua aberto")
            # o X fecha
            await pg.click("#barcode-by-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden")
            await pg.click("#barcode-cam-x")
            await pg.wait_for_timeout(300)
            check(await pg.locator("#barcode-cam-ui").is_hidden() and not await pg.evaluate("history.state && history.state.cam"), "o X fecha e tira a entrada do histórico")
            # dois toques enquanto ela abre: uma câmera só, e o X desliga
            await pg.evaluate("""(() => { const md = navigator.mediaDevices, real = md.getUserMedia.bind(md); window.__cams = [];
              md.getUserMedia = async (c) => { const s = await real(c); window.__cams.push(s.getVideoTracks()[0]); return s; };
              const b = document.getElementById('barcode-by-photo'); b.click(); b.click(); })()""")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden")
            await pg.wait_for_timeout(300)
            await pg.click("#barcode-cam-x")
            await pg.wait_for_timeout(300)
            check(await pg.evaluate("window.__cams.map(t => t.readyState)") == ["ended"], "dois toques em Tirar foto: nenhuma câmera fica ligada depois de fechar")
            # o botão do meio: a foto vai para o leitor próprio (a câmera de teste não tem código)
            await pg.click("#barcode-by-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden && document.getElementById('barcode-video').readyState >= 2")
            await pg.click("#barcode-cam-photo")
            await waits(pg, "() => /Não consegui ler o código/.test(document.getElementById('barcode-msg').textContent)")
            check(await pg.locator("#barcode-cam-ui").is_hidden(), "tirar a foto fecha a câmera e lê a foto")
            # o leitor do navegador acha o código sozinho, com a câmera aberta
            await pg.click("#barcode-by-photo")
            await waits(pg, "() => !document.getElementById('barcode-cam-ui').hidden")
            await pg.evaluate(f"window.__acha = '{EAN}'")
            await waits(pg, "() => document.getElementById('barcode-cam-ui').hidden")
            check(await pg.input_value("#barcode-num") == EAN, "achou o código: fecha e põe os números")
            await waits(pg, "() => !document.getElementById('barcode-result').hidden || /Procurando|Coxinha/.test(document.getElementById('barcode-msg').textContent)")
            check(True, "e procura o produto")
            # O QR Code de propaganda sozinho não fecha a câmera; com o código do produto junto, vale o do produto
            check({"ean_13", "qr_code", "data_matrix"} <= set(await pg.evaluate("window.__formatos")), "pede também o QR Code e o DataMatrix")
            for which_ones, name in (([PROMO, EAN], "o código de barras ao lado"), ([PROMO, GS1], "o QR Code da GS1"), ([f"010{EAN}17270131"], "o DataMatrix")):
                await pg.evaluate("t => { window.__acha = t; window.__vezes = 0; document.getElementById('barcode-num').value = ''; }", [PROMO])
                await pg.click("#barcode-by-photo")
                await waits(pg, "() => window.__vezes >= 2")
                check(await pg.locator("#barcode-cam-ui").is_visible(), "só a propaganda: a câmera continua")
                await pg.evaluate("t => { window.__acha = t; }", which_ones)
                await waits(pg, "() => document.getElementById('barcode-cam-ui').hidden")
                check(await pg.input_value("#barcode-num") == EAN, name)
            # na foto, o mesmo
            await pg.evaluate("t => { window.__acha = t; document.getElementById('barcode-num').value = ''; }", [PROMO, GS1])
            await pg.set_input_files("#barcode-file", files=[{"name": "embalagem.png", "mimeType": "image/png", "buffer": code_png(EAN, height=0)}])
            await waits(pg, f"() => document.getElementById('barcode-num').value === '{EAN}'")
            await pg.evaluate("t => { window.__acha = t; document.getElementById('barcode-num').value = ''; }", [PROMO])
            await pg.set_input_files("#barcode-file", files=[{"name": "embalagem.png", "mimeType": "image/png", "buffer": code_png(EAN)}])
            await waits(pg, f"() => document.getElementById('barcode-num').value === '{EAN}'")
            check(True, "o navegador só viu a propaganda: o leitor próprio acha o código de barras da foto")
            # e o texto que um leitor de mão escreve no campo
            for written_text in (GS1, f"]d2010{EAN}17270131", f"0{EAN}"):
                await pg.fill("#barcode-num", written_text)
                await pg.press("#barcode-num", "Enter")
                await waits(pg, "() => /Achei|Procurando/.test(document.getElementById('barcode-msg').textContent)")
                check(await pg.input_value("#barcode-num") == EAN, f"escrito no campo: {written_text[:30]}")
            await b.close()
            # sem câmera (http): abre a escolha da foto, sem aviso
            b, pg = await page(p)
            await pg.add_init_script(NO_CAMERA)
            await open_code(pg, app)
            async with pg.expect_file_chooser() as fc:
                await pg.click("#barcode-by-photo")
            await (await fc.value).set_files([])
            msg = await pg.locator("#barcode-msg").inner_text()
            check(msg == "" and await pg.locator("#barcode-gal").is_visible() and await pg.locator("#barcode-cam-ui").is_hidden(),
                  f"sem câmera: só oferece escolher a foto ({msg})")
            await b.close()
    summary()


asyncio.run(main())
