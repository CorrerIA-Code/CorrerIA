"""IN-Q03 («Vendeu? O resto vai junto»): a chave em Integrações › CorrerIA (com o CorrerIA de antes, o motivo); na janela Vendido, o que era do item
nos outros módulos, sem nada marcado, e o que fazer antes de entregar; parar, o Desfazer que traz de volta, o que não deu e o Parar o resto de um
vendido. O CorrerIA é de mentira e a casa é inventada."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from e2e_lib import CONTRAST, OVERFLOW, SIZES, TMP, FakeHA, main

SIZES.setdefault("cel390", (390, 844, True))
CUTOFFS = "es => es.filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim())"
ITEMS = [
    {"id": "cronologia|evento|a", "app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo e o filtro do carro", "diz": "Manutenção · a cada 6 meses · próxima em 10/01/2027"},
    {"id": "cronologia|carro|Solaris", "app": "CronologIA", "tipo": "carro", "nome": "Solaris 1.0", "diz": "Carro na lista dos quilômetros"},
    {"id": "gerencia|fixo|s", "app": "GerencIA", "tipo": "fixo", "nome": "Seguro do Solaris", "diz": "R$ 210,50 por mês · fica até 11/2026"},
    {"id": "resolvia|tarefa|t", "app": "ResolvIA", "tipo": "tarefa", "nome": "Trocar o limpador", "diz": "Tarefa em Casa · até 20/11/2026"}]


class Correria(BaseHTTPRequestHandler):
    requests, view, failures, waits = [], {"itens": ITEMS, "mudos": []}, [], 0

    def log_message(self, *a):
        pass

    def do_POST(self):
        c, k = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"), type(self)
        route = self.path.rsplit("/", 1)[-1]
        k.requests.append((route, c))
        time.sleep(k.waits)
        if route == "ver":
            d = k.view
        elif route == "encerrar":
            bad = {f["nome"] for f in k.failures}
            d = {"feitos": [{"app": i["app"], "tipo": i["tipo"], "nome": i["nome"], "volta": "v" + i["id"]} for i in ITEMS if i["id"] in c["ids"] and i["nome"] not in bad], "falhas": k.failures}
        else:
            d = {"voltaram": len(c["feitos"]), "falhas": []}
        st, datum = (500, b"{}") if d is None else (200, json.dumps(d).encode())
        self.send_response(st)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


async def body(r, p):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Correria)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    file = os.path.join(TMP, "chrome-venda.json")

    def publishes(**more):
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": f"http://127.0.0.1:{srv.server_address[1]}", **more}, f)
    publishes()
    r.start(search=False, mock_ai=False, ha=FakeHA(), env={"INV_CHROME_CORRERIA": file})
    r.api("PUT", "/api/settings", {"bens": True})
    d = r.data()
    assets = r.api("POST", "/api/rooms", {"kind": "bens"})["room"]["id"]
    living_room = d["rooms"][0]["id"]
    car = r.api("POST", "/api/items", {"name": "Solaris 1.0", "room": assets, "cat": "veiculos", "value": 60000, "qty": "1"})["item"]
    cel = r.api("POST", "/api/items", {"name": "Celular Lume X", "room": living_room, "cat": "eletronicos", "value": 900, "qty": "1"})["item"]
    b = await r.browser(p)

    # -- a chave: com o CorrerIA desligado, não aparece; com um de antes, o motivo; com o de agora, desligada
    ctx, pg = await r.page(b, "cel390", "dark")
    row = pg.locator("#p-correria li", has=pg.locator("#venda-h"))
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.eq(await row.count(), 0, "sem o CorrerIA, a opção não aparece")
    r.api("PUT", "/api/settings", {"correria": True})
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.eq((await row.locator(".motivo").inner_text(), await row.locator("input").count()), ("Atualize o CorrerIA para a versão 1.185.0.", 0), "um CorrerIA de antes: o motivo")
    publishes(venda=1)

    async def was_sold(pg, it):
        await r.open(pg, f"#/i/{it['id']}", ".ihead")
        await pg.locator("dialog.sheet [data-act=venda-vendido]").click()
        await pg.locator("dialog [data-vd]").wait_for(timeout=8000)
        return pg.locator("dialog", has=pg.locator("[data-vd]"))

    await pg.reload()
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.check(not await row.locator("input").is_checked(), "a chave vem desligada")
    await row.scroll_into_view_if_needed()
    await row.locator(".switch").click()
    await pg.locator("#toasts .toast", has_text="Opção ligada").wait_for(timeout=8000)
    r.check(await pg.evaluate(OVERFLOW), "as Integrações cabem")
    await r.shot(pg, "chave-cel390-dark")

    # -- a janela Vendido do carro: a espera, a lista sem nada marcado, o antes de entregar
    Correria.waits = 0.6
    dlg = await was_sold(pg, car)
    r.check(await dlg.get_by_text("Procurando nos outros módulos").is_visible(), "a espera")
    await dlg.locator("[data-ficou]").first.wait_for(timeout=8000)
    Correria.waits = 0
    r.eq(await dlg.locator("[data-ficou] .nm").all_inner_texts(), [i["nome"] for i in ITEMS], "o que era do carro, de cada app")
    r.eq(await dlg.locator('[data-ficou][aria-pressed="true"]').count(), 0, "nada vem marcado")
    r.eq(await dlg.locator('[data-f="antes"] .help').inner_text(), "Comunique a venda no Detran. Sem isso, as multas podem vir para você.", "o que fazer antes de entregar")
    r.check(await pg.evaluate(OVERFLOW), "a janela cabe")
    r.eq(await dlg.locator(".nm, .z, .btn, .help").evaluate_all(CUTOFFS), [], "nada cortado")
    await r.shot(pg, "vendido-cel390-dark")
    # fechar sem mexer em nada não pergunta por mudanças; com um marcado, pergunta
    await dlg.locator("[data-x]").click()
    await dlg.wait_for(state="detached", timeout=5000)
    dlg = await was_sold(pg, car)
    await dlg.locator("[data-ficou]").first.click()
    await dlg.locator("[data-x]").click()
    r.check(await pg.get_by_text("Salvar as mudanças?").is_visible(), "com um marcado, pergunta antes de fechar")
    await pg.keyboard.press("Escape")
    await dlg.locator("[data-ficou]").nth(2).click()
    r.eq(await dlg.locator("[data-ficou]").evaluate_all("es => es.map(e => e.getAttribute('aria-pressed'))"), ["true", "false", "true", "false"], "o toque marca e fica")
    r.eq(await dlg.locator('[data-f="ficou"] > .lbl').get_attribute("data-val"), "2 marcados", "o título do campo fechado diz quantos")
    await dlg.locator("[data-ficou]").nth(2).scroll_into_view_if_needed()
    await r.shot(pg, "marcados-cel390-dark")
    await dlg.locator("[name=valor]").fill("55000")
    await dlg.locator("[data-ok]").click()
    t = pg.locator("#toasts .toast, .toast", has_text="2 coisas pararam nos outros módulos.").first
    await t.wait_for(timeout=8000)
    r.eq(Correria.requests[-1][1]["ids"], [ITEMS[0]["id"], ITEMS[2]["id"]], "só o escolhido")
    r.eq(len(r.data()["sold"][0]["soldParou"]), 2, "guardado para voltar")
    await t.get_by_role("button", name="Desfazer").click()
    await pg.locator(".toast", has_text="O que tinha parado nos outros módulos também voltou.").first.wait_for(timeout=8000)
    r.eq((Correria.requests[-1][0], len(Correria.requests[-1][1]["feitos"]), len(r.data()["sold"])), ("voltar", 2, 0), "o Desfazer traz de volta lá e aqui")

    # -- o celular vendido: nada nos outros módulos; um que não deu; o app mudo e o CorrerIA fora do ar
    Correria.view = {"itens": [], "mudos": []}
    dlg = await was_sold(pg, cel)
    await dlg.get_by_text("Nada deste item nos outros módulos.").wait_for(timeout=8000)
    r.eq(await dlg.locator('[data-f="antes"] .help').inner_text(), "Saia das contas do aparelho e apague os dados.", "de um aparelho")
    await dlg.locator("[data-x]").click()
    Correria.view = {"itens": ITEMS[:1], "mudos": ["GerencIA", "ResolvIA"]}
    dlg = await was_sold(pg, cel)
    await dlg.get_by_text("GerencIA e ResolvIA não responderam.").wait_for(timeout=8000)
    Correria.view = None
    await dlg.locator("[data-ficou-denovo]").click()
    await dlg.locator("[data-ficou]").first.wait_for(state="detached", timeout=8000)
    await dlg.locator("[data-ficou-denovo]").wait_for(timeout=8000)
    await r.shot(pg, "mudo-cel390-dark")
    Correria.view, Correria.failures = {"itens": ITEMS, "mudos": []}, [{"app": "GerencIA", "nome": "Seguro do Solaris", "erro": "o GerencIA não respondeu"}]
    await dlg.locator("[data-ficou-denovo]").click()
    for n in (0, 2):
        await dlg.locator("[data-ficou]").nth(n).click()
    await dlg.locator("[name=valor]").fill("800")
    await dlg.locator("[data-ok]").click()
    await pg.locator(".toast", has_text="Vendido. Não parou: Seguro do Solaris (o GerencIA não respondeu)").first.wait_for(timeout=8000)
    await ctx.close()

    # -- o Parar o resto, em Vendidos: no computador e no celular estreito, claro
    Correria.failures = []
    for size in ("pc", "estreito"):
        ctx, pg = await r.page(b, size, "light", accent="laranja")
        await r.open(pg, "#/vendas", ".vendidos")
        await pg.locator(".vendidos > summary").click()
        r.eq(await pg.locator(".vend-b .btn").evaluate_all(CUTOFFS), [], f"{size}: os botões do vendido inteiros")
        await pg.locator("[data-act=vendido-parar]").click()
        dlg = pg.locator("dialog", has=pg.locator('[data-slot="ficou"]'))
        await dlg.locator("[data-ficou]").first.wait_for(timeout=8000)
        ok = dlg.locator("[data-ok]")
        r.check(await ok.is_disabled(), f"{size}: sem escolher, não para")
        await dlg.locator("[data-ficou]").nth(3).click()
        r.eq((await ok.inner_text()).strip(), "Parar 1", f"{size}: quantos")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: cabe")
        r.eq(await dlg.locator(".nm, .z, .btn, .help").evaluate_all(CUTOFFS), [], f"{size}: nada cortado")
        ct = await pg.evaluate(CONTRAST, [".ficou-l .nm", ".ficou-l .z", "dialog .help"])
        r.check(all(x and x >= 4.5 for x in ct), f"{size}: se lê ({ct})")
        await r.shot(pg, f"resto-{size}-light")
        await ok.click()
        t = pg.locator(".toast", has_text="1 coisa parou nos outros módulos").first
        await t.wait_for(timeout=8000)
        n = len(r.data()["sold"][0]["soldParou"])
        await t.get_by_role("button", name="Desfazer").click()
        await pg.locator(".toast", has_text="De volta nos outros módulos").first.wait_for(timeout=8000)
        r.eq((len(r.data()["sold"][0]["soldParou"]), len(Correria.requests[-1][1]["feitos"])), (n - 1, 1), f"{size}: o Desfazer volta só o último")
        await ctx.close()
    await b.close()
    srv.shutdown()


if __name__ == "__main__":
    main("e2e_sold_apps", body)
