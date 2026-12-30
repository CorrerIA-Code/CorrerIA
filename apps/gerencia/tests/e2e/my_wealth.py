"""Patrimônio só o meu: o placar do Início soma só os seus investimentos (o dinheiro de terceiros fica de fora), com
quantos são, em quantos bancos e o rendimento por mês só deles, igual ao destaque Rende por mês."""
import os, sys, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, values, photo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app'))
from services import calc
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    st = get('api/state')
    mine_list = [i for i in st['investimentos'] if i.get('titular') != 'terceiros']
    t, tm = calc.totals_list(st), calc.totals_list(dict(st, investimentos=mine_list))
    pat = values(pg.get_attribute('.scoreboard-num', 'aria-label'))[0]
    yes(abs(pat - t['meu']) <= 1, 'placar: o patrimônio é só o meu (calculado como no servidor)', (pat, t['meu']))
    yes(abs(pat - t['total']) > 100, 'placar: sem o dinheiro de terceiros', (pat, t['total'], t['terceiros']))
    cols = pg.locator('.scoreboard-cols > div').all_inner_texts()
    is_equal([c.split('\n')[0].upper() for c in cols], ['INVESTIMENTOS', 'BANCOS', 'POR MÊS'], 'placar: investimentos, bancos e por mês')
    is_equal([c.split('\n')[1] for c in cols[:2]], [str(len(mine_list)), str(len({i['banco'] for i in mine_list if i.get('banco')}))], 'placar: quantos são os meus e em quantos bancos')
    month_scoreboard = values(cols[2])[0]
    yes(abs(month_scoreboard - tm['rende_mes']) <= 1, 'placar: o rendimento por mês só dos meus', (month_scoreboard, tm['rende_mes']))
    yields = pg.locator('.hl-row').first.inner_text().split('\n')
    is_equal((yields[0], yields[-1]), ('Rende por mês', 'antes do IR'), 'destaque: Rende por mês, antes do IR')
    has(yields[1], 'Média de ', 'destaque: com a média ao ano')
    is_equal(values(yields[2])[0] if len(yields) > 2 and values(yields[2]) else None, month_scoreboard, 'destaque: o mesmo rendimento do placar')
    photo(pg, '.scoreboard', f'{SP}/shots/pat-meu.png')
    print('ERROS', errors); b.close()
