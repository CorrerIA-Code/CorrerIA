"""Base dos testes da tela (tests/test_screen*.py): o app.js de verdade num Chromium, sem servidor.

A página abre com window.GERENCIA_DEMO = true (a "prévia": os dados ficam na memória, em apiDemo) e
window.GERENCIA_TESTE = true, que entrega qualquer função ou variável de dentro do app.js pelo nome:
T.totalsList(...), T.S (o estado da tela), T.api, T.TOP_SHEET (a janela de cima), T.LF (o formulário de lançamento aberto)...

O relógio fica parado em 02/11/2026 10:00 (segunda-feira), no fuso de São Paulo, e a tela tem 390 px (celular).
Precisa do playwright (pip install playwright; playwright install chromium); sem ele, os testes são pulados.

Dados sempre inventados (Ana, Beto, Banco Azul...): nunca nomes, bancos ou valores reais de ninguém.
"""
import json
import os
import re
import unittest
from pathlib import Path
from datetime import date

from tests.base import ROOT, INDICES, start_playwright

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

TODAY = date(2026, 11, 2)
INDEX = "file://" + os.path.join(ROOT, "app", "www", "index.html")


# As funções do app devolvem marcação do Lit; o teste, que as chama pelo nome (T.entryRow(...)), a recebe em texto, como a página a mostra, também dentro
# do que um aviso devolve ({ n, html }). As build* (as janelas) ficam como são, porque o teste as entrega ao app (T.openSheet(T.buildAI)).
AS_TEXT = """(() => {
  const app = window.GERENCIA_TESTE, isMarkup = x => !!x && (x._$litType$ != null || x._$litDirective$ != null || (Array.isArray(x) && x.some(isMarkup)));
  const markupText = x => { const box = document.createElement('div'); app.draw(x, box);
    for (const e of box.querySelectorAll('option, input')) { if (e.selected) e.setAttribute('selected', ''); if (e.checked) e.setAttribute('checked', ''); }
    return box.innerHTML.replace(/<!--[^>]*-->/g, '').replaceAll('&nbsp;', '\\u00a0').replace(/ (disabled|hidden|selected|checked|open|readonly)=""/g, ' $1'); };
  const isPlain = x => !!x && typeof x === 'object' && Object.getPrototypeOf(x) === Object.prototype;
  const asText = x => isMarkup(x) ? markupText(x) : Array.isArray(x) && x.some(y => isPlain(y) && Object.values(y).some(isMarkup)) ? x.map(asText)
    : isPlain(x) && Object.values(x).some(isMarkup) ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, asText(v)])) : x;
  const wrapped = new WeakMap();
  const wrap = f => { if (!wrapped.has(f)) wrapped.set(f, new Proxy(f, { apply: (_, self, args) => asText(Reflect.apply(f, self, args)) })); return wrapped.get(f); };
  window.__T = new Proxy(app, { get: (_, k) => { const v = app[k]; return typeof v === 'function' && !/^(draw$|build)/.test(String(k)) ? wrap(v) : v; } });
  window.__asText = asText;
})()"""


def _serve_www():
    """A mesma pasta www por http, num servidor local numa porta livre (só para a medida da tela)."""
    import functools
    import http.server
    import threading

    class Silenced(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silenced, directory=os.path.join(ROOT, "app", "www")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}/index.html"


if os.environ.get("COBERTURA_TELA"):
    # a medida da tela (tools/screen_coverage.py, pelo tests/screen_coverage.py) só conta os scripts que vêm por http:
    # com ela ligada, a página abre pelo servidor local; sem ela, direto do arquivo, como sempre
    INDEX = _serve_www()


def base(**more):
    """Dados mínimos (como o servidor guarda), com os índices de exemplo."""
    d = {"indices": dict(INDICES), "ajustes": {"corrigir": True}, "bancos": [], "investimentos": [], "lancamentos": [], "recorrencias": []}
    d.update(more)
    return d


BANKS = [
    {"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": [
        {"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 5, "vencimento": 12},
        {"id": "k-beto", "pessoa": "Beto", "cartao": True, "fechamento": 25, "vencimento": 5}]},
    {"id": "b-verde", "nome": "Banco Verde", "cor": "#4CD3A5", "contas": [{"id": "k-verde", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10}]},
]


# A régua, os vãos e a largura da skill padroes-tela (medidas.md), para os testes de tela: REGUA % (novo, referência) devolve [] quando o elemento
# novo tem as medidas da referência do mesmo papel; VAOS % (cartão, título, conteúdo) devolve {titulo, cima, baixo}; LARGURA, com a janela em 390 e
# 320 px, {passa: False, fora: [], cortados: []}
RULER = """((novo, ref) => {
  const acha = (s, r = document) => { const e = r.querySelector(s); if (e) return e;
    for (const h of r.querySelectorAll('*')) if (h.shadowRoot) { const x = acha(s, h.shadowRoot); if (x) return x; }
    return null; };
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'flex-direction'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); const i = e.querySelector('svg');
    o.icone = i ? Math.round(i.getBoundingClientRect().width) : 0; return o; };
  const a = acha(novo), b = acha(ref);
  if (!a || !b) return ['não achei ' + (a ? ref : novo)];
  const A = med(a), B = med(b);
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
})(%r, %r)"""
GAPS = """((cartao, titulo, conteudo) => {
  const acha = (s, r = document) => { const e = r.querySelector(s); if (e) return e;
    for (const h of r.querySelectorAll('*')) if (h.shadowRoot) { const x = acha(s, h.shadowRoot); if (x) return x; }
    return null; };
  const c = acha(cartao), R = c.getBoundingClientRect(), vis = (e) => e.getClientRects().length > 0;
  const folhas = [...c.querySelectorAll('*')].filter(e => vis(e) && getComputedStyle(e).visibility !== 'hidden'
    && (e.matches('button, input, select, textarea, svg, img') || ![...e.children].some(vis)));
  const topo = Math.min(...folhas.map(e => e.getBoundingClientRect().top));
  const fim = Math.max(...folhas.map(e => e.getBoundingClientRect().bottom));
  const t = titulo && acha(titulo, c), k = conteudo && acha(conteudo, c);
  return { titulo: t && k ? Math.round(k.getBoundingClientRect().top - t.getBoundingClientRect().bottom) : null,
    cima: Math.round(topo - R.top), baixo: Math.round(R.bottom - fim) };
})(%r, %r, %r)"""
WIDTH = """(() => {
  const W = document.documentElement.clientWidth, fora = [], cortados = [];
  const rola = (e) => { for (let p = e.parentElement; p; p = p.parentElement || p.getRootNode().host)
    if (/(auto|scroll|hidden)/.test(getComputedStyle(p).overflowX)) return true; return false; };
  const anda = (r) => { for (const e of r.querySelectorAll('*')) {
    if (e.shadowRoot) anda(e.shadowRoot);
    if (!e.getClientRects().length) continue;
    if (e.getBoundingClientRect().right > W + 1 && !rola(e)) fora.push(e.className || e.tagName);
    if (e.matches('button, .btn') && e.scrollWidth > e.clientWidth + 1) cortados.push(e.textContent.trim().slice(0, 30)); } };
  anda(document);
  return { passa: document.documentElement.scrollWidth > W, fora: fora.slice(0, 10), cortados };
})()"""

# Na tela, o espaço do «R$ 5», o de «50 mil», o de antes do « ·» e o de «parcela 8/10» não quebram a linha (são o \xa0). Para o teste ler como a
# pessoa lê, js, texto, textos, tela, sheet_text e aviso o devolvem como o espaço comum; os outros \xa0 e o dados ficam crus (o que é guardado não
# pode ter esse espaço).
_NBSP = re.compile(r"(?<=\$)\xa0|\xa0(?=·)|(?<=parcela)\xa0|(?<=vence)\xa0|(?<=dia)\xa0|(?<=\d)\xa0(?=(?:compras?|estornos?|mil|mi|bi)\b)")


def spaces(x):
    """O espaço que não quebra dos valores e do « ·» como o espaço comum (em textos, listas e objetos)."""
    if isinstance(x, str):
        return _NBSP.sub(" ", x)
    if isinstance(x, list):
        return [spaces(i) for i in x]
    if isinstance(x, dict):
        return {k: spaces(v) for k, v in x.items()}
    return x


_OPEN = """async (a) => {
  const T = window.GERENCIA_TESTE;
  T.closeSheet(true);
  if (T.CAM) T.closeCamera(true);
  // o que um teste deixou agendado (as dicas 1,2 s depois de salvar, as conferências) redesenhava a tela no meio do próximo
  for (const t of [T.tipsSchedule, T.tipsTimer, T.oportTimer, T.promosTimer, T.S.emailsTimer, T.enT]) clearTimeout(t);
  for (const p of [T.tipsRequest, T.oportRequest, T.promosRequest, T.S.emailsPedido, T.enRequest]) { try { await p; } catch (e) { /* ok */ } }  // e o que já estava a caminho
  try { for (const k of ['tema', 'agrupar', 'agrupar-fechado', 'cx-grupos', 'inv-grupos']) localStorage.removeItem('gerencia.' + k); } catch (e) { /* o que é de cada aparelho (o tema, o Agrupar por): um teste não passa o seu para o próximo */ }
  // 1.192.0: no celular, o Filtros e o Agrupar por começam fechados na primeira vez; nos testes, o aparelho é de quem já abriu os dois
  // (a primeira vez é do test_screen_colors_and_layout)
  try { for (const k of ['agrupar-fechado', 'filtros-fechado']) localStorage.setItem('gerencia.' + k, JSON.stringify(Object.fromEntries(['relatorio', 'relob', 'relgr', 'invest', 'caixa', 'fluxo', 'graficos', 'categorias'].map(x => [x, false])))); } catch (e) { /* ok */ }
  T.MISSING.clear(); T.NO_NETWORK.fazer.clear();  // 1.192.0: o que não chegou num teste não fica no próximo
  if (T.CH_KEEP) Object.assign(T.CH_KEEP, { texto: '', anexos: [], fonte: '', erro: '', enviando: null });
  T.S.usoAberto = false;  // 1.171.0: os Últimos pedidos abertos num teste não abrem no próximo
  let rev = 0;
  try { await T.api.save({ rev: -1 }); } catch (e) { rev = e.d.rev; }
  const d = a.d;
  // 1.176.0: as oportunidades também (as de um teste apareciam no próximo)
  // 1.188.0: as horas também (as do teste do horário apareciam no próximo)
  let r = await T.api.save(Object.assign({ bancos: [], investimentos: [], lancamentos: [], horas: [], recorrencias: [], beneficios: [], metas: [], ajustes: {}, exemplo: false,
    categorias: T.clone(T.DEFAULT_CATEGORIES) }, d, { rev, substituir_historico: true, historico: d.historico || [] }));
  if (d.indices) r = await T.api.indices({ cdi: d.indices.cdi, selic: d.indices.selic, ipca: d.indices.ipca, tr: d.indices.tr });
  const u0 = JSON.parse(window.__UI0);
  for (const k of Object.keys(T.S.ui)) if (!(k in u0)) delete T.S.ui[k]; // o que um teste deixou (ex.: descAberto) não passa para o próximo
  Object.assign(T.S.ui, u0, a.ui || {});
  Object.assign(T.S, { lsel: null, oculto: false, bens: a.bens === undefined ? null : a.bens, promos: a.promos === undefined ? null : a.promos, dicas: null, ia: null, uso: null, backups: null, senhas: undefined, senhasPedido: null, oport: undefined, novidades: null, novAntes: false });
  T.OP_ALL = false;
  T.api._passwords = [];  // as senhas dos PDFs da prévia (na memória)
  T.S.d = T.normalize(r);
  const t = document.getElementById('toast'); if (t) { t.classList.remove('on'); t.textContent = ''; }
  // o histórico começa sem janelas nem telas de Mais; uma tela de Mais aberta aqui ganha a entrada dela (o Voltar volta ao menu)
  try { history.replaceState(null, ''); } catch (e) { /* ok */ }
  T.SCREEN_VIEW = ''; T.SCREEN_OF = null;
  T.render();
  return true;
}"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class Screen(unittest.TestCase):
    WIDTH, HEIGHT = 390, 844

    @classmethod
    def setUpClass(cls):
        cls.pw = start_playwright()
        cls.b = cls.pw.chromium.launch()
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": cls.WIDTH, "height": cls.HEIGHT})
        cls.ctx.set_default_timeout(8000)  # um clique ou uma leitura que não acha o que procura desiste em 8 s, não nos 30 s do Playwright
        cls.pg = cls.ctx.new_page()
        cls.errors = []
        cls.pg.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00")
        cls.pg.add_init_script("window.GERENCIA_DEMO = true; window.GERENCIA_TESTE = true;")
        cls.pg.goto(INDEX)
        cls.pg.wait_for_function("window.GERENCIA_TESTE && window.GERENCIA_TESTE.S && window.GERENCIA_TESTE.S.d")
        cls.pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")

    @classmethod
    def tearDownClass(cls):
        cls.b.close()
        cls.pw.stop()

    def tearDown(self):
        errors, self.errors[:] = list(self.errors), []
        self.assertEqual(errors, [], "nenhum erro na página")

    # ---- funções do app
    def js(self, expr, arg=None):
        """Roda uma expressão com T (as funções do app) e a (o argumento); devolve o resultado (espera Promises)."""
        return spaces(self._raw(expr, arg))

    def _raw(self, expr, arg=None):
        return self.pg.evaluate(f"async (a) => {{ if (!window.__T) {{ {AS_TEXT}; }} const T = window.__T; return ({expr}); }}", arg)

    def use(self, d):
        """Só troca os dados (para testar cálculos; não salva nem redesenha)."""
        self.js("(T.S.d = T.normalize(a), T.S.bens = null, T.S.oculto = false, true)", d)

    # ---- a tela
    def open_(self, d=None, ui=None, assets=None, promos=None):
        """Abre o app com estes dados (gravados na prévia, como se viessem do servidor), na tela Início, sem janelas.
        promos: o que /api/promocoes devolve (sem ele, nenhuma promoção de assinatura)."""
        self.pg.evaluate(_OPEN, {"d": d if d is not None else base(), "ui": ui or {}, "bens": assets, "promos": promos})
        self.wait()

    def wait(self):
        """Espera o que foi salvo voltar e a tela se redesenhar."""
        self.pg.evaluate("() => window.GERENCIA_TESTE.queue")
        self.pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

    def go_to(self, tab):
        """Vai para uma aba: inicio, caixa, investimentos ou mais (o menu)."""
        self.pg.click(f'#nav [data-a="tab"][data-v="{tab}"]')
        self.wait()

    def go_to_more(self, screen, tab=None):
        """Pelo menu de Mais, abre uma tela (bancos, caixa, invest ou config) e, em Configurações, uma aba
        (integracoes, dados, aparencia ou opcoes), como a pessoa faz."""
        self.go_to("mais")
        self.pg.click(f'#app .menu-row[data-v="{screen}"]')
        self.wait()
        if tab:
            self.pg.click(f'#app .more-tab-row [data-a="mais-aba"][data-v="{tab}"]')
            self.wait()

    def click(self, sel, n=0):
        self.pg.locator(sel).nth(n).click()
        self.wait()

    def open_discounts(self):
        """Abre o Descontos na fonte do recebimento (um campo que fecha pelo título; vazio, começa fechado; Só na categoria Salário, que este passo
        escolhe quando o campo ainda não está lá)."""
        if not self.account('#sheets .desc-sec'):
            self.click('#sheets [data-a="lf-set"][data-k="categoria"][data-v="c-salario"]')
        if self.account('#sheets .desc-sec.shut'):
            self.click('#sheets .desc-sec.shut > .lbl')

    def type_in(self, sel, text):
        """Clica no campo, apaga e digita (nos campos de dinheiro, os números entram como centavos: 5990 = 59,90)."""
        el = self.pg.locator(sel).first
        el.click()
        el.press("Control+a")
        el.press("Backspace")
        if text:
            self.pg.keyboard.type(str(text))
        self.wait()

    def fill_in(self, sel, text):
        if self.pg.locator(sel).first.evaluate("e => e.hasAttribute('data-dcv')"):
            self.choose_date(sel, text)
            return
        self.pg.fill(sel, str(text))
        self.pg.locator(sel).first.dispatch_event("input")
        self.wait()

    def choose_date(self, sel, iso):
        """Uma data no campo de data (os atalhos e o Outra data): pela escolha do campo, como um toque num dia do mês
        (os testes das datas, em test_screen_dates.py, tocam nos botões de verdade)."""
        self.pg.locator(sel).first.evaluate("(e, v) => window.GERENCIA_TESTE.dcChoose(e.id, v)", str(iso))
        self.wait()

    def text(self, sel):
        loc = self.pg.locator(sel)
        return spaces(loc.first.inner_text()) if loc.count() else None

    def markup_of(self, sel):
        """O que há dentro do primeiro que casa, em HTML, sem os comentários que o Lit deixa."""
        return re.sub(r"<!--.*?-->", "", self.pg.locator(sel).first.inner_html(), flags=re.S)

    def texts(self, sel):
        return spaces(self.pg.locator(sel).all_inner_texts())

    def account(self, sel):
        return self.pg.locator(sel).count()

    def screen(self):
        """O texto da tela principal (sem as janelas)."""
        return spaces(self.pg.inner_text("#app"))

    def sheet(self):
        """Título da janela de cima, ou None (sem janela aberta, mesmo que a animação de fechar ainda esteja na tela)."""
        return self.js("T.TOP_SHEET ? document.querySelector('#sheets .dialog-header h2').innerText : null")

    def sheet_text(self):
        """O texto da janela de cima ('' sem janela)."""
        return self.js("T.TOP_SHEET ? document.querySelector('#sheets .page-sheet').innerText : ''")

    def levels_list(self):
        """Quantas janelas abertas (a de cima e as de baixo dela)."""
        return self.js("T.TOP_SHEET ? T.STACK.length + 1 : 0")

    def go_back(self):
        """O Voltar do celular."""
        self.pg.go_back()
        self.pg.wait_for_timeout(50)
        self.wait()

    def data(self):
        """Os dados como estão salvos agora (cópia, com cada texto como foi guardado)."""
        return self._raw("JSON.parse(JSON.stringify(T.S.d))")

    def notice(self):
        """O aviso que está na tela (embaixo, some sozinho), ou None."""
        return self.js("(e => e && e.classList.contains('on') ? (e.querySelector('.toast-t') || e).textContent : null)(document.getElementById('toast'))")


def dump(x):  # para depurar um teste: print(dump(self.dados))
    return json.dumps(x, ensure_ascii=False, indent=1)
