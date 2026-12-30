"""Aporte como conta a pagar: a Evolução mostra o aporte das contas a pagar (sem campo de digitar), Adicionar › Aporte
cria um aporte fixo A aplicar, a projeção soma os dois, trocar Aporte ⇄ Despesa no formulário e o aporte vencido
sem aplicar vira conta atrasada (avisos, lista e contas do CronologIA); com De terceiros, o aporte não entra."""
import sys, os, json, calendar, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, yes, values, month, data, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
def put(d):
    r = urllib.request.Request(B + 'api/state', data=json.dumps(d).encode(), method='PUT', headers={'Content-Type': 'application/json'})
    urllib.request.urlopen(r)
today = date.today()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 396, 'height': 900}, device_scale_factor=2, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    # O a pagar fica embaixo do Saiu do Caixa do mês (sem nada a pagar, a linha fica vazia)
    to_pay = lambda: (values(pg.inner_text('.cash-view-l.outgoing .cash-view-s')) or [0])[-1]
    pay0 = to_pay()
    # 1 Evolução: sem campo; mostra o aporte das contas a pagar
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    is_equal(pg.locator('#aporte').count(), 0, 'Evolução sem campo para digitar o aporte')
    is_equal(pg.inner_text('.contribution-info').split('\n'), ['R$ 800,00', 'Todo dia 6, saindo de Banco Coral · Ana.'], 'o aporte fixo do exemplo, com dia e conta')
    is_equal([x.strip() for x in pg.locator('#inv-aporte .btns-2 .btn').all_inner_texts()], ['Mudar o aporte', 'Outro aporte'], 'botões do aporte')
    photo(pg, '#inv-aporte', f'{SP}/shots/ap2-evolucao.png')
    pg.click('[data-a="aporte-ajustar"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Aporte', 'Mudar o aporte abre o aporte do mês')
    has(pg.inner_text('.page-sheet .notice-fixed'), 'todo dia 6. Valor de cada mês: R$ 800,00.', 'com o dia e o valor de cada mês')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # 3 Adicionar › Aporte
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300)
    is_equal([x.split('\n')[0] for x in pg.locator('.choices .op').all_inner_texts()], ['Despesa', 'Recebimento', 'Aporte', 'Ler com IA', 'Trazer o extrato', 'Investimento', 'Atualizar investimentos', 'Benefício', 'Oportunidade'], 'opções do Adicionar')
    pg.click('.choices [data-a="aporte-novo"]'); pg.wait_for_timeout(400)
    is_equal((pg.inner_text('.dialog-header h2'), pg.inner_text('.kind-seg button.on').strip(), pg.inner_text('[data-k="repete"].on').strip()), ('Novo aporte', 'Aporte', 'Todo mês'), 'Novo aporte, todo mês')
    is_equal((pg.locator('[data-a="lf-set"][data-k="categoria"]').count(), pg.locator('[data-a="lf-cartao"]').count()), (0, 0), 'aporte sem categoria nem cartão')
    is_equal([x.strip() for x in pg.locator('[data-a="lf-pago"]').all_inner_texts()], ['Aplicado', 'A aplicar'], 'situação: Aplicado ou A aplicar')
    pg.screenshot(path=f'{SP}/shots/ap2-novo.png', full_page=True)
    pg.click('#lf-value'); pg.keyboard.type('20000')
    data(pg, 'lf-data', today.isoformat()); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('[data-a="lf-pago"].on').strip(), 'A aplicar', 'o aporte novo nasce A aplicar (mesmo com a data de hoje)')
    pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(800)
    rs = [(r['descricao'], r['valor'], r['dia'], r['inicio'], r.get('categoria'), bool(r.get('cartao')), r.get('aporte')) for r in get('api/state')['recorrencias'] if r.get('aporte')]
    is_equal(rs, [('Aporte nos investimentos', 800, 6, month(-6), 'c-investimentos', False, True), ('Aporte nos investimentos', 200, today.day, month(), 'c-investimentos', False, True)], 'dois aportes fixos (o do exemplo e o novo)')
    is_equal(round(to_pay() - pay0, 2), 200.0, 'o aporte novo entra no "a pagar" do mês')
    one_year = pg.locator('.hl-row:has-text("Seu dinheiro em 1 ano")').inner_text()
    has(one_year, 'Com aporte de R$ 1.000 por mês', 'Início: o dinheiro em 1 ano conta os dois aportes')
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.contribution-info').split('\n'), ['R$ 1.000,00', '2 aportes fixos nas contas a pagar.'], 'Evolução: a soma dos aportes fixos')
    is_equal([x.strip() for x in pg.locator('#inv-aporte .btns-2 .btn').all_inner_texts()], ['Ver os aportes', 'Outro aporte'], 'com dois aportes: Ver os aportes')
    pg.click('[data-a="aporte-ajustar"]'); pg.wait_for_timeout(500)
    is_equal((pg.inner_text('.header h1'), pg.inner_text('.uplink').strip()), ('Fixos', 'Mais'), 'com dois, abre Mais › Fixos')
    # 5 trocar de Aporte para Despesa
    expense_cats = len([c for c in get('api/state')['categorias'] if c.get('tipo', 'despesa') == 'despesa'])
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Nova despesa', 'Caixa › Adicionar abre a Nova despesa')
    is_equal([x.strip() for x in pg.locator('.kind-seg button').all_inner_texts()], ['Despesa', 'Recebimento', 'Aporte'], 'tipos no formulário')
    pg.click('[data-a="lf-tipo"][data-v="aporte"]'); pg.wait_for_timeout(300)
    r1 = (pg.inner_text('.dialog-header h2'), pg.inner_text('[data-k="repete"].on').strip(), pg.locator('[data-k="categoria"]').count())
    pg.click('[data-a="lf-tipo"][data-v="despesa"]'); pg.wait_for_timeout(300)
    r2 = (pg.inner_text('.dialog-header h2'), pg.inner_text('[data-k="repete"].on').strip(), pg.locator('[data-k="categoria"]').count())
    is_equal(r1, ('Novo aporte', 'Todo mês', 0), 'trocar para Aporte: todo mês, sem categoria')
    is_equal(r2, ('Nova despesa', 'Uma vez', expense_cats), 'voltar para Despesa: uma vez, com as categorias de gasto')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # 6 aporte vencido sem aplicar: é compromisso (conta atrasada, a pagar e CronologIA)
    past = month(-1)
    d = get('api/state')
    ap = [r for r in d['recorrencias'] if r.get('aporte') and r['id'] == 'r-aporte'][0]
    ap['dia'] = 20
    d['lancamentos'] = [l for l in d['lancamentos'] if not (l.get('recorrencia') == 'r-aporte' and l.get('competencia') == past)]
    put(d); pg.reload(); pg.wait_for_timeout(1200)
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(400)
    behind = [x.replace('\n', ' · ') for x in pg.locator('.op-t').all_inner_texts() if 'atrasad' in x]
    is_equal(behind, ['2 contas atrasadas · Aporte nos investimentos, IPTU'], 'aviso: o aporte do mês passado atrasado, junto do IPTU')
    has(pg.inner_text('.cash-view-l.outgoing'), 'a pagar', 'o Caixa do mês tem o a pagar')
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(400)
    row = pg.locator('.entry:has-text("Aporte nos investimentos"):has-text("200,00")').first.inner_text()
    has(row, 'A aplicar', 'na lista, o aporte novo fica A aplicar')
    has(row, 'fixo', 'marcado como fixo')
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app'))
    from integrations import shared_data
    last = month(1); src = date.fromisoformat(month(-2) + '-01'); until = date(int(last[:4]), int(last[5:]), calendar.monthrange(int(last[:4]), int(last[5:]))[1])
    lst = shared_data.list_items(get('api/state'), src, until, today)
    aps = {c['id']: c for c in lst['contas'] if c['descricao'] == 'Aporte nos investimentos'}
    v = aps.get(f'v:r-aporte:{past}') or {}
    is_equal((v.get('vencimento'), v.get('pago'), v.get('atrasada')), (f'{past}-20', False, True), 'CronologIA: o aporte do mês passado é conta atrasada')
    yes(any(not c['pago'] and c['vencimento'] == today.isoformat() and c['valor'] == 200 for c in aps.values()), 'CronologIA: o aporte novo é conta a pagar de hoje', list(aps.values()))
    # 7 terceiros
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#filters-invest'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.locator('#inv-evolucao').scroll_into_view_if_needed(); pg.wait_for_timeout(300)
    pg.click('[data-a="filtro"][data-v="terc"]'); pg.wait_for_timeout(300)
    ctrl = pg.inner_text('#inv-aporte')
    has(ctrl, 'Aportes contam só nos seus investimentos.', 'De terceiros: o aporte não entra')
    is_equal(pg.locator('[data-a="aporte-ajustar"]').count(), 0, 'De terceiros: sem Mudar o aporte')
    has(pg.inner_text('.leg'), 'Valor investido', 'De terceiros: legenda sem aportes')
    without(pg.inner_text('.leg'), 'aportes', 'De terceiros: sem "Investido + aportes"')
    print('ERROS', errors); b.close()
