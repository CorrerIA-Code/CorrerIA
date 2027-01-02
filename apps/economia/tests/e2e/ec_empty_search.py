# EconomIA: toda busca que não acha nada diz «Nada com esse nome. Tente outra palavra.», com o Limpar embaixo (na barra lateral, com o campo logo em
# cima, só a frase), e não sobra vazio na tela; os Combustíveis dizem que estão carregando e, sem resposta, têm o Tentar de novo e voltam sozinhos;
# as linhas do Mais em 17 px, o título das janelas em 22 px; e o Exportar, com o ícone de cada formato, avisa que as chaves não vão. A página do
# add-on com a API de mentira (fake_api.py); tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from fake_api import open_addon
from base_e2e import open_more, check, waits, summary, shot

SENTENCE = "Nada com esse nome. Tente outra palavra."
MEMORIA_DATA = {"lista": [{"id": "m1", "texto": "O café é sempre o da marca azul", "em": "2026-11-02T09:30:00-0300", "app": "EconomIA", "quem": "Ana"},
                     {"id": "m2", "texto": "Leite sem lactose para o Beto", "em": "2026-11-03T09:30:00-0300", "app": "EconomIA", "quem": "Beto"}], "max": 60}
GAS_STATIONS = {"cidade": "Exemplópolis", "uf": "EX", "buscado_em": "2026-11-24T09:00:00+00:00", "buscando": False, "erro": "", "produtos": [
    {"produto": "gasolina", "nome": "Gasolina", "media": 6.09, "n": 1, "data": "2026-11-23", "postos": []}],
    "postos": [{"posto": "Posto da Ana", "bairro": "Centro", "rua": "Rua das Flores 10", "nome": "Posto da Ana", "endereco": "Rua das Flores, 10", "km": None, "data": "2026-11-23", "precos": [{"produto": "gasolina", "nome": "Gasolina", "preco": 5.99}]}]}
BRANDS = {"item": "Leite", "estado": "pronto", "msg": "", "gostos": False, "em": "2026-12-13T10:00:00-03:00", "parecido": False, "lojas": ["Mercado Azul"], "linhas": [
    {"chave": "a", "nome": "Leite Integral Vaca Feliz 1 L", "marca": "Vaca Feliz", "preco": 4.59, "loja": "Mercado Azul", "lojas": 1, "quantidade": 1, "unidade": "L", "por_unidade": 4.59, "contra": 0},
    {"chave": "b", "nome": "Leite Integral Serra Azul 1 L", "marca": "Serra Azul", "preco": 4.79, "loja": "Mercado Azul", "lojas": 1, "quantidade": 1, "unidade": "L", "por_unidade": 4.79, "contra": 4}]}
# a mensagem da busca à vista: a frase, a medida do botão, o vão e se é a única
NOTHING = """() => { const v = (e) => e.getClientRects().length > 0, R = (e) => e.getBoundingClientRect(), bs = [...document.querySelectorAll('[data-limpa-busca]')].filter(v), b = bs[0], c = b && b.closest('.search-nothing');
  return c ? {frase: c.querySelector('p').textContent, n: bs.length, bt: b.textContent.trim(), ic: !!b.querySelector('svg'), alt: Math.round(R(b).height), larg: Math.round(R(b).width), cheio: Math.round(c.clientWidth), vao: Math.round(R(b).top - R(c.querySelector('p')).bottom),
    contorno: getComputedStyle(b).backgroundColor === 'rgba(0, 0, 0, 0)' || getComputedStyle(b).backgroundColor === getComputedStyle(document.querySelector('.panel')).backgroundColor, papel: c.getAttribute('role'), sobra: document.documentElement.scrollHeight - innerHeight, corta: document.documentElement.scrollWidth > innerWidth} : null; }"""
FONT = "(s) => { const e = document.querySelector(s), c = getComputedStyle(e); return [c.fontSize, c.fontWeight, c.fontFamily === getComputedStyle(document.body).fontFamily]; }"


async def nothing_val(pg, tag, field, w, card=False):
    """Escreve o que não existe, confere a frase e o botão, e o Limpar traz tudo de volta."""
    await pg.fill(f"#{field}", "zzz")
    await pg.wait_for_timeout(120)
    m = await pg.evaluate(NOTHING)
    check(m and (m["frase"], m["n"], m["bt"], m["ic"], m["papel"]) == (SENTENCE, 1, "Limpar", True, "status"), f"{tag}: a frase da família e o Limpar ({m})")
    check(m and m["alt"] == 50 and m["vao"] == 12 and m["larg"] == (280 if w >= 700 else m["cheio"]) and m["contorno"] and not m["corta"], f"{tag}: o botão com contorno, 50 px, na largura toda no celular ({m})")
    await pg.locator("[data-limpa-busca]:visible").click()
    await pg.wait_for_timeout(120)
    check(await pg.input_value(f"#{field}") == "" and await pg.locator("[data-limpa-busca]:visible").count() == 0, f"{tag}: o Limpar apaga o que foi escrito, e tudo volta")
    if w >= 1000:
        check(await pg.evaluate("document.activeElement.id") == field, f"{tag}: no computador, o foco volta ao campo")
    return m


async def searches(p, w):
    pc = w >= 1000
    b, pg, api = await open_addon(p, "vazio", width=w, height=900 if pc else 844, tap=not pc, dark_tone=w in (390, 1000), open_items=True)
    api.state["config"]["reposicao"] = [{"id": "f1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-11-01"}]
    api.state["config"]["lista"] += [{"produto": "Leite", "compras": []}]
    api.responses["api/memoria-ia"] = (200, MEMORIA_DATA)
    api.responses["api/combustivel"] = (200, GAS_STATIONS)
    api.responses["POST api/marcas"] = (202, dict(BRANDS, generico=True))
    api.responses["api/marcas"] = (200, BRANDS)
    await pg.reload()
    await waits(pg, "() => document.querySelectorAll('#wish > li').length > 0")
    if pc:  # a barra lateral, no Agora
        await pg.fill("#side-search-in", "zzz")
        check(await pg.inner_text("#side-nothing") == SENTENCE and await pg.locator("[data-limpa-busca]:visible").count() == 0, f"{w}: na barra lateral, só a frase")
        await pg.click("#side-search-x")

    await pg.click('[data-lado="ofertas"]' if pc else '.tabbar [data-view="ofertas"]')
    await pg.wait_for_timeout(200)
    had = await pg.locator("#resumo").is_visible()
    await pg.fill("#of-search", "zzz")
    await pg.wait_for_timeout(120)
    y = await pg.evaluate("() => [document.querySelector('#deals .search-nothing').getBoundingClientRect().bottom, innerHeight, document.getElementById('tickets').textContent.trim()]")
    check(had and await pg.locator("#resumo").is_hidden() and y[0] < y[1], f"{w}: procurando, o Resumo sai, e a resposta fica à vista ({y[:2]})")
    check(y[2] == SENTENCE, f"{w}: nos cupons, a mesma frase ({y[2]})")
    await shot(pg, f"nada-ofertas-{w}")
    await nothing_val(pg, f"{w} Ofertas", "of-search", w)
    check(await pg.locator("#resumo").is_visible() and await pg.locator("#deals .deal").count() > 0, f"{w}: sem nada escrito, o Resumo e as ofertas de volta")

    await open_more(pg, "lojas", computer=pc)
    await nothing_val(pg, f"{w} Lojas", "store-search", w)
    await open_more(pg, "reposicao", computer=pc)
    await nothing_val(pg, f"{w} Reposição", "restock-search", w)
    await open_more(pg, "combustivel", computer=pc)
    await pg.wait_for_selector("#fuel-body .fuel-card")
    await nothing_val(pg, f"{w} Combustíveis", "fuel-search", w)
    await open_more(pg, "integracoes", computer=pc)
    await waits(pg, "() => document.querySelectorAll('#mem-list li').length === 2")
    await nothing_val(pg, f"{w} Memória da IA", "mem-search-in", w)
    await pg.fill("#mem-search-in", "BETO leite")
    did_find = await pg.evaluate("[...document.querySelectorAll('#mem-list > li')].filter(l => l.getClientRects().length).length")
    check(did_find == 1 and await pg.locator("[data-limpa-busca]:visible").count() == 0, f"{w}: 1.145.2: as palavras em qualquer ordem ({did_find})")
    await pg.fill("#mem-search-in", "")
    m = await nothing_val(pg, f"{w} Configurações", "cfg-search-in", w)
    check(m["sobra"] <= 0, f"{w}: nas Configurações, nenhuma tela de vazio embaixo ({m['sobra']} px)")
    check(await pg.locator("#more-tabs").is_visible() and await pg.locator("#mp-integracoes").is_visible(), f"{w}: o Limpar volta à aba de antes")
    # o Exportar: o ícone de cada formato, a frase na mesma linha do nome e o aviso das chaves
    await open_more(pg, "dados", computer=pc)
    e = await pg.evaluate("""() => { const R = (x) => x.getBoundingClientRect(); return [...document.querySelectorAll('#mp-dados .opts .ot')].map((o) => { const s = o.querySelector('svg.t-ic'), n = document.createRange(); n.selectNodeContents(o.querySelector('b').lastChild); const f = document.createRange(); f.selectNodeContents(o.querySelector('span'));
      return [!!s && Math.round(R(s).width), Math.round(R(n).left - R(f).left), o.querySelector('span').textContent]; }); }""")
    check([x[0] for x in e] == [18] * 4 and all(abs(x[1]) <= 1 for x in e), f"{w}: cada formato com o ícone, e a frase embaixo do nome ({[x[:2] for x in e]})")
    # um nome em duas linhas (a letra maior do aparelho) fica todo ao lado do ícone, e não embaixo dele
    e2 = await pg.evaluate("""() => { const o = [...document.querySelectorAll('#mp-dados .opts .ot')][2], n = document.createRange(), f = document.createRange(); o.style.cssText = 'flex:none;width:150px;min-width:0'; n.selectNodeContents(o.querySelector('b').lastChild); f.selectNodeContents(o.querySelector('span'));
      const x = [n.getClientRects().length, Math.round(n.getBoundingClientRect().left - f.getBoundingClientRect().left)]; o.style.cssText = ''; return x; }""")
    check(e2[0] >= 2 and e2[1] == 0, f"{w}: o nome de um formato em duas linhas fica ao lado do ícone ({e2})")
    check("As chaves das Integrações não vão junto." in e[1][2] and "As chaves das Integrações não vão junto." in await pg.inner_text('[aria-labelledby="h-bk"]'), f"{w}: o arquivo e o backup avisam que as chaves não vão")
    # sem risco (sobrava um embaixo do título), à distância das opções dos outros cartões, 20 px entre um e outro e os botões na borda
    x = await pg.evaluate("""() => { const R = (x) => x.getBoundingClientRect(), s = document.querySelector('#mp-dados [aria-labelledby="h-exp"]'), li = [...s.querySelectorAll('.opts > li')], b = li.map((l) => R(l.querySelector('.ghost.big'))), lados = (e) => { const c = R(e.closest('section')), r = R(e); return [r.left - c.left, c.right - r.right]; }, out = lados(document.querySelector('label[for="imp-file"]'));
      return {risco: [...s.querySelectorAll('.opts, .opts > li')].filter((x) => parseFloat(getComputedStyle(x).borderTopWidth) + parseFloat(getComputedStyle(x).borderBottomWidth) > 0).length, alto: Math.round(R(li[0].querySelector('svg')).top - R(s.querySelector('.set-head')).bottom), vaos: li.slice(1).map((l, i) => Math.round(R(l.querySelector('.ot')).top - b[i].bottom)), borda: li.map((l) => lados(l.querySelector('.ghost.big'))).map((q) => Math.round(Math.abs(q[0] - out[0]) + Math.abs(q[1] - out[1])))}; }""")
    check(x["risco"] == 0 and abs(x["alto"] - 20) <= 1 and x["vaos"] == [20] * 3 and max(x["borda"]) <= 1, f"{w}: o Exportar sem risco, com os vãos e a borda dos outros cartões ({x})")
    # o Escolher a marca: a busca de dentro da janela
    if w in (390, 1280):
        await pg.click('[data-lado="lista"]' if pc else '.tabbar [data-view="lista"]')
        await pg.locator("#wish li.item", has_text="Leite").filter(has_not_text="UHT").locator("[data-buscaitem]").first.click()
        await pg.wait_for_selector("#brand-search-in")
        await nothing_val(pg, f"{w} Escolher a marca", "brand-search-in", w)
        check(await pg.evaluate(FONT, "#window .window-header h2") == ["22px", "600", False], f"{w}: o título da janela em 22 px, na letra dos títulos ({await pg.evaluate(FONT, '#window .window-header h2')})")
        await pg.click("#window-x")
    await pg.click('[data-lado="mais"]' if pc else '.tabbar [data-view="mais"]')
    await pg.wait_for_timeout(150)
    if not await pg.locator("#more-menu").is_visible():
        await pg.click('[data-lado="mais"]' if pc else '.tabbar [data-view="mais"]')
    check(await pg.evaluate(FONT, "#more-menu .menu-row b") == ["17px", "600", True], f"{w}: o nome das linhas do Mais em 17 px, na letra comum ({await pg.evaluate(FONT, '#more-menu .menu-row b')})")
    check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")
    await b.close()


async def gas_stations(p, w):
    """Os Combustíveis: carregando, sem conexão, de volta sozinhos, e o Atualizar sem conexão com os preços na tela."""
    pc = w >= 1000
    b, pg, api = await open_addon(p, "vazio", width=w, height=900 if pc else 844, tap=not pc, dark_tone=not pc)
    release = asyncio.Event()

    async def wait_drop(route):
        await release.wait()
        await route.abort()
    await pg.context.route("**/api/combustivel*", wait_drop)
    await open_more(pg, "combustivel", computer=pc)
    await pg.wait_for_timeout(250)
    check((await pg.inner_text("#fuel-body")).strip() == "Carregando…" and await pg.locator("#fuel-line").is_hidden(), f"{w}: esperando, a tela diz Carregando, sem o Procurar")
    release.set()
    await pg.wait_for_selector('#fuel-body [data-tenta="comb"]')
    cx = await pg.locator('#fuel-body [data-tenta="comb"]').bounding_box()
    check((await pg.inner_text("#fuel-body .hint")).strip() == "Sem conexão com o Home Assistant." and round(cx["height"]) == 50 and await pg.locator("#fuel-line").is_hidden(), f"{w}: sem resposta, a frase da família e o Tentar de novo ({cx})")
    await shot(pg, f"comb-sem-{w}")
    await pg.context.unroute("**/api/combustivel*", wait_drop)
    api.responses["api/combustivel"] = (None, None)
    await pg.click('#fuel-body [data-tenta="comb"]')
    await pg.wait_for_selector('#fuel-body [data-tenta="comb"]')
    api.responses["api/combustivel"] = (200, GAS_STATIONS)
    await pg.evaluate("window.dispatchEvent(new Event('online'))")
    await pg.wait_for_selector("#fuel-body .fuel-card")
    check(await pg.locator("#fuel-line").is_visible(), f"{w}: com a conexão de volta, os preços vêm sozinhos, com o Procurar")
    api.responses["api/combustivel"] = (None, None)
    await pg.click("#fuel-search-button")
    await waits(pg, "() => !document.getElementById('toast').hidden && document.getElementById('toast').textContent.includes('Sem conexão')")
    check((await pg.inner_text("#toast")).strip() == "Sem conexão com o Home Assistant. Tente de novo." and await pg.locator("#fuel-body .fuel-card").count() == 1 and await pg.locator("#fuel-search-button").is_enabled(),
          f"{w}: o Atualizar sem conexão avisa, e os preços ficam")
    check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")
    await b.close()


async def main():
    async with async_playwright() as p:
        for w in (390, 320, 1000, 1280):
            await searches(p, w)
        for w in (390, 1280):
            await gas_stations(p, w)


asyncio.run(main())
summary()