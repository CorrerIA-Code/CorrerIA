"""O caminho principal: exemplo, fixo no cartão, pagar com outro valor, fatura futura, IA no caixa e nos
investimentos, imagem no formulário, banco com pessoas, categoria nova e fixo encerrado."""
import sys
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, state, month, go_to_more
SP=sys.argv[1]; errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, extra_http_headers={'X-Remote-User-Display-Name': 'Ana'}); pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' and 'Tunnel' not in m.text else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(700)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    d0=state(pg); is_equal([x['nome'] for x in d0['bancos']], ['Banco Lua', 'Banco Sol', 'Banco Coral', 'Corretora Norte', 'Banco Azul', 'Banco Verde'], 'bancos do exemplo'); yes(len(d0['lancamentos']) > 100, 'exemplo com lançamentos'); print('exemplo: lanc', len(d0['lancamentos']), 'rec', len(d0['recorrencias']), 'cats', len(d0['categorias']), 'bancos/contas', [(x['nome'], len(x['contas'])) for x in d0['bancos']])
    # 1) fixo no cartão
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300)
    pg.click('.choices [data-a="lanc-novo"][data-v="despesa"]'); pg.wait_for_timeout(300)
    pg.click('#lf-value'); pg.keyboard.type('5990')
    pg.fill('#lf-desc', 'Netflix')
    pg.click('[data-a="lf-set"][data-k="categoria"][data-v="c-assinaturas"]')
    pg.click('[data-a="lf-conta"][data-v="k-lua-ana"]'); pg.wait_for_timeout(150)
    pg.click('[data-a="lf-cartao"][data-v="1"]'); pg.wait_for_timeout(150)
    has(pg.locator('.page-sheet .help-text').first.inner_text(), 'Entra na fatura que vence em', 'no cartão, diz em que fatura entra')
    pg.click('[data-a="lf-set"][data-k="repete"][data-v="mensal"]'); pg.wait_for_timeout(150)
    pg.screenshot(path=f'{SP}/shots/d1-form-fixo.png')
    pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(700)
    d1=state(pg); r=[x for x in d1['recorrencias'] if x['descricao']=='Netflix']; is_equal(r and {k:r[0][k] for k in ('valor','dia','inicio','cartao','conta')}, {'valor': 59.9, 'dia': date.today().day, 'inicio': month(), 'cartao': True, 'conta': 'k-lua-ana'}, 'fixo no cartão criado')
    # 2) pagar conta de luz com outro valor
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="cx-modo"][data-v="lista"]'); pg.wait_for_timeout(300)
    light_power = pg.locator('.entry:has-text("Conta de luz") [data-a="lanc-pagar"]')
    # o exemplo já traz confirmado o que venceu até hoje: a luz (dia 21) só espera o Pagar antes do dia 21
    is_equal(light_power.count(), 1 if date.today().day < 21 else 0, 'conta de luz com Pagar (até o dia 20; depois, o exemplo já traz paga)')
    if light_power.count():
        light_power.first.click(); pg.wait_for_timeout(300)
        pg.fill('#pay-v', ''); pg.click('#pay-v'); pg.keyboard.type('28745'); pg.wait_for_timeout(100)
        pg.screenshot(path=f'{SP}/shots/d2-pagar.png')
        pg.click('[data-a="pg-ok"]'); pg.wait_for_timeout(600)
        d2=state(pg); m=[x for x in d2['lancamentos'] if x.get('recorrencia')=='r-luz' and x['competencia']==d2['historico'][-1]['d'][:7]]
        is_equal(m and (m[0]['valor'], m[0]['pago']), (287.45, True), 'luz paga com o valor do mês')
        is_equal([x['valor'] for x in d2['recorrencias'] if x['id']=='r-luz'], [260], 'o valor do fixo não muda')
    # 3) próximo mês mostra o fixo novo e a fatura
    pg.click('[data-a="cx-mes"][data-v="1"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="cx-mes"][data-v="1"]'); pg.wait_for_timeout(300)
    fat = pg.locator('.entry.invoice:has-text("Fatura Banco Lua"):has(.invoice-opener:has-text("Ana"))')  # A pessoa vai na linha de baixo
    is_equal(fat.count(), 1, 'fatura do Banco Lua da Ana daqui a 2 meses')
    if fat.count():
        fat.first.click(); pg.wait_for_timeout(300)
        is_equal(pg.locator('.invoice-items .entry:has-text("Netflix")').count(), 1, 'o fixo novo já está na fatura futura')
        pg.screenshot(path=f'{SP}/shots/d3-fatura.png', full_page=True)
    # 4) IA no caixa (texto)
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300); pg.click('.op[data-a="ia"]'); pg.wait_for_timeout(300)
    pg.fill('#ia-txt', 'gastei 45 no mercado ontem e recebi 150 do João'); pg.wait_for_timeout(100)
    pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2600)
    pg.screenshot(path=f'{SP}/shots/d4-ia-caixa.png')
    n_before=len(state(pg)['lancamentos'])
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(800)
    d4=state(pg); is_equal(len(d4['lancamentos'])-n_before, 8, 'IA no caixa: 8 lançamentos')
    is_equal(sorted(x['parcela'] for x in d4['lancamentos'] if x['descricao']=='Magazine Luiza'), ['2/6', '3/6', '4/6', '5/6', '6/6'], 'compra parcelada vira as parcelas que faltam')
    # 5) IA nos investimentos (imagem)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.locator('#inv-carteira').scroll_into_view_if_needed(); pg.wait_for_timeout(200)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300)
    with pg.expect_file_chooser() as fc: pg.click('[data-a="ia-de"][data-ini="arquivo"]')
    fc.value.set_files(f'{SP}/print.jpg'); pg.wait_for_timeout(700)
    pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2600)
    pg.screenshot(path=f'{SP}/shots/d5-ia-inv.png')
    n_inv=len(state(pg)['investimentos'])
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(800)
    d5=state(pg); is_equal(len(d5['investimentos']), n_inv+1, 'IA nos investimentos: um novo')
    yes(any(i.get('fotos') for i in d5['investimentos']), 'o print fica guardado no investimento')
    # 6) imagem no formulário
    pg.click('.invest >> nth=0'); pg.wait_for_timeout(300)
    with pg.expect_file_chooser() as fc: pg.click('[data-a="f-foto-add"]')
    fc.value.set_files(f'{SP}/print.jpg'); pg.wait_for_timeout(900)
    is_equal(pg.locator('.picture img').count(), 1, 'miniatura da imagem no formulário')
    pg.click('[data-a="f-salvar"]:not([data-mais])'); pg.wait_for_timeout(600)
    # 7) banco com pessoas
    go_to_more(pg, 'bancos')
    pg.click('[data-a="banco"][data-id="b-lua"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.account-ed').count(), 2, 'duas pessoas no Banco Lua')
    pg.click('[data-a="bc-add"]'); pg.wait_for_timeout(150)
    pg.fill('[data-fbc="pessoa"][data-i="2"]', 'Ana')
    pg.click('[data-a="bc-aba"][data-i="2"][data-v="cartoes"]'); pg.wait_for_timeout(150)  # O cartão fica na aba Cartões
    pg.click('[data-a="bc-cartao"][data-i="2"]'); pg.wait_for_timeout(150)
    pg.fill('[data-fbc="fechamento"][data-i="2"]', '7'); pg.fill('[data-fbc="vencimento"][data-i="2"]', '15')
    pg.screenshot(path=f'{SP}/shots/d6-banco.png')
    pg.click('[data-a="b-salvar"]:not([data-mais])'); pg.wait_for_timeout(600)
    d7=state(pg); is_equal([(c['pessoa'], c['cartao'], c['fechamento'], c['vencimento']) for c in d7['bancos'][0]['contas']][-1], ('Ana', True, 7, 15), 'conta nova com cartão')
    # 8) categoria nova e fixo encerrado
    go_to_more(pg, 'categorias')  # A tela delas, e o + cria uma
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(200)
    pg.fill('#cat-nome', 'Viagens'); pg.click('[data-a="cat-salvar"]:not([data-mais])'); pg.wait_for_timeout(500)
    go_to_more(pg, 'caixa')
    pg.click('[data-a="fixo"][data-id="r-musica"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="lf-excluir"]'); pg.wait_for_timeout(200)
    pg.click('[data-a="escolha"][data-v="1"]'); pg.wait_for_timeout(600)
    d8=state(pg); yes(any(c['nome']=='Viagens' for c in d8['categorias']), 'categoria nova')
    is_equal([r.get('fim') for r in d8['recorrencias'] if r['id']=='r-musica'], [month()], 'fixo encerrado neste mês (o passado fica)')
    pg.screenshot(path=f'{SP}/shots/d7-mais.png', full_page=True)
    print('ERROS', errors); b.close()
