"""Telas principais com o exemplo (capturas): Início com o cumprimento e o caixa do mês, Caixa (lista, fluxo com o
dedo no gráfico e categorias) e a Evolução do Invest; confere que os números de cada tela fecham entre si."""
import sys
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, values, values_s
MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
SP=sys.argv[1]; errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme='dark', extra_http_headers={'X-Remote-User-Display-Name': 'Ana Souza'}); pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    has(pg.inner_text('.header .eyebrow').lower(), 'olá, ana', 'Início: cumprimenta pelo primeiro nome')
    has(pg.get_attribute('.scoreboard-num', 'aria-label'), 'Patrimônio de R$', 'Início: o placar do patrimônio')
    is_equal(pg.inner_text('.cash-card .rot-t'), f'Caixa de {MONTHS[date.today().month - 1]}', 'Início: o caixa do mês atual')
    start_summary = [pg.inner_text(f'.cash-card .cash-view-l.{k} .cash-view-v') for k in ('incoming', 'outgoing', 'under')]  # O Caixa do mês com cara de valores
    pg.screenshot(path=f'{SP}/shots/c1-inicio.png', full_page=True)
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(500)
    is_equal([pg.inner_text(f'.cash-side .cash-summary > div:nth-child({k}) b') for k in (1, 2, 3)], start_summary, 'Caixa: os mesmos números do Início')
    ent, leaves, under = (values_s(pg.inner_text(f'.cash-side .cash-summary > div:nth-child({k}) b'))[0] for k in (1, 2, 3))
    label = pg.inner_text('.cash-side .cash-summary > div:nth-child(3)')
    yes(abs(under - abs(ent - leaves)) <= 1 and ('Faltou' in label) == (leaves > ent), 'Caixa: sobrou (ou faltou) = entrou − saiu', (ent, leaves, under, label))
    yes(pg.locator('.cash-list .entry').count() > 5, 'Caixa: os lançamentos do mês', pg.locator('.cash-list .entry').count())
    pg.screenshot(path=f'{SP}/shots/c2-caixa.png', full_page=True)
    pg.click('[data-a="cx-modo"][data-v="fluxo"]'); pg.wait_for_timeout(500)
    pg.click('#filters-fluxo'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    is_equal(pg.inner_text('.chips.c4 .chip.on'), 'Meio a meio', 'Fluxo: começa em Meio a meio (6 + 6)')
    is_equal(pg.locator('#ch-flow .pt-net').count(), 12, 'Fluxo: 12 meses no gráfico')
    box=pg.locator('#ch-flow').bounding_box(); pg.mouse.move(box['x']+box['width']*0.62, box['y']+80); pg.wait_for_timeout(200)
    yes(pg.locator('#ch-flow .tip').is_visible(), 'Fluxo: o dedo no gráfico mostra o mês')
    tip = pg.evaluate("() => [...document.querySelectorAll('#ch-flow .tip .t-r')].map(r => [r.querySelector('span').textContent, r.querySelector('b').textContent])")
    rows = {n: values_s(v)[0] for n, v in tip}
    account = rows.get('Entradas', 0) - rows.get('Saídas', rows.get('Saídas lançadas', 0)) - rows.get('Aportes', 0) - rows.get('Dia a dia (média)', 0)
    yes('Sobrou' in rows and abs(rows['Sobrou'] - account) <= 2, 'Fluxo: no mês tocado, sobrou = entradas − saídas − aportes − dia a dia', rows)
    pg.screenshot(path=f'{SP}/shots/c3-fluxo.png', full_page=True)
    pg.click('[data-a="cx-modo"][data-v="categorias"]'); pg.wait_for_timeout(500)
    total = values(pg.inner_text('.stat-duo > div:nth-child(1) b'))[0]
    vls = pg.locator('#cx-por-categoria .comps .vl').all_inner_texts()  # Os recebimentos no cartão deles
    yes(abs(sum(values(v)[0] for v in vls) - total) <= len(vls), 'Categorias: as categorias somam os gastos do mês', (total, vls))
    pcts = [float(v.split('%')[0].replace(',', '.')) for v in pg.locator('#cx-por-categoria .comps .vl small').all_inner_texts()]
    yes(abs(sum(pcts) - 100) <= 0.1 * len(pcts), 'Categorias: as porcentagens somam 100%', pcts)
    pg.screenshot(path=f'{SP}/shots/c4-cat.png', full_page=True)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    is_equal(pg.locator('#ch-evo svg').count(), 1, 'Evolução: o gráfico')
    duo = pg.inner_text('#inv-evolucao .stat-duo')
    has(duo, 'Em 5 anos', 'Evolução: projeção de 5 anos')
    h, f = values(duo)[:2]
    yes(f > h > 0, 'Evolução: em 5 anos vale mais que hoje', (h, f))
    pg.screenshot(path=f'{SP}/shots/c5-inv-evo.png')
    print('ERROS', errors); b.close()
