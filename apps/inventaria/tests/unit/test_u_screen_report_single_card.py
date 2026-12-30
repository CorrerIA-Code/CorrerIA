"""O Relatório:

- as chaves e o Baixar PDF num cartão, na largura toda dele, sem o limite de 280 px, como no CorrerIA;
- sem os itens e sem os
  consumíveis, o Mostrar fotos fica à vista, com a escolha guardada, e não muda."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")

def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()

class ReportAtWidth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")
        cls.rep = cls.js[cls.js.index("function viewReport()"):]
        cls.rep = cls.rep[:cls.rep.index("\n/* ")]

    def test_num_cartao_sem_o_limite(self):
        # O cartão é o do Filtros (o .upper-list das listas), com as chaves; embaixo, fora dele, o Baixar PDF
        rule_def = lambda s: self.css[self.css.index("\n" + s + " {"):].split("}")[0]  # noqa: E731
        self.assertIn("background: var(--surface); border: 1px solid var(--line)", rule_def(".upper-list"))
        for s in (".rep-tools", ".rep-filter", ".upper-list"):
            self.assertNotIn("max-width", rule_def(s), s)
        self.assertIn("grid-template-columns: repeat(var(--n, 2), minmax(0, 1fr))", rule_def(".rep-filter"))
        self.assertLess(self.rep.index('<div class="rep-tools no-print">'), self.rep.index('<div class="upper-list"><button type="button" class="filters-h" id="rep-filters-h"'))
        fil = self.rep[self.rep.index('swBtn("rep-fotos"'):]
        self.assertLess(fil.index("</div></div>\n"), fil.index('<a class="btn primary rep-pdf"'), "depois do cartão")
        # Até 1199 px, duas em cada linha; no celular, uma embaixo da outra (a chave com 50 × 30, com o ícone)
        self.assertIn("@media (max-width: 1199px) {\n  .rep-filter { grid-template-columns: repeat(2, minmax(0, 1fr)); }", self.css)
        self.assertIn("@media (max-width: 480px) { .rep-filter { grid-template-columns: minmax(0, 1fr); } }", self.css)
        self.assertNotIn(".rep-sw .switch {", self.css, "a chave do Relatório é a das Configurações")

    def test_mostrar_fotos_so_de_leitura(self):
        self.assertIn('swBtn("rep-fotos", "rep-photos", "image", "Mostrar fotos", withItems || withCons ? withPhotos : LS.get("reportPhotos", true), noPhotos)', self.rep)
        self.assertNotIn('withItems || withCons ? swBtn("rep-fotos"', self.rep)
        self.assertIn(' ?disabled=${reading}', self.rep)
        self.assertIn("aria-disabled=${reading ? 'true' : nothing} title=${reading || nothing}", self.rep)
        self.assertIn("nTools = 2 + (house ? 1 : 0) + (nc ? 1 : 0);", self.rep)
        self.assertIn(".rep-sw.only-reading { opacity: .55; cursor: default; }", self.css)

if __name__ == "__main__":
    unittest.main()
