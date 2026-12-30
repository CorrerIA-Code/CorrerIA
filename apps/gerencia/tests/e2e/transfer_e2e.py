"""Transferir entre investimentos: valor, destino, tudo (e tirar da carteira) e mais do que tem."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values, photo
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
    invs = get('api/state')['investimentos']
    n0 = len(invs)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(500)
    pg.locator('.invest').first.click(); pg.wait_for_timeout(600)
    is_equal(pg.locator('.page-sheet .invest-actions .btn').all_inner_texts(), ['Aplicar mais', 'Transferir'], 'botões lado a lado')
    wid = [round(pg.locator('.page-sheet .invest-actions .btn').nth(i).bounding_box()['width']) for i in range(pg.locator('.page-sheet .invest-actions .btn').count())]
    is_equal(len(set(wid)), 1, f'do mesmo tamanho {wid}')
    photo(pg, '.invest-apply', f'{SP}/shots/inv-acoes.png')
    pg.click('.page-sheet [data-a="inv-transferir"]'); pg.wait_for_timeout(500)
    tit = pg.inner_text('.dialog-header h2'); has(tit, 'Transferir de ', 'janela Transferir')
    is_equal(pg.locator('[data-a="tr-para"]').count(), n0 - 1, 'destinos: todos os outros')
    of_name = tit.replace('Transferir de ', '')
    src = [i for i in invs if i['nome'] == of_name][0]
    pg.click('[data-a="tr-ok"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.msg-error').all_inner_texts(), ['Coloque o valor.'], 'sem valor não transfere')
    pg.fill('#transfer-v', ''); pg.type('#transfer-v', '500000'); pg.wait_for_timeout(200)
    is_equal(pg.inner_text('[data-a="tr-ok"]'), 'Transferir R$ 5.000', 'o valor no botão')
    pg.click('[data-a="tr-ok"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.msg-error').all_inner_texts(), ['Escolha para onde vai o dinheiro.'], 'sem destino não transfere')
    target = pg.locator('[data-a="tr-para"]').nth(1); target_id = target.get_attribute('data-v'); target.click(); pg.wait_for_timeout(300)
    to0 = [i for i in invs if i['id'] == target_id][0]
    stays, to_before, to_after = values(pg.inner_text('#transfer-help'))
    near(to_after - to_before, 5000, 'mostra como fica o destino')
    pg.screenshot(path=f'{SP}/shots/transferir.png')
    pg.click('[data-a="tr-ok"]'); pg.wait_for_timeout(1000)
    st = get('api/state')['investimentos']
    src1 = [i for i in st if i['id'] == src['id']][0]; to1 = [i for i in st if i['id'] == target_id][0]
    near(src1['valor'], stays, 'a origem fica com o que foi mostrado')
    near(to1['valor'], to_after, 'o destino recebe')
    is_equal(pg.locator('.page-sheet').count(), 0, 'a janela fecha')
    # tudo e tirar da carteira
    pg.locator('.invest').first.click(); pg.wait_for_timeout(500)
    pg.click('.page-sheet [data-a="inv-transferir"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="tr-tudo"]'); pg.wait_for_timeout(300)
    yes(values('R$ ' + pg.input_value('#transfer-v'))[0] > 0, 'Tudo preenche o valor de hoje')
    is_equal(pg.locator('[data-a="tr-apagar"]').all_inner_texts(), ['Manter na carteira', 'Tirar da carteira'], 'tudo: pergunta se tira da carteira')
    pg.click('[data-a="tr-apagar"][data-v="1"]'); pg.wait_for_timeout(200)
    pg.locator('[data-a="tr-para"]').nth(0).click(); pg.wait_for_timeout(200)
    pg.click('[data-a="tr-ok"]'); pg.wait_for_timeout(1000)
    is_equal(len(get('api/state')['investimentos']), n0 - 1, 'zerado e tirado da carteira')
    # mais que o valor
    pg.locator('.invest').first.click(); pg.wait_for_timeout(500)
    pg.click('.page-sheet [data-a="inv-transferir"]'); pg.wait_for_timeout(400)
    pg.type('#transfer-v', '999999999'); pg.locator('[data-a="tr-para"]').nth(0).click(); pg.click('[data-a="tr-ok"]'); pg.wait_for_timeout(300)
    has(' '.join(pg.locator('.msg-error').all_inner_texts()), 'Passa do valor de hoje', 'mais do que tem: recusa')
    print('ERROS', errors); b.close()
