"""IA do Home Assistant sem escolher o tipo: a IA separa lançamentos e investimentos; da tela de investimentos, só investimentos."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, device_scale_factor=2, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300); pg.click('.op[data-a="ia"]'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.page-sheet .seg').count(), 0, 'não pede para escolher o tipo')
    is_equal(pg.inner_text('[data-a="ia-arq"]'), 'Fatura, print, foto ou PDF', 'botão do arquivo')
    pg.fill('#ia-txt', 'paguei 180 da luz ontem, tenho que pagar o boleto do IPVA e apliquei 15 mil no CDB do Banco Sol a 112% do CDI')
    pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2600)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir o que a IA leu', 'janela de conferir')
    has(pg.inner_text('.dialog-body p'), 'Achei 1 lançamento e 1 investimento', 'diz o que achou')
    is_equal(pg.locator('.ai-sec').all_inner_texts(), ['Lançamentos', 'Investimentos'], 'separa em duas partes')
    is_equal(pg.inner_text('[data-a="ia-salvar"]'), 'Adicionar 2', 'salva os dois')
    pg.screenshot(path=f'{SP}/shots/ia-auto-conferir.png', full_page=True)
    n0 = len(get('api/state')['lancamentos']); i0 = len(get('api/state')['investimentos'])
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(1000)
    d = get('api/state')
    is_equal(len(d['lancamentos']) - n0, 1, 'um lançamento novo')
    is_equal(len(d['investimentos']) - i0, 0, 'o aporte vai no CDB que já existe (não cria outro)')
    is_equal(pg.inner_text('.header h1'), 'Caixa', 'depois de salvar, mostra o caixa')
    # só investimento
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300); pg.click('[data-a="ia-de"][data-ini="texto"]'); pg.wait_for_timeout(400)
    pg.fill('#ia-txt', 'saldo da LCA do Banco Mar e do CDB do Banco Sol'); pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2600)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir investimentos', 'da tela de investimentos: só investimentos')
    is_equal(pg.locator('.ai-sec').count(), 0, 'sem a parte de lançamentos')
    is_equal(pg.inner_text('[data-a="ia-salvar"]'), 'Adicionar 2', 'os dois investimentos')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # Falar, sem escolher
    is_equal(get('api/ia/uso')['today'].get('kinds', {}).get('ler'), 2, 'as duas leituras contam no uso da IA')
    print('ERROS', errors); b.close()
