"""O app.js, o style.css, o keyboard-keys.js e o select-sheet.js lidos como texto.

- «O contorno do foco só com o teclado»: o keyboard-keys.js
  marca o jeito da última mexida no data-focus do <html>; o CSS só desenha o contorno com o teclado, na cor do app, sem
  mudar os cantos do elemento, e por dentro nas linhas de lista.
- «Passar o mouse não pinta nada»: nenhum:hover
  do CSS pinta (fundo, borda, contorno, sombra, filtro ou cor), fora as linhas da barra lateral.
- O InventarIA: o Catalogar itens com IA do alto na cor do app; no cômodo, o Adicionar item e o Catalogar só no alto, a
  busca com o Abrir tudo e o Fechar tudo, o Agrupar por logo embaixo e as fotos depois; a janela do item sem o Conversar;
  no Catalogar, a Zona embaixo do Cômodo; a busca de foto da internet com «Procurar»; no Agora, o Abrir tudo dos cartões.
"""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")

def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()

# o que um:hover pode fazer: o cursor, o sublinhado de um link e mostrar um botão escondido (a opacidade)
CAN = {"cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"}
LATERAL = re.compile(r"\.nav a:hover|\.side-room:hover|button\.side-room:hover")

def hovers(css):
    """Cada regra com:hover: (seletor, [propriedades])."""
    for m in re.finditer(r":hover", css):
        i = m.start()
        a = max(css.rfind("}", 0, i), css.rfind("{", 0, i), css.rfind(";", 0, i), css.rfind("`", 0, i))
        b = css.find("{", i)
        c = css.find("}", b)
        sel = " ".join(css[a + 1:b].split())
        props = [p.split(":")[0].strip() for p in css[b + 1:c].split(";") if ":" in p]
        yield sel, props

class Screen1138(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css, cls.key_names, cls.ss = helpers.screen_source(), read("style.css"), read("keyboard-keys.js"), read("select-sheet.js")

    # -- o foco
    def test_o_teclas_marca_o_jeito_da_ultima_mexida(self):
        self.assertIn('window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);', self.key_names)
        self.assertIn('if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");', self.key_names)
        self.assertIn("for (const el of [document.documentElement, r && r.host])", self.key_names)
        # da busca para a lista de resultados, pela seta: o teclado
        self.assertRegex(self.key_names, r'markFocus\("teclado"\);[^\n]*\n\s*L\[0\]\.focus\(\);')

    def test_o_contorno_so_com_o_teclado(self):
        self.assertIn(":focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }", self.css)
        self.assertNotRegex(self.css, r"\n:focus-visible \{[^}]*border-radius")  # os cantos são os do elemento
        self.assertIn("--focus: var(--a-text);", self.css)  # na cor do app, também no tema claro
        self.assertFalse("--focus: #" in self.css, "o --focus sempre na cor do app")
        stashes = self.css[self.css.index('html:not([data-focus="teclado"]) :focus-visible,'):]
        stashes = stashes[:stashes.index("}") + 1]
        for sel in (".switch input:focus-visible + .track", ".chip:has(input:focus-visible)", ".sw:has(input:focus-visible)"):
            with self.subTest(sel=sel):
                self.assertIn(f'html:not([data-focus="teclado"]) {sel}', stashes)
        self.assertIn("{ outline: none !important; }", stashes)
        # nas linhas de lista, por dentro
        self.assertRegex(self.css, r"\.irow:focus-visible, \.rrow:focus-visible, \.menu-row:focus-visible[^{]*\{ outline-offset: -2px; \}")

    def test_a_caixa_de_selecao_tambem(self):
        self.assertIn('html[data-focus="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}', self.ss)
        self.assertIn('html:not([data-focus="teclado"]) .ss-wrap :focus-visible{outline:none}', self.ss)

    # -- passar o mouse
    def test_passar_o_mouse_nao_pinta_nada(self):
        for name, css in (("style.css", self.css), ("select-sheet.js", self.ss)):
            for sel, props in hovers(css):
                if LATERAL.search(sel):
                    continue
                with self.subTest(arquivo=name, sel=sel):
                    self.assertEqual([p for p in props if p not in CAN], [])

    # -- o alto das telas e o cômodo
    def test_o_catalogar_esta_dentro_do_adicionar(self):
        # Catalogar itens com IA saiu da barra do alto e fica dentro do menu Adicionar
        top = self.js[self.js.index("function renderTop()"):self.js.index("function addHere(")]
        self.assertNotIn('data-act="catalog"', top)
        self.assertIn('["catalog", "scan", "Catalogar itens com IA"', self.js)

    def test_no_comodo_o_adicionar_e_o_catalogar_so_no_alto(self):
        top = self.js[self.js.index("function renderTop()"):self.js.index("function addHere(")]
        self.assertNotIn('r.name !== "room" ? html`<div class="top-actions">', top)
        # O botão do alto sempre Adicionar, com a ação da tela (o add_here); no cômodo, o menu com o cômodo
        self.assertIn('data-room=${aq.act === "add-menu" && r.name === "room" ? r.id : nothing}', top)
        living_room = self.js[self.js.index("function viewRoom(id, zone"):self.js.index("function zonesHtml(id)")]
        actions = living_room[living_room.index('<section class="rhead">'):living_room.index("</section>")]
        self.assertNotIn('data-act="item-new"', actions)
        self.assertNotIn('data-act="catalog"', actions)
        self.assertNotIn('data-act="room-edit"', actions)  # o Editar cômodo é o lápis da linha, em Mais › Cômodos
        self.assertFalse("so-pc" in self.css, "sem o .only-pc no CSS")

    def test_no_comodo_a_busca_o_agrupar_e_as_fotos(self):
        living_room = self.js[self.js.index("function viewRoom(id, zone"):self.js.index("function zonesHtml(id)")]
        search, group, photos = living_room.index("'data-input': 'room-filter'"), living_room.index('groupByHtml("comodo-agrupar"'), living_room.index('<div class="strip"')
        self.assertLess(search, group)
        self.assertLess(group, photos)
        # O Abrir tudo ao lado do Procurar do cômodo; sem a busca (6 itens ou menos), na linha da contagem
        self.assertIn('"Procurar neste cômodo", roomFilter[id])}${foldGroups("#zones")}</div>', living_room)
        zone_list = self.js[self.js.index("function zonesHtml(id)"):self.js.index("const roomGroupOptions")]
        self.assertIn('${all.length > 6 ? "" : foldGroups("#zones")}`);', zone_list)
        self.assertNotIn("groupByHtml(", zone_list)

    def test_a_janela_do_item_sem_o_conversar(self):
        info_card = self.js[self.js.index("function itemSheetHtml(it)"):]
        info_card = info_card[:info_card.index('<div class="dlg-b">')]
        self.assertNotIn('data-act="chat"', info_card)
        self.assertFalse("Conversar sobre este item" in self.js, "sem o Conversar sobre este item")

    def test_no_catalogar_a_zona_embaixo_do_comodo(self):
        cat = self.js[self.js.index("async function openCatalog("):self.js.index("const setFile = async (files)")]
        self.assertNotIn('<div class="${zonesUse ? "row2" : ""}">', cat)
        self.assertRegex(cat, r'\$\{roomField\(C\.room, \["", "A IA escolhe"\]\)\}\n\s*\$\{zonesUse \? html`<div class="field"><label for="c-zone">Zona</label>')  # Sem o (opcional)

    def test_a_busca_de_foto_diz_procurar(self):
        m = re.search(r'<input id="wq"[^>]*>', self.js)
        self.assertIn('placeholder="Procurar"', m.group(0))
        self.assertIn('aria-label="Procurar foto na internet"', m.group(0))
        self.assertIn('<label class="wq-field">${ic("search", "sm")}', self.js)

    def test_no_agora_o_abrir_tudo_dos_cartoes(self):
        # Ao lado do Procurar do Agora, na .search-line.home-search
        home = self.js[self.js.index('<div class="search-line home-search">'):]
        self.assertIn('<button type="button" class="fold-all-button" data-cabecas="section.sec[id] > .sec-h .fold-btn" data-escopo="#view" data-min="1" hidden></button>', home[:900])
        self.assertLess(home.index("fold-all-button"), home.index('id="home-comodos"'))

if __name__ == "__main__":
    unittest.main()
