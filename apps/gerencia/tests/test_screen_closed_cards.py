"""Fechado, todo cartão com título tem a mesma altura, 78 px por dentro mais a borda, com ou sem a linha de baixo do título (o valor do Fim do mês, o
das Dicas), no Agora e no Investimentos. Dados inventados (Ana, Banco Azul)."""
import unittest

from tests.screen_base import Screen, base, BANKS, sync_playwright
from tests.test_screen_invest import INVS

HEIGHTS = """() => [...document.querySelectorAll('#app .card.dobra.fechada')].filter(e => e.offsetParent)
  .map(e => [(e.id || e.className).slice(0, 40), Math.round(e.getBoundingClientRect().height)])"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestClosedCards(Screen):
    def test_a_mesma_altura(self):
        all_items = []
        for w in (390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 900})
            for tab in ("inicio", "investimentos"):
                self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": tab})
                # todos os títulos fechados (no celular, o Fechar tudo é só o ícone): um toque em cada título aberto
                while self.pg.locator("#app .card.dobra:not(.fechada) > .rot:visible").count():
                    self.pg.locator("#app .card.dobra:not(.fechada) > .rot:visible").first.click()
                    self.wait()
                alt = self.pg.evaluate(HEIGHTS)
                self.assertGreaterEqual(len(alt), 1, f"{w} {tab}: os cartões fechados ({alt})")
                all_items += alt
                self.assertTrue(all(78 <= h <= 80 for _, h in alt), f"{w} {tab}: a mesma altura ({alt})")
        self.assertGreaterEqual(len({n for n, _ in all_items}), 2, f"cartões diferentes conferidos ({all_items})")
        self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})


if __name__ == "__main__":
    unittest.main()
