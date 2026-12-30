"""Sensores no Home Assistant (Mais › Configurações › Integrações): Criar sensores desligado por padrão, sem falar de sensor nenhum; ligado, a lista
num quadro embaixo da chave só com os que o app cria (o da IA com a IA ligada; o dos bens só com o InventarIA, que este teste não sobe). O
sensor.gerencia_ia_hoje fica nessa lista (não no Uso da IA) e some com a IA desligada."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
NOTE = 'sensor.gerencia_ia_hoje\npedidos à IA hoje, com erros, limite e tokens estimados'
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    go_to_more(pg, 'config', 'integracoes', 1200)
    is_equal(pg.locator('#uso-ia').count(), 1, 'o quadro Uso da IA')
    without(pg.inner_text('#uso-ia'), 'gerencia_ia_hoje', 'Uso da IA sem a explicação do sensor')
    has(pg.inner_text('#sensores'), 'O que o GerencIA acompanha aparece no Home Assistant, para usar em painéis e automações.', 'sensores desligados por padrão (1.107.0: o que fazem, sem «Desligado»)')
    is_equal(pg.locator('#sensores .sensor-row').count(), 0, 'desligados: sem a lista dos sensores')
    photo(pg, '#sensores', f'{SP}/shots/sensores.png')
    pg.click('#sensores [data-a="ajuste"][data-k="sensores"]'); pg.wait_for_timeout(800)
    is_equal(get('api/state')['ajustes'].get('sensores'), True, 'ligar os sensores fica salvo')
    txt = pg.inner_text('#sensores')
    without(txt, 'Ligado.', 'ligados, sem «Ligado»'); is_equal(pg.locator('#sensores .sub-op > .sub-box.sensor-list .sensor-row code').first.inner_text(), 'sensor.gerencia_patrimonio', 'ligados: lista os sensores num quadro embaixo da chave')
    for s in ('_meu', '_terceiros', '_rendimento_mensal', '_saldo_caixa', '_entradas_mes', '_saidas_mes', '_ia_hoje'):
        has(txt, s, f'ligados: {s}')
    without(txt, '_bens', 'sem o InventarIA, sem o sensor dos bens')
    is_equal(pg.locator('#sensores .sensor-row', has_text='gerencia_ia_hoje').inner_text().replace('\t', '\n'), NOTE, 'o sensor de IA fica na lista de Sensores')
    photo(pg, '#sensores', f'{SP}/shots/sensores-ligados.png')
    pg.click('#ia [data-a="ajuste"][data-k="ia"]'); pg.wait_for_timeout(800)
    is_equal(pg.locator('#uso-ia').count(), 0, 'com a IA desligada: sem o Uso da IA')
    without(pg.inner_text('#sensores'), '_ia_hoje', 'com a IA desligada, sem o sensor da IA na lista')
    print('ERROS', errors); b.close()
