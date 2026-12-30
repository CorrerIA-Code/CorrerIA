"""Conversar com a IA, com o servidor de verdade (IA simulada): perguntar, lançar um gasto, pagar a conta de luz
pelo chat (Confirmar e Editar), a conversa guardada no servidor depois de recarregar e o Voltar do celular."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes

SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def get(p): return json.loads(urllib.request.urlopen(B + p).read())

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, color_scheme='dark', extra_http_headers={'X-Remote-User-Display-Name': 'Ana'})
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    title = lambda: pg.inner_text('.dialog-header h2') if pg.locator('.dialog-header h2').count() else '(nenhuma)'
    def submit(t):
        pg.fill('#ch-txt', t); pg.press('#ch-txt', 'Enter')
        pg.wait_for_function("() => !document.querySelector('.ch-thinking')", timeout=10000); pg.wait_for_timeout(200)

    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    is_equal([x.get_attribute('data-a') for x in pg.locator('.header-top button:not(.brand-mark)').all()], ['chat', 'falar'], 'o balão ao lado do microfone')
    pg.click('.header-top [data-a="chat"]'); pg.wait_for_timeout(600)
    is_equal(title(), 'Conversa', 'abre o chat')
    is_equal(pg.locator('.ch-sug .chip').count(), 6, 'conversa nova com as 6 sugestões (1.79.0)')
    pg.screenshot(path=f'{SP}/shots/chat-vazio.png')

    submit('qual o saldo do caixa?')
    has(pg.locator('.ch-msg.ai-mark .ch-bubble').last.inner_text(), 'O saldo do caixa hoje é', 'responde com os dados do app')

    n0 = len(get('api/state')['lancamentos'])
    submit('gastei 45 no mercado')
    has(pg.locator('.ch-action').last.inner_text(), 'Mercado', 'propõe o lançamento')
    pg.locator('[data-a="ch-ok"]').last.click(); pg.wait_for_timeout(900)
    d = get('api/state')
    new_item = [l for l in d['lancamentos'] if l['descricao'] == 'Mercado' and l['data'] == date.today().isoformat() and l['valor'] == 45]
    is_equal((len(d['lancamentos']) - n0, len(new_item)), (1, 1), 'Confirmar lança no caixa')
    is_equal(pg.locator('.ch-completed').last.inner_text().strip(), 'Lançado', 'o cartão fica como lançado')

    light_power = next(l for l in get('api/state')['recorrencias'] if l['id'] == 'r-luz')
    submit(f"paguei a {light_power['descricao'].lower()}, 287,45")
    has(pg.locator('.ch-action').last.inner_text(), 'R$ 287,45', 'propõe pagar a conta com o valor dito')
    pg.locator('[data-a="ch-editar"]').last.click(); pg.wait_for_timeout(500)
    is_equal((title(), pg.input_value('#pay-v')), ('Confirmar pagamento', '287,45'), 'Editar abre o Confirmar pagamento')
    pg.go_back(); pg.wait_for_timeout(400)
    is_equal(title(), 'Conversa', 'Voltar do celular volta para a conversa')
    pg.locator('[data-a="ch-editar"]').last.click(); pg.wait_for_timeout(400)
    pg.click('[data-a="pg-ok"]'); pg.wait_for_timeout(900)
    is_equal(title(), 'Conversa', 'Paguei volta para a conversa')
    paid = [l for l in get('api/state')['lancamentos'] if l.get('recorrencia') == 'r-luz' and l.get('pago') and l['valor'] == 287.45]
    is_equal(len(paid), 1, 'a conta de luz ficou paga com o valor')
    pg.screenshot(path=f'{SP}/shots/chat-conversa.png')

    msgs = get('api/chat')['mensagens']
    is_equal(len(msgs), 6, 'a conversa fica guardada no servidor')
    is_equal([m.get('estado') for m in msgs if m.get('acoes')], [{'lancamentos': 'feito'}, {'pagar.0': 'feito'}], 'com o que foi confirmado')
    yes(get('api/ia/uso')['today'].get('kinds', {}).get('chat', 0) >= 3, 'conta no uso da IA como conversa')

    pg.reload(); pg.wait_for_timeout(1200)
    pg.click('.header-top [data-a="chat"]'); pg.wait_for_timeout(700)
    is_equal(pg.locator('.ch-msg').count(), 6, 'depois de recarregar, a conversa volta de onde parou')
    is_equal(pg.locator('[data-a="ch-ok"]').count(), 0, 'e o que foi confirmado não pede de novo')
    pg.go_back(); pg.wait_for_timeout(400)
    is_equal(title(), '(nenhuma)', 'Voltar fecha o chat')

    pg.click('.header-top [data-a="chat"]'); pg.wait_for_timeout(500)
    pg.click('[data-a="ch-nova"]'); pg.wait_for_timeout(500)
    is_equal((pg.locator('.ch-msg').count(), get('api/chat')['mensagens']), (0, []), 'Nova conversa recomeça do zero')
    print('ERROS', errors); b.close()
