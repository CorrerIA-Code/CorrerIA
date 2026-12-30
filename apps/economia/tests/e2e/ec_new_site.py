# EconomIA: a oferta de uma loja da internet com o site de menos de 6 meses ganha o Site novo em vermelho e não é o menor preço em lugar nenhum, mas
# continua na lista: nas Ofertas (por último em toda ordem, nunca o Destaque), no Comparar preço (depois das outras), no item do Agora (uma linha à
# parte, também no outro tamanho e quando é o único preço) e na escolha que a pessoa já fez. A janela da loja diz desde quando o site existe, e avisa
# quando ele é novo. 390 px escuro, 320 px claro e 1280 px claro. O registro dos sites e as lojas são de mentira.
import asyncio
from datetime import datetime, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, waits, close_dialog, page, summary, shot

DAY = (datetime.now() - timedelta(days=20)).strftime("%Y-%m-%d")
BR = f"{DAY[8:]}/{DAY[5:7]}/{DAY[:4]}"
NETWORKS = [("onli-loja-novinha", "Loja Novinha", None), ("onli-loja-antiga", "Loja Antiga", None)]
OFFERS = {"versao": 2, "gerado_em": datetime.now().strftime("%Y-%m-%dT08:00:00-03:00"), "lista": [
    {"produto": "Café Solar 500 g", "precos": {"merc-solaris": {"preco": 21.9, "obs": ""}, "onli-loja-novinha": {"preco": 6.9, "frete": 3, "prazo_dias": 5},
                                               "onli-loja-antiga": {"preco": 18.5, "frete": 0, "prazo_dias": 3}}, "melhor": "onli-loja-novinha",
     "base": {"quantidade": 0.5, "unidade": "kg"}, "links": {"onli-loja-novinha": "https://www.lojanovinha.com.br/cafe", "onli-loja-antiga": "https://lojaantiga.com.br/cafe"},
     "tamanhos": [{"rede": "onli-loja-novinha", "quantidade": 1, "preco": 11, "frete": 3, "prazo_dias": 5, "fonte": "https://www.lojanovinha.com.br/cafe-1kg"}]},
    {"produto": "Fone Azul", "precos": {"onli-loja-novinha": {"preco": 19.9, "frete": None}}, "melhor": "onli-loja-novinha",
     "links": {"onli-loja-novinha": "https://www.lojanovinha.com.br/fone"}},
    {"produto": "Panela Lume 20 cm", "precos": {"merc-solaris": {"preco": 80, "obs": ""}, "onli-loja-novinha": {"preco": 30, "frete": 0}}, "melhor": "onli-loja-novinha",
     "links": {"onli-loja-novinha": "https://www.lojanovinha.com.br/panela"}}],
    "categorias": [category("mercados", [("merc-solaris", "Mercado Solaris", 1.1)]), category("online", NETWORKS, offers=[
        {"id": "o-tv", "rede": "onli-loja-novinha", "produto": "TV Lume 50 polegadas", "preco_oferta": 499, "preco_normal": 2999, "tipo": "promo", "tags": [],
         "fonte": "https://www.lojanovinha.com.br/tv"},
        {"id": "o-som", "rede": "onli-loja-antiga", "produto": "Caixa de som Neblina", "preco_oferta": 899, "preco_normal": 999, "tipo": "promo", "tags": [],
         "fonte": "https://lojaantiga.com.br/som"}])]}
PRICES = [{"loja": "Loja Novinha", "preco": 199, "equivale": 199, "online": True, "fonte": "https://www.lojanovinha.com.br/som"},
          {"loja": "Loja Surpresa", "preco": 599, "equivale": 599, "online": True, "fonte": "https://lojasurpresa.com/som"},
          {"loja": "Loja da Ana", "preco": 799, "equivale": 799, "online": True, "fonte": "https://www.google.com/shopping/product/1"},
          {"loja": "Mercado Solaris", "preco": 950, "equivale": 950}]
COMPARED = {"o-som": {"em": datetime.now().strftime("%Y-%m-%dT12:00:00+00:00"), "produto": "Caixa de som Neblina", "preco": 899, "precos": PRICES},
             "o-tv": {"em": datetime.now().strftime("%Y-%m-%dT12:00:00+00:00"), "produto": "TV Lume 50 polegadas", "preco": 499, "precos": [
                 {"loja": "Loja Antiga", "preco": 2500, "equivale": 2500, "online": True, "fonte": "https://lojaantiga.com.br/tv"}]}}
OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#deals *, #wish *, #window .window, #window-body *')) { const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""
RED = """e => { const p = document.createElement('i'); p.style.color = 'var(--deal-ink)'; document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return getComputedStyle(e).color === c; }"""


def prepares(stores):
    stores.sites.update({"lojanovinha.com.br": DAY, "lojaantiga.com.br": "2009-03-15", "lojasurpresa.com": DAY})


def before(S):
    S.write_json(S.SITES_SINCE, {"lojanovinha.com.br": {"desde": DAY, "em": S.today_br()}, "lojaantiga.com.br": {"desde": "2009-03-15", "em": S.today_br()}})
    S.write_json(S.OFFERS, OFFERS)
    S.write_json(S.COMPARISONS, COMPARED)


async def txt(loc):
    return " ".join((await loc.inner_text()).replace("\xa0", " ").split())


async def goes(pg, screen, width):
    await pg.click(f'.tabbar [data-view="{screen}"]' if width < 1000 else f'#sidebar [data-lado="{screen}"]')


async def open_store(pg, offer, store):
    await pg.locator(f'#deals [data-oferta="{offer}"] .cmp button', has_text=store).click()
    await waits(pg, "() => !/Vendo desde quando/.test(document.getElementById('window-body').textContent)")
    return await txt(pg.locator("#window-body"))


async def main():
    # a pessoa já tinha escolhido a Loja Novinha para a panela, antes de o app saber que o site é novo
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "usar_ia": False, "lista": [
        {"produto": "Café Solar 500 g"}, {"produto": "Fone Azul"}, {"produto": "Panela Lume 20 cm", "escolha": {"rede": "onli-loja-novinha"}}]}
    with App(cfg, fetch=False, prepare=prepares, before=before, service_list=True) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, True), (320, False), (1280, False)):
                tag = f"{width} px {'escuro' if dark_tone else 'claro'}"
                g = app.S.read_json(app.S.SITES_SINCE, {})
                g.pop("lojasurpresa.com", None)
                app.S.write_json(app.S.SITES_SINCE, g)
                b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=width < 1000)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish .item').length === 3")
                # o Agora
                coffee, phone_num, pot = [pg.locator("#wish .item", has_text=n) for n in ("Café Solar", "Fone Azul", "Panela Lume")]
                check("R$ 18,50" in await txt(coffee.locator(".i-best")) and "Loja Antiga" in await txt(coffee.locator(".i-best")), f"{tag}: o mais barato é o do site antigo ({await txt(coffee.locator('.i-best'))})")
                rows = [await txt(x) for x in await coffee.locator(".i-aside").all()]
                check(rows == [f"Loja Novinha · R$ 9,90 com frete Site novo existe desde {BR}: confira a loja antes de comprar",
                                 f"Loja Novinha · 1 kg · R$ 14,00 com frete Site novo existe desde {BR}: confira a loja antes de comprar"], f"{tag}: o do site novo continua no item, à parte, nos dois tamanhos ({rows})")
                check("Sem preço" in await txt(phone_num.locator(".i-best")) and "Loja Novinha · R$ 19,90 + frete Site novo" in await txt(phone_num), f"{tag}: o único preço é de um site novo ({await txt(phone_num)})")
                check("Sua escolha" in await txt(pot.locator(".i-best")) and "Site novo" in await txt(pot.locator(".i-best")), f"{tag}: a escolha da pessoa vale, com a etiqueta ({await txt(pot.locator('.i-best'))})")
                check(await coffee.locator(".chip.deal").first.evaluate(RED), f"{tag}: a etiqueta é vermelha")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: o Agora cabe {await pg.evaluate(OUT_MARK)}")
                await coffee.evaluate("e => e.scrollIntoView({block: 'start'})")
                await pg.wait_for_timeout(200)
                await shot(pg, f"sn-agora-{width}")

                # as Ofertas: por último em toda ordem, e o Destaque é outro
                await goes(pg, "ofertas", width)
                await pg.click('#cats [data-cat="online"]')
                await waits(pg, "() => document.querySelectorAll('#deals li.deal').length === 2")
                check("Caixa de som" in await txt(pg.locator("#sumTopS")), f"{tag}: o Destaque não é o do site novo ({await txt(pg.locator('#sumTopS'))})")
                for order in ("voce", "desconto", "preco"):
                    if not await pg.locator(f'#of-order [data-ord="{order}"]').count():
                        await pg.click("#of-order-l")
                    await pg.click(f'#of-order [data-ord="{order}"]')
                    ids = await pg.locator("#deals li.deal").evaluate_all("ls => ls.map(l => l.dataset.oferta)")
                    check(ids == ["o-som", "o-tv"], f"{tag}: por último na ordem {order} ({ids})")
                tv = pg.locator('#deals [data-oferta="o-tv"]')
                check((await txt(tv.locator(".d-meta"))).startswith("Loja Novinha Site novo") and not await tv.locator(".why").count(), f"{tag}: a etiqueta na oferta, sem elogio ao desconto ({await txt(tv.locator('.d-txt'))})")
                check(await txt(tv.locator(".cmp-t")) == "Preço em outra loja" and await txt(pg.locator('#deals [data-oferta="o-som"] .cmp-t')) == "Mais barato em 2 lojas",
                      f"{tag}: o título do Comparar preço ({await txt(tv.locator('.cmp-t'))})")
                sound = pg.locator('#deals [data-oferta="o-som"]')
                await sound.locator(".cmp-t").click()
                lis = [await txt(x) for x in await sound.locator(".cmp li").all()]
                check(lis == ["Loja Surpresa R$ 599,00", "Loja da Ana R$ 799,00", "Mercado Solaris R$ 950,00", "Loja Novinha R$ 199,00 Site novo"], f"{tag}: a do site novo por último, com a etiqueta ({lis})")
                check([await txt(x) for x in await sound.locator(".cmp li.cheap").all()] == lis[:2], f"{tag}: e sem o destaque do barato")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: as Ofertas cabem {await pg.evaluate(OUT_MARK)}")
                await sound.evaluate("e => e.scrollIntoView({block: 'start'})")
                await pg.wait_for_timeout(200)
                await shot(pg, f"sn-ofertas-{width}")

                # a janela da loja
                body = await open_store(pg, "o-som", "Loja Novinha")
                check(body == f"Caixa de som Neblina R$ 199,00 Site da loja Existe desde {BR} Site novo lojanovinha.com.br Tem menos de 6 meses. Confira bem a loja antes de comprar. Abrir na loja",
                      f"{tag}: a janela avisa do site novo ({body})")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: a janela cabe {await pg.evaluate(OUT_MARK)}")
                check(await pg.locator("#window-body .window-heading svg > *").count() > 0, f"{tag}: o título do campo tem o ícone")
                await pg.wait_for_timeout(200)
                await shot(pg, f"sn-janela-{width}")
                await close_dialog(pg)
                body = await open_store(pg, "o-som", "Loja da Ana")
                check(body == "Caixa de som Neblina R$ 799,00 Não consegui saber desde quando o site dessa loja existe. Abrir na loja", f"{tag}: sem o site da loja, diz ({body})")
                await shot(pg, f"sn-naosei-{width}")
                await close_dialog(pg)
                # a que o app ainda não conhecia: a janela descobre, e a etiqueta aparece na hora
                body = await open_store(pg, "o-som", "Loja Surpresa")
                check("Tem menos de 6 meses" in body, f"{tag}: descobriu agora ({body})")
                await close_dialog(pg)
                await waits(pg, """() => document.querySelectorAll('#deals [data-oferta="o-som"] .cmp .chip.deal').length === 2""")
                check(await txt(sound.locator(".cmp-t")) == "Mais barato em outra loja", f"{tag}: e deixa de ser a mais barata ({await txt(sound.locator('.cmp-t'))})")
                await pg.locator('#deals [data-oferta="o-tv"] .cmp-t').click()
                body = await open_store(pg, "o-tv", "Loja Antiga")
                check(body == "TV Lume 50 polegadas R$ 2.500,00 Site da loja Existe desde 15/03/2009 lojaantiga.com.br Abrir na loja", f"{tag}: o site antigo ({body})")
                await shot(pg, f"sn-antigo-{width}")
                await close_dialog(pg)

                if width == 390:  # o registro fora do ar: diz e tenta de novo
                    await pg.route("**/api/site-da-loja", lambda r: r.abort())
                    await pg.locator('#deals [data-oferta="o-tv"] .cmp button').click()
                    await waits(pg, "() => document.querySelector('#window-body .hint.err')")
                    check([await txt(x) for x in await pg.locator("#window-body .window-actions > *").all()] == ["Tentar de novo", "Abrir na loja"], f"{tag}: com erro, o Tentar de novo")
                    await pg.unroute("**/api/site-da-loja")
                    await pg.click('#window-body [data-ra="de-novo"]')
                    await waits(pg, "() => document.querySelector('#window-body .window-field')")
                    check("Existe desde 15/03/2009" in await txt(pg.locator("#window-body")), f"{tag}: e agora respondeu")
                    await close_dialog(pg)
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
