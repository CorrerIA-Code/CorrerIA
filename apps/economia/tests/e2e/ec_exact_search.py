# O que o cartão do item mostra: o preço sem tamanho (a Shopee sem tamanho no título saía «R$ 108,31/L») e o fora do comum (um kit) numa linha à
# parte, fora da economia; o parecido que nunca é o «Mais barato»; o «Procurado em» (as lojas que acharam, as que não acharam nada, as que não
# responderam e a IA no online); e o «Buscando online…» com os preços dos sites já na tela. Produtos e marcas inventados.
import asyncio

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import check, waits, page, summary, shot

DISINFECTANT, SOAP, MILK = "Desinfetante Serra Azul 360 ml", "Sabao em po Brilhex 1 kg", "Leite Vaca Feliz 1 L"
OLIVE_OIL, TEA = "Azeite Serra Azul 500 ml", "Cha Flor 100 g"


def item(name):
    return "#wish li.item[data-k=\"" + name.lower() + "\"]"


async def main():
    async with async_playwright() as p:
        api = FakeApi("vazio")
        api.state["config"]["lista"] += [{"produto": n, "compras": []} for n in (DISINFECTANT, SOAP, MILK, OLIVE_OIL, TEA)]
        api.state["ofertas"]["lista"] += [
            {"produto": DISINFECTANT, "base": {"quantidade": 0.36, "unidade": "L"}, "a_parte": {"shopee": "tamanho"},
             "precos": {"sol": 9.9, "lua": 10.5, "shopee": {"preco": 38.99, "frete": None, "carrinho": True}}},
            {"produto": SOAP, "base": {"quantidade": 1, "unidade": "kg"}, "precos": {"serra": 39.9}},
            {"produto": MILK, "base": {"quantidade": 1, "unidade": "L"}, "a_parte": {"mercadolivre": "kit"},
             "precos": {"sol": 4.49, "lua": 4.59, "mercadolivre": {"preco": 30.31, "frete": 0}}},
            {"produto": OLIVE_OIL, "base": {"quantidade": 0.5, "unidade": "L"}, "a_parte": {"lua": "baixo"}, "precos": {"sol": 39.9, "lua": 3.99}},
            {"produto": TEA, "base": {"quantidade": 0.1, "unidade": "kg"}, "a_parte": {"sol": "confira"}, "precos": {"sol": 39.9, "lua": 7.9}}]
        api.state["parecidos"] = {SOAP.lower(): ["Mercado Serra"]}
        api.state["procurados"] = {
            DISINFECTANT.lower(): {"achou": ["Mercado Sol", "Mercado Lua"], "nada": ["Shopee"], "falhou": ["Mercado Serra"], "ia": {"mkts": ["Mercado Livre", "Amazon"], "estado": "ok"}},
            SOAP.lower(): {"achou": ["Mercado Serra"], "nada": ["Mercado Sol"], "falhou": [], "ia": {"mkts": [], "estado": "sem_online"}},
            MILK.lower(): {"achou": ["Mercado Sol", "Mercado Lua"], "nada": [], "falhou": [], "ia": {"mkts": ["Mercado Livre"], "estado": "falhou"}},
            OLIVE_OIL.lower(): {"achou": ["Mercado Sol", "Mercado Livre"], "nada": ["Amazon"], "falhou": [], "ia": {"mkts": [], "estado": "pela_api"}},
            TEA.lower(): {"achou": ["Mercado Lua"], "nada": [], "falhou": [], "ia": {"mkts": [], "estado": "nenhuma"}}}
        b, pg = await page(p, dark_tone=False, open_items=True)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")

        d = pg.locator(item(DISINFECTANT))
        best = await d.locator(".i-best").first.text_content()
        check("Mais barato" in best and "9,90" in best, f"o mais barato é o do tamanho certo ({best.strip()[:60]})")
        ap = await d.locator(".i-aside").text_content()
        check("Shopee" in ap and "38,99" in ap and "tamanho não informado" in ap, f"a Shopee sem tamanho à parte ({ap.strip()})")
        check(await d.locator(".i-save").count() == 0, "1.130.0: sem o «economia de …» ao lado do nome")
        proc = await d.locator(".i-searched").text_content()
        check(proc == "Mercado Sol, Mercado Lua, Shopee (nada), Mercado Serra (sem resposta) · Mercado Livre e Amazon pela IA", f"o procurado ({proc})")
        # Recolhido, com o «Em … · preços de…» dentro
        pd = d.locator("details.i-searching")
        check(await pd.count() == 1 and not await pd.evaluate("x => x.open"), "o Procurado em fechado")
        check((await pd.locator("summary").text_content()).strip() == "Procurado em", "o título é Procurado em")
        check(not await d.locator(".i-searched").is_visible(), "fechado, a lista das lojas não aparece")
        check(await pd.locator(".i-foot").count() == 1, "o Em … · preços de… dentro do Procurado em")
        await pd.locator("summary").click()
        check(await d.locator(".i-searched").is_visible(), "aberto, a lista das lojas aparece")
        await d.scroll_into_view_if_needed()
        await shot(pg, "search-certa-aparte")

        s = pg.locator(item(SOAP))
        best = await s.locator(".i-best").first.text_content()
        check("Parecido" in best and "Mais barato" not in best, f"só o parecido: sem o «Mais barato» ({best.strip()[:50]})")
        proc = await s.locator(".i-searched").text_content()
        check(proc.endswith("Mercado Serra, Mercado Sol (nada) · online pela IA: desligado (Mais › Lojas)"), f"o procurado sem o online ({proc})")

        l = pg.locator(item(MILK))
        ap = await l.locator(".i-aside").text_content()
        check("Mercado Livre" in ap and "pode ser um kit" in ap, f"o kit à parte ({ap.strip()})")
        check((await l.locator(".i-searched").text_content()).endswith("· a IA não respondeu"), "a IA não respondeu")
        # As lojas online todas pela API não são «a IA desligada», e nenhuma marcada diz isso
        procs = [await pg.locator(item(n)).locator(".i-searched").text_content() for n in (OLIVE_OIL, TEA)]
        check(procs == ["Mercado Sol, Mercado Livre, Amazon (nada)", "Mercado Lua · nenhuma loja online marcada (Mais › Lojas)"], f"o procurado das lojas pela API e sem nenhuma marcada ({procs})")
        # O preço baixo demais também fica à parte, com o porquê; o muito diferente do único outro pede para conferir
        a = pg.locator(item(OLIVE_OIL))
        best, ap = await a.locator(".i-best").first.text_content(), await a.locator(".i-aside").text_content()
        check("39,90" in best and "Mercado Lua" in ap and "3,99" in ap and ap.endswith("preço baixo demais: confira na loja"), f"o preço errado não ganha ({best.strip()[:40]} | {ap.strip()})")
        await a.scroll_into_view_if_needed()
        await shot(pg, "search-certa-baixo")
        ap = await pg.locator(item(TEA)).locator(".i-aside").text_content()
        check("Mercado Sol" in ap and ap.endswith("os preços estão muito diferentes: confira"), f"dois preços muito diferentes ({ap.strip()})")

        # o Buscar de novo (o data-buscapreco): os sites acharam e a IA procura no online («Buscando online…»), com os preços dos sites já na tela
        api.responses["POST api/marcas"] = (200, {"item": DISINFECTANT, "generico": False})
        api.responses["POST api/buscar-itens"] = (202, {"ok": True, "itens": {DISINFECTANT: {"estado": "buscando", "msg": ""}}})
        api.responses["GET api/busca"] = (200, {"rodando": True, "tipo": "itens", "fila": 0, "itens": {DISINFECTANT: {"estado": "buscando", "msg": ""}}})
        before = sum(1 for m, c in api.requests if c.startswith("api/estado"))
        await d.locator("[data-buscapreco]").first.click()
        await waits(pg, "() => /Buscando…/.test(document.querySelector('" + item(DISINFECTANT).replace('"', '\\"') + " [data-buscapreco]').textContent)", 6000)
        api.responses["GET api/busca"] = (200, {"rodando": True, "tipo": "itens", "fila": 0, "itens": {DISINFECTANT: {"estado": "buscando", "msg": "online"}}})
        await waits(pg, "() => /Buscando online…/.test(document.querySelector('" + item(DISINFECTANT).replace('"', '\\"') + " [data-buscapreco]').textContent)", 8000)
        await pg.wait_for_timeout(300)
        after = sum(1 for m, c in api.requests if c.startswith("api/estado"))
        check(after > before, f"os sites acharam: a página recarrega já ({before} → {after})")
        api.responses["GET api/busca"] = (200, {"rodando": False, "tipo": "itens", "fila": 0, "itens": {DISINFECTANT: {"estado": "pronto", "msg": ""}}})
        await waits(pg, "() => !/Buscando/.test(document.querySelector('" + item(DISINFECTANT).replace('"', '\\"') + " [data-buscapreco]').textContent)", 8000)
        # com o Usar IA desligado, o Procurado em só diz as lojas; ligado de novo, volta
        names = (DISINFECTANT, SOAP, MILK, TEA)
        searched = [" ".join((await pg.locator(item(n)).locator(".i-searched").text_content()).split()) for n in names]
        for on in (False, True):
            api.state["config"]["usar_ia"] = on
            await pg.reload()
            await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
            now = [" ".join((await pg.locator(item(n)).locator(".i-searched").text_content()).split()) for n in names]
            check(now == searched if on else not [t for t in now if "IA" in t] and now[0].endswith(" · Mercado Livre e Amazon") and now[3] == searched[3], f"o procurado com o Usar IA {'ligado' if on else 'desligado'} ({now})")
        check(not errors, f"sem erro na página ({errors[:1]})")
        await b.close()
    summary()


asyncio.run(main())
