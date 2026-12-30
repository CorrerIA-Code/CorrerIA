"""Cor do dia (Mais › Configurações › Aparência), com o servidor de verdade: vem ligada, a cor do app é a do dia (as cores do app em
ordem, sem o Grafite, pela data de hoje) no app, no ícone e no relatório; tocar numa cor desliga e fica com ela (também
depois de recarregar); ligar de novo volta para a do dia. Capturas no escuro e no claro."""
import sys, json, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
def st(): return json.loads(urllib.request.urlopen(B + 'api/state').read())
# as cores do app sem as neutras, na ordem do seletor; uma por dia, contando os dias desde 01/01/1970
COLORS = [('Vermelho', '#FF5A4F'), ('Coral', '#FF8A65'), ('Laranja', '#FFA23E'), ('Ouro', '#F2C14E'), ('Verde', '#8BD45F'), ('Menta', '#4ED3A6'),
         ('Turquesa', '#3CCBDA'), ('Azul', '#62B5FF'), ('Índigo', '#8F9BFF'), ('Lilás', '#B99BFF'), ('Rosa', '#FF77A9')]
n = (date.today() - date(1970, 1, 1)).days
NAME, COLOR = COLORS[n % len(COLORS)]
ANOTHER_ONE, ANOTHER = COLORS[(n + 1) % len(COLORS)]  # a de amanhã: uma cor diferente da de hoje
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, color_scheme='dark', device_scale_factor=2)
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1200)
    accent_mark = lambda: pg.evaluate("document.documentElement.style.getPropertyValue('--accent')")
    is_marked = lambda: pg.locator('#cor .tsw[aria-checked="true"]').all_inner_texts()
    key = lambda: pg.get_attribute('#cor [data-a="ajuste"][data-k="cor_dia"]', 'aria-checked')
    is_equal(st()['ajustes'].get('cor_dia'), True, 'o servidor começa com a Cor do dia ligada')
    is_equal(accent_mark(), COLOR, f'Início: a cor do dia ({NAME})')
    pg.screenshot(path=f'{SP}/shots/cor-dia-inicio.png')
    report = urllib.request.urlopen(B + 'relatorio').read().decode()
    has(report, f':root{{--a:{COLOR};', 'o relatório na cor do dia')
    # Mais › Configurações › Aparência
    go_to_more(pg, 'config', 'aparencia', 500)
    is_equal(' '.join(pg.inner_text('#cor .linha-sw').split()), 'Cor do dia Muda a cor do módulo todo dia.', 'a chave com a explicação curta')
    is_equal(key(), 'true', 'Cor do dia ligada')
    is_equal(is_marked(), [NAME], 'a cor do dia é a marcada')
    sw_box = pg.locator('#cor .linha-sw .sw').bounding_box()
    card_box = pg.locator('#cor').bounding_box()
    yes(sw_box and sw_box['x'] + sw_box['width'] <= card_box['x'] + card_box['width'], 'a chave cabe no quadro', (sw_box, card_box))
    photo(pg, '#cor', f'{SP}/shots/cor-dia-ligada.png')
    # tocar numa cor: desliga e fica com ela
    pg.click(f'#cor [data-a="cor"][data-v="{ANOTHER}"]'); pg.wait_for_timeout(700)
    a = st()['ajustes']
    is_equal((a.get('cor'), a.get('cor_dia')), (ANOTHER, False), f'tocar em {ANOTHER_ONE}: guarda a cor e desliga a Cor do dia')
    is_equal((key(), accent_mark(), is_marked()), ('false', ANOTHER, [ANOTHER_ONE]), 'a chave desliga e a cor escolhida vale')
    photo(pg, '#cor', f'{SP}/shots/cor-dia-escolhida.png')
    has(urllib.request.urlopen(B + 'relatorio').read().decode(), f':root{{--a:{ANOTHER};', 'o relatório na cor escolhida')
    pg.reload(); pg.wait_for_timeout(900)
    is_equal(accent_mark(), ANOTHER, 'recarregando, continua a escolhida')
    # ligar de novo: volta para a do dia
    pg.click('#cor [data-a="ajuste"][data-k="cor_dia"]'); pg.wait_for_timeout(700)
    is_equal(st()['ajustes'].get('cor_dia'), True, 'ligar de novo grava')
    is_equal((key(), accent_mark(), is_marked()), ('true', COLOR, [NAME]), 'e volta para a cor do dia')
    # no tema claro
    pg.click('#tema [data-a="tema"][data-v="claro"]'); pg.wait_for_timeout(500)
    photo(pg, '#cor', f'{SP}/shots/cor-dia-claro.png')
    pg.click('#tema [data-a="tema"][data-v="auto"]'); pg.wait_for_timeout(400)
    print('ERROS', errors); b.close()
