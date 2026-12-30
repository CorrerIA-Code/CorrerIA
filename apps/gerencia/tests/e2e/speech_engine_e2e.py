"""Passar a fala para texto à escolha (Mais › Configurações › Integrações › IA): a lista com Padrão do Home Assistant e as falas para
texto do HA, o status do Falar com o nome da escolhida, a transcrição usando a escolhida e a volta ao padrão."""
import sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
STATUS = 'Pronto para ouvir · Transcreve com {}.'
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    speak = lambda: [' '.join(x.split()) for x in pg.locator('#falar .status').all_inner_texts()]
    v = get('api/voz/status')
    is_equal((v['nome'], [o['id'] for o in v['opcoes']], v['selecionada']), ('Fala simulada (teste)', ['stt.simulada', 'stt.outra_simulada'], ''), 'api: as falas para texto do HA, no padrão')
    pg.goto(B); pg.wait_for_timeout(800)
    go_to_more(pg, 'config', 'integracoes', 1500)
    is_equal(pg.locator('#speech-engine option').all_inner_texts(), ['Automático: Fala simulada (teste)', 'Fala simulada (teste)', 'Outra fala simulada (teste)'], 'lista Passar a fala para texto: o automático (com quem é) e cada uma pelo nome')
    is_equal(speak(), [STATUS.format('Fala simulada (teste)')], 'status do Falar com a do padrão')
    pg.select_option('#speech-engine', 'stt.outra_simulada'); pg.wait_for_timeout(1500)
    v = get('api/voz/status')
    is_equal((get('api/state')['ajustes'].get('voz_motor'), v['nome'], v['selecionada']), ('stt.outra_simulada', 'Outra fala simulada (teste)', 'stt.outra_simulada'), 'a escolhida fica salva')
    is_equal(speak(), [STATUS.format('Outra fala simulada (teste)')], 'status do Falar com a escolhida')
    is_equal(pg.eval_on_selector('#speech-engine', 'e => e.value'), 'stt.outra_simulada', 'a lista mostra a escolhida')
    el = pg.locator('#falar'); el.scroll_into_view_if_needed(); photo(pg, el, f'{SP}/shots/fala-motor.png')
    # falar usa a escolhida
    pcm = b'\x00\x01' * 16000
    r = urllib.request.Request(B + 'api/voz', data=pcm, method='POST', headers={'Content-Type': 'application/octet-stream'})
    is_equal(json.loads(urllib.request.urlopen(r).read()).get('nome'), 'Outra fala simulada (teste)', 'a transcrição usa a escolhida')
    pg.select_option('#speech-engine', ''); pg.wait_for_timeout(1500)
    is_equal((get('api/state')['ajustes'].get('voz_motor'), get('api/voz/status')['nome']), ('', 'Fala simulada (teste)'), 'Automático: volta à do padrão')
    is_equal(pg.locator('#speech-engine option').first.inner_text(), 'Automático: Fala simulada (teste)', 'e a lista diz de novo quem é o automático')
    print('ERROS', errors); b.close()
