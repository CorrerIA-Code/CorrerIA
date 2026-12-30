"""Salário bruto com impostos na fonte e despesa ligada: a lista mostra os descontos e o líquido; confirmar o salário de
outro valor recalcula os impostos e dá baixa no plano de saúde junto; o formulário do plano mostra a ligação; Ler recibo
com IA preenche o bruto, os impostos em % e as despesas ligadas e confere com o líquido; o CSV traz os descontos."""
import os, sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, near, values, month, photo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app'))
from services import calc
SP=sys.argv[1]; errors=[]
B='http://localhost:8099/'
def st(): return json.loads(urllib.request.urlopen(B+'api/state').read())
INSS, RATE, PLAN_DATA = 10, 5, 650  # descontos do salário do exemplo
r2 = lambda v: round(v + 1e-9, 2)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme='dark'); pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    # o exemplo dá como feito o que já passou do mês: do dia 5 em diante o salário (e o plano) do mês já viriam recebidos.
    # Tira, para o teste não depender da data (fica como do dia 1 ao 4: o salário do mês a receber)
    d=st(); d['lancamentos']=[l for l in d['lancamentos'] if not (l.get('recorrencia') in ('r-sal', 'r-plano') and l.get('competencia')==month())]
    urllib.request.urlopen(urllib.request.Request(B+'api/state', data=json.dumps(d).encode(), method='PUT', headers={'Content-Type': 'application/json'}))
    pg.reload(); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(500)
    lin=pg.locator('.entry:has-text("Salário")').first
    raw = values(lin.locator('.entry-d b').inner_text())[0]
    tog=pg.locator('.desc-tog').first
    desc = r2(r2(raw * INSS / 100) + r2(raw * RATE / 100) + PLAN_DATA)
    is_equal(tog.inner_text().split('\n'), ['3 descontos · líquido ' + calc.fmt_brl(raw - desc), '− ' + calc.fmt_brl(desc)], 'salário na lista: 3 descontos e o líquido')
    tog.click(); pg.wait_for_timeout(300)
    items = [t.split('\n') for t in pg.locator('.desc-items .entry').all_inner_texts()]
    is_equal([(x[1], x[2], values(x[3])[0]) for x in items],
          [('INSS', 'Impostos e taxas · 10% do bruto · na fonte', r2(raw * INSS / 100)), ('Imposto de renda', 'Impostos e taxas · 5% do bruto · na fonte', r2(raw * RATE / 100)), ('Plano de saúde', 'Saúde · fixo · baixa junto', PLAN_DATA)],
          'os descontos: impostos em % do bruto e o plano ligado')
    photo(pg, lin, f'{SP}/shots/s0-linha.png')
    box=lin.bounding_box()
    pg.screenshot(path=f'{SP}/shots/s1-lista.png', clip={'x':0,'y':max(0,box['y']-60),'width':396,'height':420})
    # próximo mês: Recebi no salário
    pg.click('[data-a="cx-mes"][data-v="1"]'); pg.wait_for_timeout(400)
    salt=pg.locator('.entry:has-text("Salário")').first
    is_equal(salt.inner_text().split('\n')[1:], ['Salário', 'Salário · Banco Coral · Ana · fixo', '+ R$ 9.500,00', 'A receber'], 'mês que vem: o salário com o bruto padrão, a receber')
    salt.locator('[data-a="lanc-pagar"]').click(); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Confirmar recebimento', 'o círculo abre Confirmar recebimento')
    is_equal(pg.locator('[data-a="lf-pago"][data-v="1"].on').count(), 1, 'já como recebido')
    pg.fill('#lf-value',''); pg.type('#lf-value','1250000'); pg.wait_for_timeout(300)
    d125 = r2(1250 + 625 + PLAN_DATA)
    is_equal(pg.inner_text('#lf-desc-result').split('\n')[:7], ['Bruto', 'R$ 12.500,00', 'Descontos', '− ' + calc.fmt_brl(d125), 'Líquido', calc.fmt_brl(12500 - d125), 'cai na conta'], 'outro bruto: os impostos acompanham')
    photo(pg, '.desc-sec', f'{SP}/shots/s2-impostos.png')
    pg.click('[data-a="lf-salvar"][data-v="este"]'); pg.wait_for_timeout(1200)
    d=st(); nxt = month(1)
    sl=[l for l in d['lancamentos'] if l.get('recorrencia')=='r-sal' and l.get('competencia')==nxt]
    pl=[l for l in d['lancamentos'] if l.get('recorrencia')=='r-plano' and l.get('competencia')==nxt]
    is_equal([(x['valor'], x['pago'], x['data']) for x in sl], [(12500, True, f'{nxt}-05')], 'Só este mês: o salário recebido com o valor do mês')
    is_equal([(x['valor'], x['pago'], x['data'], x.get('vinculo')) for x in pl], [(PLAN_DATA, True, f'{nxt}-05', 'r-sal')], 'o plano de saúde fica pago junto, no mesmo dia')
    is_equal([r['valor'] for r in d['recorrencias'] if r['id']=='r-sal'], [9500], 'o bruto padrão continua o mesmo')
    # plano: formulário
    pg.locator('.desc-tog').first.click(); pg.wait_for_timeout(300)
    pg.locator('.desc-items .entry:has-text("Plano de saúde")').first.click(); pg.wait_for_timeout(500)
    is_equal((pg.locator('#lf-linked').input_value(), pg.inner_text('.linked-st').strip()), ('r-sal', 'Baixa com Salário'), 'o formulário do plano: descontado do salário, baixa com ele')
    pg.screenshot(path=f'{SP}/shots/s3-plano.png')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # novo recebimento fixo lendo recibo
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('[data-a="lf-tipo"][data-v="receita"]'); pg.wait_for_timeout(300)
    pg.fill('#lf-desc','Segundo emprego')
    pg.click('[data-a="lf-set"][data-k="repete"][data-v="mensal"]'); pg.wait_for_timeout(200)
    pg.click('.page-sheet [data-a="lf-set"][data-k="categoria"][data-v="c-salario"]'); pg.wait_for_timeout(300)  # Os descontos só no Salário
    if pg.locator('.desc-sec.shut').count(): pg.click('.desc-sec.shut > .lbl'); pg.wait_for_timeout(300)  # Vazio, começa fechado
    with pg.expect_file_chooser() as fc: pg.click('[data-a="lf-ler-recibo"]')
    fc.value.set_files(f'{SP}/recibo-teste.pdf'); pg.wait_for_timeout(2500)
    # recibo de teste: créditos R$ 6.000,00; INSS 480,00 e imposto de renda 270,00; plano de saúde 300,00 e odontológico 50,00; líquido 4.900,00
    is_equal(pg.input_value('#lf-value'), '6.000,00', 'recibo: o bruto é a soma dos créditos')
    is_equal([pg.input_value(f'[data-lfd="valor"][data-i="{i}"]') for i in range(pg.locator('[data-lfd="valor"]').count())], ['8', '4,5'], 'recibo: os impostos viram % do bruto')
    is_equal([t.split('\n') for t in pg.locator('.link-l').all_inner_texts()], [['Plano de saúde · nova despesa fixa ligada', '− R$ 300,00'], ['Plano odontológico · nova despesa fixa ligada', '− R$ 50,00']], 'recibo: os outros descontos viram despesas fixas ligadas')
    res = pg.inner_text('#lf-desc-result')
    is_equal(res.split('\n')[:7], ['Bruto', 'R$ 6.000,00', 'Descontos', '− R$ 1.100,00', 'Líquido', 'R$ 4.900,00', 'cai na conta'], 'recibo: bruto, descontos e líquido')
    has(res, 'Confere com o líquido do recibo: R$ 4.900,00.', 'recibo: confere com o líquido')
    photo(pg, '.desc-sec', f'{SP}/shots/s4-recibo.png')
    pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(1300)
    d=st(); r=[x for x in d['recorrencias'] if x['descricao']=='Segundo emprego'][0]
    is_equal((r['valor'], [(x['descricao'], x['modo'], x['valor'], x['categoria']) for x in r.get('descontos') or []]),
          (6000, [('INSS', 'pct', 8, 'c-impostos'), ('Imposto de renda', 'pct', 4.5, 'c-impostos')]), 'recebimento fixo com os impostos em %')
    is_equal([(x['descricao'], x['valor'], x['categoria'], x.get('tipo')) for x in d['recorrencias'] if x.get('vinculo')==r['id']],
          [('Plano de saúde', 300, 'c-saude', 'despesa'), ('Plano odontológico', 50, 'c-saude', 'despesa')], 'as despesas ligadas ao recebimento')
    csv=urllib.request.urlopen(B+'api/export/lancamentos').read().decode('utf-8')
    is_equal(sum(1 for ln in csv.splitlines() if 'Desconto do recebimento' in ln), sum(len(calc.discounts_of(l)) for l in d['lancamentos']), 'CSV: uma linha por desconto de cada recebimento lançado')
    # categorias do mês (o mês que vem): os impostos saem em Impostos e taxas
    pg.click('[data-a="cx-modo"][data-v="categorias"]'); pg.wait_for_timeout(500)
    # As Categorias têm o seu período; o mês que vem pelo Outro
    pg.click('#filters-categorias'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.evaluate("document.querySelector('[data-a=\"cat-per\"][data-v=\"outro\"]').click()"); pg.wait_for_timeout(400)
    if month(1)[:4] != month()[:4]:
        pg.click('[data-a="cat-ano"][data-v="1"]'); pg.wait_for_timeout(300)
    pg.click(f'[data-a="cat-mes"][data-v="{month(1)}"]'); pg.wait_for_timeout(500)
    imp = pg.locator('.comps .composition:has-text("Impostos e taxas")')
    is_equal(imp.count(), 1, 'Categorias: os impostos na fonte em Impostos e taxas')
    if imp.count():
        near(values(imp.locator('.vl').inner_text())[0], round(1250 + 625 + 480 + 270), 'Categorias: os impostos do salário e do segundo emprego', tol=0.6)
    print('ERROS', errors); b.close()
