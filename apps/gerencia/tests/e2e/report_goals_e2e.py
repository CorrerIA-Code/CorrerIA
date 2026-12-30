"""O Relatório de oportunidades e benefícios com o servidor de verdade (dados de exemplo e benefícios inventados): abre de Mais como uma tela do app,
no tema dele, com o cabeçalho dos relatórios (GerencIA · finanças, a contagem e quando) e a marca CorrerIA Code no fim; os Filtros (Tudo, Benefícios,
Oportunidades) trocam as seções e o nome do PDF, sem empilhar páginas; Baixar PDF baixa o arquivo de verdade; no computador, na barra lateral.
Capturas no escuro (celular) e no claro (computador)."""
import sys, json, re, zlib, shutil, subprocess, urllib.request
from pathlib import Path
from datetime import date, timedelta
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
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', device_scale_factor=2, accept_downloads=True)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    # benefícios inventados na primeira conta do exemplo
    d = req('api/state')
    account = d['bancos'][0]['contas'][0]['id']
    today = date.today()
    d['beneficios'] = [
        {'id': 'x1', 'nome': 'Sala VIP de teste', 'origem': f'conta:{account}', 'tipo': 'contagem', 'total': 4, 'renova': 'ano', 'desde': f'{today.year}-01-01',
         'usos': [{'id': 'u1', 'data': today.isoformat(), 'qtd': 1}]},
        {'id': 'x2', 'nome': 'Crédito de teste', 'origem': f'conta:{account}', 'tipo': 'saldo', 'total': 50, 'moeda': 'BRL', 'renova': 'mes',
         'desde': today.replace(day=1).isoformat(), 'usos': []},
        {'id': 'm1', 'tipo': 'milhas', 'nome': 'Voa Teste', 'pessoa': 'Ana', 'saldo': 12000, 'saldo_em': today.isoformat(), 'nivel': 'Prata', 'usos': [],
         'vencem': [{'qtd': 2000, 'data': (today + timedelta(days=60)).isoformat()}]}]
    req('api/state', d, 'PUT')
    # as taxas do Tesouro (a tabela de exemplo do fixtures), como no Conferir agora das Oportunidades
    req('api/oportunidades/conferir', {}, 'POST')
    for _ in range(60):
        if not req('api/oportunidades').get('conferindo'):
            break
        pg.wait_for_timeout(250)
    pg.reload(); pg.wait_for_timeout(1000)
    pg.click('#nav [data-v="mais"]'); pg.wait_for_timeout(300)
    url0 = pg.url
    pg.click('#app .menu-row[data-v="relatorio"]')
    pg.locator('#report-body .header h1').wait_for()
    pg.click('#app .rel-abas [data-v="ob"]')  # Uma aba do Relatório
    pg.wait_for_function("() => (document.getElementById('report-body')?.shadowRoot?.querySelector('.report')?.dataset.escolhas || '').includes('mostrar')")  # O título é igual nas abas
    pg.wait_for_timeout(300)
    is_equal(pg.url, url0, 'uma tela do app: a página é a mesma')
    is_equal(pg.inner_text('#app .header-line h1').strip(), 'Relatório', 'o título da tela')
    is_equal(pg.locator('#app .uplink').inner_text().strip(), 'Mais', 'o ‹ Mais no alto')
    is_equal(pg.evaluate("getComputedStyle(document.getElementById('report-body').shadowRoot.querySelector('.header')).backgroundColor"), 'rgb(28, 28, 28)', 'no tema do app (escuro)')
    is_equal(pg.inner_text('#report-body .header h1'), 'Relatório', 'o título no cabeçalho (1.173.2: só Relatório)')
    is_equal(pg.inner_text('#report-body .header .app'), 'GerencIA · finanças', 'o app')
    yes(re.search(r'2 benefícios · 1 programa de milhas · .*\d\d/\d\d/\d{4} às \d\d:\d\d$', pg.inner_text('#report-body .header p')), 'a contagem e quando', pg.inner_text('#report-body .header p'))
    is_equal(' '.join(pg.inner_text('#report-body .brand-mark').split()), 'CorrerIA Code DESENVOLVIMENTO DE SOFTWARES', 'no fim, a marca CorrerIA Code')
    title_list = [h.split('\n')[0].strip() for h in pg.locator('#report-body h2 > span').all_inner_texts()]
    yes(title_list[:2] == ['Benefícios', 'Milhas'] and 'Pós-fixado' in title_list, 'os benefícios e as oportunidades', title_list)
    has(pg.inner_text('#report-body [data-escolhas]'), 'Sala VIP de teste', 'o benefício')
    has(pg.inner_text('#report-body [data-escolhas]'), 'restam 3', 'o que resta')
    is_equal(pg.inner_text('#filters-relob .grouping-val'), '· Tudo', '1.192.0: no celular, o Filtros começa fechado, com o escolhido ao lado')
    pg.click('#filters-relob'); pg.wait_for_timeout(200)
    is_equal(pg.locator('.report-who button').all_inner_texts(), ['Tudo', 'Benefícios', 'Oportunidades'], 'o Mostrar')
    wid = pg.evaluate("[...document.querySelectorAll('.report-who button')].map(b => Math.round(b.getBoundingClientRect().width))")
    is_equal(len(set(wid)), 1, 'os três do mesmo tamanho')
    yes(not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), 'nada sai da tela (390 px)')
    pg.screenshot(path=f'{SP}/shots/relob-tudo.png', full_page=True)
    # Oportunidades: sem empilhar páginas
    n0 = pg.evaluate('history.length')
    pg.click('.report-who button[data-v="oportunidades"]'); pg.wait_for_timeout(1000)
    is_equal(pg.evaluate('history.length'), n0, 'trocar o filtro não empilha páginas')
    has(pg.inner_text('#report-body .header p'), 'Só as oportunidades · ', 'o cabeçalho diz o filtro')
    without(pg.inner_text('#report-body [data-escolhas]'), 'Sala VIP de teste', 'sem os benefícios')
    has(pg.get_attribute('.report-tools a.btn', 'download'), '-oportunidades.pdf', 'o nome do PDF acompanha o filtro')
    pg.screenshot(path=f'{SP}/shots/relob-oportunidades.png', full_page=True)
    pg.click('.report-who button[data-v="beneficios"]'); pg.wait_for_timeout(1000)
    with pg.expect_download(timeout=30000) as dl:
        pg.click('.report-tools a.btn')
    file = dl.value
    is_equal(file.suggested_filename, f'oportunidades-{today.isoformat()}-beneficios.pdf', 'o PDF baixa com o nome do filtro')
    full_path = f'{SP}/shots/relob.pdf'; file.save_as(full_path)
    body = Path(full_path).read_bytes()
    yes(body.startswith(b'%PDF-1.4'), 'é um PDF')
    t = ' | '.join(pdf_texts(body))
    for x in ('Relatório', 'Só os benefícios · ', 'Sala VIP de teste', 'Voa Teste · Ana', 'DESENVOLVIMENTO DE SOFTWARES'):
        has(t, x, f'PDF: {x}')
    without(t, 'Pós-fixado', 'PDF: só os benefícios')
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-r', '80', '-png', '-l', '1', full_path, f'{SP}/shots/relob-pdf'], check=False)
    pg.go_back(); pg.wait_for_timeout(800)
    yes(pg.locator('#app .menu-list').count() == 1 and pg.locator('#report-body').count() == 0, 'Voltar: de volta ao Mais')
    # no computador: na barra lateral, sem o ‹ Mais, no claro
    pg3 = b.new_page(viewport={'width': 1280, 'height': 900}, color_scheme='light')
    pg3.set_default_timeout(8000)
    pg3.on('pageerror', lambda e: errors.append(str(e)))
    pg3.goto(B); pg3.wait_for_timeout(800)
    is_equal(pg3.locator('#sidebar .side-link[data-v="relob"]').count(), 0, 'computador: sem a linha Oportunidades (é uma aba do Relatório)')
    pg3.click('#sidebar .side-link[data-v="relatorio"]')
    pg3.locator('#report-body .header h1').wait_for()
    pg3.click('#app .rel-abas [data-v="ob"]')
    pg3.wait_for_function("() => (document.getElementById('report-body')?.shadowRoot?.querySelector('.report')?.dataset.escolhas || '').includes('mostrar')")
    is_equal(pg3.inner_text('#sidebar .side-link[aria-current="page"]').strip(), 'Relatório', 'computador: o Relatório marcado na barra lateral')
    is_equal(pg3.locator('#app .uplink').is_visible(), False, 'computador: sem o ‹ Mais')
    pg3.click('#sidebar .side-link[data-v="mais"]'); pg3.wait_for_timeout(400)
    is_equal(pg3.locator('#app .menu-row[data-v="relatorio"]').is_visible(), False, 'computador: o Mais não repete o relatório')
    pg3.click('#sidebar .side-link[data-v="relatorio"]')
    pg3.locator('#report-body .header h1').wait_for(); pg3.wait_for_timeout(300)
    is_equal(pg3.get_attribute('#app .rel-abas [aria-selected=true]', 'data-v'), 'ob', 'a aba fica guardada')
    pg3.screenshot(path=f'{SP}/shots/relob-computador.png', full_page=True)
    b.close()
print('ERROS', errors)
