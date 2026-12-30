"""Fatura em PDF com senha, com o servidor de verdade (IA simulada; fatura inventada em tests/fixtures/locked_pdf):
a leitura pede a senha, avisa a senha errada e, com a certa, lê e guarda para as próximas; a senha aparece escondida em
Mais › Configurações › Integrações › Senhas dos PDFs, onde dá para cadastrar outra e apagar; a próxima fatura abre
sozinha. Capturas no celular (390 px)."""
import sys, os, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, without, yes, go_to_more
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fixtures', 'locked_pdf')
def passwords(): return json.loads(urllib.request.urlopen(B + 'api/senhas').read())['senhas']
def read_pdf(pg, name):
    with pg.expect_file_chooser() as fc:
        pg.click('[data-a="ia-de"][data-ini="arquivo"]')
    fc.value.set_files(os.path.join(FIX, name)); pg.wait_for_timeout(800)
    pg.click('.page-sheet [data-a="ia-ler"]')
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' and '400' not in m.text else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    is_equal(passwords(), [], 'começa sem senhas')
    # Caixa › Adicionar › Escolher fotos ou PDF: o PDF com senha
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(500)
    read_pdf(pg, 'fatura-aes256.pdf')
    pg.wait_for_selector('#ai-password', timeout=8000)
    is_equal(pg.inner_text('.page-sheet .msg-error'), 'Este PDF tem senha.', 'pede a senha')
    is_equal(pg.evaluate("document.activeElement.id"), 'ai-password', 'o cursor já na senha')
    has(pg.inner_text('.page-sheet .line-sw'), 'Guardar para as próximas faturas', 'oferece guardar')
    is_equal(pg.get_attribute('.page-sheet [data-a="ias-guardar"]', 'aria-checked'), 'true', 'guardar vem ligado')
    yes(not pg.evaluate("document.querySelector('.dialog-body').scrollWidth > document.querySelector('.dialog-body').clientWidth"), 'nada sai da folha')
    pg.screenshot(path=f'{SP}/shots/senha-pede.png')
    # a errada
    pg.fill('#ai-password', '000'); pg.click('.page-sheet [data-a="ia-ler"]')
    pg.wait_for_function("() => (document.querySelector('.page-sheet .msg-error') || {}).textContent === 'Senha errada para este PDF.'", timeout=8000)
    is_equal(pg.inner_text('.page-sheet .msg-error'), 'Senha errada para este PDF.', 'senha errada')
    # a certa: lê e guarda
    pg.fill('#ai-password', '12345'); pg.click('.page-sheet [data-a="ia-ler"]')
    pg.wait_for_selector('.page-sheet [data-a="ia-salvar"]', timeout=15000)
    without(pg.inner_text('.page-sheet'), 'tem senha', 'leu a fatura')
    s = passwords()
    is_equal([(x['nome'], x['fim']) for x in s], [('Da fatura fatura-aes256', '••••45')], 'guardou a senha (escondida)')
    pg.screenshot(path=f'{SP}/shots/senha-leu.png')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    if pg.locator('.page-sheet').count():
        pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # Mais › Configurações › Integrações › Senhas dos PDFs
    go_to_more(pg, 'config', 'integracoes')
    card = pg.locator('#senhas-pdf')
    card.scroll_into_view_if_needed()
    is_equal(card.locator('.password-l b').all_inner_texts(), ['Da fatura fatura-aes256'], 'a senha guardada na lista')
    is_equal(card.locator('.password-l small').all_inner_texts(), ['••••45'], 'escondida')
    without(card.inner_text(), '12345', 'a senha nunca aparece')
    pg.click('#senhas-pdf [data-a="senha-nova"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Nova senha', 'abre a janela')
    # O Adicionar e abrir outro (data-mais) vem antes do Adicionar, com a mesma ação
    is_equal(pg.locator('.page-sheet .dialog-footer .btn').all_inner_texts(), ['Adicionar e abrir outro', 'Adicionar'], 'os dois botões')
    pg.click('.page-sheet .btn.pri[data-a="senha-salvar"]'); pg.wait_for_timeout(300)
    is_equal(pg.inner_text('.page-sheet .msg-error'), 'Digite a senha.', 'sem senha não salva')
    pg.fill('#password-form-name', 'CPF do Beto'); pg.fill('#password-form-value', '98765')
    pg.screenshot(path=f'{SP}/shots/senha-nova.png')
    pg.click('.page-sheet .btn.pri[data-a="senha-salvar"]'); pg.wait_for_timeout(600)
    is_equal(pg.locator('.page-sheet').count(), 0, 'fecha ao salvar')
    is_equal(card.locator('.password-l b').all_inner_texts(), ['Da fatura fatura-aes256', 'CPF do Beto'], 'a nova na lista')
    pg.screenshot(path=f'{SP}/shots/senha-lista.png')
    pg.click('#senhas-pdf [data-a="senha-apagar"] >> nth=1'); pg.wait_for_timeout(600)
    is_equal(card.locator('.password-l b').all_inner_texts(), ['Da fatura fatura-aes256'], 'apagou')
    is_equal(len(passwords()), 1, 'apagou no servidor')
    # a próxima fatura (outra cifra, a mesma senha) abre sozinha
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(500)
    read_pdf(pg, 'fatura-rc4-128.pdf')
    pg.wait_for_selector('.page-sheet [data-a="ia-salvar"]', timeout=15000)
    is_equal(pg.locator('#ai-password').count(), 0, 'a próxima abre sozinha, sem pedir')
    b.close()
print('ERROS', errors)
