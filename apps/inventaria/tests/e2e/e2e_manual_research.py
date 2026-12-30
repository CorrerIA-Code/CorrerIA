"""Mais › Pesquisas da IA › Recalls e Manuais, como os Preços de mercado. A lista dos itens com marca e modelo (um por marca e modelo), Os que
faltam, a janela de um item (Guardar o link do manual, Apagar, Ver item), Apagar manuais e recalls (o link guardado na ficha fica; O Apagar
pesquisas de cada aba, só o dela), o Procurar do alto e as abas só com a busca com fonte ligada. O Todos (manda os ids de todos e busca de novo,
também os já buscados) ao lado do Os que faltam, do mesmo tamanho; o Escolher quais saiu. A central do CorrerIA é de mentira (sem rede); os itens
são inventados."""
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from e2e_lib import OVERFLOW, SIZES, main

SIZES["c390"] = (390, 844, True)  # um celular comum

MANUAL = "https://marcax.example/manuais/ab123.pdf"
NOTICE = "https://recall.example/avisos/ab123"
REFRIGERATOR = {"resumo": "A Marca X publica o manual do AB123 em PDF.", "manual": {"url": MANUAL, "titulo": "Manual da geladeira AB123"},
             "recall": {"ha": True, "resumo": "Risco no compressor: a Marca X troca de graça.", "url": NOTICE}}
TV = {"resumo": "Nada achado da TV CD456.", "manual": None, "recall": {"ha": False}}
REQUESTS = []


class Api(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8")
        REQUESTS.append(body)
        d = TV if "Marca Y" in body else REFRIGERATOR
        datum = json.dumps({"texto": json.dumps(d), "dados": d, "fontes": [{"titulo": "marcax.example", "url": MANUAL}], "modelo": "gemini-2.5-flash"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


ROWS = """(s) => [...document.querySelectorAll(`#view [data-slot="${s}"] .nlist > li:not([hidden])`)].map((li) => [
  li.querySelector('b').textContent.trim(), li.querySelector('.nm').textContent.replace(/\\s+/g, ' ').trim().replace(/ · (hoje|ontem|\\d)[^·]*$/, ' · data'),
  li.querySelector('.pill') ? li.querySelector('.pill').textContent.trim() : ''])"""


async def body(r, p):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    central = os.path.join(tempfile.gettempdir(), f"inv-e2e-central-pm-{os.getpid()}.json")
    with open(central, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": f"http://127.0.0.1:{srv.server_address[1]}", "ip_url": None,
                   "buscar": {"modelo": "gemini-2.5-flash", "rota": "/api/central/buscar"}}, f)
    r.start(search=False, env={"INV_CENTRAL": central})
    r.api("PUT", "/api/settings", {"correria": True})
    # a casa de teste não tem marca nem modelo: a lista fica só com os daqui
    gel = r.api("POST", "/api/items", {"room": "cozinha", "name": "Geladeira Marca X", "cat": "utilidades", "brand": "Marca X", "model": "AB123"})["item"]
    r.api("POST", "/api/items", {"room": "sala", "name": "Geladeira de reserva da sala", "cat": "utilidades", "brand": "marca x", "model": "AB-123"})
    tv = r.api("POST", "/api/items", {"room": "sala", "name": "TV Marca Y", "cat": "eletronicos", "brand": "Marca Y", "model": "CD456"})["item"]
    r.api("POST", "/api/items", {"room": "sala", "name": "Ventilador sem marca", "cat": "utilidades"})
    b = await r.browser(p)

    # -- as abas e a lista, antes de buscar: 390 px escuro e 320 px claro
    for device, theme_name in (("c390", "dark"), ("estreito", "light")):
        ctx, pg = await r.page(b, device, theme_name, accent="azul")
        await r.open(pg, "#/pesquisas/recalls", ".more-tabs")
        await pg.wait_for_selector('[data-slot="recall-list"] .nlist', timeout=8000)
        tabs = await pg.evaluate("[...document.querySelectorAll('#view .more-tabs [role=tab]')].map((t) => t.textContent.trim())")
        r.check(tabs.index("Preços de mercado") + 1 == tabs.index("Recalls") == tabs.index("Manuais") - 1, f"{device}: Recalls e Manuais depois dos Preços de mercado ({tabs})")
        r.eq(await pg.evaluate(ROWS, "recall-list"), [["Geladeira Marca X", "2 cômodos · Ainda não buscado", ""], ["TV Marca Y", "Sala de estar · Ainda não buscado", ""]],
             f"{device}: um por marca e modelo, sem o item sem marca")
        r.eq([txt(await pg.text_content(f"#view #{i} h2")) for i in ("p-recall-list", "p-recall", "p-recall-clear")],
             ["Recalls dos itens", "Buscar recalls", "Apagar pesquisas"], f"{device}: os cartões, como nos Preços de mercado")
        r.eq([txt(await pg.text_content(s)) for s in ('#view [data-act="man-todos"]', '#view [data-act="man-faltam"]', '#view [data-act="recall-clear"]')],
             ["Todos", "Os que faltam", "Apagar recalls"], f"{device}: os botões")
        # O Todos e o Os que faltam, nessa ordem, do mesmo tamanho e na mesma linha
        batch = await pg.evaluate("""[...document.querySelectorAll('#view #p-recall .oa .btn')].map((b) => { const q = b.getBoundingClientRect();
          return [b.textContent.trim(), Math.round(q.width), Math.round(q.height), Math.round(q.top)]; })""")
        r.check([x[0] for x in batch] == ["Todos", "Os que faltam"] and batch[0][1:] == batch[1][1:], f"{device}: o Todos e o Os que faltam lado a lado, do mesmo tamanho ({batch})")
        r.eq(await pg.locator('#view [data-act="man-escolher"]').count(), 0, f"{device}: sem o Escolher quais")
        r.eq((txt(await pg.text_content("#view #p-recall-clear .ot > span")), await pg.locator('#view [data-act="man-clear"]').count()),
             ("De todos os itens.", 0), f"{device}: o Apagar pesquisas da aba Recalls, só dos recalls")
        r.check(await pg.evaluate(OVERFLOW), f"{device}: sem rolagem para o lado")
        await r.shot(pg, f"pesq-recalls-{device}")
        await ctx.close()

    ctx, pg = await r.page(b, "c390", "dark", accent="azul")
    await r.open(pg, "#/pesquisas/recalls", ".more-tabs")
    await pg.wait_for_selector('[data-slot="recall-list"] .nlist', timeout=8000)
    # -- Os que faltam: uma busca por marca e modelo
    await pg.click('#view [data-act="man-faltam"]')
    await pg.locator(".toast", has_text="2 itens buscados.").wait_for(timeout=10000)
    await pg.wait_for_function("() => !document.querySelector('[data-slot=recall-list]').textContent.includes('Ainda não buscado')", timeout=8000)
    r.eq(len(REQUESTS), 2, "duas buscas: a geladeira igual vai junto")
    r.eq(await pg.evaluate(ROWS, "recall-list"), [["Geladeira Marca X", "2 cômodos · Recall · data", "Recall"], ["TV Marca Y", "Sala de estar · Sem recall · data", ""]],
         "o recall primeiro, com o selo")
    await r.shot(pg, "pesq-recalls-buscados")
    r.eq(r.app.request("POST", "api/manual/lote", {})[0], 400, "nada falta: o lote nem começa")
    # -- Manuais: a mesma busca, o outro lado da resposta
    await pg.click("#pt-manuais")
    await pg.wait_for_selector('[data-slot="manual-list"] .nlist', timeout=8000)
    r.eq(await pg.evaluate(ROWS, "manual-list"), [["Geladeira Marca X", "2 cômodos · Manual achado · data", ""], ["TV Marca Y", "Sala de estar · Sem manual · data", ""]],
         "o manual achado primeiro")
    r.eq(txt(await pg.text_content("#view #p-manual h2")), "Buscar manuais", "o cartão de buscar dos Manuais")
    # a janela de um item: a resposta da ficha, Guardar o link do manual
    await pg.click(f'#view [data-act="man-open"][data-id="{gel["id"]}"]')
    dlg = pg.locator("dialog.modal")
    await dlg.locator(".manual-link").wait_for(timeout=8000)
    r.eq((txt(await dlg.locator("h2").text_content()), txt(await dlg.locator(".news-of").text_content())), ("Manual e recall", "Geladeira Marca X"), "a janela")
    r.check("Risco no compressor" in txt(await dlg.locator(".manual-rec").text_content()), "o recall na janela")
    r.eq(len(REQUESTS), 2, "a janela mostra a resposta guardada, sem buscar")
    r.check(await pg.evaluate(OVERFLOW), "a janela sem rolagem para o lado")
    await r.shot(pg, "pesq-manuais-janela")
    await dlg.locator('[data-act="item-manual-guardar"]').click()
    await pg.locator(".toast", has_text="Link do manual guardado na ficha.").wait_for(timeout=5000)
    await dlg.locator(".manual-link .pill", has_text="Guardado na ficha").wait_for(timeout=5000)
    r.eq((r.app.data()["items"][[i["id"] for i in r.app.data()["items"]].index(gel["id"])].get("manual") or {}).get("url"), MANUAL, "o link na ficha")
    await dlg.locator("[data-x]").click()
    await pg.wait_for_selector("dialog.modal", state="detached", timeout=5000)
    await pg.wait_for_function("() => document.querySelector('[data-slot=manual-list]').textContent.includes('Guardado na ficha')", timeout=5000)
    # Apagar (a TV): a janela pergunta e a linha volta a faltar
    await pg.click(f'#view [data-act="man-open"][data-id="{tv["id"]}"]')
    await dlg.locator("[data-delete]").wait_for(timeout=8000)
    await dlg.locator("[data-delete]").click()
    await pg.locator("dialog.narrow h2", has_text="Apagar o manual e o recall?").wait_for(timeout=5000)
    await pg.click('dialog.narrow [data-r="1"]')
    await pg.locator(".toast", has_text="Manual e recall apagados.").wait_for(timeout=5000)
    await dlg.locator("[data-x]").click()
    await pg.wait_for_function("() => document.querySelector('[data-slot=manual-list]').textContent.includes('Ainda não buscado')", timeout=5000)
    # -- Os que faltam: só a TV, que o Apagar deixou sem resposta
    bodies = []
    pg.on("request", lambda q: bodies.append(q.post_data) if q.method == "POST" and q.url.endswith("/api/manual/lote") else None)
    await pg.click('#view [data-act="man-faltam"]')
    await pg.locator(".toast", has_text="1 item buscado.").wait_for(timeout=10000)
    r.eq((len(REQUESTS), bodies), (3, ["{}"]), "Os que faltam: só a TV, o servidor escolhe")
    # -- 1.191.0: o Todos busca de novo todos (um por marca e modelo), também os já buscados
    await pg.wait_for_selector('#view [data-act="man-cancel"]', state="detached", timeout=5000)
    bodies.clear()
    await pg.click('#view [data-act="man-todos"]')
    await pg.locator(".toast", has_text="2 itens buscados.").wait_for(timeout=10000)
    r.eq(sorted(json.loads(bodies[0])["itens"]) if len(bodies) == 1 else bodies, sorted([gel["id"], tv["id"]]), "Todos: manda um de cada marca e modelo")
    r.eq(len(REQUESTS), 5, "e busca os dois de novo")
    # -- o Procurar do alto: as listas de todas as abas
    await pg.fill('#view input[data-busca="pesq"]', "TV Marca")
    await pg.wait_for_selector('#view #pp.research-everything [data-slot="recall-list"] .nlist', timeout=8000)
    await pg.wait_for_timeout(300)
    r.eq([x[0] for x in await pg.evaluate(ROWS, "recall-list")] + [x[0] for x in await pg.evaluate(ROWS, "manual-list")], ["TV Marca Y", "TV Marca Y"],
         "Procurar: só o que casa, nas duas listas")
    await pg.fill('#view input[data-busca="pesq"]', "")
    await pg.wait_for_selector("#pt-manuais", timeout=5000)
    # --: o Apagar manuais, só dos manuais (os recalls ficam); o link guardado na ficha fica
    await pg.wait_for_selector('[data-slot="manual-list"] .nlist', timeout=8000)
    r.eq((txt(await pg.text_content('#view [data-act="man-clear"]')), txt(await pg.text_content("#view #p-manual-clear .ot > span")),
          await pg.locator('#view [data-act="recall-clear"]').count()), ("Apagar manuais", "De todos os itens.", 0), "o Apagar pesquisas da aba Manuais")
    before = {k: (v or {}).get("recall") for k, v in r.api("GET", "api/manual/todos")["itens"].items()}
    await pg.click('#view [data-act="man-clear"]')
    await pg.locator("dialog.narrow h2", has_text="Apagar os manuais?").wait_for(timeout=5000)
    await pg.click('dialog.narrow [data-r="1"]')
    await pg.locator(".toast", has_text="Manuais apagados.").wait_for(timeout=5000)
    after = r.api("GET", "api/manual/todos")["itens"]
    r.eq({k: (v or {}).get("recall") for k, v in after.items()}, before, "os recalls ficam")
    r.check(all(not (v or {}).get("manual") for v in after.values()), "os manuais saem")
    await pg.wait_for_function("() => !document.querySelector('[data-slot=manual-list]').textContent.includes('Manual achado')", timeout=5000)
    r.eq(await pg.evaluate(ROWS, "manual-list"), [["Geladeira Marca X", "2 cômodos · Ainda não buscado", "Guardado na ficha"], ["TV Marca Y", "Sala de estar · Ainda não buscado", ""]],
         "Apagar manuais: tudo volta a faltar; o link guardado na ficha fica")
    await r.shot(pg, "pesq-manuais-limpo")
    # o Apagar recalls, só dos recalls
    await r.open(pg, "#/pesquisas/recalls", ".more-tabs")
    await pg.wait_for_selector('[data-slot="recall-list"] .nlist', timeout=8000)
    await pg.click('#view [data-act="recall-clear"]')
    await pg.locator("dialog.narrow h2", has_text="Apagar os recalls?").wait_for(timeout=5000)
    await pg.click('dialog.narrow [data-r="1"]')
    await pg.locator(".toast", has_text="Recalls apagados.").wait_for(timeout=5000)
    await pg.wait_for_function("() => !/Recall ·|Sem recall/.test(document.querySelector('[data-slot=recall-list]').textContent)", timeout=5000)
    r.eq(await pg.evaluate(ROWS, "recall-list"), [["Geladeira Marca X", "2 cômodos · Ainda não buscado", ""], ["TV Marca Y", "Sala de estar · Ainda não buscado", ""]],
         "Apagar recalls: os recalls voltam a faltar")
    # -- a busca com fonte desligada: sem as duas abas
    r.api("PUT", "/api/settings", {"busca": "desligado"})
    await r.open(pg, "#/pesquisas/recalls", ".more-tabs")
    tabs = await pg.evaluate("[...document.querySelectorAll('#view .more-tabs [role=tab]')].map((t) => t.textContent.trim())")
    r.check("Recalls" not in tabs and "Manuais" not in tabs, f"sem a busca com fonte, sem as abas ({tabs})")
    await ctx.close()
    await b.close()
    srv.shutdown()
    os.unlink(central)


main("pesq_manuais", body)
