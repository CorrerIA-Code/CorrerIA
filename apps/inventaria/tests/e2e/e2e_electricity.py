"""IN-S02: quanto cada item gasta de luz. Em Configurações › Integrações › Aparelhos do Home Assistant, a chave Gasto de luz (vem desligada) e o que
ela achou; no Editar, o Medidor de luz; na ficha, a linha Luz; nos Gráficos, o cartão Gasto de luz, do que mais gasta para o que menos. 390, 320,
1000 e 1280 px, claro e escuro. Casa, medidores e preço inventados."""
import json
import os
import tempfile

from e2e_lib import CONTRAST, OVERFLOW, SIZES, FakeHA, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
MEASURE_JS = [("sensor.tomada_a", "Consumo total", "d-a", 1.9), ("sensor.tomada_b", "Consumo total", "d-b", 0.25), ("sensor.tomada_c", "Energia da tomada do escritório", "d-c", 0.02)]


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def body(r, p):
    folder = tempfile.mkdtemp(prefix="inv-luz-")
    file = os.path.join(folder, "integracao.json")

    def price(v):
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", **({"kwh_preco": v} if v else {})}, f)
    price(None)
    ha = FakeHA()
    ha.areas = [{"area_id": "a1", "name": "Cozinha"}]
    ha.devices = [{"id": "d-a", "name": "Tomada da geladeira", "area_id": "a1"}, {"id": "d-b", "name": "Tomada da TV", "area_id": None}, {"id": "d-c", "name": "Tomada 3", "area_id": None}]
    ha.registry = [{"entity_id": e, "device_id": d, "platform": "zha", "unique_id": e} for e, _n, d, _k in MEASURE_JS]
    ha.states = [*ha.states, *({"entity_id": e, "state": "1", "attributes": {"device_class": "energy", "state_class": "total_increasing", "unit_of_measurement": "kWh", "friendly_name": n}} for e, n, _d, _k in MEASURE_JS)]
    ha.consumption = {e: [k] * (30 if d != "d-c" else 4) for e, _n, d, k in MEASURE_JS}
    r.start(search=False, mock_ai=False, ha=ha, env={"INV_GERENCIA": file})
    r.api("PUT", "api/settings", {"aparelhos": True})
    gel, tv, imp = [i["id"] for i in r.data()["items"] if i["room"] in ("cozinha", "sala", "quarto")][:3]
    for iid, n in ((gel, "Geladeira"), (tv, "TV"), (imp, "Impressora")):
        r.api("PUT", f"api/items/{iid}", {"name": n})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "c390", "light", accent="ouro")
    st = lambda: pg.text_content("#power-st")  # noqa: E731

    async def waits(js):
        await pg.wait_for_function(js, timeout=8000)

    # -- vem desligada; ligada, diz o que falta
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    r.eq((await pg.is_checked('[data-input="luz-on"]'), await st()), (False, "Cada item com um medidor mostra quanto gasta por mês."), "vem desligada")
    await pg.click('#p-aparelhos li:has(#power-h) .switch')
    await waits("() => /Nenhum item tem medidor/.test(document.querySelector('#power-st').textContent)")
    r.eq(r.data()["settings"]["luz"], True, "ligada, grava")

    # -- no Editar, o Medidor de luz
    await pg.evaluate(f"location.hash = '#/i/{gel}'")
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-med", state="attached")
    r.eq(await pg.evaluate("() => [...document.querySelector('#f-med').options].map((o) => o.textContent)"),
         ["Nenhum", "Consumo total · Tomada da geladeira · Cozinha", "Consumo total · Tomada da TV", "Energia da tomada do escritório · Tomada 3"], "os medidores, com o aparelho e o cômodo")
    await pg.evaluate("() => { document.querySelector('#f-med-f').classList.remove('shut'); }")
    await pg.locator("#f-med-f").scroll_into_view_if_needed()
    await r.shot(pg, "editar")
    await pg.select_option("#f-med", "sensor.tomada_a")
    await pg.click('dialog[open] [data-ed="save"]')
    await pg.wait_for_selector("#f-name", state="detached")
    r.eq(r.item(gel)["medidor"] if hasattr(r, "item") else next(i for i in r.data()["items"] if i["id"] == gel)["medidor"], "sensor.tomada_a", "o Salvar grava o medidor")
    # sem o preço do kWh: os kWh, e a chave diz onde escrever
    await r.open(pg, f"#/i/{gel}", '[data-slot="luz"]')
    r.eq(cleaned(await pg.text_content('[data-slot="luz"]')), "57 kWh por mês", "sem o preço, os kWh")
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    await waits("() => /^Falta o preço do kWh\\. Escreva no GerencIA/.test(document.querySelector('#power-st').textContent)")

    # -- a TV pelo aparelho associado; a Impressora, com um medidor novo
    r.api("PUT", f"api/items/{tv}", {"ha": ["d-b"]})
    r.api("PUT", f"api/items/{imp}", {"medidor": "sensor.tomada_c"})
    price(1.07)
    await pg.reload()
    await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
    await waits("() => /^3 itens com medidor, com o kWh a R\\$\\s1,07\\.$/.test(document.querySelector('#power-st').textContent)")
    await r.open(pg, f"#/i/{gel}", '[data-slot="luz"]')
    r.eq(cleaned(await pg.text_content('[data-slot="luz"]')), "R$ 61 por mês · 57 kWh", "a ficha da geladeira")
    await r.shot(pg, "ficha")
    await r.open(pg, f"#/i/{imp}", '[data-slot="luz"]')
    r.eq(cleaned(await pg.text_content('[data-slot="luz"]')), "Medindo há 4 dias", "com menos de 7 dias, espera")
    # o medidor de outro item não aparece na lista deste
    await pg.click('dialog.sheet [data-act="item-edit"].primary')
    await pg.wait_for_selector("#f-med", state="attached")
    r.eq(await pg.evaluate("() => [...document.querySelector('#f-med').options].map((o) => [o.value, o.selected])"), [["", False], ["sensor.tomada_b", False], ["sensor.tomada_c", True]], "o da geladeira é dela")
    await ctx.close()

    # -- os Gráficos e o desenho
    for size, theme_name in (("c390", "dark"), ("estreito", "light"), ("t1000", "dark"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name, accent="ouro")
        await r.open(pg, "#/graficos", "#g-luz")
        r.eq(cleaned(await pg.text_content("#g-luz .lead")), "Juntos, 2 itens gastam R$ 69 por mês.", f"{size}: a soma")
        r.eq([cleaned(x) for x in await pg.locator("#g-luz .hbar").all_inner_texts()], ["Geladeira Cozinha R$ 61 57 kWh".replace("Cozinha", cleaned(await pg.locator("#g-luz .hb-s").first.text_content())),
                                                                                    f"TV {cleaned(await pg.locator('#g-luz .hb-s').last.text_content())} R$ 8,03 7,5 kWh"], f"{size}: do que mais gasta para o que menos")
        r.check(await pg.evaluate(OVERFLOW), f"{size} {theme_name}: os Gráficos sem rolagem para o lado")
        await pg.locator("#g-luz").scroll_into_view_if_needed()
        c = await pg.evaluate(CONTRAST, ["#g-luz .hb-n b", "#g-luz .hb-s"])
        r.check(all(x and x >= 4.5 for x in c), f"{size} {theme_name}: contraste ({c})")
        await r.shot(pg, f"graficos-{size}-{theme_name}")
        await r.open(pg, "#/mais/integracoes", "#p-aparelhos")
        await pg.wait_for_function("() => /^3 itens/.test(document.querySelector('#power-st').textContent)", timeout=8000)
        await pg.locator("#p-aparelhos").scroll_into_view_if_needed()
        r.check(await pg.evaluate(OVERFLOW), f"{size} {theme_name}: Integrações sem rolagem para o lado")
        await r.shot(pg, f"config-{size}-{theme_name}")
        await ctx.close()


main("luz", body)
