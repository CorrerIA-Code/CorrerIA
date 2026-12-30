"""Faturas por e-mail com o servidor de verdade (IA simulada; e-mails e faturas inventados de tests/fixtures/locked_pdf,
que chegam pela rota de teste /api/emails/simular como se viessem do Home Assistant): ligar em Integrações, De quem,
a fatura com senha pede a senha no Início e, com ela, lê e lança (e guarda a senha); a sem senha já chega lida para
conferir (as compras já lançadas vêm desmarcadas) e dá para ignorar; os avisos somem; a próxima fatura com a mesma
senha abre sozinha. Capturas no celular (390 px), no tema escuro e no claro."""
import sys, os, json, base64, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fixtures', 'locked_pdf')
def api(m, p, c=None):
    r = urllib.request.Request(B + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(r).read())
def arrive(name, subject, src='Banco Azul <fatura@bancoazul.com.br>'):
    with open(os.path.join(FIX, name), 'rb') as f:
        api('POST', 'api/emails/simular', {'de': src, 'assunto': subject, 'arquivo': name, 'b64': base64.b64encode(f.read()).decode()})
def states(): return {x['assunto']: x['estado'] for x in api('GET', 'api/emails')['itens']}
def wait_state(pg, subject, state, ms=15000):
    for _ in range(ms // 100):
        if states().get(subject) == state:
            return True
        pg.wait_for_timeout(100)
    is_equal(states().get(subject), state, f'{subject}: {state}')
    return None
with sync_playwright() as p:
    b = p.chromium.launch()
    for theme_name in ('dark', 'light'):
        pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme=theme_name, device_scale_factor=2)
        pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' and '400' not in m.text else None)
        pg.goto(B); pg.wait_for_timeout(800)
        if theme_name == 'dark':
            pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
            # Mais › Configurações › Integrações › Faturas por e-mail
            go_to_more(pg, 'config', 'integracoes')
            card = pg.locator('#email'); card.scroll_into_view_if_needed()
            has(card.inner_text(), 'A IA lê as faturas em PDF que chegam no e-mail e deixa para você conferir no Agora.', 'começa desligado (1.107.0: o que faz, sem «Desligado»)')
            pg.click('#email [data-a="ajuste"][data-k="email"]'); pg.wait_for_timeout(800)
            is_equal(pg.inner_text('#email .status'), 'ana@exemplo.com', 'a conta de e-mail do Home Assistant')
            pg.fill('#email-from', 'bancoazul.com.br'); pg.press('#email-from', 'Enter'); pg.wait_for_timeout(500)
            is_equal(pg.locator('#email .email-from .chip').all_inner_texts(), ['bancoazul.com.br'], 'De quem')
            # chegam três: com senha, sem senha e um de outro remetente
            arrive('fatura-aes256.pdf', 'Fatura de novembro')
            arrive('fatura-azul.pdf', 'Fatura de outubro')
            arrive('fatura-rc4-40.pdf', 'Boleto da loja', src='Loja Exemplo <ofertas@lojaexemplo.com>')
            wait_state(pg, 'Fatura de novembro', 'senha'); wait_state(pg, 'Fatura de outubro', 'conferir'); wait_state(pg, 'Boleto da loja', 'fora')
            pg.reload(); pg.wait_for_timeout(1200)
            go_to_more(pg, 'config', 'integracoes')
            card = pg.locator('#email'); card.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
            is_equal(sorted(pg.locator('#email .emails .email-l em, #email .emails .email-l button.btn').all_inner_texts()), sorted(['Precisa da senha', 'Para conferir', 'Ler']), 'Recebidos com o estado de cada um')
            is_equal(pg.locator('#email .emails [data-a="email-menu"]').count(), 3, 'cada um com o ⋯ (Abrir o PDF e E-mails deste remetente)')
            photo(pg, card, f'{SP}/shots/email-card.png')
            # Opções: avisar no celular
            pg.click('#app .more-tab-row [data-a="mais-aba"][data-v="opcoes"]'); pg.wait_for_timeout(300)
            has(pg.inner_text('#op-email'), 'Avisar no celular', 'a opção do aviso')
        else:
            pg.wait_for_timeout(600)
        # Início: os avisos
        pg.click('#nav [data-a="tab"][data-v="inicio"]'); pg.wait_for_timeout(500)
        av = pg.locator('[data-a="email-abrir"]')
        if theme_name == 'dark':
            is_equal(sorted(pg.locator('[data-a="email-abrir"] .op-t b').all_inner_texts()), ['Fatura Banco Azul', 'Fatura Banco Azul'], 'as duas faturas nos avisos (a da loja não)')
        av.first.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SP}/shots/email-inicio-{theme_name}.png')
        if theme_name == 'light':
            pg.close(); break
        # a com senha: pede a senha, lê e lança
        pg.click('[data-a="email-abrir"]:has-text("o PDF tem senha")'); pg.wait_for_selector('#ai-password', timeout=8000)
        is_equal(pg.inner_text('.dialog-header h2'), 'Escolher fotos ou PDF', 'abre o PDF que chegou')
        is_equal(pg.inner_text('.page-sheet .msg-error'), 'Este PDF tem senha.', 'pede a senha')
        pg.screenshot(path=f'{SP}/shots/email-senha.png')
        pg.fill('#ai-password', '12345'); pg.click('.page-sheet [data-a="ia-ler"]')
        pg.wait_for_selector('.page-sheet [data-a="ia-salvar"]', timeout=15000)
        is_equal(pg.inner_text('.page-sheet .dialog-footer .btn >> nth=0'), 'Ignorar', 'Ignorar no lugar de Voltar')
        pg.click('.page-sheet [data-a="ia-salvar"]'); pg.wait_for_timeout(1200)
        is_equal(states().get('Fatura de novembro'), 'feito', 'lançada')
        is_equal([x['nome'] for x in api('GET', 'api/senhas')['senhas']], ['Da fatura fatura-aes256'], 'a senha ficou guardada')
        # a sem senha: já lida, é só conferir
        pg.click('#nav [data-a="tab"][data-v="inicio"]'); pg.wait_for_timeout(500)
        is_equal(pg.locator('[data-a="email-abrir"]').count(), 1, 'sobrou um aviso')
        pg.click('[data-a="email-abrir"]'); pg.wait_for_timeout(500)
        is_equal(pg.inner_text('.dialog-header h2'), 'Conferir lançamentos', 'direto na conferência')
        # a IA simulada lê as mesmas compras: vêm desmarcadas, como já lançadas (a fatura que já foi lançada não entra de novo)
        yes(pg.locator('.page-sheet .ai-item.off').count() > 0, 'parecidas com as já lançadas vêm desmarcadas', pg.locator('.page-sheet .ai-item.off').count())
        has(pg.inner_text('.page-sheet'), 'parece já lançado', 'e avisa')
        pg.screenshot(path=f'{SP}/shots/email-conferir.png')
        pg.click('.page-sheet [data-a="email-ignorar"]'); pg.wait_for_timeout(800)
        is_equal(states().get('Fatura de outubro'), 'ignorado', 'ignorada')
        pg.click('#nav [data-a="tab"][data-v="inicio"]'); pg.wait_for_timeout(500)
        is_equal(pg.locator('[data-a="email-abrir"]').count(), 0, 'sem avisos de e-mail')
        # a da loja dá para ler pelos Recebidos (e volta a esperar a conferência)
        arrive('fatura-aes128-objstm.pdf', 'Fatura de dezembro')
        wait_state(pg, 'Fatura de dezembro', 'conferir')  # a senha guardada abre sozinha
        pg.close()
    b.close()
print('ERROS', errors)
