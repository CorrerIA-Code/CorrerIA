"""No celular estreito, nada dentro dos cartões dos Gráficos passa da borda do cartão. Dados inventados (Ana, Banco Azul)."""
import unittest

from tests.screen_base import sync_playwright
from tests.test_screen_charts import _Charts

OUT_MARK = """() => { const out = [];
  for (const c of document.querySelectorAll('#app section.card.g-sec')) {
    const r = c.getBoundingClientRect();
    for (const e of c.querySelectorAll('*')) {
      if (!e.getClientRects().length) continue;
      const b = e.getBoundingClientRect();
      if (b.width && (b.right > r.right + 1 || b.left < r.left - 1))
        out.push([c.id, e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/).join('.') : ''), Math.round(b.left - r.left), Math.round(b.right - r.right)]);
    }
  }
  return out.slice(0, 12); }"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestCharts320(_Charts):
    WIDTH, HEIGHT = 320, 800

    def test_nada_passa_do_cartao(self):
        self.charts()
        self.wait()
        self.assertEqual(self.pg.evaluate(OUT_MARK), [])
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada passa da largura da tela")


if __name__ == "__main__":
    unittest.main()
