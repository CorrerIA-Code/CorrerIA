# EconomIA 0.19.0: o Roteiro: total, paradas da mais perto para a mais longe, pedido online do que sai mais barato com
# frete, o número de paradas (1 a 4) e a recomendação, Compare, "Sem limite de paradas", o que acaba (Acabando),
# preço de clube de quem é sócio, "Sem preço em nenhuma loja" e o link da rota no Google Maps (com a casa no começo e no fim).
import asyncio
import urllib.parse
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, category, check, page, summary

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-mercado-sol", "Mercado Sol", 0.8, {"endereco": "Rua A, 10"}), ("merc-mercado-mar", "Mercado Mar", 2.5),
                           ("merc-atacado-norte", "Atacado Norte", 4.0, {"endereco": "Rua F, 400"})]),
    category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 1.2, {"endereco": "Rua P, 12"})]),
    category("online", [("onli-amazon", "Amazon", None)])],
    "lista": [{"produto": "Leite integral", "precos": {"merc-mercado-sol": 4.89, "merc-mercado-mar": 4.59, "merc-atacado-norte": 4.29}},
              {"produto": "Café Pilão 500 g", "precos": {"merc-mercado-sol": 19.9, "merc-atacado-norte": 21.9, "onli-amazon": {"preco": 16.9, "frete": 0, "prazo_dias": 2}}},
              {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
              {"produto": "Dipirona", "precos": {"farm-farmacia-azul": {"preco": 8.9, "clube": 7.9}}}]}


def before(S):
    S.write_json(S.OFFERS, OFFERS)


async def total(pg):
    return (await pg.text_content("#route-result .route-total .via")).replace("\xa0", " ")


async def stops(pg):
    return [(await li.locator(".stop-h b").inner_text()) for li in await pg.locator("#route-result .stop").all()]


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "clubes": ["farm-farmacia-azul"],
           "lista": [{"produto": "Leite integral", "compras": [D(-14), D(-7)]}, {"produto": "Café Pilão 500 g"}, {"produto": "Arroz 5 kg"},
                     {"produto": "Dipirona"}, {"produto": "Abacaxi"}]}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(400)
            check(await pg.text_content("#screenTitle") == "Roteiro", "tela do Roteiro")
            # A Preparação, depois o Roteiro de compras, 18 px entre os dois; dentro, 18 px entre os campos e 7 px do título de cada um às escolhas
            g = await pg.evaluate("""() => { const r = (s) => document.querySelector(s).getBoundingClientRect();
              const p = r('#rotPrep'), o = r('#roteiro'), m = r('#rotPrep .sec-meta'), g1 = document.querySelector('#route-stops').parentElement.getBoundingClientRect();
              const h = document.querySelector('#route-stops').previousElementSibling.getBoundingClientRect(), s = r('#route-stops');
              return [Math.round(o.top - p.bottom), Math.round(g1.top - m.bottom), Math.round(s.top - h.bottom),
                !!document.querySelector('#rotPrep #route-scope'), !!document.querySelector('#roteiro #route-result'), !!document.querySelector('#roteiro #route-stops')]; }""")
            check(g == [18, 18, 7, True, True, False], f"a Preparação e o Roteiro de compras, com os vãos da família ({g})")
            check(await pg.locator("#v-roteiro .fold-all-line .fold-all-button").is_visible(), "o Abrir tudo dos dois cartões, numa linha fina")
            buttons = [t.strip() for t in await pg.locator("#route-stops button").all_inner_texts()]
            check(buttons == ["1", "2", "3", "4"] and await pg.get_attribute('#route-stops [data-v="2"]', "aria-pressed") == "true", "paradas de 1 a 4, 2 marcado")
            # Sem o Pedir online; o online entra com o Online no Onde
            check(await pg.locator("#rotOnline").count() == 0, "sem a chave Pedir online")
            # 2 paradas + o café online (mais barato com frete grátis)
            check(await total(pg) == "R$ 51,99", f"total do roteiro ({await total(pg)})")
            sub = (await pg.text_content("#route-result .route-sub")).replace("\xa0", " ")
            check("em 2 paradas + pedido online" in sub and "economia de R$ 3,97 sobre o preço médio" in sub, f"resumo do total ({sub})")
            check(await stops(pg) == ["Farmácia Azul", "Atacado Norte", "Amazon"], f"da loja mais perto para a mais longe, e o online no fim ({await stops(pg)})")
            norte = (await pg.locator("#route-result .stop", has_text="Atacado Norte").inner_text()).replace("\xa0", " ")
            check("Leite integral" in norte and "Arroz 5 kg" in norte and "Café" not in norte and "4,0 km" in norte, "o Atacado Norte leva leite e arroz")
            blue = (await pg.locator("#route-result .stop", has_text="Farmácia Azul").inner_text()).replace("\xa0", " ")
            check("R$ 7,90" in blue and "CLUBE" in blue.upper(), "Dipirona pelo preço de clube (é sócio)")
            amz = (await pg.locator("#route-result .stop", has_text="Amazon").inner_text()).replace("\xa0", " ")
            check("Café Pilão 500 g" in amz and "chega em 2 dias" in amz, "o café pedido online, com o prazo")
            txt_label = await pg.text_content("#route-result")
            check("Sem preço em nenhuma loja" in txt_label and "Abacaxi" in txt_label, "o que não tem preço")
            href = await pg.get_attribute('#route-result a:has-text("Abrir rota no Maps")', "href")
            # O Abrir rota no Maps na largura do cartão, como os botões de todos os apps; Com o recuo da parada (13 px de cada lado), da largura do
            # Simular carrinho
            w = await pg.evaluate("() => { const a = [...document.querySelectorAll('#route-result a')].find(x => /Abrir rota/.test(x.textContent)), p = a.parentElement, cs = getComputedStyle(p); return [Math.round(a.getBoundingClientRect().width), Math.round(p.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight))]; }")
            check(abs(w[0] - w[1]) <= 1, f"Abrir rota no Maps na largura do cartão ({w})")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            check(q["origin"] == [CEP + ", Brasil"] and q["destination"] == [CEP + ", Brasil"], "a rota sai de casa e volta para casa")
            check(q["waypoints"] == [f"Farmácia Azul, Rua P, 12, {CEP}|Atacado Norte, Rua F, 400, {CEP}"], f"as paradas na ordem, com o endereço ({q.get('waypoints')})")
            ops = [t.replace("\xa0", " ") for t in await pg.locator("#route-result .route-op").all_inner_texts()]
            check(len(ops) == 2 and "1 parada" in ops[0] and "sem 1 item" in ops[0] and "2 paradas · recomendado" in ops[1], f"Compare ({ops})")
            await pg.locator("#roteiro").screenshot(path=SHOTS + "/ecr-roteiro.png")
            # ver a opção de 1 parada no Compare
            await pg.click('#route-result [data-rotk="1"]')
            check(await total(pg) == "R$ 44,09" and await stops(pg) == ["Atacado Norte", "Amazon"], "Compare: 1 parada no Atacado Norte")
            txt_label1 = await pg.text_content("#route-result")
            check("Sem preço nas lojas deste roteiro" in txt_label1 and "Dipirona" in txt_label1, "avisa o que fica de fora")
            await pg.click('#route-result [data-rotk="2"]')  # de volta à recomendação
            # sem o Online no Onde (Configurações › Casa): tudo nas lojas
            await open_more(pg, "casa")
            await pg.click('#catsCfg .pick[data-v="online"]')
            await pg.wait_for_timeout(700)
            check("online" not in app.saved_config()["categorias"], f"o Online desmarcado no Onde ({app.saved_config()['categorias']})")
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(500)
            check(await total(pg) == "R$ 56,99" and "Amazon" not in await stops(pg), f"sem online: o café no Atacado Norte ({await total(pg)})")
            check("Sem limite de paradas: 3 lojas, R$ 54,99." in (await pg.text_content("#route-result")).replace("\xa0", " "), "quanto daria sem limite de paradas")
            await pg.click('#route-stops [data-v="3"]')
            await pg.wait_for_timeout(700)
            check(app.saved_config()["roteiro"]["paradas"] == 3, "3 paradas fica salvo")
            check(await total(pg) == "R$ 56,99", "com 3 paradas a economia é pouca: continua a recomendação de 2")
            note = (await pg.text_content("#route-result .i-note")).replace("\xa0", " ")
            check("Com 3 paradas a economia sobe só R$ 2,00, por isso recomendo 2 paradas." in note, f"explica a recomendação ({note})")
            # só o que está acabando
            await pg.click('#route-scope [data-v="acabando"]')
            await pg.wait_for_timeout(700)
            check(app.saved_config()["roteiro"]["escopo"] == "acabando", "escopo salvo")
            check(await stops(pg) == ["Atacado Norte"] and await total(pg) == "R$ 4,29", "Acabando: só o leite, no Atacado Norte")
            await pg.locator("#roteiro").screenshot(path=SHOTS + "/ecr-acabando.png")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
