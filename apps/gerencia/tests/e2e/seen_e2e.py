"""Pago fica verde com o visto, como no CronologIA: no Caixa, o que já foi pago tem o visto e o que falta tem o círculo
(sem o botãozinho de antes); tocar no círculo abre a confirmação (Paguei) e a linha fica verde."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes, month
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
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(500)
    # este mês: cada pago tem o visto; cada círculo fica numa linha que ainda falta
    done, seen_items = pg.locator('.entry.completed').count(), pg.locator('.entry.completed > .watched.on').count()
    is_equal(seen_items, done, 'este mês: toda linha paga (verde) tem o visto')
    is_equal(pg.locator('.watched.on').count(), done, 'este mês: só as pagas têm o visto')
    circ = pg.locator('button.watched').count()
    is_equal(pg.locator('.entry:not(.completed) > button.watched').count(), circ, 'este mês: os círculos ficam nas que faltam')
    yes(done + circ > 0, 'este mês tem lançamentos', (done, circ))
    is_equal(pg.locator('.pagar').count(), 0, 'sem o botãozinho antigo de pagar')
    pg.screenshot(path=f'{SP}/shots/caixa-vistos.png')
    # mês que vem: tudo falta; o círculo do aluguel abre a confirmação e grava
    pg.click('[data-a="cx-mes"][data-v="1"]'); pg.wait_for_timeout(400)
    is_equal(pg.locator('.entry.completed').count(), 0, 'mês que vem: nada pago ainda')
    yes(pg.locator('button.watched').count() > 0, 'mês que vem: os fixos com o círculo')
    btn = pg.locator('.entry:has-text("Aluguel") button.watched[data-a="lanc-pagar"]')
    is_equal(btn.count(), 1, 'o aluguel do mês que vem tem o círculo')
    if btn.count():
        is_equal(btn.get_attribute('aria-label'), 'Paguei: Aluguel', 'o círculo diz o que faz')
        lid = btn.get_attribute('data-id')
        is_equal(lid, f'v:r-alug:{month(1)}', 'o fixo ainda não lançado tem o id do mês')
        btn.scroll_into_view_if_needed(); btn.click(); pg.wait_for_timeout(600)
        is_equal(pg.locator('.dialog-header h2').all_inner_texts(), ['Confirmar pagamento'], 'tocar no círculo abre a confirmação')
        is_equal([x.strip() for x in pg.locator('.dialog-footer .btn').all_inner_texts()], ['Paguei'], 'botões: só o Paguei (1.130.2: sem o Cancelar)')
        pg.locator('.dialog-footer .btn.pri').last.click(); pg.wait_for_timeout(900)
        is_equal(pg.locator('.dialog-header h2').all_inner_texts(), [], 'Paguei fecha a janela')
        l = [x for x in get('api/state')['lancamentos'] if x.get('recorrencia') == 'r-alug' and x.get('competencia') == month(1)]
        is_equal([(x['valor'], x['pago']) for x in l], [(2300, True)], 'o fixo vira um lançamento pago, com o valor padrão')
        if l:
            is_equal(pg.locator(f'.entry.completed[data-id="{l[0]["id"]}"] > .watched.on').count(), 1, 'a linha fica verde, com o visto')
            is_equal(pg.locator('.entry:has-text("Aluguel") button.watched').count(), 0, 'e sem o círculo')
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(300)
    print('ERROS', errors); b.close()
