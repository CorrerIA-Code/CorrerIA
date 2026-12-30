"""Bem de terceiros (tipo Bens, sem o InventarIA): o formulário só pede nome, valor e categoria; salva com a taxa da
categoria, fica fora do patrimônio, muda com a tabela de Configurações › Opções e aparece na Evolução e na Divisão de terceiros."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values, go_to_more
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
loses_month = lambda v, t: v * (1 - (1 - t / 100) ** (1 / 12))
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    pat0 = pg.get_attribute('.scoreboard-num', 'aria-label')
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="f-set"][data-k="titular"][data-v="terceiros"]'); pg.wait_for_timeout(200)
    pg.fill('[data-f="terceiro"]', 'Carla')
    pg.click('[data-a="f-tipo"][data-v="bens"]'); pg.wait_for_timeout(300)
    vis = lambda t: pg.locator(f'.page-sheet .form-field:has(.lbl:text-is("{t}"))').first.is_visible() if pg.locator(f'.page-sheet .form-field:has(.lbl:text-is("{t}"))').count() else False
    is_equal({t: vis(t) for t in ('Banco', 'Rendimento', 'Categoria', 'Liquidez')}, {'Banco': False, 'Rendimento': False, 'Categoria': True, 'Liquidez': False}, 'tipo Bens: só a categoria (sem banco, rendimento nem liquidez)')
    pg.click('[data-a="f-set"][data-k="categoria_bem"][data-v="veiculos"]'); pg.wait_for_timeout(200)
    is_equal(pg.locator('.form-field:has(.lbl:text-is("Categoria")) .help-text').inner_text(), 'Perde 15% por ano. As taxas ficam em Configurações › Opções.', 'Veículos: perde 15% por ano')
    pg.fill('#f-nome', 'Carro da Carla'); pg.locator('#f-value').click(); pg.keyboard.type('6000000')
    pg.screenshot(path=f'{SP}/shots/bens-terc-form.png')
    pg.click('[data-a="f-salvar"]:not([data-mais])'); pg.wait_for_timeout(900)
    inv = [i for i in get('api/state')['investimentos'] if i['nome'] == 'Carro da Carla'][0]
    is_equal((inv['tipo'], inv['indexador'], inv['taxa'], inv.get('categoria_bem'), inv['banco'], inv['titular'], inv['terceiro'], inv['valor']),
          ('bens', 'deprecia', 15, 'veiculos', '', 'terceiros', 'Carla', 60000), 'salvo como bem de terceiros, perdendo 15% a.a.')
    card = pg.locator('.invest:has-text("Carro da Carla")').inner_text()
    is_equal(card.split('\n')[:5], ['Carro da Carla', 'R$ 60.000,00', 'Bens · Veículos', 'perde 15% a.a.', 'De Carla'], 'cartão: valor, categoria, perda e dono')
    near(values(card)[1], round(loses_month(60000, 15), 2), 'cartão: perde por mês', tol=0.02)
    has(card, 'valor de ' + date.today().strftime('%d/%m'), 'cartão: valor de hoje')
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(400)
    is_equal(pg.get_attribute('.scoreboard-num', 'aria-label'), pat0, 'o patrimônio não muda (bens de terceiros ficam fora)')
    go_to_more(pg, 'config', 'opcoes', 500)
    has(pg.inner_text('#perda-bens'), 'Veículos\nR$ 60.000', 'Configurações › Opções: Veículos na tabela de perda, com o valor')
    is_equal(pg.input_value('[data-bens-taxa="veiculos"]'), '15', 'tabela: veículos 15%')
    pg.fill('[data-bens-taxa="veiculos"]', '12'); pg.press('[data-bens-taxa="veiculos"]', 'Tab'); pg.wait_for_timeout(1000)
    st = get('api/state')
    inv = [i for i in st['investimentos'] if i['nome'] == 'Carro da Carla'][0]
    is_equal((inv['taxa'], st['ajustes'].get('bens_taxas')), (12, {'veiculos': 12}), 'mudar a taxa da categoria muda o carro')
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    pg.click('[data-a="filtro"][data-v="terc"]'); pg.wait_for_timeout(500)
    years = int(pg.inner_text('.chips.c5 .chip.on').split()[0])
    duo = pg.inner_text('#inv-evolucao .stat-duo')
    today_third = values(duo)[0]
    near(values(duo.split('bens −')[-1])[0] if 'bens −' in duo else None, round(60000 - 60000 * 0.88 ** years), f'Evolução de terceiros: o carro perde 12% a.a. em {years} anos', tol=0.6)
    pg.locator('#inv-divisao').scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    pg.click('[data-a="g"][data-k="gAgrup"][data-v="tipo"]'); pg.wait_for_timeout(400)
    comps = pg.locator('.composition').all_inner_texts()
    is_equal([x.split('\n')[0] for x in comps], ['Bens', 'Poupança', 'CDB', 'Caixinha'], 'Divisão de terceiros por tipo, Bens primeiro')
    has(comps[0], f'1 investimento · perde ≈ R$ {round(loses_month(60000, 12))}/mês', 'Divisão: o bem perde por mês, com a taxa nova')
    yes(abs(sum(values(x)[-1] for x in comps) - today_third) <= len(comps), 'a Divisão soma o Hoje da Evolução', (today_third, comps))
    near(float(comps[0].split('\n')[-1].rstrip('%').replace(',', '.')), round(60000 / today_third * 100, 1), 'Divisão: a porcentagem do bem', tol=0.051)
    print('ERROS', errors); b.close()
