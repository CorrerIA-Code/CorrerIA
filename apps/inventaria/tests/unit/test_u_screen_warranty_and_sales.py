"""O app.js e o style.css lidos como texto; o comportamento fica no e2e_warranty, no e2e_sales e no e2e_resolvia."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Screen1135(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_o_mes_num_lugar_so(self):
        self.assertIn("function calendarCal(cal, { ate: until = \"\", aoEscolher: onChoose = () => {} } = {})", self.js)
        for who in ('calendarCal($("[data-tn-cal]", entry.dlg)', 'calendarCal($("[data-vd-cal]", dlg), { ate: dayPlus(1)', 'calendarCal($("[data-gar-cal]", warF)'):
            self.assertIn(who, self.js)
        self.assertNotIn("pintaCal", self.js)

    def test_o_nome_do_mes_mostra_os_meses_do_ano(self):
        self.assertIn('class="tcal-t" data-cal-meses', self.js)
        self.assertIn('data-cal="-12" aria-label="Ano anterior"', self.js)
        self.assertIn('data-mes="${month(k)}"', self.js)
        self.assertIn(".tcal-m { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; }", self.css)

    def test_a_garantia_em_botoes_sem_o_campo_de_texto(self):
        self.assertIn('const WARRANTIES = [["", "Sem garantia", "close"], ["12", "Em 1 ano", "calendar"], ["24", "Em 2 anos", "calendar"], ["outra", "Outra data", "calendar"]];', self.js)
        self.assertIn('<input type="hidden" id="f-warranty" name="warranty" value="${F.warranty}">', self.js)
        self.assertNotIn('placeholder="DD/MM/AAAA"', self.js)
        self.assertNotIn("garMask", self.js)
        self.assertIn("F.warranty = t.value ? warBr(inMonths(+t.value)) : \"\";", self.js)

    def test_buscar_com_o_abrir_tudo_dos_grupos(self):
        self.assertRegex(self.js, r'<section class="sbar">\s*<div class="search-line">\s*<form data-form="search" role="search">\$\{searchFor\(')
        self.assertIn('${foldGroups("#results")', self.js)
        self.assertIn(".search-line > .search-quick, .search-line > form { flex: 1; min-width: 0; }", self.css)


if __name__ == "__main__":
    unittest.main()
