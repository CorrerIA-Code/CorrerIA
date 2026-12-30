"""Apagar um fixo pela lixeira (aberto em Mais › Caixa › Fixos, que abre a próxima ocorrência): as três opções (só
aquele mês ou ano, parar a partir dali, apagar com o que ele já lançou); parar deixa o que já foi lançado e tira o fixo
da lista; apagar tudo leva os lançamentos dele."""
import sys, json, urllib.request
from datetime import date, timedelta
from playwright.sync_api import sync_playwright
from _checks import is_equal, month, go_to_more, data
MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
today = date.today()
d_yearly = today - timedelta(days=6)    # recebido há poucos dias
d_monthly = today - timedelta(days=28)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, device_scale_factor=2, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    # recebimento todo ano, recebido
    pg.click('[data-a="lanc-novo"][data-v="receita"]'); pg.wait_for_timeout(400)
    pg.click('#lf-valor'); pg.keyboard.type('2400000')
    data(pg, 'lf-data', d_yearly.isoformat()); pg.wait_for_timeout(300)
    pg.click('[data-a="lf-set"][data-k="repete"][data-v="anual"]'); pg.wait_for_timeout(200)
    pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(800)
    d = get('api/state')
    is_equal([(r['descricao'], r.get('freq'), r['inicio'], r['dia'], r['valor']) for r in d['recorrencias']], [('Recebimento', 'anual', d_yearly.isoformat()[:7], d_yearly.day, 24000)], 'recebimento fixo todo ano criado')
    is_equal([(l['valor'], l['pago'], l['data']) for l in d['lancamentos']], [(24000, True, d_yearly.isoformat())], 'o deste ano lançado e recebido')
    go_to_more(pg, 'caixa')
    is_equal(pg.locator('#fixos-ano .banco-row').count(), 1, 'o fixo na lista de Fixos')
    pg.locator('#fixos-ano .banco-row').first.click(); pg.wait_for_timeout(400)
    pg.click('[data-a="lf-excluir"]'); pg.wait_for_timeout(400)
    nxt = d_yearly.year + 1  # a próxima ocorrência de um fixo anual que já aconteceu este ano
    is_equal(pg.locator('[data-a="escolha"]').all_inner_texts(), [f'Só o de {nxt}', f'Parar a partir de {MONTHS[d_yearly.month - 1]} de {nxt}', 'Apagar o fixo e o que ele já lançou (1)'], 'opções para apagar o fixo anual')
    pg.screenshot(path=f'{SP}/shots/fixo-apagar.png')
    pg.click('[data-a="escolha"] >> nth=1'); pg.wait_for_timeout(800)
    d = get('api/state')
    end = month(-1, date(nxt, d_yearly.month, 1))
    is_equal([r.get('fim') for r in d['recorrencias']], [end], 'parar: o fixo termina no mês anterior')
    is_equal(pg.locator('#fixos-ano .banco-row').count(), 0, 'parado, sai da lista de Fixos')
    is_equal(len(d['lancamentos']), 1, 'o que já foi lançado continua')
    # de novo: criar e apagar tudo
    # No Caixa, o + é o Novo fixo (uma despesa); a receita, pelo + do Início
    pg.click('#nav [data-a="tab"][data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(300); pg.click('.escolhas [data-a="lanc-novo"][data-v="receita"]'); pg.wait_for_timeout(400)
    pg.click('#lf-valor'); pg.keyboard.type('100000'); data(pg, 'lf-data', d_monthly.isoformat()); pg.wait_for_timeout(300)
    pg.click('[data-a="lf-set"][data-k="repete"][data-v="mensal"]'); pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(800)
    d = get('api/state'); n0 = len(d['lancamentos'])
    is_equal(n0, 2, 'o fixo mensal lançou o primeiro mês')
    go_to_more(pg, 'caixa')
    is_equal(pg.locator('#fixos-rec .banco-row').count(), 1, 'só o fixo mensal na lista')
    pg.locator('#fixos-rec .banco-row').first.click(); pg.wait_for_timeout(400)
    pg.click('[data-a="lf-excluir"]'); pg.wait_for_timeout(400)
    following = MONTHS[int(month(1)[5:]) - 1]  # do Fixos abre o do mês que vem
    is_equal(pg.locator('[data-a="escolha"]').all_inner_texts(), [f'Só o de {following}', f'Parar a partir de {following}', 'Apagar o fixo e o que ele já lançou (1)'], 'opções para apagar o fixo mensal')
    pg.click('[data-a="escolha"] >> nth=2'); pg.wait_for_timeout(800)
    d = get('api/state')
    is_equal([(r.get('freq'), r.get('fim')) for r in d['recorrencias']], [('anual', end)], 'apagar tudo: o fixo mensal sai (o anual parado fica)')
    is_equal(len(d['lancamentos']), n0 - 1, 'apagar tudo: o lançamento dele também sai')
    is_equal([l['valor'] for l in d['lancamentos']], [24000], 'fica só o recebimento anual')
    is_equal(pg.locator('#fixos-rec .banco-row').count(), 0, 'nenhum fixo na lista')
    print('ERROS', errors); b.close()
