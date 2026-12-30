"""A cor e o layout da família. As 12 cores com a cor cheia nos fundos e a da letra nos textos; o contraste das etiquetas; no celular, o Filtros e o
Agrupar por fechados na primeira vez; a seta para baixo do Procurar; a marca redonda e a barra do Selecionar; o respiro dos cartões; os 18 px
entre eles; nada menor que 12 px; e as abas das Configurações inteiras no celular.

Dados inventados (Ana, Beto, Banco Azul...); 02/11/2026."""
import unittest
from pathlib import Path

from tests.screen_base import Screen, base, BANKS, sync_playwright
from services import calc  # noqa: E402  (a pasta do app entra no caminho pelo tests.base)

CDB = {"id": "i-cdb", "nome": "CDB Azul 2028", "tipo": "cdb", "banco": "b-azul", "valor": 10000, "indexador": "cdi_pct", "taxa": 110, "liquidez": "vencimento",
       "vencimento": "2028-03-15", "data_valor": "2026-11-01", "titular": "meu"}
TES = {"id": "i-tes", "nome": "Tesouro Selic", "tipo": "tesouro", "banco": "b-verde", "valor": 2000, "indexador": "selic_mais", "taxa": 0, "liquidez": "diaria",
       "data_valor": "2026-11-01", "titular": "meu"}
BOX = {"id": "i-cx", "nome": "Caixinha da Carla", "tipo": "caixinha", "banco": "b-azul", "valor": 800, "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria",
      "data_valor": "2026-11-01", "titular": "terceiros", "terceiro": "Carla"}
ENTRY_DATA = [dict(id="l-merc", tipo="despesa", descricao="Mercado do bairro", valor=80, data="2026-11-01", pago=True, conta="k-verde", categoria="c-mercado"),
        dict(id="l-net", tipo="despesa", descricao="Internet", valor=100, data="2026-11-20", pago=False, conta="k-verde", categoria="c-contas"),
        dict(id="l-gas", tipo="despesa", descricao="Gás", valor=90, data="2026-10-30", pago=False, conta="k-verde", categoria="c-contas"),
        dict(id="l-tenis", tipo="despesa", descricao="Tênis", valor=300, data="2026-11-01", pago=False, conta="k-ana", cartao=True, categoria="c-roupas"),
        dict(id="l-free", tipo="receita", descricao="Freela", valor=700, data="2026-11-03", pago=False, conta="k-verde", categoria="c-salario"),
        dict(id="l-ap", tipo="aporte", descricao="Aporte no CDB Azul", valor=200, data="2026-11-01", pago=True, conta="k-ana", investimento="i-cdb")]
RECURRINGS = [dict(id="r-sal", tipo="receita", descricao="Salário", valor=5000, dia=5, inicio="2026-01", conta="k-verde", categoria="c-salario"),
         dict(id="r-luz", tipo="despesa", descricao="Luz", valor=150, dia=10, inicio="2026-01", conta="k-verde", categoria="c-contas")]
ASSETS = {"ok": True, "hoje": 34728, "registrado": 40000, "perde_ano": 4330, "n": 34, "versao": "1.17.0",
        "categorias": [{"id": "moveis", "nome": "Móveis", "taxa": 10, "hoje": 34728, "registrado": 40000, "n": 34}], "comodos": []}

# o contraste do texto de cada elemento à vista (o fundo é a soma dos que ele tem por baixo; em cima de um degradê, fica de fora):
# os que ficam abaixo de 4,5 (3 na letra grande), menos os botões desligados
CONTRAST = """(sel) => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', { willReadFrequently: true });
  const cor = (s) => { let m = /^rgba?\\(([\\d.]+),\\s*([\\d.]+),\\s*([\\d.]+)(?:,\\s*([\\d.]+))?\\)$/.exec(s); if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
    m = /^color\\(srgb ([\\d.e-]+) ([\\d.e-]+) ([\\d.e-]+)(?: \\/ ([\\d.e-]+))?\\)$/.exec(s); if (m) return [m[1] * 255, m[2] * 255, m[3] * 255, m[4] === undefined ? 1 : +m[4]];
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = s; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const sobre = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = (c) => { const f = (x) => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const razao = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const sai = [];
  for (const e of document.querySelectorAll(sel)) {
    if (!e.getClientRects().length || e.closest('[disabled], [aria-disabled=true]')) continue;
    const t = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim(); if (!t || parseFloat(getComputedStyle(e).fontSize) < 1) continue;  // o ponto do painel é um desenho
    const pilha = []; let img = false, op = 1;
    for (let p = e; p; p = p.parentElement) { const c = getComputedStyle(p); op *= Number(c.opacity); if (c.backgroundImage !== 'none') { img = true; break; } const b = cor(c.backgroundColor); if (b[3] > 0) pilha.push(b); if (b[3] >= .999) break; }
    if (img || op < .95) continue;
    let f = [255, 255, 255, 1]; while (pilha.length) f = sobre(pilha.pop(), f);
    const c = getComputedStyle(e), px = parseFloat(c.fontSize), grande = px >= 24 || (px >= 18.66 && Number(c.fontWeight) >= 700), z = razao(sobre(cor(c.color), f), f);
    if (z < (grande ? 3 : 4.5)) sai.push([t.slice(0, 40), Math.round(z * 100) / 100, e.className]); }
  return sai; }"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class _Screens(Screen):
    def width(self, w, h=900):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))

    def theme_name(self, which):
        self.js("(localStorage.setItem('gerencia.tema', JSON.stringify(a)), T.applyTheme(), true)", which)
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.tema'), T.applyTheme(), true)"))

    def at(self, **ui):
        """Vai direto para uma tela (no computador, a barra de baixo não aparece)."""
        self.js("(Object.assign(T.S.ui, a), T.render(), true)", ui)
        self.wait()

    def home(self, **more):
        d = dict(bancos=BANKS, investimentos=[CDB, TES, BOX], lancamentos=ENTRY_DATA, recorrencias=RECURRINGS)
        d.update(more)
        return base(**d)

    def speakers(self, sel):
        """{left, top, right, bottom, width, height} de cada um à vista."""
        return self.js("[...document.querySelectorAll(a)].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); "
                       "return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height }; })", sel)


class TestAppColor(_Screens):
    """A cor cheia nos fundos e a da letra nos textos e nos ícones, como nos outros apps (antes, a letra era uma conta que dava um
    tom acinzentado no tema claro)."""
    SCREEN_LIST = (dict(tab="inicio"), dict(tab="caixa"), dict(tab="investimentos"), dict(tab="mais", maisTela="config", maisAba="aparencia"))

    def test_as_12_cores_no_claro_e_no_escuro(self):
        self.open_(self.home())
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for name, full_screen, letter in calc.APP_COLORS:
                self.js("(Object.assign(T.S.d.ajustes, { cor: a, cor_dia: false }), T.applyTheme(), true)", full_screen)
                for ui in self.SCREEN_LIST:
                    with self.subTest(tema=theme_name, cor=name, tela=ui.get("maisAba") or ui["tab"]):
                        self.at(maisTela="", **ui) if "maisTela" not in ui else self.at(**ui)
                        self.assertEqual(self.pg.evaluate(CONTRAST, "#app *, #nav *"), [], "todo texto dá para ler")
                        self.assertEqual(self.js("['--accent', '--accent-text'].map(v => { const e = document.createElement('i'); e.style.color = `var(${v})`; document.body.append(e); "
                                                 "const c = getComputedStyle(e).color; e.remove(); return '#' + c.match(/\\d+/g).slice(0, 3).map(x => (+x).toString(16).padStart(2, '0')).join('').toUpperCase(); })"),
                                         [full_screen, letter if theme_name == "claro" else "#FF7268" if name == "Vermelho" else full_screen])  # A do Vermelho, mais clara

    def test_as_etiquetas_dao_para_ler(self):
        """«Para conferir», «Lançada», «Meu», «De terceiros» e os alertas, em cima do cartão."""
        self.open_(self.home())
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for name, full_screen, _ in calc.APP_COLORS:
                with self.subTest(tema=theme_name, cor=name):
                    self.js("(Object.assign(T.S.d.ajustes, { cor: a, cor_dia: false }), T.applyTheme(), true)", full_screen)
                    self.js("""(document.getElementById('app').insertAdjacentHTML('beforeend', `<div id="prova"><section class="card">${['tag rate', 'tag mine', 'tag third', 'tag warning', 'tag pending',
                        'email-st st-conferir', 'email-st st-feito', 'email-st st-senha', 'email-st', 'promo-new', 'sb-here'].map(c => `<em class="${c}">Etiqueta</em>`).join('')}</section></div>`), true)""")
                    self.assertEqual(self.pg.evaluate(CONTRAST, "#prova *"), [])
                    self.js("(document.getElementById('prova').remove(), true)")

    def test_a_bolinha_da_cor_do_app_aparece_no_escolhido(self):
        """O banco da mesma cor do app, escolhido, ficava sem a bolinha."""
        self.open_(self.home(bancos=[dict(BANKS[0], cor="#B99BFF"), BANKS[1]]))
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.js("""(document.querySelector('#sheets .chip:has(.boleto)').click(), true)""")
        self.wait()
        r = self.js("(b => [getComputedStyle(b.parentNode).backgroundColor === getComputedStyle(b).backgroundColor, getComputedStyle(b).boxShadow])(document.querySelector('#sheets .chip.on .boleto'))")
        self.assertIn(" 0px 0px 0px 2px", r[1], r)

    def test_o_icone_do_tema_escolhido_aparece(self):
        self.open_(self.home(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            with self.subTest(tema=theme_name):
                self.at()
                is_equal = self.js("(b => getComputedStyle(b.querySelector('.ic')).color === getComputedStyle(b).color)(document.querySelector('.seg.theme-list button.on'))")
                self.assertTrue(is_equal, "o ícone na cor da letra do botão marcado")
                self.assertEqual(self.pg.evaluate(CONTRAST, ".seg.theme-list button.on *"), [])

    def test_o_procurar_com_a_borda_e_50_de_altura(self):
        self.open_(self.home())
        for ui in (dict(tab="inicio"), dict(tab="caixa"), dict(tab="investimentos"), dict(tab="mais", maisTela="bancos")):
            with self.subTest(ui=ui):
                self.at(**ui)
                self.assertEqual(self.js("(e => { const c = getComputedStyle(e); return [Math.round(e.getBoundingClientRect().height), c.borderTopStyle, c.borderTopColor !== c.backgroundColor]; })"
                                         "(document.querySelector('#app .search'))"), [50, "solid", True])


class TestFirstTime(_Screens):
    """No celular, o Filtros e o Agrupar por começam fechados, com o escolhido ao lado; no computador, abertos. Depois, o que a
    pessoa deixou naquele aparelho."""

    def forget(self):
        self.js("(['agrupar-fechado', 'filtros-fechado'].forEach(k => localStorage.removeItem('gerencia.' + k)), true)")

    def blocks(self):
        return self.js("[...document.querySelectorAll('#app .grouping > .grouping-l')].filter(b => b.getClientRects().length).map(b => [b.id, b.getAttribute('aria-expanded'), (b.querySelector('.grouping-val') || {}).textContent || ''])")

    def test_no_celular_fechados_com_o_escolhido(self):
        self.open_(self.home())
        self.forget()
        self.at(tab="caixa", cxModo="lista")
        self.assertEqual(self.blocks(), [["filters-caixa", "false", "· Tudo"], ["grouping-caixa", "false", "· Data"]])
        self.assertLess(self.speakers("#app .entry")[0]["top"], self.HEIGHT, "a lista já aparece na primeira tela")
        self.at(tab="investimentos")
        self.assertEqual([b[1] for b in self.blocks() if b[0] in ("filters-invest", "grouping-invest")], ["false", "false"])
        self.assertTrue(all(b[2] for b in self.blocks() if b[1] == "false"), "o escolhido ao lado do nome")

    def test_no_computador_abertos(self):
        self.open_(self.home())
        self.width(1280)
        self.forget()
        self.at(tab="caixa", cxModo="lista")
        self.assertEqual({b[1] for b in self.blocks()}, {"true"})
        self.assertGreater(self.account('[data-a="cx-filtro"]'), 0)

    def test_vale_o_que_a_pessoa_deixou(self):
        self.open_(self.home())
        self.forget()
        self.at(tab="caixa", cxModo="lista")
        self.click("#filters-caixa")
        self.assertEqual([b[1] for b in self.blocks()], ["true", "false"], "só o que ela abriu")
        self.at(tab="investimentos")
        self.at(tab="caixa")
        self.assertEqual([b[1] for b in self.blocks()], ["true", "false"], "e continua assim ao voltar")
        self.click("#filters-caixa")
        self.width(1280)
        self.at()
        self.assertEqual([b[1] for b in self.blocks()], ["false", "true"], "fechado por ela, fica fechado no computador também")


class TestSearchArrow(_Screens):
    """A seta para baixo no Procurar vai para o primeiro resultado, em toda lista (antes, no GerencIA, não andava)."""

    def move_down(self, sel):
        self.pg.click(sel)
        self.pg.keyboard.press("ArrowDown")
        return self.js("(e => ({ classe: e.className, id: e.dataset.id || e.dataset.v || '', txt: e.innerText, campo: e.tagName === 'INPUT' }))(document.activeElement)")

    def test_caixa_e_investimentos(self):
        self.open_(self.home())
        self.at(tab="caixa", cxModo="lista")
        one = self.move_down("#cash-q")
        self.assertIn("entry", one["classe"])
        self.pg.keyboard.press("ArrowDown")
        two = self.js("document.activeElement.dataset.id || document.activeElement.dataset.v")
        self.assertNotEqual(one["id"], two, "a próxima linha")
        self.pg.keyboard.press("ArrowUp")
        self.pg.keyboard.press("ArrowUp")
        self.assertEqual(self.js("document.activeElement.id"), "cash-q", "para cima, de volta ao campo")
        self.at(tab="investimentos", sec="lista")
        self.assertIn("invest", self.move_down("#q")["classe"])

    def test_no_agora_os_achados(self):
        self.open_(self.home())
        self.at(tab="inicio", agoraBusca="mercado")
        self.assertIn("Mercado do bairro", self.move_down("#home-q")["txt"])

    def test_no_mais_o_enter_abre_a_linha_e_nao_muda_chave(self):
        self.open_(self.home())
        self.at(tab="mais", maisTela="bancos")
        self.pg.fill('#app .search-quick input', "verde")
        self.wait()
        before = self.data()
        self.assertIn("Banco Verde", self.move_down('#app .search-quick input')["txt"])
        self.pg.keyboard.press("Enter")
        self.wait()
        self.assertEqual(self.sheet(), "Editar banco")
        self.assertEqual(self.data(), before, "nada mudou nos dados")

    def test_nas_configuracoes_a_seta_nao_muda_nada(self):
        """Nas Configurações o Procurar acha cartões, não linhas: a seta não vai para uma chave, e o Enter não a muda."""
        self.open_(self.home())
        self.at(tab="mais", maisTela="config", maisAba="opcoes")
        self.pg.fill('#app .search-quick input', "saldo")
        self.wait()
        before = self.data()["ajustes"]
        self.move_down('#app .search-quick input')
        self.pg.keyboard.press("Enter")
        self.wait()
        self.assertEqual(self.data()["ajustes"], before)


class TestSelect(_Screens):
    """O Selecionar do Caixa como nos outros apps: o círculo de 26 px numa coluna só, a linha marcada de cantos redondos e a barra
    encostada na barra de baixo."""

    def start(self):
        self.open_(self.home())
        self.at(tab="caixa", cxModo="lista")
        self.click('[data-a="lsel-comecar"]')

    def test_a_marca_redonda_numa_coluna(self):
        self.start()
        self.click('.entry[data-id="l-merc"]')
        for m in self.js("[...document.querySelectorAll('.brand-logo')].map(e => { const c = getComputedStyle(e), r = e.getBoundingClientRect(); return [r.width, r.height, c.borderTopWidth, c.borderTopLeftRadius]; })"):
            self.assertEqual(m, [26, 26, "2px", "50%"])
        ini = self.js("[...document.querySelectorAll('.entry:not(.sub) .home')].map(e => Math.round(e.getBoundingClientRect().left))")
        self.assertEqual(len(set(ini)), 1, "as iniciais na mesma coluna, mesmo na linha que não se marca (o aporte, a fatura)")
        self.assertGreater(self.account(".brand-logo-slot"), 0)
        radius, background = self.js("(c => [c.borderTopLeftRadius, c.backgroundColor])(getComputedStyle(document.querySelector('.entry[data-id=\"l-merc\"]')))")
        self.assertEqual(radius, "14px", "a linha marcada de cantos redondos")
        self.assertNotIn(background, ("rgba(0, 0, 0, 0)", "transparent"), "e com o fundo da cor")

    def test_a_barra_encostada_na_de_baixo(self):
        self.start()
        self.click('.entry[data-id="l-merc"]')
        self.pg.evaluate("scrollTo(0, 0)")
        bar, nav = self.speakers(".selbar")[0], self.speakers("#nav")[0]
        self.assertAlmostEqual(bar["bottom"], nav["top"], delta=1.5)
        self.assertNotIn(self.js("getComputedStyle(document.querySelector('.selbar')).backgroundColor"), ("rgba(0, 0, 0, 0)", "transparent"), "com fundo: a lista não aparece atrás")
        self.assertEqual(self.js("(b => { const r = b.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return b.contains(e); })(document.querySelector('.selbar .btn:last-child'))"), True)

    def test_o_ir_para_o_comeco_nao_cobre_a_barra(self):
        self.start()
        self.click('.entry[data-id="l-merc"]')
        self.width(390, 420)
        self.pg.evaluate("scrollTo(0, 500)")
        self.pg.wait_for_timeout(400)
        top = self.speakers(".mwg-top")
        if not top:
            self.skipTest("a lista não rolou o bastante para o botão aparecer")
        gap = self.speakers(".selbar")[0]["top"] - top[0]["bottom"]
        self.assertTrue(-1 <= gap <= 20, f"o botão fica logo acima da barra, sem subir demais: {gap:.0f} px")


class TestBreather(_Screens):
    """O respiro do cartão igual em cima e embaixo, e 18 px de um cartão ao outro."""
    REMAINDER = """() => { const vis = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest('[hidden]'), sai = [];
      for (const c of document.querySelectorAll('#app .card')) { if (!vis(c) || c.classList.contains('folded') || c.parentElement.closest('.card')) continue;
        const some = e => !vis(e) || e.closest('details:not([open]) > :not(summary)'), fins = [...c.querySelectorAll('button, input, select, textarea, svg, img')].filter(e => !some(e)).map(e => e.getBoundingClientRect().bottom);
        const w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { if (!n.textContent.trim() || some(n.parentElement)) continue; const r = document.createRange(); r.selectNodeContents(n); fins.push(r.getBoundingClientRect().bottom); }
        if (!fins.length) continue; const s = c.getBoundingClientRect().bottom - Math.max(...fins); if (s > 40) sai.push([(c.querySelector('h2, .rot-t') || c).textContent.slice(0, 30), Math.round(s)]); }
      return sai; }"""

    def test_nada_sobra_embaixo_do_ultimo(self):
        """Antes, a margem do último elemento somava ao respiro do cartão: sobravam de 31 a 55 px embaixo."""
        self.open_(self.home())
        for ui in (dict(tab="inicio"), dict(tab="caixa", cxModo="fluxo"), dict(tab="caixa", cxModo="categorias"), dict(tab="caixa", cxModo="lista"), dict(tab="investimentos"),
                   *(dict(tab="mais", maisTela="config", maisAba=a) for a in ("integracoes", "dados", "aparencia", "opcoes")),
                   *(dict(tab="mais", maisTela=t) for t in ("bancos", "caixa", "categorias", "invest", "beneficios", "graficos", "relatorio"))):
            with self.subTest(ui=ui):
                self.at(**ui)
                self.assertEqual(self.pg.evaluate(self.REMAINDER), [])

    def test_18_px_de_um_campo_ao_outro(self):
        """Depois de um campo de escolhas eram 28 a 32 px: a margem das escolhas somava à do campo."""
        self.open_(self.home(ajustes={"ben_aviso": True}))
        BETWEEN = """() => { const vis = e => e.getClientRects().length > 0, cs = [...document.querySelectorAll('#sheets .form-field, #app .form-field')].filter(vis), sai = [];
          for (const c of cs) { const s = getComputedStyle(c), fs = [...c.children].filter(vis); if (!fs.length || c.matches('.shut')) continue;  // o que sobra dentro do campo, fora o respiro e a linha dele
            const d = Math.round(c.getBoundingClientRect().bottom - Math.max(...fs.map(e => e.getBoundingClientRect().bottom)) - parseFloat(s.paddingBottom) - parseFloat(s.borderBottomWidth)); if (d > 1) sai.push([c.innerText.split('\\n')[0], d]);
            let p = c.nextElementSibling; while (p && !vis(p)) p = p.nextElementSibling; if (p && p.matches('.form-field') && p.getBoundingClientRect().top > c.getBoundingClientRect().top + 1 && Math.round(p.getBoundingClientRect().top - c.getBoundingClientRect().bottom) > 19) sai.push([c.innerText.split('\\n')[0], 'entre']); }
          return sai; }"""
        for name, opens in (("Nova oportunidade", "T.openGoal(null)"), ("Novo benefício", "T.openBenefit(null)"), ("Novo investimento", "T.openInvestment(null)"), ("Editar banco", "T.openBank('b-azul')")):
            with self.subTest(janela=name):
                self.js(f"({opens}, true)")
                self.pg.wait_for_selector("#sheets .page-sheet .form-field")
                self.wait()
                self.assertEqual(self.pg.evaluate(BETWEEN), [])
                self.js("(T.closeSheet(true), document.getElementById('sheets').innerHTML = '', true)")
        for tab in ("integracoes", "opcoes"):
            with self.subTest(aba=tab):
                self.at(tab="mais", maisTela="config", maisAba=tab)
                self.assertEqual(self.pg.evaluate(BETWEEN), [])

    def test_18_px_entre_as_colunas_e_as_fileiras(self):
        self.open_(self.home())
        self.width(1280, 900)
        self.at(tab="inicio")
        scoreboard, summary = self.speakers(".home-g > .scoreboard")[0], self.speakers(".home-side > .card")[0]
        self.assertAlmostEqual(summary["left"] - scoreboard["right"], 18, delta=1)
        self.assertAlmostEqual(scoreboard["height"], summary["height"], delta=1.5, msg="o painel do Patrimônio com a altura do Resumo")
        self.assertAlmostEqual(scoreboard["width"], summary["width"], delta=1.5)
        cards = self.speakers(".home-c > .card, .home-cards .card")
        left, dir_ = min(c["left"] for c in cards), max(c["left"] for c in cards)
        if left != dir_:
            self.assertAlmostEqual(dir_ - min(c["right"] for c in cards if c["left"] == left), 18, delta=1)

    def test_18_px_entre_os_cartoes_do_sobre(self):
        self.open_(self.home())
        for w in (390, 1000, 1280):
            with self.subTest(largura=w):
                self.width(w)
                self.at(tab="mais", maisTela="sobre")
                c = self.speakers(".sb-page > :not(.fold-all-line)")  # A linha do Fechar tudo, em cima deles
                self.assertEqual([round(b["top"] - a["bottom"]) for a, b in zip(c, c[1:])], [18, 18, 18, 8], "os cartões, e o Relatar problema junto do Meu GitHub")

    def test_18_px_entre_as_fileiras_dos_graficos(self):
        self.open_(self.home())
        self.width(1280, 900)
        self.at(tab="mais", maisTela="graficos")
        cards = self.speakers(".g-pairs > .card")
        self.assertGreater(len(cards), 2)
        col = sorted((c for c in cards if abs(c["left"] - cards[0]["left"]) < 2), key=lambda c: c["top"])
        for a, b in zip(col, col[1:]):
            end = max(c["bottom"] for c in cards if abs(c["top"] - a["top"]) < 2)
            self.assertAlmostEqual(b["top"] - end, 18, delta=1)


class TestSmallPrint(_Screens):
    """Nenhum texto menor que 12 px, nem nos Vencimentos com treze colunas no celular estreito."""
    SMALL_ONES = """() => [...document.querySelectorAll('#app *, #sheets *')].filter(e => e.getClientRects().length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())
      && parseFloat(getComputedStyle(e).fontSize) < 12 && parseFloat(getComputedStyle(e).fontSize) >= 1 && !e.closest('svg')).map(e => [e.className, e.textContent.trim().slice(0, 30), getComputedStyle(e).fontSize])"""

    def test_os_vencimentos_com_treze_meses(self):
        months = [dict(CDB, id=f"m{m}", nome=f"CDB mês {m}", valor=1000 * m, vencimento=f"2027-{m:02d}-10") for m in range(1, 13)]
        self.open_(self.home(investimentos=months + [TES]))
        for w in (390, 320):
            with self.subTest(largura=w):
                self.width(w, 800)
                self.at(tab="investimentos", sec="divisao", gAgrup="liq", gVenc="2027")
                self.assertEqual(self.account(".due-card .due-bar"), 13)
                self.assertEqual(self.pg.evaluate(self.SMALL_ONES), [])
                names = self.js("[...document.querySelectorAll('.due-card .due-axis span')].filter(e => getComputedStyle(e).visibility !== 'hidden').map(e => { const r = document.createRange(); r.selectNodeContents(e); "
                                "const b = r.getBoundingClientRect(); return [e.textContent, b.left, b.right]; })")
                self.assertGreaterEqual(len(names), 6, "pelo menos um sim, um não")
                self.assertEqual(names[0][0], "Imediato")
                for a, b in zip(names, names[1:]):
                    self.assertLessEqual(a[2], b[1] + .5, f"{a[0]} não encosta em {b[0]}")

    def test_as_telas_de_sempre(self):
        self.open_(self.home())
        self.width(320, 800)
        for ui in (dict(tab="inicio"), dict(tab="caixa", cxModo="lista"), dict(tab="caixa", cxModo="fluxo"), dict(tab="caixa", cxModo="categorias"), dict(tab="investimentos"),
                   *(dict(tab="mais", maisTela="config", maisAba=a) for a in ("integracoes", "dados", "aparencia", "opcoes")),
                   *(dict(tab="mais", maisTela=t) for t in ("bancos", "caixa", "categorias", "invest", "beneficios", "graficos", "relatorio"))):
            with self.subTest(ui=ui):
                self.at(**ui)
                self.assertEqual(self.pg.evaluate(self.SMALL_ONES), [])


class TestNarrowPhone(_Screens):
    def test_as_quatro_abas_das_configuracoes_inteiras(self):
        self.open_(self.home())
        for w in (390, 320):
            with self.subTest(largura=w):
                self.width(w, 800)
                self.at(tab="mais", maisTela="config", maisAba="opcoes")
                tabs = self.js("[...document.querySelectorAll('#app .more-tab-row button')].map(b => { const r = b.getBoundingClientRect(); return [b.innerText.trim(), r.left >= 0 && r.right <= innerWidth + .5, b.scrollWidth <= b.clientWidth + 1, "
                               "getComputedStyle(b).fontSize, [...b.querySelectorAll('svg')].some(s => s.getClientRects().length)]; })")
                self.assertEqual(tabs, [[n, True, True, "13px", False] for n in ("Integrações", "Dados", "Aparência", "Opções")])

    def test_os_campos_ficam_dentro_do_cartao(self):
        self.open_(self.home())
        self.width(320, 800)
        for tab in ("opcoes", "integracoes", "dados", "aparencia"):
            with self.subTest(aba=tab):
                self.at(tab="mais", maisTela="config", maisAba=tab)
                self.assertEqual(self.js("[...document.querySelectorAll('#app .card')].flatMap(c => { const l = c.getBoundingClientRect().right - parseFloat(getComputedStyle(c).paddingRight) + 1; "
                                         "return [...c.querySelectorAll('input, select, button:not(.more-head):not(.rot)')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > l + 6).map(e => e.className + ' ' + (e.id || e.textContent.trim().slice(0, 20))); })"), [])

    def test_o_exemplo_cabe_no_campo(self):
        """O remetente das faturas, a frase da Memória da IA e a senha: o exemplo inteiro, sem corte."""
        cuts = """(() => { const c = document.createElement('canvas').getContext('2d');
          return [...document.querySelectorAll('#email-from, #mem-texto, #password-form-value')].filter(e => e.getClientRects().length).map(e => { const s = getComputedStyle(e); c.font = s.font;
            return [e.id, c.measureText(e.placeholder).width <= e.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) + 1]; }); })()"""
        self.open_(self.home(ajustes={"ia": True, "email": True}))
        for w in (390, 320, 1000, 1280):  # a 1000 px o cartão tem a largura do celular
            with self.subTest(largura=w):
                self.width(w, 844)
                self.at(tab="mais", maisTela="config", maisAba="integracoes")
                self.assertEqual(sorted(self.js(cuts)), [["email-from", True], ["mem-texto", True]])
                self.js("(T.openNewPassword(), true)")
                self.pg.wait_for_selector("#password-form-value")
                self.assertIn(["password-form-value", True], self.js(cuts))
                self.js("(T.closeSheet(true), true)")
                self.pg.wait_for_function("!document.querySelector('#password-form-value')")

    def test_no_cartao_estreito_de_1000_px_nada_passa_da_borda(self):
        """A 1000 px, o cartão das Integrações é mais estreito que o do celular: os dias com a letra só, e a lista que não cabe com «…»."""
        self.open_(self.home(ajustes={"ia": True, "hora_on": True, "hora_valor": 50, "hora_fixo": "r-sal", "hora_aviso": True}))
        for w, days in ((1000, list("DSTQQSS")), (1280, ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]), (390, list("DSTQQSS"))):
            with self.subTest(largura=w):
                self.width(w)
                self.at(tab="mais", maisTela="config", maisAba="integracoes")
                self.pg.wait_for_selector(".wdp")
                self.assertEqual(self.js("[...document.querySelectorAll('.wdp')].map(b => b.innerText.trim())"), days)
                self.assertEqual(self.js("[...document.querySelectorAll('.wdp')].filter(b => { const s = [...b.children].find(x => x.getClientRects().length).getBoundingClientRect(), r = b.getBoundingClientRect(); "
                                         "return s.left < r.left + 1 || s.right > r.right - 1; }).length"), 0, "a letra dentro do botão")
        self.assertEqual(self.js("[...new Set([...document.querySelectorAll('select.inp')].map(s => getComputedStyle(s).textOverflow))]"), ["ellipsis"])

    def test_o_nome_das_12_cores_inteiro(self):
        """A 1000 px, o cartão da Cor do app é estreito: quatro por linha, como no celular (o «Vermelho» saía cortado)."""
        self.open_(self.home())
        for w, columns in ((1000, 4), (1280, 6), (390, 4), (320, 4)):
            with self.subTest(largura=w):
                self.width(w)
                self.at(tab="mais", maisTela="config", maisAba="aparencia")
                self.pg.wait_for_selector("#cor .tsw")
                self.assertEqual(self.js("getComputedStyle(document.querySelector('#cor .tag-colors')).gridTemplateColumns.split(' ').length"), columns)
                self.assertEqual(self.js("[...document.querySelectorAll('#cor .tsw')].filter(b => { const s = b.querySelector('span').getBoundingClientRect(), r = b.getBoundingClientRect(); "
                                         "return s.left < r.left - .5 || s.right > r.right + .5; }).map(b => b.textContent.trim())"), [])

    def test_os_milhoes_nao_passam_por_cima_do_do_lado(self):
        """Os três embaixo do placar, num painel de 280 px (1000 px de tela) ou de 254 (320): com 16 milhões, e com o nome comprido
        («Investimentos», sem os bens), nenhum nome ou valor encosta no do lado nem sai do painel; a letra fica em 12 px ou mais."""
        bad = """(() => { const p = document.querySelector('.scoreboard').getBoundingClientRect(), txt = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
          const c = [...document.querySelectorAll('.scoreboard-cols > div')].map(d => { const a = txt(d.querySelector('span')), b = d.querySelector('b').classList.contains('accent-text') ? d.querySelector('b').getBoundingClientRect() : txt(d.querySelector('b'));
            return { l: Math.min(a.left, b.left), r: Math.max(a.right, b.right) }; });
          return { colunas: c.length, encosta: c.slice(1).some((x, i) => x.l < c[i].r + 6), sai: c.some(x => x.r > p.right - 10 || x.l < p.left + 10),
            pequena: [...document.querySelectorAll('.scoreboard-cols b')].some(b => parseFloat(getComputedStyle(b).fontSize) < 12) }; })()"""
        correct = {"colunas": 3, "encosta": False, "sai": False, "pequena": False}
        equal = "[...new Set([...document.querySelectorAll('.scoreboard-cols > div')].map(e => Math.round(e.getBoundingClientRect().width)))].length"
        for name, value, assets in (("milhões e bens", 16120872, ASSETS), ("milhões", 16120872, None), ("o de sempre e bens", 100017, ASSETS), ("o de sempre", 100017, None)):
            self.open_(self.home(investimentos=[dict(CDB, valor=value)]), assets=assets)
            for w in (1000, 1280, 390, 320):
                with self.subTest(caso=name, largura=w):
                    self.width(w)
                    self.at(tab="inicio")
                    self.pg.wait_for_selector(".scoreboard-cols b")
                    self.assertIn("Bens" if assets else "Bancos", self.js("document.querySelector('.scoreboard-cols').textContent"))
                    self.assertEqual(self.js(bad), correct)
                    if w == 1280:  # com espaço, os três da mesma largura e a letra de sempre
                        self.assertEqual(self.js(equal), 1)
                        self.assertEqual(self.js("getComputedStyle(document.querySelector('.scoreboard-cols b')).fontSize"), "20px")

    def test_no_caixa_do_mes_o_valor_nao_cobre_o_nome(self):
        """«Faltou R$ 49.081» a 320 px, e com milhões: o nome inteiro, com espaço até o valor, e o valor inteiro dentro do quadro."""
        bad = """[...document.querySelectorAll('.cash-card .cash-view-l')].map(l => { const t = s => { const r = document.createRange(); r.selectNodeContents(l.querySelector(s)); return r.getBoundingClientRect(); };
          const k = t('.cash-view-k'), v = t('.cash-view-v'), q = l.getBoundingClientRect(), lado = v.top < k.bottom && k.top < v.bottom;
          return [l.className.replace('cash-view-l ', ''), lado && v.left < k.right + 4, v.right > q.right - 8 || k.left < q.left, parseFloat(getComputedStyle(l.querySelector('.cash-view-v')).fontSize) < 14]; }).filter(x => x[1] || x[2] || x[3])"""
        for has_left in (900, 58581, 1258581):
            self.open_(self.home(lancamentos=[dict(ENTRY_DATA[0], valor=has_left), dict(ENTRY_DATA[4], valor=9500, data="2026-11-01", pago=True), ENTRY_DATA[1]]))
            for w in (320, 360, 390, 1000, 1280):
                with self.subTest(saiu=has_left, largura=w):
                    self.width(w)
                    self.at(tab="inicio")
                    self.pg.wait_for_selector(".cash-card .cash-view-v")
                    self.assertEqual(self.js(bad), [])

    def test_o_escolhido_comprido_do_filtros_e_a_carteira_com_milhoes(self):
        """A 320 px, «· De terceiros · Todos os bancos» empurrava a seta para fora do cartão, e R$ 16 milhões cobriam a «Carteira»."""
        self.open_(self.home(investimentos=[dict(CDB, valor=16120872), TES, dict(BOX, valor=8000)]))
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.filtros-fechado'), true)"))
        for w in (320, 390, 1000):
            with self.subTest(largura=w):
                self.width(w)
                self.js("(localStorage.setItem('gerencia.filtros-fechado', JSON.stringify({ invest: true })), true)")
                self.at(tab="investimentos", filtro="terc", pessoa=None, banco=None)
                self.pg.wait_for_selector("#filters-invest .grouping-val")
                self.assertEqual(self.text("#filters-invest .grouping-val"), "· De terceiros · Todos os bancos")
                card, buttons = self.speakers("#app .card.upper-list")[0], self.speakers("#app .upper-list .grouping-l")
                self.assertTrue(all(b["right"] <= card["right"] - 10 for b in buttons), (card, buttons))
                self.assertEqual(self.js("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"), False)
                self.at(filtro="todos")
                self.pg.wait_for_selector("#inv-carteira > .rot > b")
                self.assertEqual(self.js("""(() => { const t = s => { const r = document.createRange(); r.selectNodeContents(document.querySelector('#inv-carteira > .rot > ' + s)); return r.getBoundingClientRect(); };
                  const n = t('.rot-t'), v = t('b'), c = document.querySelector('#inv-carteira').getBoundingClientRect(); return [v.left > n.right + 4, v.right < c.right - 30]; })()"""), [True, True])

    def test_o_assunto_e_a_data_do_email_inteiros(self):
        """O «Precisa da senha» do lado levava a data para trás do «…» no celular estreito."""
        self.js("(window.__em = T.api.emails, T.api.emails = async () => (a), T.S.emails = undefined, true)", {"ligado": True, "conectada": True, "contas": [], "procura": {}, "itens": [
            {"id": "e00000000001", "de": "Banco Verde", "endereco": "fatura@bancoverde.com.br", "assunto": "Fatura 2", "arquivo": "f.pdf", "data": "2026-11-01", "estado": "senha"}]})
        self.addCleanup(lambda: self.js("(T.api.emails = window.__em, T.S.emails = undefined, true)"))
        self.open_(self.home(ajustes={"ia": True, "email": True}))
        self.width(320, 844)
        self.at(tab="mais", maisTela="config", maisAba="integracoes")
        self.pg.wait_for_selector("#email .email-l small")
        self.assertEqual(self.text("#email .email-l small"), "Fatura 2 · 01/11")
        self.assertTrue(self.js("(e => e.scrollWidth <= e.clientWidth && getComputedStyle(e).whiteSpace === 'normal')(document.querySelector('#email .email-l small'))"), "quebra a linha, sem cortar")

    def test_quem_vai_receber_com_o_sem_celular_embaixo(self):
        self.js("(window.__ap = T.api.avisoPessoas, T.api.avisoPessoas = async () => (a), T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)",
                {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": False}]})
        self.addCleanup(lambda: self.js("(T.api.avisoPessoas = window.__ap, T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)"))
        self.open_(self.home(ajustes={"dicas_aviso": True}))
        self.at(tab="mais", maisTela="config", maisAba="opcoes")
        self.pg.wait_for_selector("#op-dicas .who-p")
        a, b = self.speakers("#op-dicas .who-p")
        self.assertEqual((round(a["height"]), round(b["height"]), round(a["top"])), (round(b["height"]), round(a["height"]), round(b["top"])), "os dois do mesmo tamanho, na mesma linha")
        self.assertTrue(self.js("(b => { const s = b.querySelector('small'), n = [...b.querySelector('small').parentElement.childNodes].find(x => x.nodeType === 3), r = document.createRange(); r.selectNode(n); "
                                "return s.getBoundingClientRect().top >= r.getBoundingClientRect().bottom - 2; })(document.querySelectorAll('#op-dicas .who-p')[1])"), "o «sem celular» na linha de baixo")


class TestLastChoice(_Screens):
    """A última escolha, quando sobra sozinha na linha, ocupa a linha toda: no celular, nenhuma grade de escolhas acaba com um vão no fim."""

    # as grades cuja última linha não chega à borda: [os três primeiros nomes, o que falta em px]
    GAP = """() => [...document.querySelectorAll('.chips:not(.scroll), .seg:not(.bank-account-tabs)')].filter(g => g.offsetParent).map(g => {
      const q = g.getBoundingClientRect(), s = getComputedStyle(g), fim = q.right - parseFloat(s.paddingRight) - parseFloat(s.borderRightWidth);
      const bs = [...g.children].filter(b => b.offsetParent).map(b => b.getBoundingClientRect()), base = Math.max(...bs.map(b => b.top));
      const falta = fim - Math.max(...bs.filter(b => Math.abs(b.top - base) < 3).map(b => b.right));
      return [[...g.children].slice(0, 3).map(b => b.textContent.trim()).join(' | '), Math.round(falta)]; }).filter(x => x[1] > 1)"""

    def test_sem_vao_no_fim_da_ultima_linha(self):
        bad = []
        for w in (390, 320):
            self.width(w)
            self.open_(self.home())
            self.js("(T.S.d.ajustes.horas = true, true)")
            for open_, where in (("T.openBank('b-azul')", "Editar banco"), ("T.openBank(null)", "Novo banco"), ("T.openBenefit(null)", "Novo benefício"),
                                ("(T.openBenefit(null), T.FBEN.tipo = 'milhas', T.renderSheet())", "Novo benefício, milhas"),
                                ("T.openEntry(null, { tipo: 'despesa' })", "Nova despesa"), ("T.openEntry(null, { tipo: 'receita' })", "Novo recebimento"),
                                ("T.openInvestment(null)", "Novo investimento"), ("(T.openGoal(null), T.FMETA.tipo = 'gasto', T.renderSheet())", "Nova oportunidade")):
                self.js("(T.closeSheet && T.closeSheet(true), true)")
                self.js(f"({open_}, true)")
                self.wait()
                self.js("(window.semCorte.conferir(document), true)")
                bad += [[w, where, *x] for x in self.pg.evaluate(self.GAP)]
            self.js("(T.closeSheet && T.closeSheet(true), true)")
            for ui in ({"tab": "caixa"}, {"tab": "investimentos"}, {"tab": "mais", "maisTela": "graficos"}, {"tab": "mais", "maisTela": "relatorio"},
                       {"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, {"tab": "mais", "maisTela": "config", "maisAba": "aparencia"}):
                self.at(**ui)
                self.js("(window.semCorte.conferir(document), true)")
                bad += [[w, str(ui), *x] for x in self.pg.evaluate(self.GAP)]
        self.assertEqual(bad, [])


class TestButtonIcon(_Screens):
    """O CSS escondia o do Tema, o do O mês fecha e o do Agrupar por do Uso da IA nas telas estreitas; agora ele aparece, e as três escolhas que não
    cabem numa linha ficam uma embaixo da outra."""
    USAGE = {"today": {"calls": 3}, "week": {"calls": 5, "kinds": {"ler": 4, "chat": 1}}, "days": [{"day": "2026-11-02", "calls": 3}], "recent": [],
           "month": {"calls": 40, "tokens": 12500, "custo_usd": 0.25, "custo_tipos": {"chat": {"usd": 0.004, "tokens": 1900}, "ler": {"usd": 0.246, "tokens": 27300}}}}
    # de cada botão: o nome, a altura, a letra, a largura do ícone à vista, se há 6 px ou mais dos dois lados e se o ícone tem a cor do
    # nome; o nome que acaba em «…», nem que falte menos de 1 px (o scrollWidth, em números inteiros, não vê), vem com o «…» no fim
    MEASURE_IT = """[...document.querySelectorAll(a + ' > button')].map(b => { const q = b.getBoundingClientRect(), i = b.querySelector('svg').getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(b);
        const t = [...r.getClientRects()].filter(x => x.width), c = getComputedStyle(b), n = b.querySelector('span') || b; r.selectNodeContents(n);
        const fim = getComputedStyle(n).textOverflow === 'ellipsis' && getComputedStyle(n).whiteSpace === 'nowrap' && r.getBoundingClientRect().width > n.getBoundingClientRect().width + 0.01 ? '…' : '';
        return [b.textContent.trim() + fim, Math.round(q.height), c.fontSize, Math.round(i.width), Math.min(...t.map(x => x.left - q.left), ...t.map(x => q.right - x.right)) >= 5.5, getComputedStyle(b.querySelector('svg')).color === c.color]; })"""
    WHERE = (("aparencia", ".seg.theme-list", ("Sistema", "Claro", "Escuro")), ("opcoes", "#op-caixa .composition-seg", ("No último dia", "Num dia fixo", "No salário")),
            ("integracoes", "#uso-ia .grouping-seg", ("Tipo e IA", "Tipo", "IA")))

    def test_em_toda_largura_nos_dois_temas(self):
        self.open_(self.home(ajustes={"ia": True, "ia_entidade": "ai_task.google_ai_task"}))
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for w in (320, 340, 351, 360, 375, 390, 1000, 1040, 1280):
                self.width(w)
                for tab, sel, names in self.WHERE:
                    with self.subTest(tema=theme_name, largura=w, onde=sel):
                        self.at(tab="mais", maisTela="config", maisAba=tab)
                        self.js("(T.S.uso = a, T.S.usoEm = Date.now(), T.render(), window.semCorte.conferir(document), true)", self.USAGE)
                        self.assertEqual(self.js(self.MEASURE_IT, sel), [[n, 50, "14px", 17, True, True] for n in names])


class TestBeforeOpening(unittest.TestCase):
    def test_logo_before_anything_else(self):
        """GE-A03: enquanto o app carrega, a logo (antes, a tela ficava vazia), antes do CSS e do app.js. O resto, no test_screen_opening."""
        import os
        from tests.base import ROOT
        html = Path(os.path.join(ROOT, "app", "www", "index.html")).read_text(encoding="utf-8")
        positions = [html.index(x) for x in ('<div id="opening" role="status"><svg', '<span>Abrindo…</span>', '<link rel="stylesheet"', '<main id="app"></main>', '<script src="app.js">')]
        self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()
