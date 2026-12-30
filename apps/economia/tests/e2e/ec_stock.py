# EconomIA 1.36.9: sem o ritmo de compra do item (ainda não aprendido), quanto um tamanho dura vem do tamanho da casa
# (Configurações › Casa › Quem mora): por semana, o de sempre por pessoa. Com o Espaço para estoque, uma caixa de 18 kg de frango
# não é sugerida a 2 pessoas que compram para o mês. O Espaço para estoque ganha "Só o do mês: até 1 mês". Lojas e preços
# inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, page, summary, shot

DC = 'details.i-detail:not([data-det*="|"])'

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-sol", "Atacado Sol", 3.0)])],
    "lista": [
        {"produto": "Peito de frango", "precos": {"merc-azul": 15.98, "merc-sol": 16.9}, "base": {"quantidade": 0.4, "unidade": "kg"},
         "tamanhos": [{"rede": "merc-sol", "embalagem": "Peito de frango caixa 18 kg", "quantidade": 18, "preco": 214.2},
                      {"rede": "merc-azul", "embalagem": "Peito de frango bandeja 1 kg", "quantidade": 1, "preco": 16.9},
                      {"rede": "merc-sol", "embalagem": "Peito de frango 2 kg", "quantidade": 2, "preco": 29.8}]}]}


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "perfil": {"adultos": 2}, "cotidiano": {"estoque": "pouco"},
           "lista": [{"produto": "Peito de frango"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            chicken = pg.locator("#wish li.item", has_text="Peito de frango").first
            best = cleaned(await chicken.locator(".i-best").inner_text())
            check("Peito de frango 2 kg por R$ 29,80 · Atacado Sol" in best and "18 kg" not in best, f"2 pessoas, 2 meses de estoque: sem a caixa de 18 kg ({best})")
            # o Comparar tamanhos (o details sem «|» no data-det; As Outras opções vêm antes, com o próximo mais barato)
            await chicken.locator(DC).first.evaluate("d => { d.open = true; }")
            nt = cleaned(await chicken.locator(DC).first.locator(".i-size").first.inner_text())
            check("Sai R$ 14,90/kg, contra R$ 16,90/kg no próximo mais barato (Peito de frango bandeja 1 kg, Mercado Azul)." in nt, f"o próximo depois dele, não a caixa que ficou de fora ({nt})")
            check("Para 2 pessoas, dura uns 18 dias." in nt and "Peito de frango caixa 18 kg sai mais barato, mas duraria uns 5 meses para 2 pessoas, mais do que você costuma guardar." in nt,
                  f"quanto dura, pelo tamanho da casa ({nt})")
            # A caixa sai do Comparar tamanhos e fica em Desconsiderados (n), recolhido logo abaixo
            size = chicken.locator(DC + ":not(.i-outside)").first
            check((await size.locator("summary").inner_text()).strip().endswith("Comparar tamanhos (4)") and await size.locator(".size-list li", has_text="18 kg").count() == 0,
                  "o Comparar tamanhos sem a caixa de 18 kg")
            outside = chicken.locator("details.i-outside")
            check(await outside.count() == 1 and cleaned(await outside.locator("summary").inner_text()) == "Desconsiderados (1)" and not await outside.evaluate("d => d.open"),
                  "Desconsiderados (1), recolhido")
            check(await outside.evaluate("d => d.previousElementSibling && d.previousElementSibling.matches('details.i-detail')"), "logo abaixo do Comparar tamanhos")
            await outside.locator("summary").click()
            await pg.wait_for_timeout(200)
            check(cleaned(await outside.locator(".i-sub").inner_text()) == "Duram mais que o seu estoque (até 2 meses, para 2 pessoas)."
                  and await outside.locator(".size-list li", has_text="caixa 18 kg").count() == 1, "dentro, a caixa e o porquê")
            await chicken.screenshot(path=__import__("os").path.join(__import__("base_e2e").SHOTS, "estoque-frango.png"))
            # dá para escolher a caixa mesmo assim (deu vontade): vira Sua escolha e volta para o Comparar tamanhos
            await outside.locator(".size-list li", has_text="caixa 18 kg").locator(".choice-btn").click()
            await pg.wait_for_timeout(800)
            e = next(i for i in app.saved_config()["lista"] if i["produto"] == "Peito de frango").get("escolha")
            check(e and e.get("q") == 18, f"escolher a caixa fica salvo ({e})")
            chicken = pg.locator("#wish li.item", has_text="Peito de frango").first
            check("SUA ESCOLHA" in cleaned(await chicken.locator(".i-best").inner_text()).upper() and await chicken.locator("details.i-outside").count() == 0, "vira Sua escolha")
            await chicken.locator("[data-desescolher]").click()
            await pg.wait_for_timeout(700)
            # ----- Só o do mês -----
            await open_more(pg, "casa")
            # Os prazos em botões, com o Outro no fim (era a caixa de seleção)
            ops = [cleaned(x) for x in await pg.locator("#estoque .pick").all_inner_texts()]
            check(ops == ["1 mês", "2 meses", "6 meses", "1 ano", "Outro"], f"o espaço para estoque ({ops})")
            await pg.click('#estoque [data-v="mes"]')
            await pg.wait_for_timeout(600)
            check(app.saved_config()["cotidiano"]["estoque"] == "mes", "Só o do mês fica guardado")
            # Quem mora é texto com inputmode="numeric" (sem as setas do navegador), com a medida dos outros campos e o título de campo sem
            # maiúsculas; o que não é número sai ao digitar
            pa = await pg.evaluate("""() => { const e = document.querySelector('#household-adults'), c = getComputedStyle(e), l = getComputedStyle(e.closest('label')), h = getComputedStyle(document.querySelector('#v-mais .group > h3'));
              return [e.type, e.inputMode, c.fontSize, c.fontWeight, c.fontFamily === getComputedStyle(document.body).fontFamily, Math.round(e.getBoundingClientRect().height),
                      l.fontSize, l.fontWeight, l.textTransform, h.textTransform, h.fontSize]; }""")
            check(pa == ["text", "numeric", "16px", "400", True, 50, "14px", "500", "none", "none", "14px"], f"Quem mora: o campo de número e o título no padrão ({pa})")
            await pg.fill("#household-adults", "")
            await pg.locator("#household-adults").press_sequentially("1a")
            check(await pg.input_value("#household-adults") == "1", f"só o número fica ({await pg.input_value('#household-adults')})")
            await pg.locator("#household-adults").dispatch_event("change")
            await pg.wait_for_timeout(600)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            chicken = pg.locator("#wish li.item", has_text="Peito de frango").first
            best = cleaned(await chicken.locator(".i-best").inner_text())
            check("Peito de frango bandeja 1 kg por R$ 16,90" in best, f"1 pessoa, 1 mês: o de 2 kg duraria uns 35 dias, mais que o mês; fica a bandeja de 1 kg ({best})")
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await shot(pg, "estoque-lista")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
