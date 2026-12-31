"""Data da última verificação das dicas: mesmo sem assinaturas (e sem dados), o app verifica no dia e mostra "Última
verificação: hoje às HH:MM"; o Conferir agora atualiza a data; e o status do Falar em Mais › Configurações › Integrações."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    # a verificação sozinha é a partir do horário escolhido (8h): à meia-noite, para o teste valer a qualquer hora
    st = get('api/state')
    body = json.dumps({'rev': st['rev'], 'ajustes': {**st['ajustes'], 'dicas_hora': '00:00'}}).encode()
    urllib.request.urlopen(urllib.request.Request(B + 'api/state', data=body, method='PUT', headers={'Content-Type': 'application/json'})).read()
    # sem dados: tips_state marca a verificação do dia
    at1 = get('api/dicas').get('atualizado') or ''
    has(at1, date.today().isoformat() + 'T', 'sem assinaturas: a verificação de hoje fica marcada')
    pg.goto(B); pg.wait_for_timeout(800)
    go_to_more(pg, 'invest', waits=1200)
    is_equal(pg.inner_text('#dicas .tip-when'), f'Última verificação: hoje às {at1[11:16]}.', 'Mais › Índices e oportunidades: a data e a hora da última verificação')
    pg.click('[data-a="dicas-conferir"]'); pg.wait_for_timeout(9000)
    at2 = get('api/dicas').get('atualizado') or ''
    yes(at2 >= at1 and at2.startswith(date.today().isoformat()), 'Conferir agora: verifica de novo', (at1, at2))
    for _ in range(20):  # numa máquina cheia, a tela mostra a hora nova um pouco depois do servidor
        if at2[11:16] in pg.inner_text('#dicas .tip-when'):
            break
        pg.wait_for_timeout(500)
    is_equal(pg.inner_text('#dicas .tip-when'), f'Última verificação: hoje às {at2[11:16]}.', 'depois de conferir: a hora da verificação nova')
    yes(pg.locator('[data-a="dicas-conferir"]:not([disabled])').count() == 1, 'o botão Conferir agora volta a funcionar')
    pg.locator('#dicas').scroll_into_view_if_needed(); pg.wait_for_timeout(200)
    photo(pg, '#dicas', f'{SP}/shots/dicas-quando.png')
    # Falar: texto do status
    go_to_more(pg, 'config', 'integracoes', 1200)
    t = [' '.join(x.split()) for x in pg.locator('#falar .status').all_inner_texts()]
    is_equal(t, ['Pronto para ouvir · Transcreve com Fala simulada (teste).'], 'o status do Falar')
    print('ERROS', errors); b.close()
