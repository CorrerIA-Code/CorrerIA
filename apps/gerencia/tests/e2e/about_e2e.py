"""Mais › Sobre, a última linha do menu, como no CronologIA 1.51.0: CorrerIA Code (desenvolvimento de softwares) e por que o nome, os oito apps da
família, cada um com a sua linha e o GitHub (este marcado com a versão), e Meu GitHub. Capturas em 390 px escuro, 320 px claro e no computador; um
toque abre o GitHub noutra aba e o app fica em Sobre; o Voltar e o "‹ Mais" voltam ao menu."""
import os, re, sys
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
GH = 'https://github.com/CorrerIA-Code'


def page_of(app):
    """A página de cada módulo, no repositório que tem todos."""
    return f'{GH}/CorrerIA' + ('' if app == 'correria' else f'/tree/main/apps/{app}')

APPS = [('CronologIA', 'cronologia'), ('ResolvIA', 'resolvia'), ('GerencIA', 'gerencia'), ('InventarIA', 'inventaria'),
        ('EconomIA', 'economia'), ('MemorIA', 'memoria'), ('OdisseIA', 'odisseia'), ('CorrerIA', 'correria')]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(f'{ROOT}/config.yaml', encoding='utf-8') as f:
    VERSION = re.search(r'^version:\s*"?([\d.]+)', f.read(), re.M).group(1)
merge = lambda t: ' '.join((t or '').split())

with sync_playwright() as p:
    b = p.chromium.launch()
    for i, (theme_name, w) in enumerate((('dark', 390), ('light', 320), ('dark', 1280))):
        ctx = b.new_context(viewport={'width': w, 'height': 844 if w < 1000 else 900}, device_scale_factor=2, color_scheme=theme_name, has_touch=w < 1000,
                            extra_http_headers={'X-Remote-User-Display-Name': 'Ana Souza'})
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
        pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        pg.goto(B); pg.wait_for_timeout(800)
        if i == 0:
            pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
        name = f'{theme_name} {w}px'
        pg.click('#lado [data-v="mais"]' if w >= 1000 else '#nav [data-v="mais"]'); pg.wait_for_timeout(500)
        last = pg.locator('#app .menu-row').last
        is_equal((last.get_attribute('data-v'), merge(last.inner_text())), ('sobre', 'Sobre CorrerIA Code, os módulos e o GitHub.'), f'{name}: Sobre é a última linha do menu')
        last.click(); pg.wait_for_timeout(600)
        is_equal((pg.inner_text('#app .cab h1'), pg.inner_text('#app .uplink').strip()), ('Sobre', 'Mais'), f'{name}: Sobre, com ‹ Mais')
        top = merge(pg.inner_text('.sobre-topo'))
        yes(top.startswith('CorrerIA Code') and 'desenvolvimento de softwares' in top.lower() and top.endswith('Feito na correria, rodado pela IA.'),
            f'{name}: CorrerIA Code, desenvolvimento de softwares e o lema', top)
        by = merge(pg.inner_text('#por-que'))
        yes(by.startswith('Por que CorrerIA?') and 'programador sem tempo' in by and 'reclamo dos botões tortos.' in by, f'{name}: Por que CorrerIA?', by[:80])
        rows = pg.locator('#os-apps .sb-app')
        is_equal([rows.nth(k).get_attribute('href') for k in range(rows.count())], [page_of(r) for _, r in APPS], f'{name}: os oito apps, cada um no seu GitHub')
        names = [merge(t) for t in rows.locator('b').all_inner_texts()]
        is_equal([n.split(' Este módulo')[0] for n in names], [n for n, _ in APPS], f'{name}: os nomes')
        txt = rows.locator('.mb > span').all_inner_texts()
        # a frase do CorrerIA, igual nos 8 («Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.»), tem 59 letras
        yes(len(txt) == 8 and all(0 < len(t) <= 60 for t in txt), f'{name}: uma linha curta cada', txt)
        here = pg.locator('#os-apps .sb-app.aqui')
        is_equal((here.count(), here.get_attribute('href'), merge(here.locator('.sb-aqui').inner_text())), (1, page_of('gerencia'), f'Este módulo · v{VERSION}'),
              f'{name}: este app marcado, com a v{VERSION}')
        targets = pg.locator('.sb-pagina a').evaluate_all("xs => xs.map(x => x.target + ' ' + x.rel)")
        is_equal(targets, ['_blank noopener'] * 10, f'{name}: os 10 links abrem fora (os 8 apps, o Relatar problema e o Meu GitHub)')
        gh = pg.locator('a.sb-github')
        is_equal((gh.get_attribute('href'), gh.inner_text().strip()), (GH, 'Meu GitHub'), f'{name}: Meu GitHub')
        passes = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        outside = pg.evaluate("""() => { const p = document.querySelector('.sb-pagina').getBoundingClientRect();
          return [...document.querySelectorAll('.sb-pagina .sobre-topo, .sb-pagina .card, .sb-pagina .sb-app, .sb-pagina .sb-github')]
            .filter(x => { const r = x.getBoundingClientRect(); return r.left < p.left - 1 || r.right > p.right + 1; }).length; }""")
        is_equal((passes <= 0, outside), (True, 0), f'{name}: nada passa da borda')
        lg, lc = gh.bounding_box()['width'], pg.locator('#os-apps').bounding_box()['width']
        yes(abs(lg - lc) <= 1, f'{name}: Meu GitHub da largura dos cartões', f'{lg:.0f} / {lc:.0f}')
        a, f = pg.locator('.sb-oque').evaluate("x => [x.getBoundingClientRect().height, parseFloat(getComputedStyle(x).fontSize)]")
        yes(a < f * 2, f'{name}: desenvolvimento de softwares numa linha só', (a, f))
        # a captura sem o aviso de Carregar exemplo e sem o mouse em cima de uma linha
        pg.wait_for_function("() => !document.getElementById('toast') || !document.getElementById('toast').classList.contains('on')", timeout=8000)
        pg.mouse.move(0, 0); pg.wait_for_timeout(500)
        pg.screenshot(path=f'{SP}/shots/sobre-{theme_name}-{w}.png')
        gh.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        pg.screenshot(path=f'{SP}/shots/sobre-{theme_name}-{w}-fim.png')
        if w == 390:
            ctx.route('https://github.com/**', lambda r: r.fulfill(body='<title>GitHub</title>ok', content_type='text/html'))
            with ctx.expect_page() as new_one:
                rows.nth(1).click()
            np = new_one.value; np.wait_for_load_state()
            is_equal(np.url, page_of('resolvia'), f'{name}: um toque abre o GitHub do app noutra aba')
            np.close()
            is_equal(pg.locator('.sobre-topo').count(), 1, f'{name}: o app fica em Sobre')
            pg.go_back(); pg.wait_for_timeout(500)
            is_equal((pg.inner_text('#app .cab h1'), pg.locator('#app .menu-list').count()), ('Mais', 1), f'{name}: o Voltar volta ao menu')
            pg.click('#app .menu-row[data-v="sobre"]'); pg.wait_for_timeout(400)
            pg.click('#app .uplink'); pg.wait_for_timeout(400)
            is_equal((pg.inner_text('#app .cab h1'), pg.evaluate('!!(history.state && history.state.tela)')), ('Mais', False), f'{name}: ‹ Mais volta ao menu')
        ctx.close()
    print('ERROS', errors); b.close()
