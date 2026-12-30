"""Atualizar saldos com IA (de uma pessoa de fora): conferir, aporte no existente e investimento novo dela."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
def post(p, c):
    r = urllib.request.Request(B + p, data=json.dumps(c).encode(), method='POST', headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1000)
    st = get('api/state'); banks = {x['id']: x['nome'] for x in st['bancos']}
    trd = [i for i in st['investimentos'] if i.get('titular') == 'terceiros']
    print('terceiros:', [(i['nome'], banks.get(i['banco']), i.get('terceiro'), i['valor']) for i in trd])
    target = trd[0]; person = target['terceiro']; bank = banks.get(target['banco'])
    text = f"{bank}, valor atualizado, R$ {int(target['valor']) + 1500}\nCofrinho, valor atualizado, R$ 600"
    # Novo investimento > Ler: textos de investimento
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.op[data-a="ia-saldos"]').count(), 1, 'Adicionar tem Atualizar saldos')
    pg.click('.op[data-a="novo-inv"]'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.imp-balances').count(), 1, 'o novo investimento oferece atualizar saldos')
    pg.click('[data-a="ia-de"][data-ini="texto"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Colar mensagem', 'ler um texto')
    has(pg.get_attribute('#ia-txt', 'placeholder'), 'Ex.:', 'com exemplo de investimento')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    if pg.locator('.page-sheet').count(): pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    # Carteira > Terceiros > pessoa
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.click('[data-a="filtro"][data-v="terc"]'); pg.wait_for_timeout(300)
    if pg.locator(f'[data-a="pessoa-f"][data-v="{person}"]').count(): pg.click(f'[data-a="pessoa-f"][data-v="{person}"]'); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('.ai-balances-btn'), f'Atualizar investimentos de {person} com IA', 'botão com o nome da pessoa')
    pg.click('.ai-balances-btn'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), f'Atualizar investimentos de {person}', 'janela da pessoa')
    is_equal(pg.inner_text('[data-a="ias-pessoa"].on'), person, 'a pessoa já marcada')
    pg.screenshot(path=f'{SP}/shots/saldos-entrada.png')
    pg.fill('#ia-txt', text); pg.wait_for_timeout(100)
    pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir os saldos', 'janela de conferir')
    has(pg.inner_text('.ai-balances-result') if pg.locator('.ai-balances-result').count() else '', 'Aportes R$', 'resumo com os aportes')
    items = pg.locator('.ai-item').all_inner_texts()
    is_equal(len(items), 2, 'um item por saldo')
    has(items[0], target['nome'], 'o primeiro é o investimento que já existe')
    has(items[0], '+ R$', 'com a diferença')
    has(items[1], 'Cofrinho', 'o segundo é novo')
    has(items[1], 'R$ 600,00', 'com o valor')
    is_equal(pg.inner_text('[data-a="ia-salvar"]'), 'Atualizar 2', 'botão')
    pg.screenshot(path=f'{SP}/shots/saldos-conferir.png', full_page=False)
    # troca o segundo para um investimento existente e depois volta a novo
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(1200)
    st2 = get('api/state')
    a2 = [i for i in st2['investimentos'] if i['id'] == target['id']][0]
    new_item = [i for i in st2['investimentos'] if i['nome'] == 'Cofrinho']
    is_equal(a2['valor'], int(target['valor']) + 1500, 'o saldo novo no investimento que existia')
    is_equal([(n['titular'], n.get('terceiro'), n['valor']) for n in new_item], [('terceiros', person, 600)], 'o novo fica com a mesma pessoa')
    is_equal(get('api/ia/uso')['today'].get('kinds', {}).get('saldos'), 1, 'conta no uso da IA')
    print('ERROS', errors); b.close()
