"""Consertar ou trocar? e o carro na ficha (com o CronologIA 1.251.0).

O preço do conserto ao lado do que o app sabe do item (vale usado, um novo, a idade, a garantia, o já gasto) e o palpite com o motivo; o que o app
não sabe não aparece, e o preço de um novo só é pesquisado quando a pessoa toca no botão. O carro: os quilômetros, a data da leitura e as
manutenções, com o link; sem o carro lá, nada. Tudo inventado."""
import json
import os
from datetime import date, timedelta

from e2e_lib import CONTRAST, OVERFLOW, SIZES, TMP, FakeHA, main

SIZES.setdefault("cel390", (390, 844, True))
TODAY = date.today()
br = lambda d: d.strftime("%d/%m/%Y")  # noqa: E731
days = lambda n: TODAY + timedelta(days=n)  # noqa: E731


async def body(r, p):
    rv, cr = os.path.join(TMP, "resolvia-conserto.json"), os.path.join(TMP, "cronologia-conserto", "integracao.json")
    os.makedirs(os.path.dirname(cr), exist_ok=True)
    for file in (rv, cr, os.path.join(os.path.dirname(cr), "correria.json")):
        if os.path.exists(file):
            os.remove(file)
    r.start(search=False, mock_ai=True, ha=FakeHA(), env={"INV_RESOLVIA": rv, "INV_CRONOLOGIA": cr, "INV_HOJE": TODAY.isoformat()})
    living_room = r.data()["rooms"][0]["id"]
    new_item = lambda name, **k: r.api("POST", "/api/items", {"name": name, "room": living_room, "qty": "1", **k})["item"]  # noqa: E731
    lava = new_item("Lava e seca Aurora 11 kg", cat="utilidades", value=1200, details="Nota fiscal · Loja Aurora · 10/03/2018")
    tv = new_item("TV Boreal 50", cat="eletronicos", value=2000, warranty=days(100).isoformat())
    nothing_val = new_item("Quadro do corredor", cat="decoracao")
    r.api("PUT", "/api/settings", {"bens": True, "garantia": True})
    with open(rv, "w", encoding="utf-8") as f:
        json.dump({"app": "ResolvIA", "nome": "ResolvIA", "prazos": True, "listas": [], "equipamentos": {"lista": [], "tarefas": {}},
                   "consertos": [{"nome": "Carla", "oque": "Troca da correia", "data": days(-400).isoformat(), "garantia": days(-310).isoformat(), "valor": 180, "itens": [lava["id"]]},
                                 {"nome": "Carla", "oque": "Limpeza da bomba", "data": days(-700).isoformat(), "garantia": "", "valor": 120, "itens": [lava["id"]]}]}, f)
    b = await r.browser(p)

    for size, theme_name in (("cel390", "dark"), ("estreito", "light"), ("pc", "light"), ("pc", "dark")):
        r.api("DELETE", f"/api/mercado?item={lava['id']}")
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, f"#/i/{lava['id']}", ".ihead")
        con = pg.locator('[data-slot="item-consertos"]')
        await con.locator(".repairs li").first.wait_for(timeout=8000)
        r.eq((await con.locator(".btn[data-act=conserto]").inner_text()).strip(), "Consertar ou trocar?", f"[{size} {theme_name}] o botão no pé dos consertos")
        await con.scroll_into_view_if_needed()
        await r.shot(pg, f"ficha-{size}-{theme_name}")
        await con.locator("[data-act=conserto]").click()
        dlg = pg.locator("dialog[open]", has=pg.locator("[data-cst]"))
        await dlg.locator(".kpi").first.wait_for(timeout=8000)
        ks = lambda: dlg.locator(".kpi").evaluate_all("es => es.map(e => [e.querySelector('.kpi-t').textContent, e.querySelector('b').textContent.replace(/\\u00a0/g, ' ')])")  # noqa: E731
        years = TODAY.year - 2018 - (1 if (TODAY.month, TODAY.day) < (3, 10) else 0)
        r.eq(await ks(), [["Vale usado", "R$ 1.200"], ["Idade", f"{years} anos"], ["Já gasto", "R$ 300"]], "só o que o app sabe: nada de garantia nem de um novo")
        r.check(await dlg.locator('[data-slot="cst-palp"]').is_hidden(), "sem o preço, nenhum palpite")
        r.eq(await dlg.locator("#repair-cost-price").get_attribute("inputmode"), "decimal", "o teclado dos números")
        await dlg.locator("#repair-cost-price").fill("600")
        palp = dlg.locator('[data-slot="cst-palp"]')
        await palp.locator("b").wait_for(timeout=8000)
        r.eq(await palp.locator("b").inner_text(), "Consertar", "sem o preço de um novo, contra quanto vale usado")
        r.check("50% do que o item vale usado" in await palp.inner_text(), "o motivo")
        await dlg.locator("[data-cst-novo]").click()
        await dlg.locator(".kpi", has_text="Um novo").wait_for(timeout=15000)
        await pg.wait_for_function("() => document.querySelector('[data-slot=\"cst-palp\"] > b')?.textContent === 'Trocar'", timeout=8000)
        r.check("67% de um novo" in (await palp.inner_text()).replace("\u00a0", " ") and "uns 10 anos" in await palp.inner_text(), "com o preço de um novo: trocar, porque passa da metade e o item já rodou bastante")
        r.eq((await ks())[:2], [["Vale usado", "R$ 450"], ["Um novo", "R$ 900"]], "os dois preços lado a lado, da mesma pesquisa")
        r.check(await dlg.locator('[data-slot="cst-novo"]').is_hidden(), "com o preço, o botão de pesquisar sai")
        r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
        ct = await pg.evaluate(CONTRAST, [".repair-cost-palp > .repair-cost-t", ".repair-cost-palp > .help", ".repair-cost-palp > b", ".kpi small"])
        r.check(all(c and c >= 4.5 for c in ct), f"[{size} {theme_name}] o palpite e os quadros se leem ({ct})")
        cutoffs = await dlg.locator(".kpi").evaluate_all("es => es.filter(e => [...e.children].some(x => x.scrollWidth > x.clientWidth + 1)).length")
        r.eq(cutoffs, 0, "nenhum número cortado")
        await pg.wait_for_timeout(300)
        await r.shot(pg, f"trocar-{size}-{theme_name}")
        await dlg.locator("#repair-cost-price").fill("")
        r.check(await palp.is_hidden(), "sem o preço, o palpite some")
        await dlg.locator("#repair-cost-price").fill("90,50")
        await pg.wait_for_function("() => document.querySelector('[data-slot=\"cst-palp\"] > b')?.textContent === 'Consertar'", timeout=8000)
        await dlg.locator("[data-x]").click()
        await dlg.wait_for(state="detached")  # o X fecha
        await ctx.close()

    ctx, pg = await r.page(b, "cel390", "light")
    await r.open(pg, f"#/i/{tv['id']}", ".ihead")
    con = pg.locator('[data-slot="item-consertos"]')
    r.check("Compare o preço do conserto" in await con.inner_text(), "sem nenhum conserto: a frase e o botão")
    await con.locator("[data-act=conserto]").click()
    dlg = pg.locator("dialog[open]", has=pg.locator("[data-cst]"))
    await dlg.locator("#repair-cost-price").fill("800")
    await dlg.locator('[data-slot="cst-palp"] b').wait_for(timeout=8000)
    r.eq(await dlg.locator('[data-slot="cst-palp"] b').inner_text(), "Acionar a garantia", "na garantia, ela vem antes")
    r.check(br(days(100)) in await dlg.locator('[data-slot="cst-palp"]').inner_text(), "com o dia")
    r.check("faltam 100 dias" in await dlg.locator(".kpi", has_text="Garantia").inner_text(), "e quantos dias faltam")
    await pg.wait_for_timeout(300)
    await r.shot(pg, "garantia")
    await dlg.locator("[data-x]").click()
    await r.open(pg, f"#/i/{nothing_val['id']}", ".ihead")
    await pg.locator("[data-act=conserto]").click()
    await dlg.locator("#repair-cost-price").fill("50")
    await dlg.locator('[data-slot="cst-palp"] p').first.wait_for(timeout=8000)
    r.check("não há com o que comparar" in await dlg.locator('[data-slot="cst-palp"]').inner_text(), "sem valor e sem preço de um novo: diz que não dá")
    r.eq(await dlg.locator(".kpi").count(), 0, "e nenhum quadro")
    await r.shot(pg, "sem-nada")
    await dlg.locator("[data-x]").click()
    await ctx.close()

    # o carro
    assets = r.api("POST", "/api/rooms", {"kind": "bens"})["room"]["id"]
    car = r.api("POST", "/api/items", {"name": "Onix prata", "room": assets, "cat": "veiculos", "value": 62000, "qty": "1"})["item"]
    for size, theme_name in (("cel390", "dark"), ("estreito", "light"), ("pc", "light")):  # Opções › Quanto dura cada tipo
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/config/opcoes", "#p-vida")
        await pg.fill("#lifespan-moveis", "20")
        await pg.press("#lifespan-moveis", "Enter")
        await pg.press("#lifespan-moveis", "Tab")
        await pg.locator(".lifespan-back").wait_for(timeout=5000)
        r.eq(next(c for c in r.data()["cats"] if c["id"] == "moveis").get("anos"), 20, "gravado na categoria")
        r.eq(await pg.locator(".lifespan-back").count(), 1, "o Voltar só no que mudou")
        r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
        await r.shot(pg, f"vida-{size}-{theme_name}")
        await pg.click(".lifespan-back")
        await pg.locator(".lifespan-back").wait_for(state="detached", timeout=5000)
        r.eq((await pg.input_value("#lifespan-moveis"), next(c for c in r.data()["cats"] if c["id"] == "moveis").get("anos")), ("10", None), "o número de sempre")
        await ctx.close()
    ctx, pg = await r.page(b, "cel390", "dark")
    await r.open(pg, f"#/i/{car['id']}", ".ihead")
    r.eq(await pg.locator('[data-slot="item-carro"]').count(), 0, "sem o carro no CronologIA, nada")
    await ctx.close()
    with open(cr, "w", encoding="utf-8") as f:
        json.dump({"app": "CronologIA", "nome": "CronologIA", "carros": [{"nome": "Onix Prata", "nomes": ["Onix Prata"], "km": 48230, "em": days(-6).isoformat(), "por_mes": 900, "medido": True,
            "manutencoes": [{"nome": "Alinhamento", "data": days(200).isoformat(), "por": "tempo", "cada_km": None, "limite_km": None, "cada": "1 ano"},
                            {"nome": "Troca de óleo", "data": days(59).isoformat(), "por": "km", "cada_km": 10000, "limite_km": 50000, "cada": "6 meses ou 10.000 km"},
                            {"nome": "Filtro de ar", "data": days(-3).isoformat(), "por": "tempo", "cada_km": 15000, "limite_km": 52000, "cada": "1 ano ou 15.000 km"}]}]}, f)
    with open(os.path.join(os.path.dirname(cr), "correria.json"), "w", encoding="utf-8") as f:
        json.dump({"app": "cronologia", "url": "http://a1b2c3d4-cronologia:8099"}, f)
    for size, theme_name in (("cel390", "dark"), ("estreito", "light"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, f"#/i/{car['id']}", ".ihead")
        sec = pg.locator('[data-slot="item-carro"]')
        await sec.locator("li").first.wait_for(timeout=8000)
        r.eq((await sec.locator(".market-val").inner_text()).replace("\u00a0", " ").split("\n"), ["48.230 km", f"em {br(days(-6))} · uns 900 km por mês"], "os quilômetros, com o dia da leitura")
        r.eq([" ".join(t.split()) for t in await sec.locator("li").all_inner_texts()],
             [f"Filtro de ar Venceu em {br(days(-3))}", f"Troca de óleo Aos 50.000 km, por volta de {br(days(59))}", f"Alinhamento Até {br(days(200))}"], "o que vence primeiro no alto")
        r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
        await sec.scroll_into_view_if_needed()
        await r.shot(pg, f"carro-{size}-{theme_name}")
        async with ctx.expect_page() as new_one:
            await sec.locator("[data-act=carro-abrir]").click()
        r.check("/app/a1b2c3d4_cronologia/mais/rotinas" in (await new_one.value).url, "o link abre o CronologIA")
        await ctx.close()


if __name__ == "__main__":
    main("e2e_repair", body)
