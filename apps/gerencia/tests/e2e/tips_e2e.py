"""Dicas de economia de ponta a ponta: as assinaturas do exemplo conferidas na página oficial (Spotify em reais, Nabu
Casa em dólar, estimada), Mudar para anual (a economia real na janela; o fixo mensal para e entra um anual), Agora não
(guardado nos ajustes), o quadro em Mais › Caixa e um fixo Todo ano pelo formulário (IPVA)."""
import sys, json, time, urllib.request
from datetime import date
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, near, values, month, go_to_more, photo
MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
SP=sys.argv[1]; errors=[]
def api(p):
    return json.loads(urllib.request.urlopen('http://localhost:8099/'+p).read())
today = date.today()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':396,'height':860}, device_scale_factor=2, color_scheme='dark', extra_http_headers={'X-Remote-User-Display-Name': 'Ana Souza'}); pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR '+str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.goto('http://localhost:8099/'); pg.wait_for_timeout(800)
    pg.click('[data-a="carregar-exemplo"]'); pg.wait_for_timeout(1500)
    for i in range(20):
        st=api('api/dicas')
        if not st['conferindo'] and st['assinaturas'] and all(a['status']!='pendente' for a in st['assinaturas']): break
        time.sleep(0.5)
    sig = {a['descricao']: a for a in st['assinaturas']}
    is_equal(sorted(sig), ['Home Assistant Cloud', 'Spotify'], 'acha as assinaturas do exemplo nos fixos')
    is_equal({k: (a['valor'], a['status']) for k, a in sig.items()}, {'Spotify': (23.9, 'ok'), 'Home Assistant Cloud': (34.9, 'ok')}, 'as duas conferidas na página oficial')
    tips = {d['id']: d for d in st['dicas']}
    is_equal(sorted(tips), ['anual:r:r-musica', 'anual:r:r-nabu'], 'uma dica por assinatura')
    for a in st['assinaturas']:
        near(a.get('economia_ano'), round(12 * a['valor'] - (a.get('preco_anual') or 0), 2), f"{a['descricao']}: economia = 12 mensalidades − o anual")
    is_equal(sorted(d['economia_ano'] for d in st['dicas']), sorted(a.get('economia_ano') for a in st['assinaturas']), 'cada dica com a economia da assinatura')
    is_equal(tips['anual:r:r-musica']['preco_anual'], 239.0, 'Spotify: o anual da página (R$ 239)')
    is_equal((tips['anual:r:r-musica']['estimado'], tips['anual:r:r-nabu']['estimado']), (False, True), 'em dólar (Home Assistant Cloud) é estimado; em reais, não')
    pg.wait_for_timeout(7000)  # front faz polling
    pg.screenshot(path=f'{SP}/shots/e1-inicio.png', full_page=True)
    # mudar Home Assistant Cloud para anual
    nabu=tips['anual:r:r-nabu']
    pg.click(f'[data-a="dica-anual"][data-v="{nabu["id"]}"]'); pg.wait_for_timeout(500)
    is_equal(pg.inner_text('.dialog-header h2'), 'Home Assistant Cloud no plano anual', 'janela de mudar para anual')
    day = 9
    prim = date(today.year, today.month, day) if day > today.day else date.fromisoformat(month(1) + f'-{day:02d}')
    is_equal(pg.input_value('#da-data'), prim.isoformat(), 'a primeira cobrança anual é a próxima no dia do fixo')
    pg.fill('#da-value', ''); pg.type('#da-value', '35500'); pg.wait_for_timeout(200)
    echo = pg.inner_text('#da-savings')
    real, desc, yields = values(echo)[:3]
    near(desc, round(12 * 34.9 - 355, 2), 'o desconto: 12 mensalidades − o anual digitado')
    near(real, round(desc - yields, 2), 'a economia real: desconto − o que o dinheiro renderia')
    has(echo, 'já com IR', 'diz que o rendimento é já com IR')
    pg.screenshot(path=f'{SP}/shots/e2-anual.png')
    pg.click('[data-a="da-ok"]'); pg.wait_for_timeout(1500)
    d=api('api/state')
    rs=[r for r in d['recorrencias'] if 'Home Assistant Cloud' in r['descricao']]
    is_equal([(r.get('freq'), r['valor'], r['inicio'], r.get('fim'), r['dia']) for r in rs],
          [(None, 34.9, month(-6), month(-1, prim), 9), ('anual', 355, prim.isoformat()[:7], None, 9)], 'o fixo mensal para e entra um anual')
    st=api('api/dicas')
    is_equal({a['descricao']: a['status'] for a in st['assinaturas']}, {'Spotify': 'ok', 'Home Assistant Cloud': 'ja_anual'}, 'Home Assistant Cloud fica como já anual')
    is_equal([x['id'] for x in st['dicas']], ['anual:r:r-musica'], 'sobra só a dica do Spotify')
    # dispensar spotify
    sp=[x for x in st['dicas'] if x['servico']=='spotify']
    yes(sp, 'a dica do Spotify continua')
    if sp:
        pg.click(f'[data-a="dica-fora"][data-v="{sp[0]["id"]}"]'); pg.wait_for_timeout(1200)
        is_equal(api('api/state')['ajustes'].get('dicas_fora'), ['anual:r:r-musica'], 'Agora não: a dica fica guardada como dispensada')
        is_equal(pg.locator('[data-a="dica-anual"]').count(), 0, 'no Início, sem dicas de plano anual')
    pg.screenshot(path=f'{SP}/shots/e3-inicio-depois.png', full_page=True)
    # Mais
    go_to_more(pg, 'invest', waits=800)
    el=pg.locator('#dicas'); el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
    has(el.inner_text(), 'Mostrar dispensadas (1)', 'Mais › Índices e oportunidades: mostrar a dispensada')
    has(el.inner_text(), 'Última verificação: hoje às', 'Mais › Índices e oportunidades: a data da última verificação')
    photo(pg, el, f'{SP}/shots/e4-mais-dicas.png')
    go_to_more(pg, 'caixa', waits=800)  # As Dicas em Índices e oportunidades, os Fixos no Caixa
    has(pg.inner_text('#fixos-ano'), f'Todo ano, 9 de {MONTHS[prim.month - 1]}', 'Fixos: o Home Assistant Cloud anual')
    photo(pg, '#fixos-ano', f'{SP}/shots/e5-fixos.png')
    # form com Todo ano
    pg.click('#nav [data-v="caixa"]'); pg.wait_for_timeout(400)
    pg.click('#nav [data-a="novo"]'); pg.wait_for_timeout(400)
    pg.type('#lf-value', '150000'); pg.fill('#lf-desc', 'IPVA')
    pg.click('[data-a="lf-set"][data-k="repete"][data-v="anual"]'); pg.wait_for_timeout(300)
    pg.locator('.dialog-body').evaluate('e => e.scrollTop = e.scrollHeight'); pg.wait_for_timeout(200)
    pg.screenshot(path=f'{SP}/shots/e6-form-anual.png')
    pg.click('[data-a="lf-salvar"]:not([data-mais])'); pg.wait_for_timeout(1200)
    d=api('api/state')
    is_equal([(r.get('freq'), r['inicio'], r['dia'], r['valor']) for r in d['recorrencias'] if r['descricao']=='IPVA'], [('anual', month(), today.day, 1500)], 'IPVA fixo todo ano, a partir de hoje')
    # fluxo
    pg.click('[data-a="cx-modo"][data-v="fluxo"]'); pg.wait_for_timeout(500)
    pg.click('#filters-fluxo'); pg.wait_for_timeout(200)  # No celular, o Filtros começa fechado
    pg.click('[data-a="cx-periodo"][data-v="futuro"]'); pg.wait_for_timeout(500)
    is_equal((pg.inner_text('.chips.c4 .chip.on'), pg.locator('#ch-flow .pt-net').count()), ('Próximo ano', 12), 'Fluxo: 12 meses à frente')
    pg.screenshot(path=f'{SP}/shots/e7-fluxo-futuro.png', full_page=True)
    print('ERROS', errors); b.close()
