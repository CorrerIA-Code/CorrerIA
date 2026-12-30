"""Alinhamento dos pares de valores e das categorias: no Caixa › Categorias, o valor do mês e a média na mesma linha,
as barras todas com a mesma largura e os percentuais com uma casa; no Fluxo e no Invest, cada par de valores na mesma altura."""
import re, sys
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes, photo
SP = sys.argv[1]; errors = []
TOPS = "() => [...document.querySelectorAll('.stat-duo')].filter(d => d.offsetParent).map(d => [...d.querySelectorAll(':scope > div > b')].map(b => Math.round(b.getBoundingClientRect().top)))"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    def pairs(where):
        ys = pg.evaluate(TOPS)
        yes(ys and all(len(set(y)) == 1 for y in ys), f'{where}: cada par de valores na mesma altura', ys)
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="cx-modo"][data-v="categorias"]'); pg.wait_for_timeout(600)
    ys = pg.evaluate(TOPS)
    is_equal([len(y) for y in ys], [2, 2], 'Categorias: os gastos e os recebimentos, cada um com o valor do mês e a média')
    pairs('Categorias')
    bars = pg.evaluate("() => [...document.querySelectorAll('.comps .meter-bar')].map(b => [Math.round(b.getBoundingClientRect().left), Math.round(b.getBoundingClientRect().width)])")
    yes(len(bars) > 2 and len(set(map(tuple, bars))) == 1, 'Categorias: as barras começam no mesmo ponto e têm a mesma largura', bars)
    pcts = pg.locator('.comps .vl small').all_inner_texts()
    yes(pcts and all(re.match(r'^\d+,\d%', x) for x in pcts), 'Categorias: percentuais com uma casa', pcts)
    photo(pg, pg.locator('.chart-card').filter(has=pg.locator('.comps')).first, f'{SP}/shots/cat-alinha.png')
    pg.click('[data-a="cx-modo"][data-v="fluxo"]'); pg.wait_for_timeout(600)
    is_equal([len(y) for y in pg.evaluate(TOPS)], [2, 2, 1], 'Fluxo: dois pares (sobrou e saldo) e o quanto guardar das Contas do ano')
    pairs('Fluxo')
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(400)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    for mode, name in (('evolucao', 'Evolução'), ('divisao', 'Divisão')):
        pg.locator(f'#inv-{mode}').scroll_into_view_if_needed(); pg.wait_for_timeout(500)
        pairs(f'Invest › {name}')
    print('ERROS', errors); b.close()
