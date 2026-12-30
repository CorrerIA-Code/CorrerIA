"""Aplicar pelo total: diz quanto tem agora e o app calcula o aporte (e recusa um total menor)."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, near, values
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(500)
    pg.locator('.invest').first.click(); pg.wait_for_timeout(500)
    is_equal(pg.locator('[data-a="f-foto-ia"]').count(), 0, 'sem imagem, sem o botão de ler')
    iid = pg.get_attribute('.page-sheet [data-a="inv-aplicar"]', 'data-v')
    pg.click('.page-sheet [data-a="inv-aplicar"]'); pg.wait_for_timeout(500)
    pg.click('[data-a="ap-modo"][data-v="total"]'); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('label[for="apply-v"]'), 'Quanto tem agora, no total', 'pelo total: o rótulo muda')
    has(pg.inner_text('#apply-help'), 'Hoje: R$', 'mostra o valor de hoje')
    today = values(pg.inner_text('#apply-help'))[0]
    pg.type('#apply-v', str(int(today * 50))); pg.wait_for_timeout(200)  # a metade de hoje (em centavos): um total menor
    has(pg.inner_text('#apply-help'), 'É menos que', 'total menor: avisa')
    is_equal(pg.inner_text('[data-a="ap-ok"]'), 'Aplicar', 'sem aporte, sem valor no botão')
    pg.click('[data-a="ap-ok"]'); pg.wait_for_timeout(300)
    has(' '.join(pg.locator('.msg-error').all_inner_texts()), 'O total precisa ser maior', 'total menor não salva')
    pg.fill('#apply-v', ''); pg.type('#apply-v', '3000000'); pg.wait_for_timeout(200)
    v = values(pg.inner_text('#apply-help'))
    near(v[0], 30000 - today, 'o aporte é a diferença')
    is_equal(v[1:], [today, 30000.0], 'de quanto para quanto')
    pg.click('[data-a="ap-destino"][data-v="nenhum"]'); pg.wait_for_timeout(200)
    is_equal(pg.input_value('#apply-v'), '30.000,00', 'trocar a opção do caixa não apaga o valor')
    pg.screenshot(path=f'{SP}/shots/aplicar-total.png')
    pg.click('[data-a="ap-ok"]'); pg.wait_for_timeout(900)
    inv = [i for i in get('api/state')['investimentos'] if i['id'] == iid][0]
    is_equal((inv['valor'], inv['data_valor']), (30000, date.today().isoformat()), 'fica com o total, com a data de hoje')
    is_equal(pg.locator('.page-sheet').count(), 0, 'a janela fecha')
    print('ERROS', errors); b.close()
