"""Falar pelo microfone do alto: ouvindo com o tempo, Pronto manda para a fala para texto e a IA, a conferência mostra o
que foi ouvido no alto, conta como Falar no Uso da IA, e Mais › Configurações › Integrações diz que o Falar está pronto."""
import re, sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes, go_to_more
SP=sys.argv[1]; errors=[]
B='http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
with sync_playwright() as p:
    b=p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'])
    ctx=b.new_context(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme='dark', permissions=['microphone'])
    ctx.set_default_timeout(8000)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.goto(B); pg.wait_for_timeout(1000)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(2000)
    is_equal(len([m for m in pg.locator('.mic-top[data-a="falar"]').all() if m.is_visible()]), 1, 'o microfone no alto da tela')
    pg.screenshot(path=f'{SP}/shots/v0-topo.png', clip={'x':0,'y':0,'width':396,'height':200})
    speech0 = get('api/ia/uso')['today'].get('kinds', {}).get('fala', 0)
    pg.click('.mic-top[data-a="falar"] >> visible=true'); pg.wait_for_timeout(2500)
    est = pg.inner_text('.speech-state')
    yes(re.match(r'^Ouvindo… \d:\d\d$', est), 'ouvindo, com o tempo', est)
    pg.screenshot(path=f'{SP}/shots/v1-ouvindo.png')
    pg.click('[data-a="fala-ok"]'); pg.wait_for_timeout(3500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir lançamentos', 'Pronto: a IA lê o que foi falado')
    is_equal(pg.inner_text('.transcript') if pg.locator('.transcript').count() else '', '“Gastei 45 reais no mercado hoje no cartão e recebi 150 do João pelo Pix”', 'o que foi ouvido no alto')
    yes(pg.locator('.ai-item').count() > 0, 'com os lançamentos para conferir', pg.locator('.ai-item').count())
    is_equal(get('api/ia/uso')['today'].get('kinds', {}).get('fala', 0) - speech0, 1, 'conta como Falar no Uso da IA')
    pg.screenshot(path=f'{SP}/shots/v2-revisao.png')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    go_to_more(pg, 'config', 'integracoes', 1200)
    is_equal([' '.join(t.split()) for t in pg.locator('#falar .status').all_inner_texts()],
          ['Pronto para ouvir · Transcreve com Fala simulada (teste).'], 'Mais › Configurações › Integrações › Falar: pronto, com a fala para texto usada')
    print('ERROS', errors); b.close()
