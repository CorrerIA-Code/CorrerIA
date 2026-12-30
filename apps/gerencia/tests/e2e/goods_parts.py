"""Bem de terceiros separado por categoria: as partes (Imóveis, Veículos, Móveis) somam o total, cada uma com a taxa da
sua categoria (a do bem é a média ponderada); a tabela de Configurações › Opções muda a taxa das partes (negativa valoriza),
a Evolução de terceiros mostra a valorização e, ao reabrir, as partes voltam."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
PARTS = {'imoveis': 500000, 'veiculos': 60000, 'moveis': 20000}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="f-set"][data-k="titular"][data-v="terceiros"]'); pg.wait_for_timeout(200)
    pg.fill('[data-f="terceiro"]', 'Carla')
    pg.click('[data-a="f-tipo"][data-v="bens"]'); pg.wait_for_timeout(300)
    cats = pg.locator('[data-k="categoria_bem"]').all_inner_texts()
    is_equal(cats[:2], ['Imóveis', 'Veículos'], 'categorias: Imóveis e Veículos primeiro')
    yes({'Eletrônicos', 'Móveis', 'Outros'} <= set(cats) and cats[-1] == 'Outros', 'categorias de costume (sem o InventarIA), Outros por último', cats)
    pg.click('[data-a="f-dividir"][data-v="1"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('[data-fparte]').count(), len(cats), 'separar: um campo por categoria')
    yes(pg.get_attribute('#f-value', 'readonly') is not None, 'separado, o total não se digita')
    for k, v in PARTS.items():
        pg.locator(f'[data-fparte="{k}"]').click(); pg.keyboard.type(str(v * 100))
    pg.wait_for_timeout(200)
    has(pg.inner_text('#parts-sum'), 'Total: R$ 580.000,00.', 'a soma das partes')
    is_equal(pg.input_value('#f-value'), '580.000,00', 'o total é a soma')
    pg.fill('#f-nome', 'Bens da Carla')
    pg.screenshot(path=f'{SP}/shots/bens-partes.png', full_page=False)
    pg.click('[data-a="f-salvar"]:not([data-mais])'); pg.wait_for_timeout(900)
    inv = [i for i in get('api/state')['investimentos'] if i['nome'] == 'Bens da Carla'][0]
    media = round((500000 * 0 + 60000 * 15 + 20000 * 10) / 580000, 2)
    is_equal((inv['valor'], inv['taxa'], inv['categoria_bem'], inv['titular'], inv['terceiro']), (580000, media, 'varias', 'terceiros', 'Carla'), 'salvo com o total e a taxa média ponderada')
    is_equal([(x['categoria'], x['valor'], x['taxa']) for x in inv['partes']], [('imoveis', 500000, 0), ('veiculos', 60000, 15), ('moveis', 20000, 10)], 'cada parte com a taxa da categoria')
    card = pg.locator('.invest:has-text("Bens da Carla")').inner_text()
    is_equal(card.split('\n')[:5], ['Bens da Carla', 'R$ 580.000,00', 'Bens · 3 categorias', 'perde 1,9% a.a.', 'De Carla'], 'cartão: total, 3 categorias, perda média e dono')
    # o "perde ≈ por mês" do cartão soma a perda de cada parte, na taxa dela (como o valor de hoje e a Evolução)
    near(values(card)[1], round(60000 * (1 - 0.85 ** (1 / 12)) + 20000 * (1 - 0.9 ** (1 / 12)), 2), 'cartão: perde por mês, somando as partes', tol=0.02)
    go_to_more(pg, 'config', 'opcoes')
    tab = pg.inner_text('#perda-bens')
    has(tab, 'Valor dos bens por ano', 'Configurações › Opções: a tabela de perda e valorização')
    for name, v in (('Imóveis', 'R$ 500.000'), ('Veículos', 'R$ 60.000'), ('Móveis', 'R$ 20.000')):
        has(tab, f'{name}\n{v}', f'tabela: {name} com o valor que tem')
    is_equal([pg.input_value(f'[data-bens-taxa="{k}"]') for k in PARTS], ['0', '15', '10'], 'tabela: as taxas de costume (imóveis 0%)')
    # imóveis valorizam 4% ao ano: Valoriza e a % ao lado (o teclado do celular não tem o "−")
    pg.click('[data-a="bens-dir"][data-k="imoveis"][data-v="-1"]'); pg.wait_for_timeout(200)
    pg.fill('[data-bens-taxa="imoveis"]', '4'); pg.press('[data-bens-taxa="imoveis"]', 'Tab'); pg.wait_for_timeout(900)
    is_equal(pg.inner_text('[data-a="bens-dir"][data-k="imoveis"].on'), 'Valoriza', 'imóveis: Valoriza marcado')
    is_equal(pg.input_value('[data-bens-taxa="imoveis"]'), '4', 'e a % sem sinal')
    photo(pg, '#perda-bens', f'{SP}/shots/bens-taxas.png')
    yes(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'a tabela não passa da largura')
    inv = [i for i in get('api/state')['investimentos'] if i['nome'] == 'Bens da Carla'][0]
    is_equal([(x['categoria'], x['taxa']) for x in inv['partes']], [('imoveis', -4), ('veiculos', 15), ('moveis', 10)], 'imóveis −4%: a parte de imóveis muda')
    is_equal(inv['taxa'], round((500000 * -4 + 60000 * 15 + 20000 * 10) / 580000, 2), 'e a taxa média do bem acompanha')
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    pg.click('[data-a="filtro"][data-v="terc"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="g"][data-k="gAnos"][data-v="10"]'); pg.wait_for_timeout(400)
    duo = pg.inner_text('#inv-evolucao .stat-duo')
    in10 = 500000 * 1.04 ** 10 + 60000 * 0.85 ** 10 + 20000 * 0.9 ** 10
    has(duo, 'bens +R$', 'Evolução de terceiros: os bens valorizam no total')
    near(values(duo.split('bens +')[-1])[0] if 'bens +' in duo else None, round(in10 - 580000), 'cada parte com a sua taxa em 10 anos', tol=1)
    # reabrir: as partes voltam
    pg.locator('#inv-carteira').scroll_into_view_if_needed(); pg.wait_for_timeout(300)
    pg.locator('.invest:has-text("Bens da Carla")').click(); pg.wait_for_timeout(400)
    is_equal([pg.input_value(f'[data-fparte="{k}"]') for k in PARTS], ['500.000,00', '60.000,00', '20.000,00'], 'reaberto: as partes voltam')
    print('ERROS', errors); b.close()
