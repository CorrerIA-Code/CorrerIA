"""O app.js e o style.css lidos como texto."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Screen1134(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_categorias_com_o_abrir_tudo_ao_lado_da_busca(self):
        self.assertIn('return html`<div class="mscreen cats">${viewCats()}</div>`', self.js)
        self.assertIn('data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.cats" data-min="1" hidden', self.js)
        self.assertIn('searchField("cats", "Procurar categoria", fold)', self.js)

    def test_pesquisas_da_ia_com_o_abrir_tudo(self):
        # Acima das abas, com o data-todas, e o RESEARCH_ALL desenha os cartões de todas as abas 1.150.3: ao lado do Procurar do alto, acima das abas
        # (o test_u_screen_search_all_tabs)
        self.assertIn('data-escopo="#pp" ?data-todas=${T.length > 1} hidden></button>`;', self.js)
        self.assertIn('return html`<div class="mscreen research">${search}${query ? "" : bar}${keyed(', self.js)
        self.assertIn("${RESEARCH_ALL ? T.map(([k]) => bodies[k]()) : bodies[tab]()}", self.js)
        self.assertIn('else if (base.name === "news") { setRESEARCHALL(!!e.detail.liga); renderView(false); }', self.js)

    def test_graficos_fecham_todos_os_cartoes(self):
        """O Bens, os consumíveis e o Patrimônio mês a mês ficam fora das duplas (.chart-pair) e também fecham."""
        self.assertIn('data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.charts"', self.js)
        self.assertNotIn('data-cabecas=".chart-pair > section.panel > h2"', self.js)

    def test_grupos_com_o_abrir_tudo_ao_lado_da_busca(self):
        # os Bens, os Consumíveis e as Vendas, na linha da contagem, antes do Selecionar (test_u_screen_room_search; os Bens com o
        # Selecionar, e2e_goods_select)
        self.assertIn('data-cabecas="section.zone > .zone-h" data-escopo="${scope}" data-min="1" hidden', self.js)
        self.assertIn('searchField("bens", "Procurar bem", foldGroups(".mscreen.bens"))', self.js)  # Ao lado do Procurar

    def test_o_agrupar_por_na_largura_toda(self):
        self.assertIn(".seg.grouping-seg { display: grid; grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr)); width: 100%; }", self.css)
        self.assertNotIn("width: min(100%, 520px)", self.css)

    def test_catalogar_com_os_campos_que_fecham(self):
        """O corpo da janela é desenhado depois de ela abrir; a cada desenho, os campos ganham o ícone e o fecha-e-abre (o fold-all.js põe o Abrir
        tudo)."""
        self.assertRegex(self.js, r'Adicionar 1 item" : "Adicionar"\}</button>`, foot\);\s*\}\s*(//[^\n]*\s*)*fieldIcons\(body\);\s*foldFields\(dlg\);\s*ovSync\(\);')

    def test_vendido_com_a_data_no_padrao(self):
        """Os botões na grade e a Outra data com o mês no visual do app, nunca o campo de texto DD/MM/AAAA."""
        self.assertNotIn('id="vd-data"', self.js)
        self.assertIn('<div class="chips grid" role="radiogroup" aria-labelledby="sale-form-day-l">', self.js)
        self.assertIn('<div data-vd-cal hidden></div>', self.js)
        self.assertIn('calendarCal($("[data-vd-cal]", dlg), { ate: dayPlus(1)', self.js)  # O mês pelo calendario
        self.assertIn(' ?disabled=${until && d > until}', self.js)
        self.assertIn(".tcal-d[disabled]", self.css)

    def test_a_busca_longe_do_titulo(self):
        self.assertIn(".mscreen > .search-quick:first-child, .mscreen > .search-line:first-child { margin-top: 14px; }", self.css)


if __name__ == "__main__":
    unittest.main()
