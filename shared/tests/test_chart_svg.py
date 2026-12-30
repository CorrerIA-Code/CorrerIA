"""As formas de um gráfico em SVG (python/chart_svg.py): as mesmas no GerencIA e no EconomIA."""
import unittest

from shared.chart_svg import svg


def drawn(*shapes, **options):
    return svg({"w": 320, "h": 120.4, "formas": shapes}, {"a": "var(--accent)"}, **options)


class ChartSvgTest(unittest.TestCase):
    def test_the_color_of_the_module_or_the_one_that_came(self):
        self.assertIn('fill="var(--accent)"', drawn(("cir", 5, 5, 3, "a")))
        self.assertIn('fill="#123456"', drawn(("cir", 5, 5, 3, "#123456")))

    def test_every_shape_has_its_tag(self):
        shapes = [("lin", 0, 0, 9, 9, "a", 1.5, True), ("txt", 1, 2, "R$ 1", 12, "a", "direita", True), ("ret", 0, 0, 9, 9, "a", 3, 0.5),
                  ("cam", [(0, 0), (9, 9)], "a", 2), ("cir", 5, 5, 3, "a"), ("anel", 50, 50, 20, 8, 37, "a"), ("anel", 50, 50, 20, 8, 100, "a")]
        t = drawn(*shapes)
        self.assertEqual([t.count(x) for x in ("<line", "<text", "<rect", "<polyline", "<circle", "</svg>")], [1, 1, 1, 1, 3, 1])
        self.assertEqual(t.count("rotate(-90 50 50)"), 1, "o anel inteiro não precisa do começo no alto")
        self.assertIn('stroke-dasharray="5 4"', t)

    def test_the_name_and_the_text_do_not_become_markup(self):
        t = drawn(("txt", 1, 2, "<b>", 12, "a", "centro", False), label='A "conta" <x>')
        self.assertIn('aria-label="A &quot;conta&quot; &lt;x&gt;"', t)
        self.assertIn(">&lt;b&gt;</text>", t)

    def test_the_outline_only_behind_what_asks_for_it_and_the_style_only_when_there_is_one(self):
        halo = 'stroke="#fff"'
        self.assertNotIn(halo, drawn(("txt", 1, 2, "1", 12, "a", "centro", False), halo=halo))
        self.assertIn(halo, drawn(("txt", 1, 2, "1", 12, "a", "centro", False, True), halo=halo))
        self.assertNotIn("style=", drawn())
        self.assertIn('style="max-width:320px"', drawn(style="max-width:320px"))


if __name__ == "__main__":
    unittest.main()
