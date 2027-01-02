"""O desenho dos Gráficos no PDF, forma por forma: onde cada uma cai no papel, o tamanho e a cor. As contas são feitas à mão. E o limite do mês, que o
GerencIA diz."""
import importlib
import unittest
from unittest import mock

from support import clean, server

APP, INK = (0.1, 0.2, 0.3), (0.4, 0.5, 0.6)
RED = (1, 0, 0)


def near(v):
    return tuple(near(x) for x in v) if isinstance(v, (list, tuple)) else round(v, 2) if isinstance(v, float) else v


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Drawing(Base):
    def setUp(self):
        self.D = importlib.import_module("services.chart_drawing")
        self.swap(self.D.pdf, "width", lambda text, size, bold: size * 2)

    def draw(self, *shapes):
        """O que o papel recebe, com a origem em (100, 200)."""
        done = []
        paper = mock.Mock(**{n: lambda *a, n=n, **k: done.append((n, *near(a), *(near(v) for v in k.values()))) for n in ("row", "text", "rectangle", "polygon")})
        self.D._shapes_pdf(paper, {"formas": shapes}, 100, 200, APP, INK)
        return done

    def test_the_colors(self):
        for color, out in (("#ff0000", RED), ("#3366cc", (0.2, 0.4, 0.8)), (None, (0, 0, 0)), ("#fff", (0, 0, 0)), ("#zzzzzz", (0, 0, 0))):
            self.assertEqual(near(self.D.calc_rgb(color)), out)
        for name, out in (("a", APP), ("traco", INK), ("l0", (59 / 255, 143 / 255, 217 / 255)), ("bom", (26 / 255, 127 / 255, 55 / 255)), ("#ff0000", RED)):
            self.assertEqual(near(self.D.rgb(name, APP, INK)), near(out), name)

    def test_a_line_and_a_path(self):
        """A linha sai com oito décimos da grossura da tela."""
        self.assertEqual(self.draw(("lin", 1, 2, 30, 40, "#ff0000", 2, None)), [("row", 101, 202, 130, 240, RED, 1.6)])
        self.assertEqual(self.draw(("cam", [(1, 2), (3, 5), (9, 7)], "a", 3)), [("row", 101, 202, 103, 205, APP, 3), ("row", 103, 205, 109, 207, APP, 3)])

    def test_a_text_and_what_is_behind(self):
        """Letra 10 da tela é 9,2 no papel; atrás, um fundo branco de 3 pontos a mais que o texto, com ele no meio."""
        text = ("txt", 50, 60, "R$ 9", 10, "traco", "m", False)
        self.assertEqual(self.draw(text), [("text", 150, 260, "R$ 9", 9.2, False, INK, "m")])
        self.assertEqual(self.draw((*text, True)), [("rectangle", 139.3, 252.4, 21.4, 9.2, (1, 1, 1)), ("text", 150, 260, "R$ 9", 9.2, False, INK, "m")])

    def test_a_bar_and_a_dot(self):
        """O ponto é um polígono de 16 lados, um a cada 22,5 graus."""
        self.assertEqual(self.draw(("ret", 5, 6, 7, 8, "a", 2, None)), [("rectangle", 105, 206, 7, 8, APP, 2)])
        (kind, points, color), = self.draw(("cir", 50, 60, 10, "#ff0000"))
        self.assertEqual((kind, len(points), color), ("polygon", 16, RED))
        self.assertEqual([points[i] for i in (0, 2, 4, 8, 12)], [(160, 260), (157.07, 267.07), (150, 270), (140, 260), (150, 250)])

    def test_what_it_does_not_know(self):
        self.assertEqual(self.draw(("nova", 1, 2)), [])


class MonthLimit(Base):
    def test_a_minute_of_memory(self):
        """A resposta do GerencIA vale por um minuto; no segundo sessenta, é perguntada de novo, e sem ela vem o aviso."""
        limit = importlib.import_module("services.month_limit")
        known, asked = {"ate": "2026-06-30", "limites": []}, []
        self.swap(limit.inventory, "_integration_of", lambda app: asked.append(app))
        for d, now, out in ((known, 10_059.0, known), (known, 10_060.0, None), (None, 10_001.0, None)):
            self.swap(limit, "_LIMITS", {"t": 10_000.0, "d": d})
            self.swap(limit.time, "time", lambda now=now: now)
            got = limit._limits_from_there()
            self.assertEqual(got if out else list(got), out or ["aviso"], now)
        self.assertEqual(asked, ["gerencia"] * 2)


if __name__ == "__main__":
    unittest.main()
