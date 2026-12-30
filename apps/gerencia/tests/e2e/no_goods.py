"""Ocultar bens e imóveis: na Evolução tira os bens do InventarIA de baixo do Hoje e do Em N anos (e a linha Bens), vale também
na Divisão e começa desligado de novo toda vez que o app abre."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, near, values, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'; INV = 'http://127.0.0.1:8098/'
def req(base, p, c=None, m='GET'):
    r = urllib.request.Request(base + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
living_room = req(INV, 'api/rooms', {'name': 'Sala'}, 'POST')['room']['id']
req(INV, 'api/items', {'room': living_room, 'name': 'Televisão', 'cat': 'eletronicos', 'value': 3000}, 'POST')
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    years = int(pg.inner_text('.chips.c5 .chip.on').split()[0])
    duo1 = pg.inner_text('#inv-evolucao .stat-duo')
    h1, f1 = values(duo1.split('\n')[1])[0], values(duo1.split('Em ')[1])[0]
    has(duo1, 'mais R$ 3.000 em bens', 'com bens: os bens embaixo do Hoje')
    near(values(duo1.split('em bens (−')[-1])[0] if 'em bens (−' in duo1 else None, round(3000 - 3000 * 0.8 ** years), f'com bens: a televisão perde 20% a.a. em {years} anos', tol=0.6)
    is_equal(pg.locator('#ch-evo .l-assets').count(), 1, 'com bens: a linha dos bens')
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    sw = pg.locator('[data-k="gSemBens"]')
    is_equal((sw.count(), sw.get_attribute('aria-checked') if sw.count() else None), (1, 'false'), 'a chave Ocultar bens, desligada')
    sw.scroll_into_view_if_needed()
    photo(pg, '#app > .card.upper-list', f'{SP}/shots/sem-bens-chave.png')
    sw.click(); pg.wait_for_timeout(500)
    duo2 = pg.inner_text('#inv-evolucao .stat-duo')
    h2, f2 = values(duo2.split('\n')[1])[0], values(duo2.split('Em ')[1])[0]
    is_equal(h1, h2, 'o Hoje é o mesmo: o investido, o da linha')
    is_equal(f1, f2, f'o Em {years} anos é o mesmo: o investido')
    without(duo2, 'bens', 'sem bens: nada de bens nos números')
    is_equal(pg.locator('#ch-evo .l-assets').count(), 0, 'sem bens: sem a linha dos bens')
    is_equal(duo2.split('\n')[-1], duo1.split('\n')[-2], 'sem bens: o rendimento dos investimentos não muda')
    pg.locator('#inv-divisao').scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    is_equal((pg.locator('.composition[data-v="_bens"]').count(), pg.get_attribute('[data-k="gSemBens"]', 'aria-checked')), (0, 'true'), 'Divisão: continua ligado, sem a fatia dos bens')
    pg.reload(); pg.wait_for_timeout(1200)
    is_equal(pg.get_attribute('[data-k="gSemBens"]', 'aria-checked'), 'false', 'ao abrir de novo, começa desligado')
    is_equal(pg.locator('.composition[data-v="_bens"]').count(), 1, 'e a fatia dos bens volta')
    print('ERROS', errors); b.close()
