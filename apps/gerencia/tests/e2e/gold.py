"""Tipo Ouro: vem com Estimado de 10% a.a. (o valor de hoje não corrige sozinho), mostra quanto rende por mês e salva
com liquidez diária."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
yields = lambda v, t: v * ((1 + t / 100) ** (1 / 12) - 1)
brl = lambda v: f'R$ {v:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    sel = pg.locator('[data-a="f-tipo"][data-v="ouro"]')
    is_equal(sel.count(), 1, 'o tipo Ouro no formulário'); sel.first.click(); pg.wait_for_timeout(300)
    pg.fill('#f-nome', 'Ouro 10g')
    v = pg.locator('[data-f="valor"]'); v.click(); pg.keyboard.type('860000'); pg.wait_for_timeout(200)
    is_equal(pg.inner_text('#adjust-rate'), f'Estimativa sua, ≈ 10% a.a. Entra na projeção, mas o valor de hoje não é corrigido sozinho. · rende ≈ {brl(round(yields(8600, 10), 2))} por mês', 'Ouro: estimado em 10% a.a., com quanto rende por mês')
    pg.screenshot(path=f'{SP}/shots/ouro.png')
    pg.click('.dialog-footer .btn.pri'); pg.wait_for_timeout(900)
    o = [i for i in get('api/state')['investimentos'] if i['nome'] == 'Ouro 10g']
    is_equal([(i['tipo'], i['indexador'], i['taxa'], i['liquidez'], i['valor']) for i in o], [('ouro', 'estimado', 10, 'diaria', 8600)], 'salvo como ouro, estimado 10% a.a., liquidez diária')
    card = pg.locator('.invest:has-text("Ouro 10g")')
    is_equal(card.count(), 1, 'na Carteira')
    if card.count(): has(card.locator('.invest-footer').inner_text(), f'≈ {brl(round(yields(8600, 10), 2))} por mês', 'o cartão com quanto rende por mês')
    print('ERROS', errors); b.close()
