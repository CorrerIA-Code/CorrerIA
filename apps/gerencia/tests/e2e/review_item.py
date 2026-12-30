"""Revisar antes, sem sair da conferência do Atualizar saldos: no investimento novo, todos os dados (valor, nome, banco,
tipo, rendimento, taxa, vencimento e liquidez); no que já existe, só o saldo; Pronto e Voltar retornam à lista e Atualizar
grava o novo com o que foi revisado e o saldo novo no que existia."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, data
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
    st0 = get('api/state'); n0 = len(st0['investimentos'])
    banks = {x['nome']: x['id'] for x in st0['bancos']}
    reserve = [i for i in st0['investimentos'] if i.get('banco') == banks['Banco Lua'] and i.get('titular') != 'terceiros'][0]
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300)
    pg.click('.op[data-a="ia-saldos"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="ias-pessoa"][data-v="meu"]'); pg.wait_for_timeout(200)
    pg.fill('#ia-txt', 'Banco Lua, valor atualizado, R$ 30.000\nBanco Mar, valor atualizado, R$ 700'); pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2500)
    is_equal((pg.inner_text('.dialog-header h2'), pg.locator('.ai-item').count()), ('Conferir os saldos', 2), 'conferir: um item por saldo')
    pg.locator('[data-a="iai-revisar"]').nth(1).click(); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Revisar investimento novo', 'Revisar antes do novo (Banco Mar)')
    is_equal(sorted(pg.locator('[data-iae]').evaluate_all('es => es.map(e => e.dataset.iae)')), sorted(['valor', 'nome', 'banco', 'tipo', 'indexador', 'taxa', 'vencimento']), 'novo: valor, nome, banco, tipo, rendimento, taxa e vencimento')
    is_equal(pg.locator('[data-a="iae-liq"]').all_inner_texts(), ['Diária', 'No vencimento'], 'novo: e a liquidez')
    is_equal(pg.locator('[data-a="iae-ok"]').count(), 1, 'continua na janela da IA (com Pronto)')
    pg.fill('#iae-nome', 'CDB Mar 2027'); pg.select_option('#iae-kind', 'cdb'); pg.wait_for_timeout(200)
    pg.fill('#iae-rate', '120'); data(pg, 'iae-venc', '2027-12-01')
    pg.screenshot(path=f'{SP}/shots/revisar-item.png')
    pg.click('[data-a="iae-ok"]'); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir os saldos', 'Pronto volta para a conferência')
    is_equal(pg.locator('.ai-item').nth(1).inner_text().split('\n')[0], 'Banco Mar · CDB Mar 2027', 'a linha mostra o que foi revisado')
    is_equal(pg.locator('.ai-item').count(), 2, 'o resto como estava')
    pg.locator('[data-a="iai-revisar"]').first.click(); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('.dialog-header h2'), f"Revisar {reserve['nome']}", 'Revisar o que já existe (o do Banco Lua)')
    is_equal(pg.locator('[data-iae]').evaluate_all('es => es.map(e => e.dataset.iae)'), ['valor'], 'existente: só o saldo')
    pg.click('[data-a="iae-voltar"]'); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir os saldos', 'Voltar volta para a conferência')
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(1200)
    st = get('api/state')['investimentos']
    is_equal(len(st), n0 + 1, 'Atualizar: um investimento novo')
    new_item = [i for i in st if i['nome'] == 'CDB Mar 2027']
    is_equal([(i['tipo'], i['indexador'], i['taxa'], i['vencimento'], i['valor'], i['titular']) for i in new_item], [('cdb', 'cdi_pct', 120, '2027-12-01', 700, 'meu')], 'o novo com os dados revisados')
    r = [i for i in st if i['id'] == reserve['id']][0]
    is_equal((r['valor'], r['data_valor']), (30000, date.today().isoformat()), 'o que existia com o saldo novo, de hoje')
    print('ERROS', errors); b.close()
