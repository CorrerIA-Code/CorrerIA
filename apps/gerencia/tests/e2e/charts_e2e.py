"""Os Gráficos com o servidor de verdade e uma casa inventada (Ana e Beto, Banco Sol e Banco Lua): primeiro os que levam a uma ação (Renda
comprometida, O que mais subiu, Quanto sobrou e Cartões, cada um com o sinal), depois o Fluxo, o Saldo e a Evolução; sem a Divisão do patrimônio
nem os Gastos por categoria de um mês só. O Relatório › Gráficos mostra os mesmos, e o Baixar PDF baixa o arquivo. Capturas no escuro (celular) e
no claro (computador)."""
import sys, json, re, zlib, urllib.request
from pathlib import Path
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, yes
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'


def req(p, c=None, m='GET'):
    r = urllib.request.Request(B + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())


def pdf_texts(b):
    out = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", b):
        ops = zlib.decompress(b[m.end():m.end() + int(m.group(1))])
        out += [re.sub(rb"\\(.)", rb"\1", t).decode('cp1252') for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops)]
    return out


def ym_plus(ym, n):
    a, m = int(ym[:4]), int(ym[5:7]) - 1 + n
    return f'{a + m // 12}-{m % 12 + 1:02d}'


today = date.today()
ym0 = today.isoformat()[:7]
months = [ym_plus(ym0, -k) for k in range(5, -1, -1)]
day = f'{min(today.day, 28):02d}'
entry = []
for k, ym in enumerate(months):  # o mercado sobe neste mês; o restaurante cai
    entry.append({'id': f'm{k}', 'tipo': 'despesa', 'descricao': 'Supermercado de teste', 'valor': 600 + (300 if ym == ym0 else 10 * k),
                 'data': f'{ym}-01', 'categoria': 'c-mercado', 'conta': 'k-sol', 'cartao': False, 'pago': True})
    entry.append({'id': f'r{k}', 'tipo': 'despesa', 'descricao': 'Restaurante de teste', 'valor': 150 - 10 * k, 'data': f'{ym}-01',
                 'categoria': 'c-restaurantes', 'conta': 'k-sol', 'cartao': False, 'pago': True})
for n in range(8):  # uma compra em 8 vezes no cartão: o limite usado passa de 70%
    ym = ym_plus(ym0, n - 2)
    entry.append({'id': f'g{n}', 'tipo': 'despesa', 'descricao': f'Geladeira de teste {n + 1}/8', 'valor': 400, 'data': f'{ym}-02', 'categoria': '',
                 'conta': 'k-lua', 'cartao': True, 'pago': ym < ym0, 'grupo': 'grp-teste', 'parcela': f'{n + 1}/8'})
rec = [{'id': 'r-sal', 'tipo': 'receita', 'descricao': 'Salário de teste', 'valor': 6000, 'categoria': 'c-salario', 'conta': 'k-sol', 'cartao': False,
        'dia': 1, 'freq': 'mensal', 'inicio': months[0]},
       {'id': 'r-alu', 'tipo': 'despesa', 'descricao': 'Aluguel de teste', 'valor': 1800, 'categoria': '', 'conta': 'k-sol', 'cartao': False,
        'dia': 1, 'freq': 'mensal', 'inicio': months[0]},
       {'id': 'r-str', 'tipo': 'despesa', 'descricao': 'Streaming de teste', 'valor': 45, 'categoria': 'c-assinaturas', 'conta': 'k-lua', 'cartao': True,
        'dia': 1, 'freq': 'mensal', 'inicio': months[0]}]
for ym in months[:-1]:  # os fixos dos meses fechados, lançados e pagos
    for r in rec:
        x = {k: v for k, v in r.items() if k not in ('dia', 'freq', 'inicio')}
        x.update({'id': f"{r['id']}-{ym}", 'data': f'{ym}-01', 'pago': True, 'recorrencia': r['id'], 'competencia': ym})
        entry.append(x)
banks = [{'id': 'b-sol', 'nome': 'Banco Sol', 'cor': '#62B5FF', 'contas': [{'id': 'k-sol', 'pessoa': 'Ana', 'cartao': False}]},
          {'id': 'b-lua', 'nome': 'Banco Lua', 'cor': '#B99BFF',
           'contas': [{'id': 'k-lua', 'pessoa': 'Beto', 'cartao': True, 'fechamento': 25, 'vencimento': 5, 'limite': 3000}]}]

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', device_scale_factor=2, accept_downloads=True)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    d = req('api/state')
    d.update({'lancamentos': entry, 'recorrencias': rec, 'bancos': banks, 'exemplo': False})
    req('api/state', d, 'PUT')
    is_equal(sorted(req('api/graficos/uso')), ['meses'], 'o uso do limite mês a mês (o log da rotina)')
    pg.goto(B); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="mais"]'); pg.wait_for_timeout(300)
    pg.click('#app .menu-row[data-v="graficos"]'); pg.wait_for_timeout(600)
    ids = pg.evaluate("[...document.querySelectorAll('#app section.card.g-sec')].map(c => c.id)")
    is_equal(ids, ['g-resumo', 'g-renda', 'g-subiu', 'g-subiu3', 'g-sobra', 'g-cartoes', 'g-fluxo', 'g-saldo'], 'primeiro os que levam a uma ação')
    without(' '.join(ids), 'g-divisao', 'sem a Divisão do patrimônio')
    is_equal(pg.get_attribute('#g-cartoes .rot-ic', 'class'), 'rot-ic missing', 'o cartão passou de 70%: vermelho')
    has(pg.inner_text('#g-cartoes .g-txt'), 'Banco Lua · Beto: R$ 2.400 de R$ 3.000, passou de 70%', 'o pior cartão')
    has(pg.inner_text('#g-subiu .g-txt'), 'Mercado +R$', 'o mercado subiu')
    # O Saldo em caixa com o sinal e a frase (o salário do mês cobre o aluguel)
    is_equal(pg.get_attribute('#g-saldo .rot-ic', 'class'), 'rot-ic bom', 'o caixa fecha o mês positivo: verde')
    is_equal(pg.inner_text('#g-saldo .g-txt.bom'), 'O caixa fecha o mês positivo', 'a frase do Saldo em caixa')
    is_equal(pg.locator('#app [data-a="g-subiu"]').count(), 0, 'sem a escolha')
    is_equal([pg.inner_text('#g-subiu .rot-t'), pg.inner_text('#g-subiu3 .rot-t')], ['O que mais subiu no mês', 'O que mais subiu em 3 meses'], 'um cartão para cada comparação')
    yes(pg.locator('#g-renda svg.g-svg rect').count() > 6, 'a renda comprometida, em pilhas')
    yes(pg.locator('#g-sobra svg.g-svg circle').count() >= 2, 'quanto sobrou, mês a mês')
    yes(not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), 'nada sai da tela (390 px)')
    pg.screenshot(path=f'{SP}/shots/graficos-celular.png', full_page=True)
    has(pg.inner_text('#g-subiu3 .note-text'), 'a média dos 3 meses antes', 'contra a média de 3 meses')
    # o Relatório › Gráficos: os mesmos, desenhados pelo servidor
    pg.click('#nav [data-v="mais"]'); pg.wait_for_timeout(300)
    pg.click('#app .menu-row[data-v="relatorio"]')
    pg.click('#app .rel-abas [data-v="graficos"]')
    pg.wait_for_function("() => (document.getElementById('report-body')?.shadowRoot?.querySelector('.report')?.dataset.escolhas || '').includes('graficos')")  # O título é igual nas abas
    pg.wait_for_timeout(300)
    is_equal(pg.inner_text('#report-body .header h1'), 'Relatório', 'o título no cabeçalho (1.173.2: só Relatório)')
    title_list = [h.split('\n')[0].strip() for h in pg.locator('#report-body h2 > span').all_inner_texts()]
    is_equal(title_list, ['Renda comprometida', 'O que mais subiu no mês', 'O que mais subiu em 3 meses', 'Quanto sobrou', 'Cartões', 'Fluxo de caixa mensal', 'Saldo em caixa'], 'na ordem da tela')
    has(pg.inner_text('#report-body [data-escolhas]'), 'Banco Lua · Beto: R$ 2.400 de R$ 3.000, passou de 70%', 'o mesmo texto da tela')
    has(pg.inner_text('#report-body [data-escolhas]'), 'O caixa fecha o mês positivo', 'a mesma frase do Saldo em caixa')
    yes(pg.locator('#report-body svg.chart-figure').count() >= 5, 'os gráficos em SVG')
    pg.screenshot(path=f'{SP}/shots/graficos-relatorio.png', full_page=True)
    with pg.expect_download(timeout=30000) as dl:
        pg.click('.report-tools a.btn')
    file = dl.value
    is_equal(file.suggested_filename, f'graficos-{today.isoformat()}.pdf', 'o PDF baixa')
    full_path = f'{SP}/shots/graficos.pdf'; file.save_as(full_path)
    body = Path(full_path).read_bytes()
    yes(body.startswith(b'%PDF-1.4'), 'é um PDF')
    t = ' | '.join(pdf_texts(body))
    for x in ('Relatório', 'Renda comprometida', 'O que mais subiu', 'Quanto sobrou', 'Cartões', 'Fluxo de caixa mensal', 'Saldo em caixa',
              'O caixa fecha o mês positivo', 'Atenção'):
        has(t, x, f'PDF: {x}')
    # no computador, no claro: duas colunas
    pg3 = b.new_page(viewport={'width': 1280, 'height': 900}, color_scheme='light')
    pg3.set_default_timeout(8000)
    pg3.on('pageerror', lambda e: errors.append(str(e)))
    pg3.goto(B); pg3.wait_for_timeout(800)
    pg3.click('#sidebar .side-link[data-v="graficos"]'); pg3.wait_for_timeout(800)
    xs = pg3.evaluate("[...new Set([...document.querySelectorAll('#app .g-pairs.g-cards > .card')].map(c => Math.round(c.getBoundingClientRect().left)))].length")
    is_equal(xs, 2, 'computador: em duas colunas')
    pg3.screenshot(path=f'{SP}/shots/graficos-computador.png', full_page=True)
    b.close()
print('ERROS', errors)
