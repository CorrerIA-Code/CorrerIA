"""Escolher fotos ou PDF e Digitalizar com IA a partir da Nova despesa: Voltar e X voltam para ela; a câmera
tira várias páginas e manda todas para a IA."""
import sys, json
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
bodies = []
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
    ctx = b.new_context(viewport={'width': 412, 'height': 900}, color_scheme='dark', permissions=['camera'])
    ctx.set_default_timeout(8000)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('request', lambda r: bodies.append(json.loads(r.post_data)) if '/api/ia/ler' in r.url and r.post_data else None)
    title = lambda: pg.inner_text('.dialog-header h2') if pg.locator('.dialog-header h2').count() else '(nenhuma)'
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    is_equal([x.replace('\n', ' ').replace('\xa0', ' ') for x in pg.locator('.imp-tile').all_inner_texts()], ['Colar mensagem', 'Escolher fotos ou PDF', 'Digitalizar com IA', 'Falar'], 'os quadrinhos da Nova despesa')
    is_equal(title(), 'Nova despesa', 'na Nova despesa')
    pg.screenshot(path=f'{SP}/shots/cam-tiles.png')
    # Escolher fotos ou PDF: a galeria abre sem trocar a janela; desistir deixa na Nova despesa
    with pg.expect_file_chooser() as fc: pg.click('[data-a="ia-de"][data-ini="arquivo"]')
    pg.wait_for_timeout(300)
    is_equal(title(), 'Nova despesa', 'a galeria abre sem trocar a janela')
    fc.value.set_files(f'{SP}/print.jpg'); pg.wait_for_timeout(900)
    is_equal((title(), pg.locator('.ai-prev').count(), pg.evaluate('history.state && history.state.g')), ('Escolher fotos ou PDF', 1, 2), 'escolheu: abre por cima da Nova despesa, com a imagem')
    pg.go_back(); pg.wait_for_timeout(500)
    is_equal((title(), pg.evaluate('history.state && history.state.g')), ('Nova despesa', 1), 'Voltar do celular volta para a Nova despesa')
    with pg.expect_file_chooser() as fc: pg.click('[data-a="ia-de"][data-ini="arquivo"]')
    fc.value.set_files(f'{SP}/print.jpg'); pg.wait_for_timeout(900)
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    is_equal((title(), pg.evaluate('history.state && history.state.g')), ('Nova despesa', 1), 'o X volta para a Nova despesa')
    # Digitalizar com IA: câmera, 2 páginas, Pronto lê na hora
    pg.click('[data-a="ia-de"][data-ini="camera"]'); pg.wait_for_timeout(1500)
    is_equal(pg.locator('#camera').count(), 1, 'a câmera abre')
    has(pg.inner_text('.cam-tip'), 'Enquadre', 'com a dica')
    is_equal(pg.evaluate('history.state && history.state.g'), 2, 'um nível a mais no histórico')
    pg.screenshot(path=f'{SP}/shots/cam-ao-vivo.png')
    pg.go_back(); pg.wait_for_timeout(500)
    is_equal((pg.locator('#camera').count(), title()), (0, 'Nova despesa'), 'Voltar fecha a câmera e fica na Nova despesa')
    yes(pg.evaluate('!document.querySelector("#camera video")'), 'a câmera desliga')
    pg.click('[data-a="ia-de"][data-ini="camera"]'); pg.wait_for_timeout(1500)
    pg.click('[data-a="cam-foto"]'); pg.wait_for_timeout(300); pg.click('[data-a="cam-foto"]'); pg.wait_for_timeout(400)
    has(pg.inner_text('.cam-tip'), '2 páginas', 'conta as páginas')
    is_equal(pg.inner_text('.cam-ready'), 'Pronto (2)', 'botão Pronto com o número')
    pg.screenshot(path=f'{SP}/shots/cam-fotos.png')
    pg.click('[data-a="cam-pronto"]'); pg.wait_for_timeout(300)
    is_equal((title(), pg.locator('#camera').count(), pg.evaluate('history.state && history.state.g')), ('Lendo com IA', 0, 2), 'Pronto: lendo, por cima da Nova despesa')
    pg.wait_for_timeout(2600)
    c = bodies[-1]
    is_equal(title(), 'Conferir lançamentos', 'leu')
    is_equal((len(c.get('anexos') or []), 'anexo' in c), (2, False), 'as duas páginas vão juntas para a IA')
    pg.go_back(); pg.wait_for_timeout(500)
    is_equal(title(), 'Nova despesa', 'Voltar da revisão volta para a Nova despesa')
    # dentro do Ler com IA (cabeçalho): Digitalizar com IA
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(500)
    is_equal((title(), pg.evaluate('history.state && history.state.g')), ('(nenhuma)', None), 'X na Nova despesa fecha tudo')
    # Pelo Adicionar do Início
    pg.click('#nav [data-v="inicio"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('.choices .op[data-a="ia"]'); pg.wait_for_timeout(400)
    is_equal(title(), 'Ler com IA', 'Ler com IA')
    is_equal([x.strip() for x in pg.locator('.ai-file .btn').all_inner_texts()], ['Fatura, print, foto ou PDF', 'Digitalizar com IA', 'Falar'], 'botões do Ler com IA')
    pg.click('[data-a="ia-cam"]'); pg.wait_for_timeout(1500)
    pg.click('[data-a="cam-foto"]'); pg.wait_for_timeout(300)
    pg.click('[data-a="cam-pronto"]'); pg.wait_for_timeout(3000)
    is_equal((title(), 'anexo' in bodies[-1], pg.evaluate('history.state && history.state.g')), ('Conferir lançamentos', True, 1), 'uma página só vai como anexo único')
    n = pg.locator('.ai-check.on').count()
    pg.click('[data-a="ia-salvar"]'); pg.wait_for_timeout(800)
    yes(n > 0, 'salvou lançamentos', n)
    is_equal((title(), pg.evaluate('history.state && history.state.g')), ('(nenhuma)', None), 'salvar fecha tudo')
    print('ERROS', errors); b.close()
