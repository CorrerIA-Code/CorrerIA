"""Bens da casa (InventarIA) nos gráficos do Invest: uma fatia própria na Divisão (fora em De terceiros) e, na Evolução, embaixo do Hoje e do Em N
anos (o número grande é o da linha), com a perda de valor, a linha Bens, a legenda e a coluna Bens na tabela por ano."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'; INV = 'http://127.0.0.1:8098/'
def req(base, p, c=None, m='GET'):
    r = urllib.request.Request(base + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
ITEMS = [('Televisão', 'eletronicos', 3000, 20), ('Sofá', 'moveis', 2500, 10), ('Notebook', 'eletronicos', 4200, 20)]
living_room = req(INV, 'api/rooms', {'name': 'Sala'}, 'POST')['room']['id']
for name, cat, val, _ in ITEMS:
    req(INV, 'api/items', {'room': living_room, 'name': name, 'cat': cat, 'value': val}, 'POST')
at = lambda years: sum(v * (1 - t / 100) ** years for _, _, v, t in ITEMS)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.locator('#inv-divisao').scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    comps = pg.locator('.composition').all_inner_texts()
    names = [x.split('\n')[0] for x in comps]
    yes(set(names) == {'Corretora Norte', 'Banco Lua', 'Banco Coral', 'Banco Sol', 'Banco Azul', 'Banco Verde', 'Bens da casa'}, 'Divisão por banco com a fatia Bens da casa', names)
    total = values(pg.inner_text('#inv-divisao .stat-duo b >> nth=0'))[0]
    yes(abs(sum(values(x)[-1] for x in comps) - total) <= len(comps), 'as fatias somam o total', (total, comps))
    assets = pg.locator('.composition[data-v="_bens"]').inner_text().split('\n')
    is_equal(assets[:3], ['Bens da casa', '3 itens · perdem ≈ R$ 1.690/ano', 'R$ 9.700'], 'fatia dos bens: itens, perda por ano e valor')
    near(float(assets[3].rstrip('%').replace(',', '.')), round(9700 / total * 100, 1), 'fatia dos bens: a porcentagem do total', tol=0.051)
    photo(pg, pg.locator('#inv-divisao .chart-card').first, f'{SP}/shots/bens-divisao.png')
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.click('[data-a="filtro"][data-v="terc"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.composition[data-v="_bens"]').count(), 0, 'De terceiros: sem os bens')
    pg.click('[data-a="filtro"][data-v="meus"]'); pg.wait_for_timeout(300)
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(600)
    pg.click('[data-a="g"][data-k="gAnos"][data-v="10"]'); pg.wait_for_timeout(500)
    duo = pg.inner_text('#inv-evolucao .stat-duo')
    has(duo, 'mais R$ 9.700 em bens', 'Evolução: os bens embaixo do Hoje')
    near(values(duo.split('em bens (−')[-1])[0] if 'em bens (−' in duo else None, round(9700 - at(10)), 'Evolução: em 10 anos, os bens perdem a taxa de cada categoria', tol=0.6)
    is_equal(pg.locator('#ch-evo .l-assets').count(), 1, 'Evolução: a linha dos bens')
    has(pg.inner_text('.leg'), 'Bens', 'Evolução: Bens na legenda')
    pg.click('details.card summary'); pg.wait_for_timeout(200)
    is_equal(pg.locator('.table thead th').all_inner_texts(), ['Quando', 'Projetado', 'Rendeu', 'Em dinheiro de hoje', 'Bens'], 'tabela por ano com a coluna Bens')
    is_equal(pg.locator('.table tbody tr').count(), 10, 'uma linha por ano')
    near(values(pg.locator('.table tbody tr').first.locator('td').last.inner_text())[0], round(at(1)), 'tabela: os bens em 1 ano', tol=0.6)
    near(values(pg.locator('.table tbody tr').last.locator('td').last.inner_text())[0], round(at(10)), 'tabela: os bens em 10 anos', tol=0.6)
    wid = pg.evaluate("() => { const t = document.querySelector('.table-scroll'); return [t.scrollWidth, t.clientWidth] }")
    yes(wid[0] <= wid[1], 'a tabela cabe no celular, sem rolar para o lado', wid)
    photo(pg, pg.locator('.chart-card').first, f'{SP}/shots/bens-evolucao.png')
    print('ERROS', errors); b.close()
