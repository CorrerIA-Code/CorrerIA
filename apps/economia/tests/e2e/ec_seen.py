# EconomIA: o preço que não veio na última busca diz o dia em que foi visto («visto em 21/12»), em letra pequena, em cada lugar que mostra o preço: o
# mais barato, as outras opções, os tamanhos, o à parte, a sua escolha, a lista resumida e o Roteiro; o da última busca não diz nada. Em Mais ›
# Lojas, a que não responde há duas buscas ou mais: «Sem resposta desde 20/12», também o marketplace; a desmarcada e a que falhou uma vez só, não.
# 390 px escuro, 320 px claro e 1280 px claro.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, waits, close_dialog, page, summary, shot

SEARCH = "2026-12-22T13:00:00+00:00"
D20, D21 = "2026-12-20T13:00:00+00:00", "2026-12-21T13:00:00+00:00"


def seen_items(**at):
    return {{"solaris": "merc-solaris", "lume": "merc-lume", "aurora": "merc-aurora", "amazon": "onli-amazon"}[r]: {"em": x, "via": "site"} for r, x in at.items()}


OFFERS = {"versao": 2, "gerado_em": SEARCH, "categorias": [
    category("mercados", [("merc-solaris", "Mercado Solaris", 0.8, {"endereco": "Rua das Flores, 10", "horario": "Aberto até 22:00"}), ("merc-lume", "Mercado Lume", 1.2, {"endereco": "Rua das Rosas, 20"}),
                           ("merc-aurora", "Mercado Aurora", 1.9, {"endereco": "Rua dos Lírios, 30"}), ("merc-brisa", "Mercado Brisa", 2.0)]),
    category("online", [("onli-amazon", "Amazon", None)])],
    "lista": [
        {"produto": "Café Solar 500 g", "base": {"quantidade": 0.5, "unidade": "kg"}, "precos": {"merc-solaris": 18.5, "merc-lume": 17.9, "onli-amazon": {"preco": 19.0, "frete": 5.0, "prazo_dias": 2}},
         "tamanhos": [{"rede": "merc-aurora", "quantidade": 0.25, "preco": 9.9}],
         "vistos": seen_items(solaris=SEARCH, lume=D21, amazon=D20, aurora=D21)},
        {"produto": "Leite integral 1 L", "base": {"quantidade": 1, "unidade": "L"}, "precos": {"merc-solaris": 5.2, "merc-lume": 5.6}, "vistos": seen_items(solaris=SEARCH, lume=SEARCH)},
        {"produto": "Sabão em pó Flor 1 kg", "precos": {"merc-solaris": 14.0, "merc-lume": 9.0, "merc-aurora": 15.0}, "a_parte": {"merc-lume": "tamanho"},
         "vistos": seen_items(solaris=SEARCH, lume=D21, aurora=D20)}]}
ITEM_LIST = [{"produto": "Café Solar 500 g"}, {"produto": "Leite integral 1 L"}, {"produto": "Sabão em pó Flor 1 kg", "escolha": {"rede": "merc-aurora", "q": None, "obs": ""}}]


def change(times, since="2026-12-20"):
    return {"desde": since, "vezes": times, "em": "2026-12-22"}


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    S.write_secrets({"serpapi": {"key": "k"}, "shopee": {"app_id": "1", "secret": "s"}})  # o preço dos marketplaces vem pela API
    S.write_json(S.SILENT_FILE, {"mercado lume": change(3), "mercado aurora": change(1), "mercado brisa": change(4), "amazon": change(2, "2026-12-19"), "shopee": change(2)})


CARD_ITEM = """(i) => { const li = document.querySelectorAll('#wish li.item')[i], t = (e) => e ? e.textContent.replace(/\\s+/g, ' ').trim() : null;
  const v = (q) => [...li.querySelectorAll(q)].map(t);
  return {melhor: v('.i-best .i-watched'), outras: v('.i-others li').map((x) => x), tamanhos: v('.size-list li'), aparte: v('.i-aside'), linha: v('.i-mini-v small')}; }"""
OUT_MARK = """(raiz) => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll(raiz + ' *')) { const r = e.getBoundingClientRect(); if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""
STORES = """() => Object.fromEntries([...document.querySelectorAll('#stores-cats li.row')].map((l) => [l.querySelector('.r-name').textContent.trim(), [...l.querySelectorAll('.r-price > *')].map((x) => x.textContent.trim())]))"""


async def goes(pg, screen, width):
    await pg.click(f'.tabbar [data-view="{screen}"]' if width < 1000 else f'#sidebar .side-nav [data-lado="{screen}"]')


async def one_width(app, p, width, dark_tone):
    b, pg = await page(p, width=width, height=844, dark_tone=dark_tone, tap=width < 1000, open_items=True)
    await pg.goto(app.url)
    await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 3")
    await pg.evaluate("() => document.querySelectorAll('#wish details.i-detail').forEach((d) => { d.open = true; })")
    coffee = await pg.evaluate(CARD_ITEM, 0)
    check(coffee["melhor"] == ["visto em 21/12"], f"{width} px: o mais barato veio ontem, e diz ({coffee['melhor']})")
    check(any("Mercado Solaris" in x and "visto" not in x for x in coffee["outras"]) and any("Amazon" in x and "c/ frete" in x and "visto em 20/12" in x for x in coffee["outras"]),
          f"{width} px: nas outras opções, só o que não veio na última ({coffee['outras']})")
    check(any("Mercado Aurora" in x and "visto em 21/12" in x for x in coffee["tamanhos"]) and any("Mercado Solaris" in x and "visto" not in x for x in coffee["tamanhos"]),
          f"{width} px: no Comparar tamanhos, também a loja que só tem outro tamanho ({coffee['tamanhos']})")
    milk = await pg.evaluate(CARD_ITEM, 1)
    check(not milk["melhor"] and not any("visto" in x for x in milk["outras"]), f"{width} px: tudo da última busca: nada escrito ({milk})")
    soap = await pg.evaluate(CARD_ITEM, 2)
    check(soap["melhor"] == ["visto em 20/12"] and any("visto em 21/12" in x for x in soap["aparte"]), f"{width} px: na sua escolha e no preço à parte ({soap})")
    letter = await pg.evaluate("""() => { const e = document.querySelector('#wish .i-watched'), c = getComputedStyle(e), r = document.createElement('i'); r.style.color = 'var(--muted)'; e.append(r);
      const m = getComputedStyle(r).color; r.remove(); return [c.fontSize, c.fontWeight, c.color === m, c.whiteSpace]; }""")
    check(letter == ["12px", "400", True, "nowrap"], f"{width} px: letra pequena e cinza, numa linha só ({letter})")
    check(await pg.evaluate(OUT_MARK, "#wish") == [], f"{width} px: nada passa da tela na lista ({await pg.evaluate(OUT_MARK, '#wish')})")
    await pg.evaluate("() => { document.querySelectorAll('#wish details.i-actions-detail').forEach((d) => d.remove()); document.querySelector('#wish li.item').scrollIntoView({block: 'start'}); scrollBy(0, -130); }")
    await shot(pg, f"visto-lista-{width}")
    return b, pg


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": ITEM_LIST, "online": {"marketplaces": ["amazon", "mercadolivre", "shopee"]}, "lojas": {"ignorar": ["merc-brisa"]}, "usar_ia": False}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, True), (320, False), (1280, False)):
                b, pg = await one_width(app, p, width, dark_tone)
                # a lista resumida: a linha do item tem o preço, a loja e o dia
                await pg.click('#vis-list [data-vis="resumida"]')
                await waits(pg, "() => document.querySelectorAll('#wish li.item.mini').length === 3")
                rows = [(await pg.evaluate(CARD_ITEM, i))["linha"] for i in range(3)]
                check([x[1:] for x in rows] == [["visto em 21/12"], [], ["visto em 20/12"]], f"{width} px: na resumida, o dia embaixo da loja ({rows})")
                check(await pg.evaluate(OUT_MARK, "#wish") == [], f"{width} px: nada passa da tela na resumida")
                await shot(pg, f"visto-resumida-{width}")
                # marcando vários (Selecionar), a linha também diz o dia
                await pg.click("#selBtn")
                await waits(pg, "() => document.querySelectorAll('#wish li.item.sel').length === 3")
                mark = await pg.evaluate("() => [...document.querySelectorAll('#wish li.item.sel')].map((l) => [...l.querySelectorAll('.i-mini-v .i-watched')].map((x) => x.textContent))")
                check(mark == [["visto em 21/12"], [], ["visto em 20/12"]] and await pg.evaluate(OUT_MARK, "#wish") == [], f"{width} px: no Selecionar, o dia embaixo da loja ({mark})")
                await pg.click("#sel-end")
                await waits(pg, "() => !document.querySelector('#wish li.item.sel')")
                await pg.click('#vis-list [data-vis="completa"]')
                # o Roteiro
                await goes(pg, "roteiro", width)
                await waits(pg, "() => document.querySelector('#route-result .stop')")
                label_text = await pg.evaluate("() => [...document.querySelectorAll('#route-result .stop ul li')].map((l) => l.textContent.replace(/\\s+/g, ' ').trim())")
                check(any(x.startswith("Café Solar 500 g") and "visto em 21/12" in x for x in label_text) and any(x.startswith("Leite") and "visto" not in x for x in label_text), f"{width} px: no Roteiro ({label_text})")
                check(await pg.evaluate(OUT_MARK, "#route-result") == [], f"{width} px: nada passa da tela no Roteiro")
                await pg.evaluate("() => document.querySelector('#route-result .stops').scrollIntoView({block: 'center'})")
                await shot(pg, f"visto-roteiro-{width}")
                # o Comprar agora de uma parada
                for store, has in (("merc-aurora", {"Sabão em pó Flor 1 kg": ["visto em 20/12"]}), ("merc-solaris", {"Leite integral 1 L": []}), ("merc-lume", {"Café Solar 500 g": ["visto em 21/12"]})):
                    if not await pg.locator(f'[data-comprar="{store}"]').count():
                        continue
                    await pg.click(f'[data-comprar="{store}"]')
                    await waits(pg, "() => document.querySelector('#purchase-list .purchase-l')")
                    ls = await pg.evaluate("() => Object.fromEntries([...document.querySelectorAll('#purchase-list .purchase-l')].map((l) => [l.querySelector('.purchase-t b').textContent, [...l.querySelectorAll('.i-watched')].map((x) => x.textContent)]))")
                    check(all(ls.get(n) == d for n, d in has.items()) and await pg.evaluate(OUT_MARK, "#window .window") == [], f"{width} px: no Comprar agora de {store}, o dia embaixo do nome ({ls})")
                    await shot(pg, f"visto-comprar-{store}-{width}")
                    await close_dialog(pg)
                # os itens no Relatório: o mais barato de cada um (o do sabão veio na última busca)
                await open_more(pg, "relatorio", width >= 1000)
                if not await pg.is_checked("#report-items"):
                    await pg.locator("#report-items").evaluate("(x) => x.click()")
                await waits(pg, "() => document.querySelectorAll('#report-body .report-list li').length === 3")
                rel = await pg.evaluate("() => [...document.querySelectorAll('#report-body .report-list li')].map((l) => [...l.querySelectorAll('.i-watched')].map((x) => x.textContent))")
                check(sorted(map(tuple, rel)) == [(), (), ("visto em 21/12",)] and await pg.evaluate(OUT_MARK, "#report-body") == [], f"{width} px: no Relatório, o dia embaixo da loja ({rel})")
                await pg.evaluate("() => document.querySelector('#report-body .report-list').scrollIntoView({block: 'center'})")
                await shot(pg, f"visto-relatorio-{width}")
                # Mais › Lojas
                await open_more(pg, "lojas", width >= 1000)
                await waits(pg, "() => document.querySelectorAll('#stores-cats li.row').length > 2")
                ls = await pg.evaluate(STORES)
                check(ls["Mercado Lume"] == ["Sem resposta desde 20/12"], f"{width} px: a loja que parou ({ls['Mercado Lume']})")
                check(not any("Sem resposta" in x for n in ("Mercado Solaris", "Mercado Aurora", "Mercado Brisa") for x in ls[n]), f"{width} px: a que respondeu, a que falhou uma vez e a desmarcada, não ({ls})")
                color = await pg.evaluate("() => { const c = document.querySelector('#stores-cats .r-price .chip'); return c.className; }")
                check(color == "chip warn", f"{width} px: com a cor de aviso das outras ({color})")
                check(await pg.evaluate(OUT_MARK, "#mp-lojas") == [], f"{width} px: nada passa da tela nas Lojas ({await pg.evaluate(OUT_MARK, '#mp-lojas')})")
                await pg.evaluate("() => document.querySelector('#stores-cats .group').scrollIntoView({block: 'center'})")
                await shot(pg, f"visto-lojas-{width}")
                await pg.click('#stores-tabs [data-loja-aba="online"]')
                ls = await pg.evaluate(STORES)
                check(ls["Amazon"] == ["Sem resposta desde 19/12"] and ls["Shopee"] == ["Sem resposta desde 20/12"], f"{width} px: também o marketplace, achado ou não na última busca ({ls})")
                check(not any("Sem resposta" in x for x in ls["Mercado Livre"]), f"{width} px: o que respondeu, não ({ls['Mercado Livre']})")
                check(not pg.errors, f"{width} px: sem erro na página ({pg.errors[:2]})")
                await b.close()


asyncio.run(main())
summary()
