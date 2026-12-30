"""Bens da casa (InventarIA): somados no patrimônio, janela, quadro em Mais, perda por categoria e desligar."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, values, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'; INV = 'http://127.0.0.1:8098/'
def req(base, p, c=None, m='GET'):
    r = urllib.request.Request(base + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
# InventarIA com itens inventados (nenhum dado real)
living_room = req(INV, 'api/rooms', {'name': 'Sala'}, 'POST')['room']['id']
coz = req(INV, 'api/rooms', {'name': 'Cozinha'}, 'POST')['room']['id']
for name, cat, val, room in [('Televisão 55"', 'eletronicos', 3000, living_room), ('Sofá 3 lugares', 'moveis', 2500, living_room), ('Notebook', 'eletronicos', 4200, living_room), ('Geladeira', 'cozinha', 3800, coz), ('Quadro', 'decoracao', 600, living_room)]:
    req(INV, 'api/items', {'room': room, 'name': name, 'cat': cat, 'value': val}, 'POST')
is_equal({k: v for k, v in req(B, 'api/bens').items() if k in ('ok', 'hoje', 'registrado', 'perde_ano', 'n', 'motivo')},
      {'ok': True, 'hoje': 14100.0, 'registrado': 14100.0, 'perde_ano': 2100.0, 'n': 5}, 'os 5 itens do InventarIA, com a perda por ano')
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    total = values(pg.get_attribute('.scoreboard-num', 'aria-label'))[0]
    invested, assets = values(pg.inner_text('.scoreboard-cols'))[:2]
    is_equal(assets, 14100.0, 'bens no placar')
    yes(abs(total - (invested + assets)) <= 1, 'patrimônio = investido + bens', (total, invested, assets))
    emphasis = pg.locator('.hl-row[data-a="bens"]').inner_text() if pg.locator('.hl-row[data-a="bens"]').count() else ''
    has(emphasis, '5 itens no InventarIA', 'destaque dos bens')
    has(emphasis, 'perdem ≈ R$ 2.100/ano', 'com a perda por ano')
    photo(pg, '.scoreboard', f'{SP}/shots/bens-placar.png')
    pg.click('.hl-row[data-a="bens"]'); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Bens da casa', 'janela dos bens')
    is_equal(values(pg.inner_text('.page-sheet .stat-duo')), [14100.0, 14100.0, 2100.0], 'hoje, registrado e perda por ano')
    pg.screenshot(path=f'{SP}/shots/bens-janela.png')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    go_to_more(pg, 'config', 'integracoes', 800)
    has(pg.inner_text('#bens'), 'R$ 14.100 em 5 itens do InventarIA no patrimônio.', 'quadro em Mais › Configurações › Integrações (1.107.0: sem «Ligado»)')
    go_to_more(pg, 'config', 'opcoes', 500)
    has(pg.inner_text('#perda-bens'), 'Eletrônicos', 'perda por categoria em Configurações › Opções')
    pg.fill('[data-bens-taxa="eletronicos"]', '30'); pg.press('[data-bens-taxa="eletronicos"]', 'Tab'); pg.wait_for_timeout(1200)
    is_equal(req(B, 'api/state')['ajustes'].get('bens_taxas'), {'eletronicos': 30}, 'a perda escolhida fica salva')
    pg.wait_for_timeout(800)
    go_to_more(pg, 'config', 'integracoes', 500)
    pg.click('[data-a="ajuste"][data-k="bens"]'); pg.wait_for_timeout(800)
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(500)
    yes(abs(values(pg.get_attribute('.scoreboard-num', 'aria-label'))[0] - invested) <= 1, 'desligado: o patrimônio volta a ser só o investido')
    is_equal(pg.locator('.hl-row[data-a="bens"]').count(), 0, 'desligado: sem o destaque dos bens')
    print('ERROS', errors); b.close()
