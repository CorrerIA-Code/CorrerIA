"""A Tabela FIPE de um veículo (um bem do tipo Veículos): no editor, o campo Tabela FIPE (o código e o ano), só num veículo; a ficha mostra o valor
do mês e o Usar este valor, que é o único jeito de o valor do bem mudar (com o Desfazer). A consulta é a um servidor de mentira; o carro e os
valores são inventados."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from e2e_lib import OVERFLOW, main

TABLE = [{"valor": "R$ 60.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Gasolina", "mesReferencia": "novembro de 2026"}]

MAKES = [{"nome": n, "valor": str(i)} for i, n in enumerate(("Marca Exemplo", "Aurora", "Colina", "Horizonte", "Litoral", "Planalto", "Vento Sul"), 1)]
LISTS = {"/marcas/carros": MAKES, "/marcas/motos": MAKES[:2], "/veiculos/carros/1": [{"modelo": "Carro Exemplo 1.0", "valor": "70"}, {"modelo": "Carro Exemplo 2.0", "valor": "71"}],
         "/anos/carros/1/70": [{"nome": "32000 Flex", "valor": "32000-5"}, {"nome": "2020 Flex", "valor": "2020-5"}], "/anos/carros/1/71": [{"nome": "32000 Flex", "valor": "32000-5"}],
         "/detalhes/carros/1/70/2020-5": {**TABLE[0], "codigoFipe": "001234-5"}}


class Api(BaseHTTPRequestHandler):
    down = False

    def log_message(self, *a):
        pass

    def do_GET(self):
        ok = self.path.endswith("/001234-5") or self.path in LISTS
        datum = json.dumps((LISTS.get(self.path) or TABLE) if ok else {"message": "x"}).encode()
        self.send_response(500 if Api.down else 200 if ok else 404)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def choose(r, pg):
    """Escolher marca e modelo: o tipo, a busca, o Voltar, um modelo só zero quilômetro, o serviço fora do ar e o código no campo."""
    win = pg.locator('dialog[aria-label="Escolher marca e modelo"]')
    rows = lambda: win.locator("li:not([hidden]) [data-pick]").all_inner_texts()  # noqa: E731
    Api.down = True
    await pg.click('[data-ed="fipe-escolher"]')
    again = win.locator("[data-again]")
    await again.wait_for()
    r.check("A Tabela FIPE não respondeu" in txt(await win.inner_text()) and "Se você tem o código" in txt(await win.inner_text()), "fora do ar: diz o que houve e que o código continua valendo")
    Api.down = False
    await again.click()
    await win.locator("[data-pick]").first.wait_for()
    r.eq(len(await rows()), 7, "as marcas de carro")
    await win.locator('[data-kind="motos"]').click()
    await pg.wait_for_function("() => document.querySelectorAll('dialog [data-pick]').length === 2")
    r.eq(await win.locator('[data-kind="motos"]').get_attribute("aria-pressed"), "true", "as de moto, com o tipo marcado")
    await win.locator('[data-kind="carros"]').click()
    await win.locator("[data-fipe-q]").fill("nenhuma assim")
    r.check(await win.locator("[data-none]").is_visible(), "nada com esse nome")
    await win.locator("[data-fipe-q]").fill("EXEMPLO marca")
    r.eq(await rows(), ["Marca Exemplo"], "a busca, sem maiúscula e em qualquer ordem")
    r.check(await pg.evaluate(OVERFLOW), "a janela sem rolagem para o lado")
    await r.shot(pg, "fipe-escolher")
    await win.locator("li:not([hidden]) [data-pick]").click()
    await win.get_by_text("Carro Exemplo 2.0").click()
    await win.get_by_text("só tem o preço do zero quilômetro").wait_for()
    await win.locator("[data-back]").click()
    await win.get_by_text("Carro Exemplo 1.0").click()
    await win.get_by_text("Escolha o ano-modelo").wait_for()
    r.check("Marca Exemplo · Carro Exemplo 1.0" in txt(await win.inner_text()) and await win.locator("[data-kinds]").is_hidden(), "o que já se escolheu fica escrito")
    await win.get_by_text("2020 Flex").click()
    await win.wait_for(state="detached")
    r.eq(await pg.input_value("#f-fipe"), "001234-5 2020", "o código e o ano no campo, sem salvar")
    r.check("R$ 60.000" in txt(await pg.inner_text("#toasts")), "o aviso diz o veículo e o valor do mês")


async def body(r, p):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r.start(search=False, env={"INV_FIPE": f"http://127.0.0.1:{srv.server_address[1]}"})
    assets = r.api("POST", "/api/rooms", {"kind": "bens"})["room"]
    car = r.api("POST", "/api/items", {"room": assets["id"], "name": "Carro Exemplo", "cat": "veiculos", "value": 50000})["item"]
    home = r.api("POST", "/api/items", {"room": assets["id"], "name": "Casa Exemplo", "cat": "imoveis", "value": 300000})["item"]
    b = await r.browser(p)
    for device, theme_name in (("cel", "dark"), ("estreito", "light")):
        ctx, pg = await r.page(b, device, theme_name, accent="azul")
        if device == "cel":
            await r.open(pg, f"#/i/{home['id']}", "dialog.sheet h1")
            await pg.click('dialog.sheet [data-act="item-edit"]')
            await pg.wait_for_selector('[data-ed="save"]')
            r.check(await pg.locator("#f-fipe-f").is_hidden(), "num imóvel, o campo Tabela FIPE não aparece")
            await pg.click('[data-ed="tipo"][data-v="veiculos"]')
            r.check(await pg.locator("#f-fipe-f").is_visible(), "trocando para Veículo, aparece")
            await pg.click('[data-ed="tipo"][data-v="imoveis"]')
            await pg.go_back()
            await pg.wait_for_timeout(300)
            await r.open(pg, f"#/i/{car['id']}", "dialog.sheet h1")
            r.check(await pg.locator('[data-slot="fipe"]').count() == 0, "sem o código, a ficha não fala da FIPE")
            await pg.click('dialog.sheet [data-act="item-edit"]')
            await pg.wait_for_selector("#f-fipe-f")
            lbl = pg.locator("#f-fipe-f > .lbl")
            r.check("shut" in (await pg.get_attribute("#f-fipe-f", "class")) and await lbl.locator("svg").count() == 1, "vazio, começa fechado; o título com o ícone")
            await lbl.click()
            await choose(r, pg)
            await pg.fill("#f-fipe", "001234-5")
            await pg.click('[data-ed="save"]')
            await pg.wait_for_timeout(300)
            r.check(await pg.is_visible('[data-err="fipe"]'), "sem o ano: o editor avisa e não salva")
            await pg.fill("#f-fipe", "0012345 2020")
            r.check(await pg.evaluate(OVERFLOW), "o editor sem rolagem para o lado")
            await r.shot(pg, "fipe-editor")
            await pg.click('[data-ed="save"]')
            await pg.wait_for_selector("dialog.modal", state="detached", timeout=8000)
            it = next(i for i in r.data()["items"] if i["id"] == car["id"])
            r.eq((it.get("fipe"), it.get("fipeYear"), it["value"]), ("001234-5", 2020, 50000), "o código e o ano gravados; o valor do bem igual")
        else:
            await r.open(pg, f"#/i/{car['id']}", "dialog.sheet h1")
        await pg.wait_for_selector('[data-slot="fipe-valor"]', timeout=8000)
        r.eq(txt(await pg.text_content('[data-slot="fipe-valor"]')), "R$ 60.000", f"{device}: o valor do mês na ficha")
        r.check("novembro de 2026" in txt(await pg.text_content('[data-slot="fipe"]')), f"{device}: de quando é a tabela")
        bt = pg.locator('[data-act="fipe-usar"]')
        r.check(await bt.count() == 1 and await bt.locator("svg").count() == 1, f"{device}: o Usar este valor, com ícone")
        r.eq(round((await bt.bounding_box())["height"]), 50, f"{device}: o botão com 50 px")
        r.check(await pg.evaluate(OVERFLOW), f"{device}: a ficha sem rolagem para o lado")
        await r.shot(pg, f"fipe-ficha-{device}")
        if device == "cel":
            await bt.click()
            await pg.wait_for_function("() => document.body.innerText.includes('Desfazer')")
            r.eq(next(i for i in r.data()["items"] if i["id"] == car["id"])["value"], 60000, "o Usar este valor grava o valor da tabela")
            await pg.wait_for_function("() => !document.querySelector('[data-act=\"fipe-usar\"]')")
            r.check(True, "com o valor igual, o botão some")
            await pg.click("#toasts .toast button")
            await pg.wait_for_timeout(600)
            r.eq(next(i for i in r.data()["items"] if i["id"] == car["id"])["value"], 50000, "o Desfazer volta o valor de antes")
        await ctx.close()
    await b.close()
    srv.shutdown()


main("fipe", body)
