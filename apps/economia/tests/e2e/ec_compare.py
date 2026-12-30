# EconomIA 1.5.0: Comparar preço nas Ofertas. Cada oferta tem "Comparar preço" ao lado do "Não mostrar" (os dois na mesma
# linha); tocar procura o mesmo produto nas outras lojas (busca de verdade contra as lojas falsas, sem IA) e mostra ali
# mesmo: "Mais barato em outra loja" com as lojas do mais barato para o mais caro (a mais barata marcada, com o link),
# "Menor preço entre 3 lojas" quando a oferta ganha e "Não achei em outras lojas". Enquanto procura: "Comparando…" e o
# Buscar girando; no fim, o aviso. Fica depois de recarregar. 390 px escuro e 320 px claro, nada para fora da tela.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_actions, category, check, waits, page, prod, summary


def offer(i, network, product, by, src=None, **kw):
    return dict({"id": i, "rede": network, "produto": product, "preco_oferta": by, "preco_normal": src, "tipo": "promo" if src else "preco", "tags": []}, **kw)


OFFERS = {"versao": 2, "gerado_em": "2026-11-08T10:00:00-03:00", "lista": [], "categorias": [
    category("mercados", [("merc-mercado-mar", "Mercado Mar Supermercados", 2.4), ("merc-giassi", "Giassi", 1.1)], offers=[
        offer("o-cafe", "merc-mercado-mar", "Café Pilão Tradicional 500 g", 21.9, 42.9),
        offer("o-nescau", "merc-mercado-mar", "Achocolatado Nescau 400 g", 7.99, 9.99),
        offer("o-geleia", "merc-mercado-mar", "Geleia de jabuticaba artesanal 300 g", 25.0, 30.0)])]}


def prepares(stores):
    stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café"), prod("Achocolatado em Pó Nescau 400g", 9.49, "Mercearia/Achocolatado")]
    stores.catalog["angeloni"] = [prod("Café Pilão Tradicional 500g", 23.50, "Mercearia/Café", link="/cafe-ang/p"),
                                  prod("Achocolatado em Pó Nescau 400g", 8.99, "Mercearia/Achocolatado", link="/nescau-ang/p")]


def before(S):
    S.write_json(S.OFFERS, OFFERS)


OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#deals *')) { const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""


async def txt(loc):
    return " ".join((await loc.inner_text()).replace("\xa0", " ").split())


async def compare(pg, name, tag, did_find=True):
    d = pg.locator("#deals .deal", has_text=name)
    await open_actions(d)
    await d.locator('[data-act="comparar"]').click()
    if did_find:
        await waits(pg, f"() => {{ const d = [...document.querySelectorAll('#deals .deal')].find(x => x.textContent.includes({name!r})); return d && d.querySelector('.cmp'); }}", 20000)
    else:  # Nada achado, nada aparece; espera o Comparar preço voltar
        await waits(pg, f"() => {{ const d = [...document.querySelectorAll('#deals .deal')].find(x => x.textContent.includes({name!r})), b = d && d.querySelector('[data-act=comparar]'); return b && !b.disabled && b.textContent.includes('Comparar preço'); }}", 20000)
    await waits(pg, "() => !document.getElementById('buscar').disabled")
    return d


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [], "usar_ia": False}
    with App(cfg, fetch=False, prepare=prepares, before=before) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, True), (320, False)):
                tag = f"{width} px {'escuro' if dark_tone else 'claro'}"
                if width == 320:  # cada tamanho começa sem comparação
                    app.S.write_json(app.S.COMPARISONS, {})
                b, pg = await page(p, width=width, height=844, dark_tone=dark_tone)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelector('.tabbar [data-view=\"ofertas\"]')")
                await pg.click('.tabbar [data-view="ofertas"]')
                await waits(pg, "() => document.querySelectorAll('#deals .deal').length === 3")
                coffee = pg.locator("#deals .deal", has_text="Café Pilão")
                bts = coffee.locator(".d-acts .d-btn:visible")
                check([x.strip() for x in await bts.all_inner_texts()] == ["Abrir na loja", "Ações"], f"{tag}: Abrir na loja e as Ações, fechadas (1.144.0)")
                c0, c1 = await bts.nth(0).bounding_box(), await bts.nth(1).bounding_box()
                check(abs(c0["y"] - c1["y"]) < 2 and abs(c0["height"] - 50) < 1 and abs(c1["height"] - 50) < 1, f"{tag}: os dois na mesma linha, com 50 px ({c0} e {c1})")
                await open_actions(coffee)
                check([x.strip() for x in await bts.all_inner_texts()] == ["Abrir na loja", "Ações", "Comparar preço", "Não mostrar"], f"{tag}: nas Ações, Comparar preço e Não mostrar (sem IA, sem o Vale a pena?)")
                check(await coffee.locator(".cmp").count() == 0, f"{tag}: nada comparado ainda")

                # mais barato em outra loja
                await coffee.locator('[data-act="comparar"]').click()
                await waits(pg, "() => [...document.querySelectorAll('#deals [data-act=\"comparar\"]')].some(b => b.disabled && b.textContent === 'Comparando…')"
                                 " || document.querySelector('#deals .cmp')", 5000)
                await waits(pg, "() => document.querySelector('#deals .deal .cmp')", 20000)
                await waits(pg, "() => !document.getElementById('buscar').disabled")
                block = coffee.locator(".cmp")
                check(await block.evaluate("d => d.tagName === 'DETAILS' && d.open"), f"{tag}: aberto logo depois de comparar (1.36.1)")
                check(await txt(block.locator(".cmp-t")) == "Mais barato em outra loja", f"{tag}: Mais barato em outra loja ({await txt(block.locator('.cmp-t'))})")
                chips = [await txt(x) for x in await block.locator("li").all()]
                check(chips == ["Giassi R$ 19,90", "Angeloni R$ 23,50"], f"{tag}: as lojas, da mais barata para a mais cara ({chips})")
                check(await block.locator("li").nth(0).get_attribute("class") == "barato" and await block.locator("li").nth(1).get_attribute("class") is None,
                      f"{tag}: só a mais barata marcada")
                href = await block.locator("li a.i-chip").nth(0).get_attribute("href")
                check(href and href.startswith("http") and "giassi" in href and await block.locator("li a").nth(0).get_attribute("target") == "_blank",
                      f"{tag}: cada loja abre o produto ({href})")
                color = await pg.evaluate("""() => { const tone = (name) => { const i = document.createElement('i'); i.style.color = `var(${name})`; document.body.append(i); const c = getComputedStyle(i).color; i.remove(); return c; };
                  const of = (sel) => getComputedStyle(document.querySelector(sel)).color; return [of('#deals .cmp-t'), tone('--deal'), of('.off.num'), tone('--deal-ink')]; }""")
                check(color[0] == color[1] and color[2] == color[3], f"{tag}: o aviso no vermelho das ofertas; a etiqueta, no das letras em cima do clarinho ({color})")
                check(await txt(coffee.locator('[data-act="comparar"]')) == "Comparar preço" and not await coffee.locator('[data-act="comparar"]').is_disabled(),
                      f"{tag}: o botão volta")
                await waits(pg, "() => /mais barato em Giassi/.test(document.getElementById('toast').textContent)", 5000)
                check(not await pg.locator("#toast").is_hidden(), f"{tag}: o aviso no fim ({await pg.text_content('#toast')})")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: nada para fora da tela {await pg.evaluate(OUT_MARK)}")
                await coffee.screenshot(path=f"{SHOTS}/ecc-mais-barato-{width}.png")

                # a oferta ganha
                nes = await compare(pg, "Nescau", tag)
                check(await txt(nes.locator(".cmp-t")) == "Menor preço entre 3 lojas", f"{tag}: Menor preço entre 3 lojas")
                check([await txt(x) for x in await nes.locator(".cmp li").all()] == ["Angeloni R$ 8,99", "Giassi R$ 9,49"] and await nes.locator(".cmp li.barato").count() == 0,
                      f"{tag}: as outras lojas, sem marcar")
                # nada achado
                gel = await compare(pg, "Geleia", tag, did_find=False)
                await pg.wait_for_timeout(600)
                # Sem o «Não achei em outras lojas», no cartão e no alto
                check(await gel.locator(".cmp").count() == 0 and "não achei" not in (await pg.inner_text("#v-ofertas")).lower(), f"{tag}: nada achado, nenhum texto")
                check([await txt(x) for x in await pg.locator("#deals .cmp-t").all()] == ["Mais barato em outra loja", "Menor preço entre 3 lojas"],
                      f"{tag}: cada oferta com a sua comparação")
                await pg.screenshot(path=f"{SHOTS}/ecc-ofertas-{width}.png", full_page=True)

                # fica depois de recarregar; esconder a oferta esconde a comparação junto
                await pg.reload()
                await pg.click('.tabbar [data-view="ofertas"]')
                await waits(pg, "() => document.querySelectorAll('#deals .cmp').length === 2")
                check(True, f"{tag}: as duas comparações ficam depois de recarregar (a sem nada achado, sem texto)")
                # Recolhidas, como o Comparar tamanhos da Minha lista; abrem num toque
                open_items = await pg.evaluate("() => [...document.querySelectorAll('#deals details.cmp')].map(d => d.open)")
                check(open_items == [False, False], f"{tag}: recolhidas depois de recarregar ({open_items})")
                coffee = pg.locator("#deals .deal", has_text="Café Pilão")
                check(not await coffee.locator(".cmp li").first.is_visible(), f"{tag}: as lojas escondidas")
                await coffee.locator(".cmp-t").click()
                await pg.wait_for_timeout(200)
                check(await coffee.locator(".cmp li").first.is_visible(), f"{tag}: um toque abre")
                check(app.saved_config()["lista"] == [], f"{tag}: a lista não muda")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
