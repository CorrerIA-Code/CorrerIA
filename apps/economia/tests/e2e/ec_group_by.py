# EconomIA: Minha lista › Agrupar por Nenhum (a ordem de sempre), Onde comprar (o setor de cada item, com mais de um setor ligado) e Loja (onde está
# o preço escolhido; sem preço no fim), numa barra só, do mesmo tamanho; cada grupo com o ícone, o nome e quantos, que fecha pelo nome; o título
# fecha o bloco; o aparelho lembra.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, waits, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)]),
                          category("farmacias", [("farm-sol", "Farmácia Sol", 1.5)])],
           "lista": [{"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
                     {"produto": "Café torrado em grãos", "precos": {"merc-mercado-sol": 81.9, "merc-atacado-norte": 95.8}},
                     {"produto": "Feijão preto 1 kg", "precos": {"merc-atacado-norte": 8.9, "merc-mercado-sol": 9.5}},
                     {"produto": "Enxaguante bucal", "precos": {"farm-sol": 59.9}}]}

# O cartão do alto da lista (#list-upper) com a cara do cartão da lista (o .panel): o fundo, a borda e os cantos; a linha e as escolhas (aberto)
# dentro dele; do cartão ao ícone de 18 px, o respiro do .panel (no alto e do lado). O .panel tem 18 px também no celular; ao lado, o ícone continua
# no respiro do .panel; no alto, os 4 px do cartão (50 px fechado, o pedido da 1.108.0) mais os 11 px da linha de 40 px
CARD_ITEM = """() => { const c = document.getElementById('list-upper'), s = getComputedStyle(c), p = getComputedStyle(document.querySelector('section[aria-labelledby="h-lista"]'));
  const r = c.getBoundingClientRect(), dentro = [...c.querySelectorAll('#list-grouping-l, .grouping-seg')].every(e => { const b = e.getBoundingClientRect(); return b.top >= r.top && b.bottom <= r.bottom && b.left >= r.left && b.right <= r.right; });
  const ic = c.querySelector('.grouping-l svg').getBoundingClientRect(), resp = parseFloat(p.paddingTop), bw = parseFloat(s.borderTopWidth);
  return {cara: s.backgroundColor === p.backgroundColor && s.borderTopWidth === p.borderTopWidth && s.borderTopStyle === p.borderTopStyle && s.borderTopColor === p.borderTopColor && s.borderTopLeftRadius === p.borderTopLeftRadius,
          dentro: dentro, respiro: Math.abs(ic.top - r.top - bw - parseFloat(s.paddingTop) - 11) < 1.5 && Math.abs(ic.left - r.left - bw - resp) < 1.5, alto: Math.round(r.height)}; }"""
GROUPS = "() => [...document.querySelectorAll('#wish > li.wish-grp')].map(g => [g.querySelector('b').textContent, g.querySelector('.grp-n').textContent, [...g.querySelectorAll(':scope > .grp-items > li .i-prod')].map(p => p.textContent)])"  # Os itens dentro do cartão do grupo


TOP_EDGE = """(id) => { const e = document.getElementById(id), v = e.querySelector('.grouping-val');
  return [e.classList.contains('is-closed'), e.querySelector('.grouping-l').getAttribute('aria-expanded'), v && !v.hidden ? v.textContent.trim() : '']; }"""


async def lists_top(pg, pc):
    """O Agrupar por e o Ver como da Minha lista, o Agrupar por da Reposição e o Filtros das Lojas: fechado, aria-expanded e o escolhido."""
    end = {}
    await pg.click('#sidebar [data-lado="lista"]' if pc else '.tabbar [data-view="lista"]')
    await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 5")
    end["lista"], end["ver"] = await pg.evaluate(TOP_EDGE, "list-grouping"), await pg.evaluate(TOP_EDGE, "vis-list")
    end["alto"] = await pg.evaluate("Math.round(document.querySelector('#wish > li.wish-grp').getBoundingClientRect().top - document.getElementById('list-upper').getBoundingClientRect().top)")
    end["linhas"] = await pg.evaluate("[...document.querySelectorAll('#list-upper .grouping-l')].map((e) => Math.round(e.getBoundingClientRect().height))")
    # em 320 px, a contagem quebra a linha: o botão de baixo fica à direita, como os de cima
    end["fim"] = await pg.evaluate("""() => { const b = document.querySelector('.list-bar').getBoundingClientRect(), v = [...document.querySelectorAll('.list-bar > button')].filter((x) => x.getClientRects().length);
      return Math.round(b.right - v[v.length - 1].getBoundingClientRect().right); }""")
    if not pc:
        await shot(pg, "alto-das-listas")
    await open_more(pg, "reposicao", pc)
    await waits(pg, "() => document.querySelectorAll('#restock-items .hist-row').length === 1")
    end["rep"] = await pg.evaluate(TOP_EDGE, "restock-grouping")
    await open_more(pg, "lojas", pc)
    await waits(pg, "() => document.getElementById('stores-filters-l').getClientRects().length > 0")
    end["lojas"] = await pg.evaluate(TOP_EDGE, "stores-filters")
    return end


async def first_time(p, app):
    """Na primeira vez, fechados no celular, com o escolhido ao lado do nome (a lista começa logo embaixo das duas linhas); no computador, abertos.
    Depois, vale o que o aparelho lembra."""
    closed = {"lista": [True, "false", "· Onde comprar"], "ver": [True, "false", "· Completa"], "rep": [True, "false", "· Categoria"], "lojas": [True, "false", "· Todas"]}
    open_items = {k: [False, "true", ""] for k in closed}
    for w, pc, is_born in ((390, False, closed), (320, False, closed), (1280, True, open_items)):
        b, pg = await page(p, w, 844, group=None, top_edge=False, tap=not pc)
        await pg.goto(app.url)
        await waits(pg, "() => !document.querySelector('.tabbar, #sidebar').closest('[hidden]')")
        a = await lists_top(pg, pc)
        top_edge, rows, end = a.pop("alto"), a.pop("linhas"), a.pop("fim")
        check(rows == [40, 40] and end <= 2, f"{w}: o nome do Agrupar por e o do Ver como numa linha só, e os botões da contagem à direita ({rows}, {end})")
        check(a == is_born, f"{w}: na primeira vez, {'abertos' if pc else 'fechados, com o escolhido ao lado'} ({a})")
        if not pc:
            check(top_edge <= (160 if w == 390 else 200), f"{w}: a lista começa logo embaixo das duas linhas fechadas ({top_edge} px do cartão ao primeiro grupo)")
        # o toque no título vale daí para a frente, também depois de abrir o app de novo
        await pg.click("#stores-filters-l")
        await open_more(pg, "reposicao", pc)
        await pg.click("#restock-grouping-l")
        await pg.click('#sidebar [data-lado="lista"]' if pc else '.tabbar [data-view="lista"]')
        await pg.click("#list-grouping-l")
        await pg.click("#list-see-l")
        await pg.reload()
        await waits(pg, "() => !document.querySelector('.tabbar, #sidebar').closest('[hidden]')")
        a = await lists_top(pg, pc)
        for x in ("alto", "linhas", "fim"):
            a.pop(x)
        check(a == (closed if pc else open_items), f"{w}: depois do toque, o aparelho lembra ({a})")
        await b.close()


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "reposicao": [{"id": "aaaa1", "nome": "Sabão Coral", "cada": 30, "unidade": "dia", "desde": "2099-01-01"}],
           "lista": [{"produto": "Arroz 5 kg"}, {"produto": "Café torrado em grãos", "escolha": {"rede": "merc-mercado-sol", "q": None, "obs": ""}},
                     {"produto": "Feijão preto 1 kg"}, {"produto": "Enxaguante bucal"}, {"produto": "Bolacha recheada"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            for w, dark_tone in ((390, True), (320, False)):
                b, pg = await page(p, w, 844, dark_tone=dark_tone, group=None)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                ops = [t.strip() for t in await pg.locator("#list-grouping .grouping-seg button").all_inner_texts()]
                # De início, a que mais ajuda (Onde comprar); o Nenhum por último
                check(ops == ["Onde comprar", "Loja", "Nenhum"], f"{w}: Onde comprar, Loja e Nenhum ({ops})")
                check(await pg.get_attribute('#list-grouping [data-agrupar="setor"]', "aria-pressed") == "true" and await pg.locator("#wish > li.wish-grp").count() >= 1, f"{w}: por Onde comprar de início")
                fs = await pg.evaluate("(() => { const e = document.querySelector('#list-grouping .grouping-l'); const r = e.getBoundingClientRect(); return [getComputedStyle(e).fontSize, Math.round(r.height)]; })()")
                check(fs == ["15px", 40], f"{w}: a linha do Agrupar por, 15 px e 40 px ({fs})")
                # Num cartão com o fundo, a borda e os cantos dos cartões do app; as escolhas dentro dele
                cart = await pg.evaluate(CARD_ITEM)
                check(cart["cara"] and cart["dentro"] and cart["respiro"], f"{w}: o Agrupar por num cartão do app, as escolhas dentro ({cart})")
                cx = await pg.evaluate("[...document.querySelectorAll('#list-grouping .grouping-seg button')].map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.top)]; })")
                check(len({c[0] for c in cx}) == 1 and len({c[1] for c in cx}) == 1, f"{w}: numa linha, do mesmo tamanho ({cx})")
                # Onde comprar
                await pg.click('#list-grouping [data-agrupar="setor"]')
                await pg.wait_for_timeout(300)
                gs = await pg.evaluate(GROUPS)
                check([g[0] for g in gs] == ["Mercado", "Farmácia", "Qualquer lugar"] and gs[1][2] == ["Enxaguante bucal"] and gs[2][2] == ["Bolacha recheada"],
                      f"{w}: Onde comprar: Mercado, Farmácia e, sem setor, Qualquer lugar ({gs})")
                check(gs[0][1] == "3 itens" and gs[1][1] == "1 item", f"{w}: quantos no título")
                # Loja: a sua escolha vale (o café no Mercado Sol); o mais cheio primeiro; sem preço no fim
                await pg.click('#list-grouping [data-agrupar="loja"]')
                await pg.wait_for_timeout(300)
                gs = await pg.evaluate(GROUPS)
                check([g[0] for g in gs] == ["Atacado Norte", "Farmácia Sol", "Mercado Sol", "Sem preço"] and sorted(gs[0][2]) == ["Arroz 5 kg", "Feijão preto 1 kg"] and gs[2][2] == ["Café torrado em grãos"],
                      f"{w}: Loja: a sua escolha vale, o mais cheio primeiro e sem preço no fim ({gs})")
                check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: nada passa da largura")
                # Cada grupo é um cartão, com o título dentro
                check(await pg.evaluate("(g => { const c = getComputedStyle(g); return c.borderTopStyle !== 'none' && parseFloat(c.borderTopLeftRadius) > 0 && !!g.querySelector(':scope > .grp-h') && !!g.querySelector(':scope > .grp-items'); })(document.querySelector('#wish > li.wish-grp'))"),
                      f"{w}: cada grupo é um cartão, com o título e os itens dentro")
                await shot(pg, f"agrupar-loja-{w}")
                # um grupo fecha pelo nome
                await pg.locator("#wish > li.wish-grp .grp-h").first.click()
                await pg.wait_for_timeout(300)
                gs = await pg.evaluate(GROUPS)
                check(gs[0][2] == [] and await pg.get_attribute("#wish > li.wish-grp:first-child .grp-h", "aria-expanded") == "false", f"{w}: o grupo fecha pelo nome")
                # o bloco fecha pelo título, com o escolhido ao lado; o aparelho lembra
                await pg.click("#list-grouping-l")
                await pg.wait_for_timeout(200)
                check(await pg.locator("#list-grouping .grouping-seg").count() == 0 and (await pg.locator("#list-grouping .grouping-val").inner_text()).strip() == "· Loja", f"{w}: fechado, o escolhido ao lado")
                cart = await pg.evaluate(CARD_ITEM)
                check(cart["cara"] and cart["dentro"] and cart["respiro"], f"{w}: fechado, o cartão fica só com a linha ({cart})")
                await pg.reload()
                await pg.wait_for_timeout(1200)
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                check(await pg.locator("#list-grouping.is-closed").count() == 1 and (await pg.evaluate(GROUPS))[0][2] == [], f"{w}: o aparelho lembra a escolha, o bloco e o grupo fechados")
                await pg.click("#list-grouping-l")
                # selecionando, o bloco sai e a lista não se agrupa
                await pg.click("#selBtn")
                await pg.wait_for_timeout(300)
                check(await pg.locator("#list-grouping").is_hidden() and await pg.locator("#list-upper").is_hidden() and await pg.locator("#wish > li.wish-grp").count() == 0, f"{w}: selecionando, sem o Agrupar nem o cartão")
                await pg.go_back()
                await pg.wait_for_timeout(300)
                await pg.click('#list-grouping [data-agrupar="nenhum"]')
                await pg.wait_for_timeout(300)
                # Um cartão só, Itens
                gs = await pg.evaluate(GROUPS)
                check(len(gs) == 1 and gs[0][0] == "Itens" and gs[0][1] == "5 itens" and await pg.locator("#wish li.item").count() == 5, f"{w}: de volta ao Nenhum, um cartão só ({gs})")
                check(await pg.locator("#list-fold-all:not([hidden])").count() == 1, f"{w}: no Nenhum, o Abrir tudo à vista")
                await pg.click("#list-fold-all")
                await pg.wait_for_timeout(300)
                check((await pg.evaluate(GROUPS))[0][2] == [] and await pg.get_attribute("#wish > li.wish-grp .grp-h", "aria-expanded") == "false", f"{w}: o Fechar tudo fecha o Itens")
                await pg.click("#list-fold-all")
                await pg.wait_for_timeout(300)
                check(len((await pg.evaluate(GROUPS))[0][2]) == 5, f"{w}: o Abrir tudo abre de novo")
                await b.close()
            await first_time(p, app)
    summary()


asyncio.run(main())
