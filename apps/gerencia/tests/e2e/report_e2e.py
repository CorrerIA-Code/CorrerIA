"""Relatório de patrimônio com o servidor de verdade e o InventarIA ao lado (dados de exemplo, inventados): abre de Mais no tema do app (numa tela do
app, com a barra lateral e o ‹ Mais), com o cabeçalho dos relatórios dos apps (o ícone, GerencIA, a contagem e quando) e, no pé, a marca CorrerIA Code;
a casa toda, sem o De quem; os bens (os cadastrados no GerencIA e os itens do InventarIA) entram em Bens, com Bens no InventarIA ligado, numa
linha ou detalhados, e trocar o Detalhar não empilha páginas; Baixar PDF baixa um arquivo de verdade (num quadro, como no Home Assistant, pela
página de cima) (patrimonio-AAAA-MM-DD.pdf), com o mesmo cabeçalho e as colunas Por mês, Em 1 ano e Em 5 anos; Voltar volta ao app. Capturas no
escuro (celular) e no claro, e das páginas do PDF quando há o pdftoppm."""
import sys, json, re, zlib, shutil, subprocess, urllib.request
from pathlib import Path
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, yes
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'; INV = 'http://127.0.0.1:8098/'
def req(base, p, c=None, m='GET'):
    r = urllib.request.Request(base + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
def st(): return req(B, 'api/state')
def pdf_texts(b):
    out = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", b):
        ops = zlib.decompress(b[m.end():m.end() + int(m.group(1))])
        out += [re.sub(rb"\\(.)", rb"\1", t).decode('cp1252') for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops)]
    return out
def speakers(pg, sel):
    return pg.evaluate(f"[...document.querySelectorAll('{sel}')].map(a => {{ const r = a.getBoundingClientRect(); return [a.textContent.trim(), Math.round(r.width), Math.round(r.top)] }})")
# InventarIA com itens inventados (nenhum dado real)
living_room = req(INV, 'api/rooms', {'name': 'Sala'}, 'POST')['room']['id']
for name, cat, val in [('Televisão 55"', 'eletronicos', 3000), ('Sofá 3 lugares', 'moveis', 2500)]:
    req(INV, 'api/items', {'room': living_room, 'name': name, 'cat': cat, 'value': val}, 'POST')
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', device_scale_factor=2, accept_downloads=True)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    d = st()
    trd = [i for i in d['investimentos'] if i.get('titular') == 'terceiros']
    mine_list = [i for i in d['investimentos'] if i.get('titular') != 'terceiros' and i.get('tipo') != 'bens']
    assets_here = [i for i in d['investimentos'] if i.get('titular') != 'terceiros' and i.get('tipo') == 'bens']
    yes(trd and mine_list, 'o exemplo tem investimentos meus e de terceiros', (len(mine_list), len(trd)))
    # de Mais, a linha do relatório: uma tela do app (o ‹ Mais, a barra lateral no computador), com a parte do servidor no #report-body
    pg.click('#nav [data-v="mais"]'); pg.wait_for_timeout(300)
    url0 = pg.url
    pg.click('#app .menu-row[data-v="relatorio"]')
    pg.locator('#report-body .header h1').wait_for()
    pg.wait_for_timeout(300)
    is_equal(pg.url, url0, 'uma tela do app: a página é a mesma')
    is_equal(pg.locator('#app .uplink').inner_text().strip(), 'Mais', 'o ‹ Mais no alto')
    is_equal(pg.inner_text('#app .header-line h1').strip(), 'Relatório', 'o título da tela, como nas outras abas')
    # As abas do Relatório, a de patrimônio escolhida; E a Gráficos, no meio
    is_equal(pg.locator('#app .rel-abas [role=tab]').all_inner_texts(), ['Patrimônio', 'Financeiro', 'Benefícios e oportunidades'], 'as abas do Relatório (1.174.0: a dos gráficos se chama Financeiro)')
    is_equal(pg.get_attribute('#app .rel-abas [aria-selected=true]', 'data-v'), 'patrimonio', 'a de patrimônio')
    is_equal(pg.locator('#app .header-line h1 .more-ic svg').count(), 1, 'o título com o ícone')
    is_equal(pg.evaluate("getComputedStyle(document.getElementById('report-body').shadowRoot.querySelector('.header')).backgroundColor"), 'rgb(28, 28, 28)', 'no tema do app (escuro)')
    is_equal(pg.inner_text('#report-body .header h1'), 'Relatório', 'título no cabeçalho (1.173.2: só Relatório)')
    is_equal(pg.inner_text('#report-body .header .app'), 'GerencIA · finanças', 'o app')
    is_equal(' '.join(pg.inner_text('#report-body .brand-mark').split()), 'CorrerIA Code DESENVOLVIMENTO DE SOFTWARES', 'no fim, a marca CorrerIA Code (como no Sobre)')
    yes(re.fullmatch(r'\d+ investimentos em \d+ bancos · \d+ bens · \d\d/\d\d/\d{4} às \d\d:\d\d', pg.inner_text('#report-body .header p')), 'a contagem e quando', pg.inner_text('#report-body .header p'))
    is_equal(pg.locator('#report-body .header .ic').count(), 1, 'o ícone do app')
    is_equal(pg.locator('.report-tools a.btn').inner_text().strip(), 'Baixar PDF', 'o Baixar PDF em cima')
    pg.click('#filters-relatorio'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado, com o escolhido ao lado
    is_equal([pg.locator('.report-tools .report-who').count(), pg.locator('.report-tools .filters-body > *').count()], [0, 1], 'no Filtros, só o Detalhar: sem o De quem')
    is_equal(pg.locator('#report-body .overview .rt').all_inner_texts(), ['Patrimônio', 'Investido', 'Bens', 'De terceiros'], 'o resumo, como no Início')
    # Cada número com o ícone e o nome em cima
    is_equal(pg.locator('#report-body .overview > div > .hic svg').count(), 4, 'um ícone em cada número')
    q = pg.evaluate("(() => { const d = document.querySelector('#report-body').shadowRoot.querySelector('.overview > div'), r = (s) => d.querySelector(s).getBoundingClientRect(); return [r('.hic').top < r('b').top, Math.abs(r('.hic').top - r('.rt').top) < 12]; })()")
    is_equal(q, [True, True], 'o ícone e o nome em cima, o número embaixo')
    title_list = [h.split('\n')[0].strip() for h in pg.locator('#report-body h2 > span').all_inner_texts()]
    yes(title_list[0] == 'Seu dinheiro' and title_list[1] in ('Bens', 'Bens e imóveis'), 'o seu dinheiro e os bens primeiro', title_list)
    section = lambda: pg.locator('#report-body section', has=pg.locator('h2 span', has_text='Bens')).inner_text()
    n_assets = 2 + len(assets_here)
    # sem detalhar: os bens numa linha (e os imóveis em outra, quando há)
    has(section(), f'{n_assets} itens', 'sem detalhar: os bens numa linha só')
    without(section(), 'Televisão', 'sem detalhar: sem os itens')
    is_equal(pg.get_attribute('.report-detail .sw', 'aria-checked'), 'false', 'Detalhar começa desligado')
    pg.screenshot(path=f'{SP}/shots/relatorio-todos.png', full_page=True)
    n0 = pg.evaluate('history.length')
    pg.click('.report-detail .sw'); pg.wait_for_timeout(1000)
    is_equal(pg.get_attribute('.report-detail .sw', 'aria-checked'), 'true', 'Detalhar ligado')
    is_equal(pg.evaluate('history.length'), n0, 'trocar o Detalhar não empilha páginas')
    for name in ['Televisão 55"', 'Sofá 3 lugares'] + [i['nome'] for i in assets_here]:
        has(section(), name, f'Bens detalhados: {name}')
    has(section(), 'perde 20% a.a.', 'Bens: a taxa da categoria')
    has(pg.get_attribute('.report-tools a.btn', 'href'), 'detalhar=1', 'o PDF vem detalhado também')
    yes(not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), 'nada sai da tela (390 px)')
    pg.screenshot(path=f'{SP}/shots/relatorio-todos-detalhado.png', full_page=True)
    pg.click('.report-detail .sw'); pg.wait_for_timeout(800)
    # a casa toda: o seu dinheiro e o de cada pessoa
    for i in mine_list[:3] + trd:
        has(pg.inner_text('#report-body [data-escolhas]'), i['nome'], f'a casa toda: {i["nome"]}')
    # Baixar PDF
    with pg.expect_download(timeout=30000) as dl:  # um download: o arquivo é feito no servidor e pode passar dos 8 s
        pg.click('.report-tools a.btn')
    file = dl.value
    is_equal(file.suggested_filename, f'patrimonio-{date.today().isoformat()}.pdf', 'o PDF baixa com a data no nome')
    full_path = f'{SP}/shots/relatorio-baixado.pdf'; file.save_as(full_path)
    body = Path(full_path).read_bytes()
    yes(body.startswith(b'%PDF-1.4') and body.rstrip().endswith(b'%%EOF'), 'é um PDF')
    t = pdf_texts(body)
    is_equal(t[2:6], ['Gerenc', 'IA', '· finanças', 'Relatório'], 'PDF: o cabeçalho dos relatórios dos apps')
    yes(re.fullmatch(r'\d+ investimentos em \d+ bancos · \d+ bens · \d\d/\d\d/\d{4} às \d\d:\d\d', t[6]), 'PDF: a contagem e quando no cabeçalho', t[6])
    for col in ('Valor hoje', 'Por mês', 'Em 1 ano', 'Em 5 anos'):
        has(' | '.join(t), col, f'PDF: coluna {col}')
    for i in mine_list[:3] + trd:
        has(' | '.join(t), i['nome'][:20], f'PDF: {i["nome"]}')
    has(' | '.join(t[-5:]), 'Correr | IA |  Code | DESENVOLVIMENTO DE SOFTWARES', 'PDF: o pé da página')
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-r', '80', '-png', full_path, f'{SP}/shots/relatorio-pdf'], check=False)
    # o PDF de todos, direto do servidor: os bens da casa e os cadastrados aqui
    all_items = urllib.request.urlopen(B + 'relatorio.pdf?detalhar=1').read()
    Path(f'{SP}/shots/relatorio-todos.pdf').write_bytes(all_items)
    t = ' | '.join(pdf_texts(all_items))
    for name in [i['nome'][:20] for i in mine_list[:3] + trd[:1] + assets_here] + ['Televisão 55"', 'Sofá 3 lugares']:
        has(t, name, f'PDF de todos: {name}')
    has(t, 'Bem | Cômodo | Por ano | Informado em', 'PDF de todos: as colunas dos bens')
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-r', '80', '-png', '-l', '2', f'{SP}/shots/relatorio-todos.pdf', f'{SP}/shots/relatorio-todos-pdf'], check=False)
    # O botão no fim da aba; a página e o PDF na ordem da casa e sem os escondidos, com o cabeçalho, o Filtros e o Baixar PDF no lugar
    TIT = "[...document.getElementById('report-body').shadowRoot.querySelectorAll('.overview, h2 > span')].map(e => e.matches('.overview') ? 'Resumo' : [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim())"
    sections = lambda: pg.evaluate(TIT)
    def wait_sections(before):
        pg.wait_for_function(f"a => JSON.stringify({TIT}) !== a", arg=json.dumps(before, ensure_ascii=False, separators=(',', ':')))
        return sections()
    always = sections()
    is_equal(always[:3], ['Resumo', 'Seu dinheiro', always[2]], 'a ordem de sempre')
    pg.click('#app .order-end'); pg.wait_for_selector('#sheets .page-sheet.on .ord-line'); pg.wait_for_timeout(400)
    names = pg.locator('#sheets .ord-name').all_inner_texts()
    is_equal(names[:3], ['Resumo', 'Seu dinheiro', always[2]], 'Ordem dos cartões: os cartões da aba, com os nomes dela')
    g, r = (pg.locator(f'#sheets .ord-line[data-cartao="{c}"] {s}').bounding_box() for c, s in (('bens', '.grip'), ('p_resumo', '.ord-name')))
    pg.mouse.move(g['x'] + g['width'] / 2, g['y'] + g['height'] / 2); pg.mouse.down()
    pg.mouse.move(g['x'] + g['width'] / 2, r['y'], steps=8); pg.mouse.up()
    new_one = wait_sections(always)
    is_equal(new_one[:3], [always[2], 'Resumo', 'Seu dinheiro'], 'arrastar: a página na ordem nova, com a janela aberta')
    pg.click('#sheets .ord-line[data-cartao="terceiros"] .sw')
    less = wait_sections(new_one)
    is_equal([x for x in new_one if x not in less] and len(less) < len(new_one), True, 'o Mostrar desligado: o cartão sai da página')
    pg.screenshot(path=f'{SP}/shots/relatorio-ordem.png')
    is_equal([st()['ajustes']['relatorio_ordem'][:2], st()['ajustes']['relatorio_ocultos']], [['bens', 'p_resumo'], ['terceiros']], 'guardado para todos da casa')
    t = pdf_texts(urllib.request.urlopen(B + 'relatorio.pdf').read())
    is_equal(t[2:6], ['Gerenc', 'IA', '· finanças', 'Relatório'], 'PDF: o cabeçalho no lugar')
    together = ' | '.join(t)
    yes(together.index(always[2]) < together.index('Seu dinheiro'), 'PDF: na mesma ordem')
    for i in trd:
        without(together, i['nome'][:20], 'PDF: sem o cartão escondido')
    pg.click('#sheets .ord-back')
    back = wait_sections(less)
    is_equal(back[:3], always[:3], 'Voltar à ordem de sempre: só a ordem; o escondido continua escondido')
    is_equal(pg.locator('#sheets .ord-back').is_disabled(), True, 'na ordem de sempre, o Voltar desligado')
    while pg.locator('#sheets .ord-line .sw[aria-checked="true"]').count():
        pg.locator('#sheets .ord-line .sw[aria-checked="true"]').first.click(); pg.wait_for_timeout(250)
    pg.wait_for_function("!document.getElementById('report-body').shadowRoot.querySelector('.overview, h2 > span')")
    pg.keyboard.press('Escape'); pg.wait_for_function("!document.querySelector('#sheets .page-sheet.on')")
    has(pg.inner_text('#report-body [data-escolhas]'), 'Ordem dos cartões', 'tudo escondido: a frase diz onde mostrar de novo')
    pg.click('#app .order-end'); pg.wait_for_selector('#sheets .page-sheet.on .ord-line'); pg.wait_for_timeout(400)
    while pg.locator('#sheets .ord-line .sw[aria-checked="false"]').count():
        pg.locator('#sheets .ord-line .sw[aria-checked="false"]').first.click(); pg.wait_for_timeout(250)
    pg.wait_for_function(f"a => JSON.stringify({TIT}) === a", arg=json.dumps(always, ensure_ascii=False, separators=(',', ':')))
    pg.keyboard.press('Escape'); pg.wait_for_function("!document.querySelector('#sheets .page-sheet.on')")
    is_equal(st()['ajustes']['relatorio_ocultos'], [], 'e tudo de volta')
    # Voltar: de volta ao menu Mais, de onde o relatório abriu
    pg.go_back(); pg.wait_for_timeout(800)
    yes(pg.locator('#app .menu-list').count() == 1 and pg.locator('#report-body').count() == 0, 'Voltar: de volta ao Mais')
    # num quadro, como no Home Assistant: o app do Home Assistant no Android só baixa o que a página de cima pede, então o Baixar PDF põe o link lá e
    # clica (como o Home Assistant faz com os backups). Numa aba nova, no lugar da resposta do rev (o mesmo endereço, sem o app): trocada a página do
    # app, a conferência dele de tempos em tempos não achava o #app
    ha = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', accept_downloads=True)
    ha.on('pageerror', lambda e: errors.append(str(e)))
    ha.goto(B + 'api/rev')
    ha.evaluate("""() => { document.documentElement.innerHTML = '<body style="margin:0"><iframe id="ha" src="../relatorio" style="width:390px;height:800px;border:0"></iframe></body>';
      document.addEventListener('click', (e) => { if (e.target.download) window.__top = [e.target.href, e.target.download, e.target.target]; }, true); }""")
    fr = ha.frame_locator('#ha')
    fr.locator('.meter-bar a.pri').wait_for()
    with ha.expect_download(timeout=30000) as dl2:  # um download: o arquivo é feito no servidor e pode passar dos 8 s
        fr.locator('.meter-bar a.pri').click()
    top = ha.evaluate('window.__top')
    yes(top and top[0].endswith('/relatorio.pdf') and top[1] == f'patrimonio-{date.today().isoformat()}.pdf' and top[2] == '_blank', 'num quadro: o link vai para a página de cima', top)
    yes(Path(dl2.value.path()).read_bytes()[:5] == b'%PDF-', 'num quadro: o PDF baixa', dl2.value.suggested_filename)
    is_equal(fr.locator('.meter-bar a.pri').inner_text().strip(), 'Baixando…', 'num quadro: diz que está baixando')
    # Bens no InventarIA desligado: os itens de lá saem do relatório (os cadastrados aqui ficam)
    d = st(); d['ajustes']['bens'] = False
    req(B, 'api/state', d, 'PUT')
    h = urllib.request.urlopen(B + 'relatorio?detalhar=1').read().decode()
    without(h, 'Televisão', 'desligado: sem os itens do InventarIA')
    for i in assets_here:
        has(h, i['nome'], f'desligado: {i["nome"]} (cadastrado aqui) continua')
    # no claro
    pg2 = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='light', device_scale_factor=2)
    pg2.set_default_timeout(8000)
    pg2.goto(B + 'relatorio?tema=claro&quem=meus'); pg2.wait_for_timeout(400)  # o endereço de antes abre a casa toda
    is_equal(pg2.evaluate("getComputedStyle(document.body).backgroundColor"), 'rgb(250, 250, 250)', 'claro: o fundo claro do Home Assistant (1.78.0)')
    is_equal(pg2.evaluate("getComputedStyle(document.querySelector('.header')).backgroundColor"), 'rgb(255, 255, 255)', 'claro: o cabeçalho branco')
    is_equal(pg2.locator('nav').count(), 0, 'claro: sem o De quem')
    has(pg2.inner_text('main'), trd[0]['nome'], 'claro: a casa toda')
    pg2.screenshot(path=f'{SP}/shots/relatorio-claro.png', full_page=True)
    # No computador, o Relatório na barra lateral (e fora do Mais), com a barra à vista na tela dele; o foco do clique sem o contorno, o do Tab com
    # ele
    d = st(); d['ajustes']['bens'] = True
    req(B, 'api/state', d, 'PUT')  # com os bens de volta, o Detalhar de novo no Filtros
    pg3 = b.new_page(viewport={'width': 1280, 'height': 900}, color_scheme='light')
    pg3.set_default_timeout(8000)
    pg3.on('pageerror', lambda e: errors.append(str(e)))
    pg3.goto(B); pg3.wait_for_timeout(800)
    pg3.click('#sidebar .side-link[data-v="caixa"]'); pg3.wait_for_timeout(400)
    pg3.click('#sidebar .side-link[data-v="relatorio"]')
    pg3.locator('#report-body .header h1').wait_for()
    is_equal(pg3.inner_text('#sidebar .side-link[aria-current="page"]').strip(), 'Relatório', 'computador: o Relatório marcado na barra lateral')
    # No computador, sem o ‹ Mais
    is_equal(pg3.locator('#app .uplink').is_visible(), False, 'computador: sem o ‹ Mais (veio da barra lateral)')
    is_equal(pg3.inner_text('#app .header-line h1').strip(), 'Relatório', 'computador: o título da tela')
    yes(pg3.locator('#sidebar').is_visible(), 'computador: a barra lateral à vista no relatório')
    # o Voltar volta para a tela de onde saiu (o Caixa), sem sair do app
    pg3.go_back(); pg3.wait_for_timeout(600)
    is_equal([pg3.locator('#report-body').count(), pg3.get_attribute('#sidebar .side-link[aria-current="page"]', 'data-v')], [0, 'caixa'], 'computador: o Voltar volta para a tela de onde saiu')
    pg3.click('#sidebar .side-link[data-v="mais"]'); pg3.wait_for_timeout(400)
    is_equal(pg3.locator('#app .menu-row[data-v="relatorio"]').is_visible(), False, 'computador: o Mais não repete o Relatório')
    pg3.click('#sidebar .side-link[data-v="relatorio"]')
    pg3.locator('#report-body .header h1').wait_for()
    pg3.click('.report-detail .sw'); pg3.wait_for_timeout(600)
    focus = pg3.evaluate("[document.activeElement.tagName, getComputedStyle(document.activeElement).outlineStyle, document.documentElement.dataset.focus]")
    is_equal(focus[1:], ['none', 'ponteiro'], 'computador: depois do clique, sem o contorno do foco')
    pg3.keyboard.press('Tab'); pg3.wait_for_timeout(400)
    is_equal(pg3.evaluate("[getComputedStyle(document.activeElement).outlineStyle, getComputedStyle(document.activeElement).outlineWidth, document.documentElement.dataset.focus]"), ['solid', '2px', 'teclado'], 'computador: com o Tab, o contorno')
    pg3.screenshot(path=f'{SP}/shots/relatorio-computador.png')
    # No computador, as seções do Patrimônio e do Financeiro em duas colunas, as duas de uma linha com a mesma altura; o Benefícios e oportunidades,
    # uma por linha
    SECTIONS = """[...document.getElementById('report-body').shadowRoot.querySelectorAll('.report > section, .secoes > section')].map(x => {
      const r = x.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; })"""
    def columns(name, two_of):
        sec = pg3.evaluate(SECTIONS)
        yes(len(sec) >= (2 if two_of else 1), f'computador, {name}: as seções', sec)
        if two_of:
            a, b2 = sec[0], sec[1]
            yes(a[1] == b2[1] and a[3] == b2[3] and b2[0] > a[0] + a[2] and abs(a[2] - b2[2]) <= 1, f'computador, {name}: as duas primeiras lado a lado, da mesma largura e altura', sec[:2])
        else:
            yes(len({x[0] for x in sec}) == 1 and all(x[2] > 800 for x in sec) and all(sec[i + 1][1] > sec[i][1] for i in range(len(sec) - 1)),
                f'computador, {name}: uma seção por linha, na largura toda', sec)
    pg3.click('.report-detail .sw'); pg3.wait_for_timeout(700)
    columns('Patrimônio', True)
    pg3.screenshot(path=f'{SP}/shots/relatorio-computador-colunas.png', full_page=True)
    pg3.click('#app .rel-abas [data-v="graficos"]'); pg3.locator('#report-body section').first.wait_for(); pg3.wait_for_timeout(700)
    columns('Financeiro', True)
    pg3.screenshot(path=f'{SP}/shots/relatorio-computador-financeiro.png', full_page=True)
    pg3.click('#app .rel-abas [data-v="ob"]'); pg3.locator('#report-body section').first.wait_for(); pg3.wait_for_timeout(700)
    columns('Benefícios e oportunidades', False)
    b.close()
print('ERROS', errors)
