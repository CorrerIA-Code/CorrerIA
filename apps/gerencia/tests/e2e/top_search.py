"""Buscar no alto do Invest (acima de Carteira, Evolução e Divisão): digitar nele abre a Carteira com o que achou,
sem perder o foco; com a IA desligada, os planos anuais somem das dicas e das Opções, com o Conferir agora."""
import sys
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, state, go_to_more
SP = sys.argv[1]; errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(500)
    yb = pg.locator('.invest-search').bounding_box()['y']; ys = pg.locator('#inv-carteira').bounding_box()['y']
    yes(yb < ys, 'a busca fica acima de Carteira, Evolução e Divisão', (yb, ys))
    pg.screenshot(path=f'{SP}/shots/invest-topo.png')
    pg.click('#q'); pg.keyboard.type('cdb'); pg.wait_for_timeout(500)
    awaited = sorted(i['nome'] for i in state(pg)['investimentos'] if 'cdb' in i['nome'].lower())
    is_equal(sorted(pg.locator('.invest .invest-name').all_inner_texts()), awaited, 'mostra os CDBs')
    is_equal((pg.evaluate('document.activeElement.id'), pg.input_value('#q')), ('q', 'cdb'), 'o cursor continua na busca, com o que foi digitado')
    # IA desligada: dicas
    go_to_more(pg, 'config', 'integracoes', 600)
    pg.click('[data-a="ajuste"][data-k="ia"]'); pg.wait_for_timeout(800)
    is_equal(state(pg)['ajustes'].get('ia'), False, 'Usar IA desligado e salvo')
    go_to_more(pg, 'invest', waits=600)
    is_equal(pg.locator('#dicas').count(), 0, 'Dicas: com a IA desligada, o cartão dos planos anuais some')
    go_to_more(pg, 'config', 'opcoes', 500)
    is_equal('IA' in pg.inner_text('#op-inicio'), False, 'Opções: sem a IA, a dica do Início não fala dela')
    print('ERROS', errors); b.close()
