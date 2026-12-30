"""Com 360 px ou menos,
as três escolhas do Como (Investindo, Gastando, Outro plano) ficam uma embaixo da outra, cada uma com 50 px, na letra de 14 px.
Dados inventados (Banco Azul)."""
import unittest

from tests.screen_base import Screen, base, BANKS, sync_playwright

HOW = """() => { const g = [...document.querySelectorAll('.seg.mini')].find(s => s.querySelector('[data-a="fmeta-seg"][data-k="tipo"]'));
  return g ? [...g.children].map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.height), getComputedStyle(b).fontSize]; }) : null; }"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestOpportunityHow(Screen):
    def test_uma_embaixo_da_outra_no_celular_estreito(self):
        for w, battery in ((320, True), (390, False)):
            self.pg.set_viewport_size({"width": w, "height": 860})
            self.open_(base(bancos=BANKS))
            self.js("(T.openGoal(null), T.renderSheet(), true)")
            self.wait()
            bs = self.pg.evaluate(HOW)
            self.assertEqual(len(bs), 3, w)
            self.assertTrue(all(b[3] == "14px" for b in bs), f"{w}: a letra de 14 px ({bs})")
            if battery:
                self.assertEqual(len({b[0] for b in bs}), 1, f"{w}: uma embaixo da outra ({bs})")
                self.assertTrue(all(b[2] >= 50 for b in bs), f"{w}: cada uma com 50 px ({bs})")
            else:
                self.assertEqual(len({b[1] for b in bs}), 1, f"{w}: numa linha ({bs})")
        self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})


if __name__ == "__main__":
    unittest.main()
