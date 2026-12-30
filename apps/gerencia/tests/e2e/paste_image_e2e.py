"""Colar ou soltar uma imagem na Nova despesa e no Novo investimento abre a leitura com a imagem; X volta."""
from _checks import is_equal
import sys, base64
from pathlib import Path
from playwright.sync_api import sync_playwright
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
img = base64.b64encode(Path(f'{SP}/print.jpg').read_bytes()).decode()
JS = """([b64, tipo]) => { const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); const f = new File([bin], 'print.jpg', { type: 'image/jpeg' });
  const dt = new DataTransfer(); dt.items.add(f);
  if (tipo === 'paste') document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
  else { const alvo = document.querySelector('.page-sheet'); alvo.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true })); alvo.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); } }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900}, color_scheme='dark')
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    pg.click('#nav [data-v="investimentos"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.imp-field .lbl'), 'Trazer de mensagem ou imagem', 'Novo investimento: trazer de mensagem ou imagem')
    is_equal([x.replace('\n', ' ').replace('\xa0', ' ') for x in pg.locator('.imp-tile').all_inner_texts()], ['Colar mensagem', 'Escolher fotos', 'Digitalizar com IA', 'Falar'], 'os quadrinhos')
    is_equal(pg.locator('.imp-ajuda').count(), 0, 'sem a frase de colar')
    pg.screenshot(path=f'{SP}/shots/colar-inv.png')
    pg.evaluate(JS, [img, 'paste']); pg.wait_for_timeout(1200)
    is_equal((pg.inner_text('.dialog-header h2'), pg.locator('.page-sheet .seg').count(), pg.locator('.ai-prev').count()), ('Escolher fotos', 0, 1), 'colou: abre a leitura com a imagem, sem escolher tipo')
    pg.click('[data-a="ia-ler"]'); pg.wait_for_timeout(2800)
    is_equal(pg.inner_text('.dialog-header h2'), 'Conferir investimentos', 'leu os investimentos')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Novo investimento', 'X volta para o Novo investimento')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(300)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.evaluate(JS, [img, 'drop']); pg.wait_for_timeout(1200)
    is_equal((pg.inner_text('.dialog-header h2'), pg.locator('.page-sheet .seg').count(), pg.locator('.ai-prev').count()), ('Escolher fotos ou PDF', 0, 1), 'soltou na despesa: abre com a imagem')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    is_equal(pg.inner_text('.dialog-header h2'), 'Nova despesa', 'X volta para a Nova despesa')
    pg.click('.dialog-header [data-a="fechar"]'); pg.wait_for_timeout(400)
    # colar texto num campo do formulário continua normal
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.click('#lf-desc'); pg.keyboard.insert_text('Mercado')
    is_equal((pg.input_value('#lf-desc'), pg.inner_text('.dialog-header h2')), ('Mercado', 'Nova despesa'), 'colar texto num campo é só texto')
    print('ERROS', errors); b.close()
