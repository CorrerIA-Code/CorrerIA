"""Mais é um menu (capturas do menu e de cada tela, no escuro e no claro): as linhas na ordem, com Configurações por
último; cada linha abre a sua tela com "‹ Mais" no alto e Mais marcado embaixo; o Voltar e o "‹ Mais" voltam ao menu;
Configurações em abas (as seções de cada uma, o backup na pasta share); a chave Usar IA (desligada some tudo o que
usa IA e o servidor recusa a leitura); nada passa da largura em 320 px; e o Buscar sempre à mostra na Carteira."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes
SP=sys.argv[1]; errors=[]
B='http://localhost:8099/'
def st(): return json.loads(urllib.request.urlopen(B+'api/state').read())
def get(p): return json.loads(urllib.request.urlopen(B+p).read())
ROWS = ['Bancos', 'Fixos', 'Categorias', 'Índices e oportunidades', 'Benefícios', 'Gráficos', 'Relatório', 'Configurações', 'Sobre']  # Os Gráficos
SCREEN_LIST = {  # tela: (título, as seções)
    'bancos': ('Bancos', ['Bancos']),  # O cartão com o cabeçalho
    'caixa': ('Fixos', ['Recebimentos', 'Gastos', 'Uma vez por ano']),  # Só os fixos, um cartão para cada
    'categorias': ('Categorias', ['Gastos', 'Recebimentos']),  # A tela delas
    'invest': ('Índices e oportunidades', ['Índices de mercado', 'Oportunidades', 'À vista ou parcelado?', 'Dicas de economia']),  # As Dicas aqui; O nome; A conta
    'beneficios': ('Benefícios', ['Benefícios Gerais', 'Benefícios de Cartões', 'Assinaturas em promoção', 'Para ganhar mais']),  # Gerais e de Cartões; O Identificar # 1.54: as oportunidades embaixo; Os benefícios com o cabeçalho; Cada grupo um cartão
}
TABS = {
    'Integrações': ['Integrações com outros módulos', 'Bens no InventarIA', 'CorrerIA', 'IA', 'Memória da IA', 'Falar', 'Uso da IA', 'Faturas por e-mail', 'Senhas dos PDFs', 'Compras do cartão', 'Bancos pelo Open Finance', 'Conta de luz', 'Salário por hora', 'Cotações da B3', 'Cota dos fundos', 'Sensores no Home Assistant'],
    'Dados': ['Exportar', 'Backup na pasta share', 'Tabelas', 'Importar', 'Versões anteriores', 'Onde ficam os dados', 'Começar do zero'],
    'Aparência': ['Tema', 'Cor do módulo'],
    'Opções': ['Agora', 'Dicas de economia', 'Fluxo de caixa', 'Investimentos', 'Gráficos', 'Oportunidades', 'Benefícios', 'Quem abre este módulo'],  # O Procurar sozinho
}
def full_screen(pg, name):
    h=pg.evaluate('document.documentElement.scrollHeight')
    pg.set_viewport_size({'width':396,'height':max(860,h)}); pg.wait_for_timeout(300)
    pg.screenshot(path=f'{SP}/shots/{name}.png')
    pg.set_viewport_size({'width':396,'height':860}); pg.wait_for_timeout(100)
def no_menu(pg):
    return (pg.inner_text('.header h1'), pg.locator('#app .menu-list').count(), pg.evaluate('!!(history.state && history.state.tela)'))
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme='dark', extra_http_headers={'X-Remote-User-Display-Name': 'Ana Souza'}); pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    d0 = st()
    # uma leitura por IA para ter uso
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300); pg.click('.op[data-a="ia"]'); pg.wait_for_timeout(400)
    pg.fill('[data-ias="texto"]', 'gastei 50 no mercado'); pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2500)
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # o menu
    pg.click('#nav [data-v="mais"]'); pg.wait_for_timeout(800)
    is_equal(pg.locator('#app .menu-row b').all_inner_texts(), ROWS, 'Mais: as linhas do menu, Configurações e Sobre por último')
    is_equal(pg.locator('#nav [aria-current="page"]').get_attribute('data-v'), 'mais', 'Mais marcado embaixo')
    is_equal((pg.locator('#app .uplink').count(), pg.locator('#app .more-tab-row').count()), (0, 0), 'no menu, sem ‹ Mais e sem abas')
    full_screen(pg, 'm0-menu-escuro')
    # cada linha abre a sua tela
    for i, (screen, (title, sections)) in enumerate(SCREEN_LIST.items(), 1):
        pg.click(f'#app .menu-row[data-v="{screen}"]'); pg.wait_for_timeout(800)
        is_equal((pg.inner_text('.header h1'), pg.inner_text('#app .uplink').strip()), (title, 'Mais'), f'{title}: o título e ‹ Mais no alto')
        is_equal(pg.locator('#nav [aria-current="page"]').get_attribute('data-v'), 'mais', f'{title}: Mais continua marcado')
        is_equal(pg.locator('.more-panel .more-head h2').all_inner_texts(), sections, f'Mais › {title}: as seções')
        # A linha embaixo do título saiu (só aparece sem o Banco Central) 1.111.0: a linha embaixo do título saiu; nas telas do Mais, nem a do Banco
        # Central (o Invest diz no cartão dos índices)
        is_equal(pg.locator('.header .sync').count(), 0, f'{title}: sem a linha embaixo do título')
        if screen == 'bancos':
            is_equal(pg.locator('#bancos .bank-row').count(), len(d0['bancos']), 'Bancos: um por linha')
        full_screen(pg, f'm{i}-{title}')
        if i % 2:
            pg.go_back(); pg.wait_for_timeout(500)
            is_equal(no_menu(pg), ('Mais', 1, False), f'{title}: o Voltar volta ao menu')
        else:
            pg.click('#app .uplink'); pg.wait_for_timeout(500)
            is_equal(no_menu(pg), ('Mais', 1, False), f'{title}: ‹ Mais volta ao menu')
    # Configurações em abas
    pg.click('#app .menu-row[data-v="config"]'); pg.wait_for_timeout(800)
    is_equal(pg.inner_text('.header h1'), 'Configurações', 'Configurações: o título')
    tabs=pg.locator('.more-tab-row button'); n=tabs.count()
    is_equal([tabs.nth(i).inner_text().strip() for i in range(n)], list(TABS), 'Configurações: as abas')
    for i in range(n):
        tabs.nth(i).click(); pg.wait_for_timeout(900)
        name=tabs.nth(i).inner_text().strip()
        if name=='Dados':
            pg.click('[data-a="backup"]'); pg.wait_for_timeout(900)
            is_equal(pg.inner_text('#versoes .panel-intro'), 'O GerencIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.', 'Dados: quando as versões anteriores são guardadas')
            yes(len(get('api/backups')['backups']) >= 1, 'Dados: Criar backup grava o .zip na pasta share', get('api/backups'))
        full_screen(pg, f'm{4+i}-Config-{name}')
        is_equal(pg.locator('.more-panel .more-head h2').all_inner_texts(), TABS.get(name), f'Mais › Configurações › {name}: as seções')
        if name == 'Integrações':
            is_equal(pg.locator('.header .sync').count(), 0, 'Integrações: sem a linha embaixo do título (1.111.0)')
    # tema claro: o menu e Configurações
    pg.emulate_media(color_scheme='light'); pg.wait_for_timeout(300)
    tabs.nth(0).click(); pg.wait_for_timeout(600)
    pg.evaluate('window.scrollTo(0, 0)'); pg.wait_for_timeout(200)
    pg.screenshot(path=f'{SP}/shots/m8-config-claro.png')
    pg.click('#app .uplink'); pg.wait_for_timeout(500)
    full_screen(pg, 'm9-menu-claro')
    pg.emulate_media(color_scheme='dark'); pg.wait_for_timeout(200)
    # 320 px: nada passa da largura
    pg.set_viewport_size({'width':320,'height':700}); pg.wait_for_timeout(300)
    wid = {'menu': pg.evaluate('document.documentElement.scrollWidth')}
    for screen in ['bancos', 'caixa', 'categorias', 'invest', 'config', 'sobre']:
        pg.click(f'#app .menu-row[data-v="{screen}"]'); pg.wait_for_timeout(500)
        wid[screen] = pg.evaluate('document.documentElement.scrollWidth')
        pg.click('#app .uplink'); pg.wait_for_timeout(400)
    is_equal(wid, {k: 320 for k in wid}, '320 px: o menu e as telas cabem na largura')
    pg.set_viewport_size({'width':396,'height':860}); pg.wait_for_timeout(200)
    # desligar IA
    pg.click('#app .menu-row[data-v="config"]'); pg.wait_for_timeout(500)
    pg.click('.more-tab-row [data-v="integracoes"]'); pg.wait_for_timeout(600)
    yes(pg.locator('#uso-ia').count() == 1, 'com a IA ligada, o Uso da IA aparece')
    pg.click('#ia [data-a="ajuste"][data-k="ia"]'); pg.wait_for_timeout(1000)
    is_equal(st()['ajustes'].get('ia'), False, 'Usar IA desligado e salvo')
    is_equal(pg.locator('#uso-ia').count(), 0, 'desligada: sem o Uso da IA')
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(500)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.op[data-a="ia"]').is_visible() if pg.locator('.op[data-a="ia"]').count() else False, False, 'desligada: sem Ler com IA no Adicionar')
    pg.click('.choices [data-a="lanc-novo"][data-v="despesa"]'); pg.wait_for_timeout(300)
    is_equal(pg.locator('.imp-tile').count(), 0, 'desligada: sem os quadrinhos de IA na Nova despesa')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    r=urllib.request.Request(B+'api/ia/ler', data=json.dumps({'modo':'caixa','texto':'x'}).encode(), method='POST', headers={'Content-Type':'application/json'})
    try: urllib.request.urlopen(r); is_equal('aceitou', 'recusou', 'desligada: o servidor recusa a leitura por IA')
    except urllib.error.HTTPError as e: is_equal((e.code, json.loads(e.read())['erro']), (400, 'A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.'), 'desligada: o servidor recusa a leitura por IA')
    # Invest: busca sempre à mostra
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(400)
    pg.locator('#inv-carteira').scroll_into_view_if_needed(); pg.wait_for_timeout(300)
    is_equal(pg.locator('#q').is_visible(), True, 'Carteira: a busca à mostra')
    pg.fill('#q','tesouro'); pg.wait_for_timeout(400)
    is_equal(sorted(pg.locator('.invest .invest-name').all_inner_texts()), sorted(i['nome'] for i in d0['investimentos'] if 'tesouro' in i['nome'].lower()), 'busca: os Tesouros')
    is_equal(pg.locator('[data-a="busca-limpar"]').count(), 1, 'com o botão de limpar')
    pg.screenshot(path=f'{SP}/shots/m-busca.png')
    print('ERROS', errors); b.close()
