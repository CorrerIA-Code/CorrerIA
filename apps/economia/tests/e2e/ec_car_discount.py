# EconomIA: Mais › Lojas › Desconto (a janela com o %, o Como, o Salvar e a pergunta de salvar), o preço com o desconto no cartão do item (o mais
# barato e o «−10%»). O carro do Roteiro saiu no 1.109.0: o guardado fica, sem chave, quadro nem conta. Lojas, preços e distâncias inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_have, open_more, category, check, waits, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-mercado-sol", "Mercado Sol", 0.8, {"endereco": "Rua A, 10"}), ("merc-atacado-norte", "Atacado Norte", 4.0, {"endereco": "Rua F, 400"})])],
    "lista": [{"produto": "Leite integral", "precos": {"merc-mercado-sol": 4.89, "merc-atacado-norte": 4.29}},
              {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}}]}


def before(S):
    S.write_json(S.OFFERS, OFFERS)


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Leite integral"}, {"produto": "Arroz 5 kg"}],
           "lojas": {"adicionar": [{"nome": "Mercado Exemplo Novo", "categoria": "mercados"}]},
           "roteiro": {"carro": {"ligado": True, "km_l": 12, "combustivel": "etanol", "litro": 6}}}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            rice = pg.locator("#wish li.item", has_text="Arroz 5 kg")
            check("Atacado Norte" in await rice.locator(".i-best").inner_text(), "sem desconto, o arroz mais barato é o do Atacado Norte")
            # ----- o desconto da loja -----
            await open_more(pg, "lojas")
            bt = (await open_have(pg, "merc-mercado-sol")).locator('[data-have-part="discount"]')
            check((await bt.inner_text()).strip() == "Pôr um desconto fixo" and await bt.locator("svg").count() == 1, "o botão do desconto, com o ícone")
            await bt.click()
            await waits(pg, "() => !!document.getElementById('discount-pcts')")
            check((await pg.text_content("#window-heading-txt")) == "Desconto fixo", "a janela Desconto fixo")
            check(await pg.locator("#discount-remove").count() == 0, "sem desconto ainda, sem o Tirar")
            # 1.123.2 / 1.127.0: cada desconto com o ícone no tamanho padrão (18 px, contorno) e botão na altura certa
            med_desc = await pg.evaluate("""() => [...document.querySelectorAll('#discount-pcts button')].map(b => {
              const s = b.querySelector('svg'), sr = s && s.getBoundingClientRect(), br = b.getBoundingClientRect();
              const cs = s && getComputedStyle(s);
              return {ok: !!s && b.scrollWidth <= b.clientWidth + 1, sw: sr ? Math.round(sr.width) : 0, sh: sr ? Math.round(sr.height) : 0, bh: Math.round(br.height), fill: cs ? cs.fill : ''};
            })""")
            check(all(m["ok"] and 14 <= m["sw"] <= 24 and 14 <= m["sh"] <= 24 and m["bh"] <= 64 and m["fill"] == "none" for m in med_desc),
                  f"cada desconto com o ícone de contorno no tamanho padrão e botão sem estourar ({med_desc})")
            await pg.click('#discount-pcts [data-pct="10"]')
            await pg.click("#window-x")
            check(not await pg.is_hidden("#leave-window"), "mudou e tocou no X: pergunta se salva")
            await pg.click("#leave-save-button")
            await pg.wait_for_selector("#window .have-form")
            check("10%" in await pg.inner_text("#window .have-form"), "a janela da loja diz o desconto")
            await pg.click("#window-x")
            await waits(pg, "() => document.getElementById('window').hidden")
            line = pg.locator('#mp-lojas .store-have[data-have="merc-mercado-sol"]')
            check("10% de desconto" in await line.inner_text(), f"com um desconto, a linha da loja diz ({await line.inner_text()})")
            await shot(pg, "desconto-lojas")
            await line.click()
            await bt.click()
            await waits(pg, "() => !!document.getElementById('discount-pcts')")
            check(await pg.get_attribute('#discount-pcts [data-pct="10"]', "aria-pressed") == "true", "abre com o 10% marcado")
            await pg.click('#discount-pcts [data-pct="outro"]')
            check(await pg.is_visible("#discount-other"), "Outro: o campo do %")
            await pg.fill("#discount-other", "80")
            await pg.click("#discount-save")
            check("de 0,5% a 50%" in await pg.text_content("#discount-error"), "fora de 0,5 a 50: diz o que vale")
            await pg.fill("#discount-other", "10")
            await pg.fill("#discount-how-to", "Cartão da loja")
            await pg.click("#discount-save")
            await pg.wait_for_selector("#window .have-form")  # a parte salva volta para o que a casa tem ali
            check("10%, Cartão da loja" in await pg.inner_text("#window .have-form"), "e o desconto aparece nela")
            await pg.click("#window-x")
            await waits(pg, "() => document.getElementById('window').hidden")
            # Também na loja posta à mão, pelo nome na aba Online: a loja posta à mão sem localização e o marketplace que a busca ainda não trouxe
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            await pg.wait_for_timeout(300)
            check(await (await open_have(pg, "mkt:amazon")).locator('[data-have-part="discount"]').count() == 1, "o marketplace que a busca não trouxe com o Desconto")
            await pg.click("#window-x")
            await waits(pg, "() => document.getElementById('window').hidden")
            new_one = pg.locator('[data-desc="nome:mercado exemplo novo"]')
            check(await new_one.count() == 1 and (await new_one.inner_text()).strip() == "Desconto", f"a loja posta à mão com o Desconto ({(await pg.inner_text('#stores-cats'))[-300:]})")
            await new_one.click()
            await waits(pg, "() => !document.getElementById('window').hidden")
            check("Mercado Exemplo Novo" in await pg.text_content("#window .hint"), "a janela com o nome da loja")
            await pg.click('#discount-pcts [data-pct="5"]')
            await pg.click("#discount-save")
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.wait_for_timeout(500)
            check((app.saved_config().get("descontos") or {}).get("nome:mercado exemplo novo", {}).get("pct") == 5, f"guardado pelo nome ({app.saved_config().get('descontos')})")
            check((await new_one.inner_text()).strip() == "Desconto 5%", "o botão diz o desconto")
            # ----- o preço com o desconto -----
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            best = (await rice.locator(".i-best").inner_text()).replace("\xa0", " ")
            check("R$ 22,41" in best and "Mercado Sol" in best and "−10%" in best, f"com 10% no Mercado Sol, o arroz sai a R$ 22,41 lá ({best})")
            # ----- O Roteiro sem o carro -----
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(400)
            requests = []
            pg.on("request", lambda r: requests.append(r.url) if "api/combustivel" in r.url else None)
            check(await pg.locator("#rotCarro, #rotCarroRow, #rotCarroOp, #rotKml, #rotLitro, #rotComb").count() == 0, "sem a chave do combustível nem o quadro dele")
            t = await pg.text_content("#v-roteiro")
            check("combustível" not in t.lower() and "Km por litro" not in t, "nada de combustível no Roteiro")
            await pg.wait_for_timeout(800)
            check(not requests and app.saved_config()["roteiro"]["carro"] == {"ligado": True, "km_l": 12, "combustivel": "etanol", "litro": 6},
                  f"o carro guardado fica, sem entrar na conta nem buscar o preço ({requests})")
            check(await pg.locator("#route-result .route-total .route-sub").count() == 1, "o total só dos produtos")
            check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), "nada passa da largura")
            await shot(pg, "desconto-roteiro-carro")
            await b.close()
    summary()


asyncio.run(main())
