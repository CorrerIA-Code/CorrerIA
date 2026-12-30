"""IN-N01 e IN-N02: os aparelhos do Home Assistant e a pilha de cada item. Em Configurações › Integrações, a chave (vem desligada) e o Escolher
aparelhos: por cômodo, nenhum marcado, com a busca; marcar e Adicionar, Associar a um item que já existe, Desassociar, cada um com o Desfazer. No
Editar, a Pilha; na ficha, a linha; no Agora, as Pilhas fracas, com o carrinho. 390, 320, 1000 e 1280 px, claro e escuro. Casa e aparelhos
inventados."""
import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration"))
from test_economia import KEY, FakeEconomia  # noqa: E402

from e2e_lib import CONTRAST, OVERFLOW, SIZES, FakeHA, main  # noqa: E402

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
LONG = "Sensor de temperatura e umidade da estante de livros do escritório"
AREAS = [{"area_id": "a1", "name": "Sala de estar"}, {"area_id": "a2", "name": "Garagem"}]
DEVS = [("d-porta", "Sensor da porta", "Marca X", "PX1", "a1"), ("d-tv", "TV grande", "Marca Y", "TV55", "a1"), ("d-comprido", LONG, "Marca de nome bem comprido", "Modelo 2026 Pro Max", "a1"),
        ("d-portao", "Portão", "Marca Z", "", "a2"), ("d-luz", "Lâmpada solta", "", "", None)]
GROUPS = """() => [...document.querySelectorAll('dialog[open] section.zone')].filter((z) => !z.hidden).map((z) => [z.querySelector('h3').textContent.trim(), z.querySelector('.zs').textContent.trim(),
  [...z.querySelectorAll('li[data-t]')].filter((l) => !l.hidden).map((l) => l.querySelector('.nm').textContent.trim())])"""
OK = "() => { const b = document.querySelector('dialog[open] [data-ok]'); return [b.textContent.trim(), b.disabled]; }"
# nada fora da linha nem por cima do vizinho; os botões com 40 px; a linha com o alto de um dedo
ROWS = """() => [...document.querySelectorAll('dialog[open] li[data-t]')].map((l) => { const R = (e) => e.getBoundingClientRect(), r = R(l), i = R(l.querySelector('.irow')), b = l.querySelector('.iacts .ai-b'), k = R(b), n = R(l.querySelector('.nm'));
  return { fora: k.right > r.right + 1 || i.left < r.left - 1, porCima: n.right > k.left + 1, alto: Math.round(r.height), nome: Math.round(R(l.querySelector('.ib')).width / r.width * 100), botao: Math.round(k.height), corta: b.scrollWidth > b.clientWidth + 1 }; })"""


async def body(r, p):
    echo = ThreadingHTTPServer(("127.0.0.1", 0), FakeEconomia)
    threading.Thread(target=echo.serve_forever, daemon=True).start()
    FakeEconomia.names, FakeEconomia.refusal = set(), None
    folder = tempfile.mkdtemp(prefix="inv-ap-")
    file = os.path.join(folder, "integracao.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"app": "economia", "nome": "EconomIA", "versao": "1.47.0", "url": f"http://127.0.0.1:{echo.server_address[1]}", "ip_url": None, "chave": KEY, "compras": "/api/integracao/compras"}, f)
    ha = FakeHA()
    ha.areas = AREAS
    ha.devices = [{"id": i, "name": n, "manufacturer": m, "model": mo, "area_id": a} for i, n, m, mo, a in DEVS]
    ha.registry = [{"entity_id": f"sensor.{i[2:]}", "device_id": i, "platform": "zha", "unique_id": i} for i, *_ in DEVS] + [
        {"entity_id": "sensor.porta_battery_type", "device_id": "d-porta", "platform": "battery_notes", "unique_id": "x_battery_type"}]
    ha.states = [*ha.states, {"entity_id": "sensor.porta", "state": "12", "attributes": {"device_class": "battery", "unit_of_measurement": "%"}},
                 {"entity_id": "sensor.porta_battery_type", "state": "CR2032", "attributes": {"battery_type": "CR2032", "battery_quantity": 1}}]
    r.start(search=False, mock_ai=False, ha=ha, env={"INV_ECONOMIA": file})
    r.api("PUT", "api/settings", {"consumiveis": True, "bens": True})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "c390", "light", accent="ouro")
    items = lambda: {i["name"]: i for i in r.data()["items"]}  # noqa: E731

    async def notice(text):
        await pg.locator(".toast", has_text=text).last.wait_for(timeout=8000)

    async def undo(text):
        await pg.locator(".toast", has_text=text).last.get_by_text("Desfazer").click()

    async def open_(page=None):
        q = page or pg
        await r.open(q, "#/mais/integracoes", "#p-aparelhos")
        await q.click('[data-act="aparelhos"]')
        await q.wait_for_selector("dialog[open] [data-ap], dialog[open] [data-ap-solta]")

    # -- vem desligada: só a chave; ligada, o botão. No Editar, a Pilha só aparece com ela
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    r.eq((await pg.is_checked('[data-input="ap-on"]'), await pg.locator('[data-act="aparelhos"]').count()), (False, 0), "vem desligada, sem o botão")
    await pg.evaluate("location.hash = '#/i/sal-001'")
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-name")
    r.eq(await pg.locator("#f-battery-f").count(), 0, "sem a chave, o Editar não tem a Pilha")
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    await pg.click("#p-aparelhos .switch")
    await pg.wait_for_selector('[data-act="aparelhos"]')
    r.eq(r.data()["settings"]["aparelhos"], True, "ligada, grava")
    before = len(items())

    # -- a janela: por cômodo, nada marcado, o Adicionar apagado
    await open_()
    r.eq(await pg.evaluate(GROUPS), [["Garagem", "1 aparelho", ["Portão"]], ["Sala de estar", "3 aparelhos", ["Sensor da porta", LONG, "TV grande"]], ["Sem cômodo no Home Assistant", "1 aparelho", ["Lâmpada solta"]]], "por cômodo")
    r.eq((await pg.locator('[data-ap][aria-pressed="true"]').count(), await pg.evaluate(OK)), (0, ["Adicionar", True]), "nada vem marcado")
    r.eq(len(items()), before, "ligar e abrir não traz nada")
    await pg.fill("[data-apq]", "marca y")
    r.eq(await pg.evaluate(GROUPS), [["Sala de estar", "3 aparelhos", ["TV grande"]]], "a busca acha pela marca")
    await pg.fill("[data-apq]", "nada disso")
    r.check(await pg.is_visible("[data-ap-nada]"), "a busca sem nada avisa")
    await pg.fill("[data-apq]", "")

    # -- escolher: o cômodo só é perguntado quando o inventário não tem um com aquele nome
    await pg.click('[data-ap="d-porta"]')
    r.eq((await pg.locator("[data-ap-comodo]").count(), await pg.evaluate(OK)), (0, ["Adicionar 1 item", False]), "a Sala de estar já existe: nada a perguntar")
    await pg.click('[data-ap="d-portao"]')
    r.eq(await pg.evaluate("() => { const b = document.querySelector('[data-ap-comodo] .pk.on'); return b.textContent.trim(); }"), "Criar Garagem", "um cômodo que não existe: criar é o sugerido")
    await pg.click('[data-ap="d-luz"]')
    r.eq(await pg.locator('[data-ap-sala][data-area=""].on').count(), 0, "sem cômodo lá: nenhum escolhido")
    await pg.click("dialog[open] [data-ok]")
    await notice("Escolha o cômodo de Lâmpada solta.")
    await pg.click('[data-ap-sala="quarto"][data-area=""]')
    await r.shot(pg, "escolher")
    await pg.click("dialog[open] [data-ok]")
    await notice("3 itens adicionados")
    it = items()
    r.eq((it["Sensor da porta"]["room"], it["Sensor da porta"]["ha"], it["Sensor da porta"]["pilha"], it["Sensor da porta"]["brand"], it["Sensor da porta"]["model"]), ("sala", ["d-porta"], {"tipo": "CR2032", "n": 1}, "Marca X", "PX1"),
         "com o cômodo, a marca, o modelo e a pilha")
    living_rooms = {x["id"]: x["name"] for x in r.data()["rooms"]}
    r.eq((living_rooms[it["Portão"]["room"]], it["Lâmpada solta"]["room"]), ("Garagem", "quarto"), "o cômodo criado e o escolhido")
    await undo("3 itens adicionados")
    for _ in range(80):  # o wait_for_function não espera a resposta de um fetch: a promessa já vale como sim
        if not any(q["name"] == "Garagem" for q in r.data()["rooms"]):
            break
        await pg.wait_for_timeout(100)
    r.eq(len(items()), before, "o Desfazer tira os itens e o cômodo")

    # -- associar a um item que já existe
    name = r.data()["items"][0]["name"]
    iid = r.data()["items"][0]["id"]
    r.api("PUT", f"api/items/{iid}", {"brand": "", "model": ""})
    await open_()
    await pg.click('[data-ap-liga="d-porta"]')
    await pg.wait_for_selector("[data-vid]")
    r.eq(await pg.text_content("dialog[open]:last-of-type h2"), "Associar Sensor da porta", "a lista de itens diz o que se associa")
    await pg.fill("dialog[open] [data-vq]", name)
    await r.shot(pg, "associar")
    await pg.click(f'[data-vid="{iid}"]')
    await notice(f"Sensor da porta associado a {name}")
    i = items()[name]
    r.eq((i["ha"], i["pilha"], i["brand"], i["model"]), (["d-porta"], {"tipo": "CR2032", "n": 1}, "Marca X", "PX1"), "o item ganha o que não tinha")
    r.eq((await pg.evaluate(GROUPS))[-1], ["Já no inventário", "1 aparelho", ["Sensor da porta"]], "passa para o fim, com o item")
    await r.shot(pg, "associado")
    await undo("associado a")
    await pg.wait_for_selector('[data-ap="d-porta"]')
    i = items()[name]
    r.eq((i.get("ha"), i.get("pilha"), i.get("brand") or ""), (None, None, ""), "o Desfazer volta tudo")
    r.api("PUT", f"api/items/{iid}", {"brand": "Marca minha", "pilha": "2 AA"})
    await open_()
    await pg.click('[data-ap-liga="d-porta"]')
    await pg.click(f'[data-vid="{iid}"]')
    await notice("associado a")
    i = items()[name]
    r.eq((i["brand"], i["pilha"], i["ha"]), ("Marca minha", {"tipo": "AA", "n": 2}, ["d-porta"]), "o que o item já tinha fica")
    await pg.click('[data-ap-solta="d-porta"]')
    await notice(f"Sensor da porta desassociado de {name}")
    r.eq(items()[name].get("ha"), None, "o Desassociar solta")
    await undo("desassociado de")
    await pg.wait_for_selector('[data-ap-solta="d-porta"]')
    r.eq(items()[name]["ha"], ["d-porta"], "com o Desfazer")
    # marcado e sem adicionar, o fechar pergunta
    await pg.click('[data-ap="d-tv"]')
    await pg.click("dialog[open] [data-x]")
    await pg.wait_for_selector("dialog.leave")
    await pg.locator("dialog.leave").get_by_text("Descartar").click()
    await pg.wait_for_selector("dialog[open]", state="detached")

    # -- no Agora: a pilha fraca, com o carrinho; na lista, a linha sai
    await r.open(pg, "#/", '[data-act="linha-compra"][data-id="pilha:aa"]')
    r.eq(" ".join((await pg.inner_text('li:has(> .iacts > [data-id="pilha:aa"]) .iv')).split()), "2 AA bateria 12%", "a pilha e quanto resta")
    await r.shot(pg, "agora")
    await pg.click('[data-id="pilha:aa"]')
    await pg.wait_for_selector('[data-id="pilha:aa"]', state="detached")
    r.eq(FakeEconomia.names, {"Pilha AA"}, "o carrinho põe a pilha na lista de compras")
    FakeEconomia.names = set()

    # -- na ficha e no Editar
    await r.open(pg, f"#/i/{iid}", '[data-slot="pilha"]')
    r.eq(await pg.text_content('[data-slot="pilha"]'), "2 AA", "a linha na ficha")
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-battery-f")
    r.eq(await pg.evaluate("() => { const f = document.querySelector('#f-battery-f'); return [f.classList.contains('shut'), f.querySelector('.lbl').getAttribute('data-val'), f.querySelector('input:checked').value]; }"), [False, "2 AA", "AA"], "a Pilha do item")
    await pg.click('#f-battery-f label:has(input[value="outro"])')
    r.eq(await pg.input_value("#f-battery-t"), "", "o Outro abre o campo do tipo")
    await pg.fill("#f-battery-t", "CR123A")
    await pg.fill("#f-battery-n", "3x")
    r.eq((await pg.input_value("#f-battery-n"), await pg.get_attribute("#f-battery-f > .lbl", "data-val")), ("3", "3 CR123A"), "só números no Quantas")
    await r.shot(pg, "editar")
    await pg.click('dialog[open] [data-ed="save"]')
    await pg.wait_for_selector("#f-name", state="detached")
    r.eq(items()[name]["pilha"], {"tipo": "CR123A", "n": 3}, "grava o tipo escrito")
    await r.open(pg, f"#/i/{iid}", '[data-slot="pilha"]')
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-battery-f")
    r.eq((await pg.evaluate("document.querySelector('#f-battery-f input:checked').value"), await pg.input_value("#f-battery-t")), ("outro", "CR123A"), "um tipo fora dos botões abre no Outro")
    await pg.click('#f-battery-f label:has(input[value="Recarregável"])')
    r.eq(await pg.is_visible("[data-pil-mais]"), False, "a recarregável não pergunta quantas")
    await pg.click('#f-battery-f label:has(input[value=""])')
    await pg.click('dialog[open] [data-ed="save"]')
    await pg.wait_for_selector("#f-name", state="detached")
    r.eq(items()[name].get("pilha"), None, "Sem pilha tira")
    # um consumível e um bem não têm o campo
    await ctx.close()

    # -- o Home Assistant fora do ar: avisa e deixa tentar de novo
    ctx, pg = await r.page(b, "c390", "dark")
    await pg.route("**/api/aparelhos", lambda rt: rt.fulfill(status=502, content_type="application/json", body='{"error": "O Home Assistant não respondeu. Tente de novo em instantes."}'))
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    await pg.click('[data-act="aparelhos"]')
    await pg.wait_for_selector("dialog[open] [data-ap-denovo]")
    r.check("O Home Assistant não respondeu" in await pg.inner_text("dialog[open]"), "o erro na janela")
    await pg.unroute("**/api/aparelhos")
    await pg.click("[data-ap-denovo]")
    await pg.wait_for_selector("dialog[open] [data-ap]")
    await ctx.close()

    # -- o desenho
    for size, theme_name in (("c390", "dark"), ("estreito", "light"), ("t1000", "dark"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name, accent="ouro")
        await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
        r.check(await pg.evaluate(OVERFLOW), f"{size} {theme_name}: Integrações sem rolagem para o lado")
        await pg.locator("#p-aparelhos").scroll_into_view_if_needed()
        await r.shot(pg, f"config-{size}-{theme_name}")
        await pg.click('[data-act="aparelhos"]')
        await pg.wait_for_selector("dialog[open] [data-ap]")
        await pg.click('[data-ap="d-portao"]')
        ls = await pg.evaluate(ROWS)
        r.check(len(ls) == 5 and all(not x["fora"] and not x["porCima"] and not x["corta"] and x["alto"] >= 48 and x["nome"] >= 45 and x["botao"] == 40 for x in ls), f"{size} {theme_name}: as linhas da janela ({ls})")
        r.check(await pg.evaluate("() => { const m = document.querySelector('dialog[open] .dlg-b'); return m.scrollWidth <= m.clientWidth + 1; }"), f"{size} {theme_name}: a janela sem rolagem para o lado")
        c = await pg.evaluate(CONTRAST, ["dialog[open] .irow .nm", "dialog[open] .irow .z"])
        r.check(all(x and x >= 4.5 for x in c), f"{size} {theme_name}: contraste ({c})")
        await r.shot(pg, f"janela-{size}-{theme_name}")
        await ctx.close()
    await b.close()
    echo.shutdown()
    echo.server_close()


main("aparelhos", body)
