"""O Claude e o Gemini pelo CorrerIA nas caixas das IAs (Mais › Configurações › Integrações › IA). Com o share/correria/central.json do CorrerIA
(inventado: as chaves ficam lá, aqui nada), ligar «Usar com o CorrerIA» põe os dois nas caixas de conversar e de fotos (não na de pesquisar);
escolhido o Claude, o cartão diz; o arquivo some (a chave saiu de lá) e o Verificar de novo diz que ele não está mais disponível, com a caixa só
com o nome dele: nunca outra no lugar. No celular (390 px), o nome cabe na caixa fechada (o «(não encontrada)» do fim cortava); o porquê fica no
alto do cartão. Com o CorrerIA que pesquisa (gerar.pesquisar no central.json), os dois também na caixa de pesquisar; escolhido o Gemini nela e o
CorrerIA de volta ao antigo, o Verificar de novo diz que ele saiu e a caixa fica com ele, só o nome."""
import sys, os, json, urllib.request
from playwright.sync_api import sync_playwright
from _checks import is_equal, yes, go_to_more, photo
SP = sys.argv[1]; errors = []
B = 'http://localhost:8099/'
FILE_PATH = os.path.join(SP, 'run-central_e2e', 'share', 'correria', 'central.json')  # ao lado de share/gerencia (o tests/e2e/run.sh)
def get(p): return json.loads(urllib.request.urlopen(B + p).read())
os.makedirs(os.path.dirname(FILE_PATH), exist_ok=True)
def central(**generate):  # Com pesquisar=True, o CorrerIA que pesquisa na internet
    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump({'versao': 1, 'url': 'http://127.0.0.1:9', 'ip_url': 'http://127.0.0.1:9', 'gerar': {'rota': '/api/central/gerar', **generate},
                   'ia': [{'id': 'correria.claude', 'nome': 'Claude (pelo CorrerIA)', 'modelo': 'modelo-claude'},
                          {'id': 'correria.gemini', 'nome': 'Gemini (pelo CorrerIA)', 'modelo': 'modelo-gemini'}]}, f)
central()
options = lambda pg, sel: pg.locator(f'{sel} option').all_inner_texts()
status = lambda pg: ' '.join(pg.locator('#ia .status').inner_text().split())
# o texto escolhido e o espaço dele na caixa fechada (sem o recuo e a seta), em px
FITS = """(s) => { const c = getComputedStyle(s), g = document.createElement('canvas').getContext('2d');
  g.font = `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}`;
  const w = t => Math.ceil(g.measureText(t).width), o = s.options[s.selectedIndex].textContent.trim();
  return { texto: o, largura: w(o), antes: w(o + ' (não encontrada)'), livre: Math.floor(s.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight)) }; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 412, 'height': 900})
    pg.set_default_timeout(8000)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.goto(B); pg.wait_for_timeout(800)
    go_to_more(pg, 'config', 'integracoes', 1500)
    is_equal(options(pg, '#ai-incoming'), ['Padrão do Home Assistant', 'IA simulada (teste)'], 'sem o CorrerIA ligado: só as do Home Assistant')
    pg.click('#correria [data-a="ajuste"][data-k="correria"]'); pg.wait_for_timeout(1500)
    is_equal(get('api/state')['ajustes'].get('correria'), True, 'Usar com o CorrerIA ligado')
    is_equal(options(pg, '#ai-incoming'), ['Padrão do Home Assistant', 'IA simulada (teste)', 'Claude (pelo CorrerIA)', 'Gemini (pelo CorrerIA)'], 'conversar: o Claude e o Gemini do CorrerIA, pelo nome')
    is_equal(options(pg, '#ai-photos'), ['Igual à de conversar', 'IA simulada (teste)', 'Claude (pelo CorrerIA)', 'Gemini (pelo CorrerIA)'], 'ler fotos e PDFs: também')
    is_equal(options(pg, '#ai-research'), ['Igual à de conversar', 'IA simulada (teste)'], 'pesquisar na internet: não (o CorrerIA antigo não busca na web)')
    pg.select_option('#ai-incoming', 'correria.claude'); pg.wait_for_timeout(1500)
    is_equal(get('api/state')['ajustes'].get('ia_entidade'), 'correria.claude', 'a escolhida fica salva')
    is_equal(status(pg), 'Pronta. Usando Claude (pelo CorrerIA).', 'o cartão diz qual')
    el = pg.locator('#ia'); el.scroll_into_view_if_needed(); photo(pg, el, f'{SP}/shots/central-escolhido.png')
    os.remove(FILE_PATH)  # a chave saiu do CorrerIA
    pg.click('#ia [data-a="ia-verificar"]'); pg.wait_for_timeout(1500)
    is_equal(status(pg), 'O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.', 'o cartão diz que saiu')
    is_equal(options(pg, '#ai-incoming'), ['Padrão do Home Assistant', 'IA simulada (teste)', 'Claude pelo CorrerIA'], 'a caixa fica com ela, só o nome')
    is_equal(pg.eval_on_selector('#ai-incoming', 'e => e.value'), 'correria.claude', 'nunca outra no lugar')
    st = get('api/ia/status')
    is_equal((st['pronta'], st['selecionada']), (False, 'correria.claude'), 'o servidor também: sem IA até escolher outra')
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_timeout(400)
    fits = pg.locator('#ai-incoming').evaluate(FITS)
    print('390 px:', fits)
    yes(fits['largura'] <= fits['livre'], '390 px: o nome da que saiu cabe na caixa fechada', fits)
    el.scroll_into_view_if_needed(); photo(pg, el, f'{SP}/shots/central-saiu.png')
    yes(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'nada passa da largura')
    # O CorrerIA que pesquisa: os dois também na caixa de pesquisar
    central(pesquisar=True)
    pg.select_option('#ai-incoming', ''); pg.wait_for_timeout(1500)
    pg.click('#ia [data-a="ia-verificar"]'); pg.wait_for_timeout(1500)
    is_equal(options(pg, '#ai-research'), ['Igual à de conversar', 'IA simulada (teste)', 'Claude (pelo CorrerIA)', 'Gemini (pelo CorrerIA)'], '1.173.0: pesquisar na internet: também, com o mesmo nome')
    is_equal(' '.join(pg.locator('#ia .note-text').first.inner_text().split()), 'Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.', 'a nota de baixo')
    pg.select_option('#ai-research', 'correria.gemini'); pg.wait_for_timeout(1500)
    is_equal(get('api/state')['ajustes'].get('ia_pesquisa'), 'correria.gemini', 'a de pesquisar fica salva')
    is_equal(get('api/ia/status')['pronta'], True, 'pronta com o Gemini para pesquisar')
    central()  # o CorrerIA voltou a ser o antigo
    pg.click('#ia [data-a="ia-verificar"]'); pg.wait_for_timeout(1500)
    is_equal(status(pg), 'O Gemini pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.', 'o cartão diz que a de pesquisar saiu')
    is_equal(options(pg, '#ai-research'), ['Igual à de conversar', 'IA simulada (teste)', 'Gemini pelo CorrerIA'], 'a caixa fica com ela, só o nome')
    is_equal(pg.eval_on_selector('#ai-research', 'e => e.value'), 'correria.gemini', 'nunca outra no lugar')
    is_equal(' '.join(pg.locator('#ia .note-text').first.inner_text().split()), 'Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.', 'a nota de antes')
    el.scroll_into_view_if_needed(); photo(pg, el, f'{SP}/shots/central-pesquisar-saiu.png')
    print('ERROS', errors); b.close()
