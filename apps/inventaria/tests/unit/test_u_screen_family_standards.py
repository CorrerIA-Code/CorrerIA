"""Os padrões da família na tela (o app.js e o style.css, lidos como texto; o comportamento fica nos visuais
e2e_room_order, e2e_room_photos, e2e_rooms e e2e_standards_filters):
- «Mudar a ordem é arrastar e soltar»: nenhum Subir nem Descer nos cômodos e nas fotos; a alça com o arrastar pelo ponteiro;
- «O alto das listas»: o Filtros e o Agrupar por dentro do cartão `.alto-lista`;
- no computador, o Mais sem os tipos e o Relatório da barra lateral;
- «O Adicionar sabe onde está»: o Buscar passa o cômodo e a categoria dos filtros."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")

def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()

class Screen1132(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css, cls.html = helpers.screen_source(), read("style.css"), read("index.html")

    def test_sem_subir_nem_descer(self):
        for stale in ('data-act="room-up"', 'data-act="room-down"', 'data-re="up"', '"room-up"', "Subir foto"):
            self.assertNotIn(stale, self.js, stale)

    def test_a_alca_e_o_arrastar(self):
        self.assertIn('id="i-grip"', self.html)
        self.assertIn('handle("comodo", r.name)', self.js)
        self.assertIn('handle("foto",', self.js)
        self.assertRegex(self.js, r"onGrabHandle\(\(ev, grip\) => \{[\s\S]{0,200}moveRow\(ev, grip,")
        self.assertRegex(self.js, r"setPointerCapture")
        self.assertRegex(self.js, r'new CustomEvent\("arrastou"')
        self.assertRegex(self.css, r"\.grip \{[^}]*touch-action: none")

    def test_os_cômodos_gravam_pelo_id_e_as_fotos_levam_a_capa(self):
        self.assertRegex(self.js, r'e\.detail\.grupo !== "comodo"[\s\S]{0,300}moveRoomNow\(id, step, to\)')
        self.assertRegex(self.js, r'R\.cover = Math\.max\(0, R\.photos\.indexOf\(capa\)\)')

    def test_filtros_e_agrupar_num_cartao(self):
        # O Filtros só com algum filtro, e o Ordenar por logo depois do Agrupar por, no mesmo cartão
        m = re.search(r'<div class="alto-lista">\s*\$\{n \? html`<button type="button" class="filtros-h"[\s\S]*?\$\{groupSearch\(q\)\}\s*\$\{sortHtml\(ord\)\}\s*</div>', self.js)
        self.assertTrue(m, "no Buscar, o Filtros, os filtros, o Agrupar por e o Ordenar por no mesmo cartão")
        self.assertIn('groupByHtml("busca-agrupar", searchOptions(q), searchAs(q), "busca-agrupar", true)', self.js)
        self.assertIn('return loose ? inside : html`<div class="alto-lista">${inside}</div>`;', self.js)
        self.assertRegex(self.css, r"\.alto-lista \{[^}]*border: 1px solid var\(--line\)[^}]*border-radius: var\(--r-card\)")

    def test_o_mais_sem_a_barra_lateral(self):
        self.assertIn('const IN_SIDEBAR = ["#/itens", "#/bens", "#/consumiveis", "#/graficos", "#/relatorio"]', self.js)  # Os Cômodos no Mais
        self.assertRegex(self.css, r"@media \(min-width: 1000px\) \{\s*\.menu-list > li\.na-lateral \{ display: none; \}")

    def test_o_adicionar_do_buscar(self):
        self.assertRegex(self.js, r"function addContext\(\)")
        self.assertIn("openEditor({ room: rid, zone, cat })", self.js)  # Na tela de uma zona, já nela
        self.assertIn("cat: from.cat || cat ||", self.js)

if __name__ == "__main__":
    unittest.main()
