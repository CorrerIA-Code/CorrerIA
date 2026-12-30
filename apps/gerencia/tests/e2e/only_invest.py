"""Colar mensagem a partir do Novo investimento: só investimentos (nada vai para o caixa); um valor com banco ou nome é o
saldo dele, "dinheiro" vira um investimento sem rendimento e o dono vem do texto ("tudo dinheiro da Carla")."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal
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
    st0 = get('api/state'); nl0 = len(st0['lancamentos']); ni0 = len(st0['investimentos'])
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="ia-de"][data-ini="texto"]'); pg.wait_for_timeout(400)
    pg.fill('#ia-txt', '15mil dinheiro\n21.500,00 Banco Lua\n\nTudo dinheiro da Carla'); pg.click('[data-a="ia-ler"]')
    # a leitura pela IA de mentira pode demorar mais que 2,6 s numa máquina ocupada (o GitHub): espera a conferência
    pg.wait_for_function("() => { const h = document.querySelector('.dialog-header h2'); return h && h.textContent !== 'Lendo com IA'; }", timeout=20000)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir investimentos', 'conferir só investimentos')
    is_equal(pg.locator('[data-iai="contasel"]').count(), 0, 'nenhum lançamento para o caixa')
    items = [it.inner_text().split('\n') for it in pg.locator('.ai-item').all()]
    is_equal([x[0] for x in items], ['Dinheiro', 'Banco Lua'], 'um investimento por valor')
    is_equal([[y for y in x if y.startswith('Novo investimento de')] for x in items], [['Novo investimento de Carla, com R$ 15.000,00'], ['Novo investimento de Carla, com R$ 21.500,00']], 'novos, da Carla, com o saldo lido ("15mil", "21.500,00")')
    pg.screenshot(path=f'{SP}/shots/so-invest.png')
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(1200)
    st = get('api/state')
    is_equal(len(st['lancamentos']) - nl0, 0, 'salvar não lança nada no caixa')
    is_equal([(i['nome'], i['tipo'], i['titular'], i.get('terceiro'), i['valor'], i['indexador']) for i in st['investimentos'][ni0:]],
          [('Dinheiro', 'dinheiro', 'terceiros', 'Carla', 15000, 'parado'), ('Banco Lua', 'outro', 'terceiros', 'Carla', 21500, 'cdi_pct')], 'os novos da Carla: o dinheiro sem rendimento e o saldo do Banco Lua')
    print('ERROS', errors); b.close()
