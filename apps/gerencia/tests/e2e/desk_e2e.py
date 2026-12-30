"""No computador (1366 px): barra lateral com bancos e pessoas que filtram a Carteira, ações no alto à direita, tecla /,
janelas no meio da tela, esconder valores, Exportar em linhas, Uso da IA (zerado antes da primeira chamada; a fala conta
como Falar) e, a 900 px, as abas de baixo de volta."""
import re, sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, go_to_more
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
def post(p, c):
    r = urllib.request.Request(B + p, data=json.dumps(c).encode(), method='POST', headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
thousand = lambda t: float(re.search(r'([\d.,]+)\s*mil', t.replace('\xa0', ' ')).group(1).replace(',', '.'))
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1366, 'height': 860}, color_scheme='dark', extra_http_headers={'X-Remote-User-Display-Name': 'Ana Souza'})
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    # Uso da IA antes de qualquer chamada: os quadros aparecem zerados
    go_to_more(pg, 'config', 'integracoes', 1200)
    is_equal(pg.locator('#uso-ia .usage-tile').count(), 3, 'Uso da IA: os três quadros antes da primeira chamada')
    is_equal([x.strip() for x in pg.locator('#uso-ia .usage-tile .v').all_inner_texts()], ['0', '0', '0'], 'Uso da IA: zerados')
    pg.click('#sidebar [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    st = get('api/state')
    is_equal((pg.locator('#sidebar').is_visible(), pg.locator('#nav').is_visible(), pg.locator('.header .brand').is_visible()), (True, False, False), 'barra lateral no lugar das abas de baixo (a marca fica nela)')
    is_equal(pg.inner_text('.header .eyebrow').lower(), 'olá, ana', 'cumprimenta pelo primeiro nome')
    side = pg.inner_text('#sidebar')
    for t in ('Agora', 'Caixa', 'Investimentos', 'Mais', 'Bancos', 'De terceiros'):
        has(side, t, f'barra lateral: {t}')
    is_equal(pg.locator('#sidebar [data-v="caixa"] .side-badge').count(), 0, 'barra lateral: o Caixa sem o número das atrasadas (1.157.0)')
    banks = pg.locator('#sidebar [data-a="lado-banco"]')
    is_equal(sorted(banks.nth(i).get_attribute('data-v') for i in range(banks.count())), sorted(x['id'] for x in st['bancos']), 'barra lateral: os bancos')
    vs = [thousand(t) for t in banks.all_inner_texts()]
    is_equal(vs, sorted(vs, reverse=True), 'bancos do maior para o menor')
    trd = sorted({i['terceiro'] for i in st['investimentos'] if i.get('titular') == 'terceiros'})
    is_equal(sorted(x.split('\n')[1] for x in pg.locator('#sidebar [data-a="pessoa"]').all_inner_texts()), trd, 'barra lateral: as pessoas de fora')
    # No alto, o Esconder valores e o Adicionar
    is_equal([x.strip() for x in pg.locator('.top-acts > *').all_inner_texts()][-2:], ['Esconder valores', 'Adicionar'], 'no alto à direita: Esconder valores e Adicionar')
    is_equal(pg.locator('.top-acts [data-a="ia"]').count(), 0, 'sem o Ler com IA no alto')
    is_equal([m.get_attribute('data-a') for m in pg.locator('.header-top .mic-top').all() if m.is_visible()], [], 'sem os botões redondos do cabeçalho do celular (ficam no alto à direita)')
    # navegação
    pg.click('#sidebar [data-v="caixa"]'); pg.wait_for_timeout(400)
    has(pg.inner_text('#sidebar [aria-current="page"]'), 'Caixa', 'Caixa marcado na barra lateral')
    is_equal(pg.inner_text('.header h1'), 'Caixa', 'título grande: Caixa')
    side_box = pg.locator('.cash-side').bounding_box(); item_list = pg.locator('.cash-list').bounding_box()
    yes(item_list['y'] >= side_box['y'] + side_box['height'] - 1, 'no Caixa, o mês/resumo/saldo ficam acima da lista', (side_box, item_list))
    month_b, res_b, sal_b = (pg.locator(s).bounding_box() for s in ('.cash-side .month-nav', '.cash-side .cash-summary', '.cash-side .cash-balance'))
    yes(month_b['x'] < res_b['x'] < sal_b['x'], 'na tela grande, mês, Entrou/Saiu/Sobrou e saldo ficam em uma linha só', (month_b, res_b, sal_b))
    # banco na barra lateral
    nu = [i for i in st['investimentos'] if i.get('banco') == 'b-lua']
    pg.click('#sidebar [data-a="lado-banco"][data-v="b-lua"]'); pg.wait_for_timeout(400)
    is_equal(sorted(pg.locator('.invest .invest-name').all_inner_texts()), sorted(i['nome'] for i in nu), 'Banco Lua na barra: a Carteira só com os do Banco Lua')
    is_equal(pg.inner_text('#app > .card.upper-list .filters-body .chip.on >> nth=-1'), 'Banco Lua', 'com o filtro do banco')  # (o Horizonte tem o filtro dele)
    marc = pg.locator('#sidebar [aria-current="page"]').all_inner_texts()
    yes(len(marc) == 1 and 'Banco Lua' in marc[0], 'só o Banco Lua marcado na barra', marc)
    is_equal(len(pg.evaluate("getComputedStyle(document.querySelector('.invest-list')).gridTemplateColumns").split()), 2, 'Carteira em duas colunas')
    person = pg.locator('#sidebar [data-a="pessoa"] >> nth=1')
    name = person.inner_text().split('\n')[1]
    person.click(); pg.wait_for_timeout(400)
    marc = pg.locator('#sidebar [aria-current="page"]').all_inner_texts()
    yes(len(marc) == 1 and name in marc[0], f'{name} marcada na barra', marc)
    is_equal(sorted(pg.locator('.invest .invest-name').all_inner_texts()), sorted(i['nome'] for i in st['investimentos'] if i.get('terceiro') == name), f'a Carteira só com os de {name}')
    is_equal(pg.locator('[data-a="filtro"][data-v="terc"].on').count(), 1, 'com o filtro De terceiros')
    # tecla /
    pg.click('#sidebar [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.keyboard.press('/'); pg.wait_for_timeout(400)
    is_equal((pg.evaluate("document.activeElement.id"), pg.inner_text('.header h1')), ('home-q', 'Agora'), '1.195.0: tecla /: o cursor no Procurar da tela')
    pg.click('#sidebar [data-v="graficos"]'); pg.wait_for_timeout(500)
    pg.keyboard.press('/'); pg.wait_for_timeout(400)
    is_equal((pg.evaluate("document.activeElement.id"), pg.inner_text('.header h1')), ('q', 'Investimentos'), 'tecla / numa tela sem Procurar: abre a Carteira com o cursor na busca')
    pg.keyboard.type('tesouro'); pg.wait_for_timeout(400)
    is_equal(sorted(pg.locator('.invest .invest-name').all_inner_texts()), sorted(i['nome'] for i in st['investimentos'] if 'tesouro' in i['nome'].lower()), 'busca: os Tesouros')
    is_equal(pg.locator('#sidebar [data-a="buscar"]').count(), 0, '1.127.1: sem o Buscar na barra')
    # Adicionar no alto: janela no meio
    pg.click('#sidebar [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('.top-acts [data-a="novo"]'); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Adicionar', 'Adicionar no alto abre a janela')
    f = pg.locator('.page-sheet').bounding_box()
    cx = f['x'] + f['width'] / 2; cy = f['y'] + f['height'] / 2
    yes(abs(cx - (272 + (1366 - 272) / 2)) <= 2 and abs(cy - 860 / 2) <= 2, 'a janela abre no meio da área ao lado da barra', (cx, cy))
    is_equal(round(f['width']), 640, 'janela com 640 px de largura')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.page-sheet').count(), 0, 'Esc fecha a janela')
    pg.click('.top-acts [data-a="novo"]'); pg.wait_for_timeout(400)
    yes(pg.locator('#sheets .op[data-a="ia"]').count() == 1, 'o Ler com IA no Adicionar'); pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    # esconder valores
    pg.click('.top-acts [data-a="olho"]'); pg.wait_for_timeout(300)
    side_num, scoreboard_num = pg.inner_text('#sidebar .sl-num >> nth=0'), pg.get_attribute('.scoreboard-num', 'aria-label')
    yes(not re.search(r'\d', side_num) and '•' in side_num, 'escondido: a barra lateral sem números', side_num)
    is_equal(scoreboard_num, 'Patrimônio de R$ •••••', 'escondido: o placar sem números')
    pg.click('.top-acts [data-a="olho"]'); pg.wait_for_timeout(300)
    yes(re.search(r'\d', pg.inner_text('#sidebar .sl-num >> nth=0')), 'mostrar de novo: os números voltam')
    # Exportar em linhas
    pg.click('#sidebar [data-v="mais"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('#app .menu-row b').all_inner_texts(), ['Bancos', 'Fixos', 'Categorias', 'Índices e oportunidades', 'Benefícios', 'Gráficos', 'Relatório', 'Configurações', 'Sobre'], 'Mais: o menu, com Configurações e Sobre por último')
    is_equal(pg.inner_text('#sidebar [aria-current="page"]').strip(), 'Mais', 'Mais marcado na barra lateral')
    pg.screenshot(path=f'{SP}/shots/desk-menu.png')
    go_to_more(pg, 'config', 'dados', 800)
    is_equal((pg.inner_text('#app .uplink').strip(), pg.inner_text('#app .header h1'), pg.inner_text('#sidebar [aria-current="page"]').strip()), ('Mais', 'Configurações', 'Mais'), 'Configurações: ‹ Mais no alto e Mais marcado')
    # Os cartões em duas colunas; em linhas de dois, os dois de cada linha (abertos) terminando juntos
    pairs = """() => { const cs = [...document.querySelectorAll('#app .more-panel.tab-row > section.card')].filter(c => c.getClientRects().length)
        .map(c => ({r: c.getBoundingClientRect(), f: c.classList.contains('folded')}));
      const xs = new Set(cs.map(c => Math.round(c.r.left))).size, ls = {};
      cs.forEach(c => (ls[Math.round(c.r.top)] = ls[Math.round(c.r.top)] || []).push(c));
      const ps = Object.values(ls).filter(l => l.length === 2);
      return [xs, Object.values(ls).every(l => l.length <= 2), ps.filter(l => !l[0].f && !l[1].f).every(l => Math.abs(l[0].r.bottom - l[1].r.bottom) <= 1), ps.length > 0]; }"""
    is_equal(pg.evaluate(pairs), [2, True, True, True], 'Configurações › Dados: em linhas de dois, cada par terminando junto')
    # no cartão de meia largura, nenhum botão passa da borda dele (o Criar backup, os Baixar)
    outside = """() => [...document.querySelectorAll('#app .more-panel.tab-row > section.card')].flatMap(p => { const c = p.getBoundingClientRect();
      return [...p.querySelectorAll('.btn')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect())
        .filter(r => r.left < c.left - 1 || r.right > c.right + 1).map(() => p.id || p.className); })"""
    for tab in ('integracoes', 'opcoes', 'dados'):
        go_to_more(pg, 'config', tab, 900)
        is_equal(pg.evaluate(outside), [], f'Configurações › {tab}: os botões dentro do cartão')
        is_equal(pg.evaluate(pairs)[1:3], [True, True], f'Configurações › {tab}: cada par terminando junto')
        pg.screenshot(path=f'{SP}/shots/desk-config-{tab}.png', full_page=True)
    rows = pg.locator('#exportar .opts > li')
    is_equal([rows.nth(i).locator('.ot b').inner_text() for i in range(rows.count())], ['Lançamentos (CSV)', 'Investimentos (CSV)', 'Dados completos (JSON)', 'Tudo (ZIP)', 'Banco de dados (SQLite)'], 'Exportar: uma linha por arquivo (o relatório tem a sua linha no menu)')
    is_equal([rows.nth(i).locator('.btn').inner_text().strip() for i in range(rows.count())], ['Baixar CSV', 'Baixar CSV', 'Baixar JSON', 'Baixar ZIP', 'Baixar banco de dados'], 'Exportar: o botão de cada um')
    hrefs = [rows.nth(i).locator('a[href]').get_attribute('href') if rows.nth(i).locator('a[href]').count() else None for i in range(rows.count())]
    is_equal(hrefs, ['api/export/lancamentos', 'api/export/csv', 'api/export/json', 'api/export/zip', 'api/export/banco'], 'Exportar: os endereços')
    is_equal([urllib.request.urlopen(B + h).status for h in hrefs if h], [200] * 5, 'Exportar: os cinco arquivos baixam')
    # Uso da IA: fala conta como Falar
    k0 = get('api/ia/uso')['today'].get('kinds', {})
    post('api/ia/ler', {'modo': 'caixa', 'texto': 'gastei 45 no mercado', 'fala': True})
    post('api/ia/ler', {'modo': 'caixa', 'texto': 'gastei 45 no mercado'})
    k = get('api/ia/uso')['today'].get('kinds', {})
    is_equal((k.get('fala', 0) - k0.get('fala', 0), k.get('caixa', 0) - k0.get('caixa', 0)), (1, 1), 'Uso da IA: a fala conta como Falar, o texto como ler lançamentos')
    pg.reload(); pg.wait_for_timeout(1000)
    is_equal(pg.inner_text('.header h1'), 'Configurações', 'recarregar volta em Configurações')
    pg.click('[data-a="mais-aba"][data-v="integracoes"]'); pg.wait_for_timeout(1000)
    # Sem a lista dos tipos; os dois pedidos nos Últimos pedidos
    is_equal(pg.locator('.usage-kinds').count(), 0, 'Uso da IA na tela: sem o Em 7 dias')
    last = pg.locator('#uso-ia details.usage-last').text_content() or ''
    yes('Falar os lançamentos' in last and 'Ler lançamentos' in last, 'Uso da IA na tela: Falar e Ler lançamentos nos Últimos pedidos', last[:200])
    # tablet: volta às abas de baixo
    pg.set_viewport_size({'width': 900, 'height': 860}); pg.wait_for_timeout(300)
    is_equal((pg.locator('#sidebar').is_visible(), pg.locator('#nav').is_visible(), pg.locator('.top-acts').is_visible()), (False, True, False), 'a 900 px: abas de baixo, sem barra lateral nem ações no alto')
    print('ERROS', errors); b.close()
