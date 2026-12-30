# EconomIA 1.35.0: a comparação é sempre por quilo, litro ou unidade (nunca pelo tamanho de sempre do item, 400 g ou
# 30 ml) e nada se compara entre setores: cada item fica no setor escolhido (Onde comprar, ao adicionar ou no pé do
# cartão) ou no das lojas em que ele mais aparece. Lojas e preços inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, close_dialog, new_entry, page, summary, was_saved, shot

# o Comparar tamanhos ou o Online ou na loja (as Outras opções, as Ações, os Similares, o Histórico e o Procurado em têm
# a chave com «|»)
DC = 'details.i-detail:not([data-det*="|"])'

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-sol", "Atacado Sol", 3.0)]),
    category("farmacias", [("farm-lua", "Farmácia Lua", 1.0), ("farm-mar", "Drogaria Mar", 1.5)])],
    "lista": [
        {"produto": "Peito de frango", "precos": {"merc-azul": 18.0, "merc-sol": 19.0}, "base": {"quantidade": 0.4, "unidade": "kg"},
         "tamanhos": [{"rede": "merc-sol", "embalagem": "Peito de frango 1,5 kg", "quantidade": 1.5, "preco": 14.4}]},
        {"produto": "Álcool 70", "precos": {"farm-lua": 6.26, "farm-mar": 6.28}, "base": {"quantidade": 0.03, "unidade": "L"},
         "tamanhos": [{"rede": "merc-sol", "embalagem": "Galão 5 L", "quantidade": 5, "preco": 42.98}]},
        {"produto": "Leite sem lactose", "precos": {"merc-azul": {"preco": 4.98, "obs": "Leite Vale Bom zero lactose 1 L"}, "merc-sol": 5.59, "farm-lua": 23.88}, "base": {"quantidade": 1, "unidade": "L"}},
        # O tamanho de sempre achado pela busca (400 g) bem acima do comum: a referência é o preço comum do quilo
        {"produto": "Coxa de frango", "precos": {"merc-azul": 18.48, "merc-sol": 19.9}, "base": {"quantidade": 0.4, "unidade": "kg"},
         "tamanhos": [{"rede": "merc-azul", "embalagem": "Coxa 1 kg", "quantidade": 1, "preco": 15.9},
                      {"rede": "merc-sol", "embalagem": "Coxa bandeja 1 kg", "quantidade": 1, "preco": 17.98},
                      {"rede": "merc-sol", "embalagem": "Coxa congelada 1,5 kg", "quantidade": 1.5, "preco": 14.38}]}]}


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"],
           "lista": [{"produto": "Peito de frango"}, {"produto": "Álcool 70"}, {"produto": "Leite sem lactose"}, {"produto": "Coxa de frango"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            item = lambda name: pg.locator("#wish li.item", has_text=name).first  # noqa: E731
            # ----- por quilo, não por 400 g -----
            chicken = item("Peito de frango")
            best = cleaned(await chicken.locator(".i-best").inner_text())
            check("R$ 9,60 por quilo" in best and "Peito de frango 1,5 kg por R$ 14,40 · Atacado Sol" in best and "400 g" not in best, f"Melhor compra por quilo ({best})")
            av = cleaned(await chicken.locator(".i-loose").first.inner_text())
            check(av == "O próximo mais barato: R$ 45,00 por quilo · 400 g por R$ 18,00 (Mercado Azul)", f"1.36.8: contra o próximo mais barato, por quilo ({av})")
            check(await chicken.locator("details.i-more .i-loose").count() == 1, "o próximo mais barato nas Outras opções")
            check(await chicken.locator(".i-save").count() == 0, "1.130.0: sem o «economia de …» ao lado do nome")
            # O porquê compara por quilo com o próximo mais barato, sem "Economia de R$ … em relação a comprar o de 400 g" nem "Rende N vezes"
            await chicken.locator(DC).evaluate("d => { d.open = true; }")
            nt = cleaned(await chicken.locator(DC + " .i-size").first.inner_text())
            check("Sai R$ 9,60/kg, contra R$ 45,00/kg no próximo mais barato (400 g, Mercado Azul)." in nt and "em relação a" not in nt and "Rende" not in nt, f"frango: o porquê ({nt})")
            await chicken.screenshot(path=__import__("os").path.join(__import__("base_e2e").SHOTS, "setor-frango.png"))
            # ----- O pacote de 400 g a R$ 46/kg não é a referência: o comum das 5 opções (R$ 17,98/kg) -----
            drumstick = item("Coxa de frango")
            best = cleaned(await drumstick.locator(".i-best").inner_text())
            check("R$ 9,59 por quilo" in best and "Coxa congelada 1,5 kg por R$ 14,38 · Atacado Sol" in best, f"a mais barata por quilo ({best})")
            av = cleaned(await drumstick.locator(".i-loose").first.inner_text())
            check(av == "O próximo mais barato: R$ 15,90 por quilo · Coxa 1 kg por R$ 15,90 (Mercado Azul)", f"1.36.8: contra o próximo mais barato, não o comum ({av})")
            check(await drumstick.locator(".i-others").count() == 0, "sem os pacotes de 400 g soltos (estão no Comparar tamanhos)")
            await drumstick.locator(DC).evaluate("d => { d.open = true; }")
            det = cleaned(await drumstick.locator(DC).inner_text())
            check("MAIS BARATO POR QUILO" in det.upper() and "Sai R$ 9,59/kg, contra R$ 15,90/kg no próximo mais barato (Coxa 1 kg, Mercado Azul)." in det and "o de 400 g" not in det, f"o porquê ({det[:200]})")
            # ----- automático: o álcool fica nas farmácias (onde mais aparece); o galão do atacado não entra -----
            alc = item("Álcool 70")
            t = cleaned(await alc.inner_text())
            check("MAIS BARATO" in t.upper() and "Farmácia Lua" in t and "Atacado Sol" not in t and "Galão" not in t, f"álcool: só as farmácias ({t[:200]})")
            check(await alc.locator(DC).count() == 0, "sem Comparar tamanhos com o galão de outro setor")
            check("Em 2 farmácias" in await alc.locator(".i-foot").text_content(), "o pé conta só as farmácias")
            milk = item("Leite sem lactose")
            t = cleaned(await milk.inner_text())
            # Sem a linha «economia de …» no cartão
            check("Farmácia Lua" not in t and "R$ 4,98" in t and "economia de" not in t and "Em 2 mercados" in await milk.locator(".i-foot").text_content(), f"leite: só os mercados ({t[:200]})")
            # O Procurado em (com "Em 2 mercados · preços de…") recolhido antes dos botões; Sem a linha Produto
            order = await milk.evaluate("""li => { const q = s => li.querySelector(s), segue = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
                return [q('.i-produto') && q('.i-produto').textContent, segue(q('.i-produto'), q('.i-best')), segue(q('.i-searching'), q('.i-buttons')), !!q('.i-searching .i-foot')]; }""")
            check(order == [None, False, True, True], f"sem a linha Produto e o Procurado em antes dos botões ({order})")
            color = await milk.evaluate("""li => { const b = li.querySelector('[data-comprei]'), c = getComputedStyle(b);
                return [b.classList.contains('btn'), c.backgroundColor === getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || c.backgroundColor !== 'rgba(0, 0, 0, 0)', Math.round(b.getBoundingClientRect().height)]; }""")
            check(color == [True, True, 50], f"Comprei hoje: o botão cheio, com 50 px ({color})")
            await milk.screenshot(path=__import__("os").path.join(__import__("base_e2e").SHOTS, "setor-leite.png"))
            sel = alc.locator("[data-setor]")  # Em botões, como na janela Novo item
            ops = [cleaned(x) for x in await sel.locator("button").all_text_contents()]
            check(ops == ["Automático", "Mercado", "Farmácia"], f"o setor nas Ações do item, como ao adicionar ({ops})")
            # ----- só mercado: o galão vira o preço do item -----
            await sel.locator('[data-v="mercados"]').click()
            check(await was_saved(app, lambda c: next(i for i in c["lista"] if i["produto"] == "Álcool 70").get("setor") == "mercados"), "o setor fica guardado")
            await pg.wait_for_timeout(700)
            alc = item("Álcool 70")
            t = cleaned(await alc.inner_text())
            check("R$ 42,98" in t and "Atacado Sol" in t and "Farmácia Lua" not in t and "Em 1 mercado" in await alc.locator(".i-foot").text_content(), f"só mercado: o galão do atacado ({t[:200]})")
            check(await alc.locator('[data-setor] > [aria-pressed="true"]').all_text_contents() == ["Mercado"], "o Mercado marcado")
            await alc.locator('[data-setor] > [data-v=""]').click()
            await pg.wait_for_timeout(700)
            check("setor" not in next(i for i in app.saved_config()["lista"] if i["produto"] == "Álcool 70"), "de volta ao automático")
            # ----- Onde comprar, ao adicionar (um campo da janela Novo item, que fecha pelo título) -----
            await new_entry(pg)
            sel = pg.locator("#new-aisle-choice")  # Escolhas em botões
            check(await sel.is_visible() and (await pg.inner_text("#add-where .window-heading")).startswith("Onde comprar"), "Onde comprar aparece com mais de um setor ligado")
            ops = [cleaned(x) for x in await sel.locator("button").all_inner_texts()]
            check(ops == ["Automático", "Mercado", "Farmácia"], f"as opções de onde comprar ({ops})")
            check(await sel.locator('button[aria-pressed="true"]').all_inner_texts() == ["Automático"], "Automático de começo")
            # o Item, embaixo o Onde comprar, embaixo os botões
            cx = {k: await pg.locator(s_).bounding_box() for k, s_ in (("nome", "#new-item"), ("onde", "#new-aisle-choice"), ("add", "#addOk"))}
            check(cx["onde"]["y"] > cx["nome"]["y"] + cx["nome"]["height"] and cx["add"]["y"] > cx["onde"]["y"] + cx["onde"]["height"], f"o Item, o Onde comprar e os botões ({cx})")
            await pg.click('#new-aisle-choice [data-v="farmacias"]')
            check(await sel.locator('button[aria-pressed="true"]').all_inner_texts() == ["Farmácia"], "a escolhida, marcada")
            await pg.click("#add-where .window-heading")
            check(await sel.is_hidden() and cleaned(await pg.inner_text("#add-where .window-heading")) == "Onde comprar · Farmácia", f"fechado, o título diz a escolha ({await pg.inner_text('#add-where .window-heading')})")
            await pg.fill("#new-item", "Dipirona 1 g")
            await pg.click("#addOk")
            await pg.wait_for_timeout(700)
            new_item = next(i for i in app.saved_config()["lista"] if i["produto"] == "Dipirona 1 g")
            check(new_item.get("setor") == "farmacias" and await pg.locator("#window").is_hidden(), f"o item novo entra com o setor ({new_item})")
            await new_entry(pg)
            check(await pg.input_value("#new-aisle") == "" and await sel.is_hidden(), "o campo volta ao automático; o aparelho lembra o fechado")
            await pg.click("#add-where .window-heading")
            await close_dialog(pg)
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            await shot(pg, "setor-lista")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
