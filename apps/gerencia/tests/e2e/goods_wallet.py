"""Bens da casa (InventarIA) na Carteira: um cartão só de leitura em Todos e em Meus (não em Terceiros), com o total,
os itens e a perda por mês; ele abre Bens da casa, com quanto valem em 1, 5 e 10 anos."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, near, values, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'; INV = 'http://127.0.0.1:8098/'
def req(base, p, c=None, m='GET'):
    r = urllib.request.Request(base + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
ITEMS = [('Televisão', 'eletronicos', 3000, 20), ('Sofá', 'moveis', 2500, 10)]  # perda por ano padrão: eletrônicos 20%, móveis 10%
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
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    for f, n in (('todos', 1), ('meus', 1), ('terc', 0)):
        pg.click(f'[data-a="filtro"][data-v="{f}"]'); pg.wait_for_timeout(300)
        is_equal(pg.locator('.invest-ro').count(), n, f'cartão dos bens no filtro {f}: {n}')
    pg.click('[data-a="filtro"][data-v="meus"]'); pg.wait_for_timeout(300)
    c = pg.locator('.invest-ro'); c.scroll_into_view_if_needed()
    txt = c.inner_text().split('\n')
    is_equal(txt[:5], ['Bens da casa', 'R$ 5.500,00', 'InventarIA · 2 itens', 'Só leitura', 'Meu'], 'cartão: nome, total, itens, só leitura e dono')
    near(values(c.inner_text())[1], round((3000 * 0.20 + 2500 * 0.10) / 12, 2), 'cartão: perde por mês (a perda do ano / 12)')
    has(c.inner_text(), 'o valor muda no InventarIA', 'cartão: diz onde muda o valor')
    photo(pg, c, f'{SP}/shots/bens-carteira.png')
    c.click(); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Bens da casa', 'o cartão abre Bens da casa')
    evo = pg.inner_text('.assets-evo')
    for years, v in zip((1, 5, 10), values(evo)):
        near(v, round(at(years)), f'quanto valem em {years} {"ano" if years == 1 else "anos"} (cada categoria perde a sua taxa)', tol=0.6)
    is_equal(len(values(evo)), 3, 'em 1, 5 e 10 anos')
    pg.screenshot(path=f'{SP}/shots/bens-janela2.png')
    is_equal(pg.locator('[data-a="bens-evolucao"]').count(), 0, 'sem o Ver na Evolução (1.146.0)')
    print('ERROS', errors); b.close()
