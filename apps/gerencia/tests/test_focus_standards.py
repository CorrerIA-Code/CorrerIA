"""Três padrões da família, lidos no app.js, no styles.css, no keyboard-keys.js e no select-sheet.js:

- «O contorno do foco só com o teclado»: o keyboard-keys.js
  marca o jeito da última mexida no data-focus do <html>; o CSS só desenha o contorno com o teclado, e nas linhas por dentro.
- «Passar o mouse não pinta nada»: nenhum:hover
  do CSS pinta, fora as linhas da barra lateral.
- «O relatório é uma tela do app»: Mais › Relatório de patrimônio é
  a tela 'relatorio', com a parte que o servidor faz (relatorio?parte=1) num Shadow DOM.
"""
import json
import os
import re
import unittest

from tests import facade
from tests.base import import_server, screen_source

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WWW = os.path.join(ROOT, "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return f.read()


CAN = {"cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"}
LATERAL = re.compile(r"^\.side-link:hover, \.side-item:hover$")


def hovers(css):
    """Cada regra com:hover: (seletor, [propriedades])."""
    for m in re.finditer(r":hover", css):
        i = m.start()
        a = max(css.rfind("}", 0, i), css.rfind("{", 0, i), css.rfind(";", 0, i), css.rfind("`", 0, i))
        b = css.find("{", i)
        c = css.find("}", b)
        sel = " ".join(css[a + 1:b].split())
        yield sel, [p.split(":")[0].strip() for p in css[b + 1:c].split(";") if ":" in p]


class Focus(unittest.TestCase):
    def test_o_teclas_marca_o_jeito_da_ultima_mexida(self):
        t = read("keyboard-keys.js")
        self.assertIn('window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);', t)
        self.assertIn('if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");', t)

    def test_o_contorno_so_com_o_teclado(self):
        css = read("styles.css")
        self.assertIn(":focus-visible { outline: 2px solid var(--accent-text); outline-offset: 2px; }", css)
        self.assertIn('html:not([data-focus="teclado"]) :focus-visible,\nhtml:not([data-focus="teclado"]) :has(> input:focus-visible) { outline: none !important; }', css.replace("\r\n", "\n"))
        self.assertRegex(css, r"\.menu-row:focus-visible, \.side-link:focus-visible, \.side-item:focus-visible, \.op:focus-visible[^{]*\{ outline-offset: -2px; \}")
        self.assertIn('html[data-focus="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}', read("select-sheet.js"))


class Mouse(unittest.TestCase):
    def test_passar_o_mouse_nao_pinta_nada(self):
        for name in ("styles.css", "select-sheet.js"):
            for sel, props in hovers(read(name)):
                if sel.startswith("@media") or LATERAL.search(sel):
                    continue
                with self.subTest(arquivo=name, sel=sel):
                    self.assertEqual([p for p in props if p not in CAN], [])


def hide_icon(css):
    """Os seletores que somem (display: none) com o ícone que está dentro de outra coisa."""
    leaves = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        if re.search(r"display:\s*none", body):
            for s in re.split(r",(?![^(]*\))", sel):
                end = re.split(r"[\s>+~]+", re.sub(r"\([^()]*\)|\[[^\]]*\]", "", s).strip())[-1]
                if re.search(r"^svg\b|\.i(c|c-s)?(?![\w-])", end):
                    leaves.append(" ".join(s.split()))
    return leaves


class IconTests(unittest.TestCase):
    """Sem lugar, quem tira o ícone, medindo e no fim, é só o no-clipping.js."""

    def test_nenhum_css_esconde_o_icone_de_um_botao(self):
        self.assertEqual(hide_icon(read("styles.css")), [".tab-row-wrap.cfg .more-tab-row .ic-s"], "só as abas das Configurações, no celular")
        pages = facade.source(os.path.join(WWW, "..")).replace("{{", "{").replace("}}", "}")
        self.assertEqual([s for s in hide_icon(pages) if len(s) < 200], [])

    def test_o_teste_acha_o_que_procura(self):
        self.assertEqual(hide_icon("""/* .a svg { display: none } */ @media (max-width: 380px) { .seg.theme-list button .ic { display: none; } .b { color: red } }
            .composition-seg > button > svg, .x:is(.y, .z) .ic-s { gap: 1px; display:none } .header > .icbtn, .top .lbl, .c:has(> .ic) { display: none; }"""),
                         [".seg.theme-list button .ic", ".composition-seg > button > svg", ".x:is(.y, .z) .ic-s"])


class Orange(unittest.TestCase):
    def test_o_adicionar_do_alto_em_laranja(self):
        """«Nova e Adicionar em laranja»: no computador, o fundo transparente dos botões do alto deixava o Adicionar branco no
        branco (o `.top-acts .btn:not(.pri)` passava por cima do `button.btn.nova`)."""
        css = read("styles.css")
        self.assertIn("button.btn.new-button { background: var(--new, #c83c0a);", css)
        self.assertIn(".top-acts .btn:not(.pri):not(.new-button) { background: transparent; }", css)
        self.assertNotIn(".top-acts .btn:not(.pri) {", css)


class Now(unittest.TestCase):
    def test_o_abrir_tudo_dos_cartoes(self):
        """No Agora, o Abrir tudo e o Fechar tudo dos cartões (o InventarIA 1.138.0: "opção para abrir e retrair tudo aqui")."""
        app = screen_source()
        now = app[app.index("function startScreen()"):app.index("function indicesNotice(")]
        # Na linha do Procurar, à direita; saiu a linha fina solta do alto
        self.assertIn("""<button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>`;""", now)
        self.assertNotIn("agora-dobrar", now.replace("a .now-fold-all", ""))
        self.assertLess(now.index('class="search home-search"'), now.index('class="fold-all-button"'), "depois do campo")


class Report(unittest.TestCase):
    def test_uma_tela_do_app(self):
        app = screen_source()
        self.assertIn("relatorio: 'Relatório'", app)
        # Com o título, como as outras telas, e o ‹ Mais só no celular (no computador, ele vem da barra lateral) 1.145.0: com as abas Patrimônio e
        # Benefícios e oportunidades; E a Gráficos, no meio
        self.assertIn("return chunks([header(MORE_SCREENS.relatorio, '', false, 'lateral'), reportTabs(), relTab() === 'ob' ? reportScreenOB() : relTab() === 'graficos' ? reportChartScreen() : reportScreen()]);", app)
        self.assertIn("'Relatório': 'clipboard-list'", app)
        self.assertRegex(read("styles.css"), r"@media \(min-width: 1000px\) \{\s+\.uplink\.in-side \{ display: none; \}\s+\}")
        self.assertNotIn("location.href = ", app)
        self.assertIn("""<button class="side-link" data-a="mais-tela" data-v="relatorio" data-caminho="/relatorio\"""", app)
        self.assertIn("else if (r === '/relatorio') { if (TOP_SHEET) closeSheet(); S.ui.relAba = 'patrimonio'; goTo('mais', null, 'relatorio'); }", app)
        # O #report-body e, no fim, a Ordem dos cartões vêm do report_body, nas três abas
        self.assertIn("""const reportBody = R => html`<div id="report-body" class="report-body"></div>${relCards(R).length ? orderButton('rel-ordem') : ''}`;""", app)
        screen = app[app.index("function reportScreen()"):app.index("function drawReport()")]
        self.assertLess(screen.index("pdfButton(`relatorio.pdf"), screen.index("${reportBody(REL)}"), "o Baixar PDF em cima")
        self.assertIn("const root = el.shadowRoot || el.attachShadow({ mode: 'open' });", app)
        self.assertIn("@media (min-width: 1000px) { .menu-list > li.in-side { display: none; } }", read("styles.css"))

    def test_a_parte_do_servidor(self):
        S = import_server()
        d = S.empty()
        part = S.generate_report(d, "escuro", part=True).decode()
        self.assertTrue(part.startswith("<style>:host{display:block;--a:"))
        self.assertIn("--bg:var(--ha-bg-dark", part)
        self.assertNotRegex(part, r"<html|<body|class=\"filtro\"|Voltar|@font-face|<script")
        for chunk in ('<header class="header">', "<h1>Relatório</h1>", '<div class="overview">', '<footer class="brand-mark">'):
            self.assertIn(chunk, part)
        m = re.search(r'<div class="report" data-escolhas="([^"]*)">', part)
        esc = json.loads(m.group(1).replace("&quot;", '"').replace("&#x27;", "'").replace("&amp;", "&"))
        self.assertEqual(esc, {"detalhar": False, "tem_bens": False, "rotulo_det": "Detalhar bens", "pdf": esc["pdf"],
                               "cartoes": ["p_resumo"], "imoveis": False}, "1.192.0: sem o De quem; 1.199.0: os cartões dela")
        self.assertTrue(esc["pdf"].startswith("patrimonio-"))
        self.assertIn("--bg:var(--ha-bg-light", S.generate_report(d, "claro", part=True).decode())
        # a página do servidor continua com os botões dela
        page = S.generate_report(d, "claro").decode()
        self.assertTrue(page.startswith("<!doctype html>") and '<div class="meter-bar">' in page and ".header{display:flex;gap:14px;" in page)


if __name__ == "__main__":
    unittest.main()
