"""Quadro Dicas de economia no Início (tema escuro e claro): uma dica por assinatura com plano anual conferido (Home Assistant Cloud
e Spotify do exemplo), a economia real (desconto menos o que o dinheiro renderia), a fonte e o total no alto."""
import sys
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, values, photo
SP=sys.argv[1]; errors=[]
texts = {}
with sync_playwright() as p:
    b=p.chromium.launch()
    for schema in ('dark','light'):
        pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme=schema)
        pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
        pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
        pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
        if pg.locator('[data-a="carregar-exemplo"]').count(): pg.click('[data-a="carregar-exemplo"]')
        pg.wait_for_timeout(9000)
        c=pg.locator('.card.dicas'); c.scroll_into_view_if_needed()
        is_equal(c.count(), 1, f'{schema}: o quadro de dicas no Início')
        subs = pg.locator('.card.dicas .dica:has([data-a="dica-anual"])')
        names = sorted(x.split(' no plano anual')[0] for x in subs.locator('.dica-t b').all_inner_texts())
        is_equal(names, ['Home Assistant Cloud', 'Spotify'], f'{schema}: dicas do plano anual das assinaturas do exemplo')
        total = 0
        for i in range(subs.count()):
            d = subs.nth(i)
            v = values(d.locator('.dica-v').inner_text())[0]; total += v
            desc, yields = values(d.locator('.dica-calc').inner_text())[:2]
            name = d.locator('.dica-t b').inner_text()
            yes(abs(v - (desc - yields)) <= 1, f'{schema}: {name}: economia = desconto − o que renderia', (v, desc, yields))
            has(d.locator('.dica-fonte').inner_text(), 'Preço conferido em', f'{schema}: {name}: com a fonte do preço')
            is_equal([x.strip() for x in d.locator('.dica-acoes .btn').all_inner_texts()], ['Mudar para anual', 'Agora não'], f'{schema}: {name}: botões')
        top = c.locator('.rot b').inner_text()
        has(top, 'até R$', f'{schema}: o total no alto (até, com mais de uma dica)')
        yes(abs(values(top)[0] - total) <= subs.count(), f'{schema}: o total soma as dicas', (top, total))
        texts[schema] = c.inner_text()
        photo(pg, c, f'{SP}/shots/e8-card-{schema}.png')
        pg.close()
    is_equal(texts.get('dark'), texts.get('light'), 'o mesmo quadro nos dois temas')
    print('ERROS', errors); b.close()
