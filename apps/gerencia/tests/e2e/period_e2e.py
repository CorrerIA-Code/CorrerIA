"""Período à escolha no Fluxo (Outro: atalhos, meses para trás e à frente, até 60 de cada lado, inválido avisa, fica
guardado) com menos nomes embaixo quando há muitos meses e a média do que sobrou desde o primeiro mês com lançamentos;
e o horizonte à escolha no Invest (Outro, de 1 a 50 anos)."""
import sys
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values_s, month, photo
MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
month_name = lambda ym: f'{MONTHS[int(ym[5:]) - 1]}/{ym[2:4]}'
SP = sys.argv[1]; errors = []
today = date.today()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    point_list = lambda: pg.locator('#ch-flow .pt-net').count()
    names = lambda: pg.locator('#ch-flow svg text[text-anchor="middle"]').all_text_contents()
    chip = lambda: pg.inner_text('.chips.c4 .chip.on')
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="cx-modo"][data-v="fluxo"]'); pg.wait_for_timeout(600)
    is_equal(pg.inner_text('#filters-fluxo .grouping-val'), '· Meio a meio', '1.192.0: no celular, o Filtros começa fechado, com o período ao lado')
    pg.click('#filters-fluxo'); pg.wait_for_timeout(200)
    is_equal(pg.locator('.chips.c4 .chip').all_inner_texts(), ['Último ano', 'Meio a meio', 'Próximo ano', 'Outro'], 'Fluxo: os períodos')
    is_equal(point_list(), 12, 'Fluxo: 12 meses')
    pg.click('[data-a="cx-periodo"][data-v="outro"]'); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Período do fluxo', 'Outro abre a janela do período')
    is_equal(pg.locator('.page-sheet [data-a="cx-per-pre"]').all_inner_texts(), ['24 meses atrás', '24 meses à frente', '36 meses atrás', '36 meses à frente', '12 + 12 meses', '24 + 12 meses'], 'atalhos do período')
    pg.screenshot(path=f'{SP}/shots/periodo-folha.png')
    pg.click('.page-sheet [data-a="cx-per-pre"][data-v="24,0"]'); pg.wait_for_timeout(600)
    is_equal((point_list(), chip(), pg.locator('.page-sheet').count()), (24, '24 meses atrás', 0), '24 meses atrás: 24 meses e o chip com o período')
    # nomes embaixo: um a cada "passo" meses, contando a partir deste mês; o ano no lugar de janeiro
    w = pg.evaluate("document.querySelector('#ch-flow').clientWidth")
    step = max(2, -(-24 // max(1, (max(280, w) - 52) // 30)))
    esp = [(ym[:4] if ym[5:] == '01' and k else MONTHS[int(ym[5:]) - 1]) for k, ym in ((k, month(-k)) for k in range(23, -1, -1)) if k % step == 0]
    is_equal(names(), esp, f'24 atrás: um nome a cada {step} meses, terminando neste mês (o ano no lugar de janeiro)')
    small = pg.inner_text('.stat-duo > div:nth-child(1) small')
    is_equal(small, f'{month_name(month(-6))} a {month_name(month())}', 'a média do que sobrou começa no primeiro mês com lançamentos')
    media = values_s(pg.inner_text('.stat-duo > div:nth-child(1) b'))[0]
    pg.click('#cx-tabela-mes > .rot'); pg.wait_for_timeout(200)  # A Tabela por mês é uma seção que começa fechada
    leftovers = []
    for tr in pg.locator('.table tbody tr').all():
        tds = tr.locator('td').all_inner_texts()
        if month(-6) <= f"20{tds[0][4:6]}-{MONTHS.index(tds[0][:3]) + 1:02d}" <= month():
            leftovers.append(values_s(tds[3])[0])
    is_equal(len(leftovers), 7, 'tabela: os 7 meses com lançamentos')
    near(media, round(sum(leftovers) / max(1, len(leftovers))), 'a média é a dos meses com lançamentos', tol=1)
    photo(pg, pg.locator('.chart-card').first, f'{SP}/shots/fluxo-24.png')
    pg.click('[data-a="cx-periodo"][data-v="outro"]'); pg.wait_for_timeout(400)
    pg.fill('#per-behind', '12'); pg.fill('#per-front', '12'); pg.press('#per-front', 'Enter'); pg.wait_for_timeout(600)
    is_equal((point_list(), chip()), (24, '12 + 12 meses'), '12 + 12 digitado (Enter): 24 meses')
    pg.click('[data-a="cx-periodo"][data-v="outro"]'); pg.wait_for_timeout(400)
    pg.fill('#per-behind', '0'); pg.fill('#per-front', '1'); pg.click('[data-a="cx-per-ok"]'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.page-sheet').count(), 1, 'menos de 2 meses: a janela continua aberta')
    is_equal(pg.inner_text('#toast.on') if pg.locator('#toast.on').count() else '', 'Escolha pelo menos 2 meses.', 'e avisa')
    pg.fill('#per-behind', '60'); pg.fill('#per-front', '60'); pg.click('[data-a="cx-per-ok"]'); pg.wait_for_timeout(600)
    n120 = names()
    is_equal((point_list(), chip()), (120, '60 + 60 meses'), '60 + 60: 120 meses')
    yes(2 <= len(n120) <= 15, 'com 120 meses, poucos nomes embaixo', n120)
    # o mês de hoje fica com o nome dele, também em janeiro
    other_items = pg.locator('#ch-flow svg text[text-anchor="middle"]:not(.today-t)').all_text_contents()
    is_equal([x for x in other_items if x == 'jan'], [], 'com muitos meses, o ano no lugar de janeiro')
    photo(pg, pg.locator('.chart-card').first, f'{SP}/shots/fluxo-120.png')
    pg.reload(); pg.wait_for_timeout(1000)
    is_equal(chip(), '60 + 60 meses', 'o período fica guardado ao recarregar')
    pg.click('[data-a="cx-periodo"][data-v="meio"]'); pg.wait_for_timeout(300)
    is_equal(point_list(), 12, '6 + 6: 12 meses')
    # invest
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(500)
    pg.locator('#inv-evolucao').scroll_into_view_if_needed()
    pg.wait_for_timeout(500)
    is_equal(pg.locator('.chips.c5 .chip').all_inner_texts(), ['1 ano', '2 anos', '5 anos', '10 anos', 'Outro'], 'Horizonte: 1, 2, 5, 10 anos e Outro')
    pg.click('[data-a="g-anos-outro"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Horizonte da projeção', 'Outro abre a janela do horizonte')
    is_equal(pg.locator('.page-sheet [data-a="g-anos-pre"]').all_inner_texts(), ['3 anos', '15 anos', '20 anos', '25 anos', '30 anos', '40 anos'], 'atalhos do horizonte')
    pg.screenshot(path=f'{SP}/shots/horizonte-folha.png')
    pg.fill('#horizon-years', '30'); pg.click('[data-a="g-anos-ok"]'); pg.wait_for_timeout(700)
    is_equal(pg.inner_text('.chips.c5 .chip.on'), '30 anos', '30 anos: o chip Outro mostra o horizonte')
    has(pg.inner_text('.stat-duo:not(.reserva-duo):has-text("Em 30 anos")'), 'Em 30 anos', '30 anos: Em 30 anos')
    rows = pg.locator('.table tbody tr')
    is_equal(rows.count(), 30, 'tabela por ano: 30 linhas')
    is_equal((rows.first.locator('td').first.text_content(), rows.last.locator('td').first.text_content()),
          (f'{MONTHS[today.month - 1]}/{(today.year + 1) % 100:02d}', f'{MONTHS[today.month - 1]}/{(today.year + 30) % 100:02d}'), 'tabela: de daqui a 1 ano até daqui a 30')
    years = [int(t) for t in pg.locator('#ch-evo svg text').all_text_contents() if t.isdigit() and len(t) == 4]
    yes(years and max(years) >= today.year + 20, 'o eixo vai até perto de daqui a 30 anos', years)
    photo(pg, pg.locator('.chart-card').first, f'{SP}/shots/evo-30.png')
    pg.click('[data-a="g"][data-k="gAnos"][data-v="5"]'); pg.wait_for_timeout(400)
    is_equal((pg.inner_text('.chips.c5 .chip.on'), pg.inner_text('[data-a="g-anos-outro"]')), ('5 anos', 'Outro'), '5 anos: o Outro volta a ser Outro')
    pg.screenshot(path=f'{SP}/shots/invest-hz.png')
    print('ERROS', errors); b.close()
