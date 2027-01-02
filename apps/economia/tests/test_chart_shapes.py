"""Os desenhos dos Gráficos, forma por forma: cada barra, ponto, linha e número no lugar que a conta à mão diz. Aqui cada letra tem 5 de largura."""
import unittest

from support import OneServer

PLAIN = "{:g}".format


class Base(OneServer):
    def setUp(self):
        self.C = self.S.charts
        self.swap(self.C.pdf, width=lambda t, size, bold=False: 5 * len(t), cut=lambda t, wid, size: f"{t}<{wid:g}")

    def same(self, got, *want):
        flat = lambda x: round(x, 2) if isinstance(x, float) else tuple(flat(i) for i in x) if isinstance(x, (list, tuple)) else x
        self.assertEqual([flat(s) for s in got["formas"]], [flat(s) for s in want])


class Fits(Base):
    def test_which_months_are_written(self):
        """Todos, ou de dois em dois, de três em três, sempre com o último. «jan» pede 19: 15 de letra e 4 de folga."""
        for n, gap, want in ((5, 19, {0, 1, 2, 3, 4}), (5, 18.9, {0, 2, 4}), (4, 10, {1, 3}), (5, 7, {1, 4}), (0, 10, set())):
            self.assertEqual(self.C._months_that_fit(["jan"] * n, gap, 11), want, (n, gap))

    def test_which_numbers_are_written(self):
        """O último fica sempre; o que encosta cabe, e o que entra um ponto no outro, não. «ab» ocupa 14 de largura e 10 de altura."""
        far = [(-99, 0, -98, 1)] * 2
        keep = lambda xs, ys, bars=far, texts=("ab", "ab"): self.C._numbers_that_fit(texts, xs, ys, bars, 10)
        self.assertEqual(keep((0, 14), (50, 50)), {0, 1})
        self.assertEqual(keep((0, 13), (50, 50)), {1})
        self.assertEqual(keep((0, 13), (40, 50)), {0, 1}, "logo em cima")
        self.assertEqual(keep((0, 13), (41, 50)), {1})
        self.assertEqual(keep((0, 13), (60, 50)), {0, 1}, "logo embaixo")
        self.assertEqual(keep((0, 13), (59, 50)), {1})
        self.assertEqual(keep((14, 0), (50, 50)), {0, 1})
        self.assertEqual(keep((13, 0), (50, 50)), {1})
        self.assertEqual(keep((0, 50), (50, 50), [far[0], (7, 30, 20, 60)]), {0, 1}, "encosta na barra do lado")
        self.assertEqual(keep((0, 50), (50, 50), [far[0], (6, 30, 20, 60)]), {1})
        self.assertEqual(keep((0, 50), (50, 50), [(-5, 30, 5, 60), far[0]]), {0, 1}, "a própria barra não conta")
        self.assertEqual(keep((0, 50), (50, 50), [far[0], (40, 30, 60, 60)]), {0, 1}, "o último, mesmo em cima da barra")
        self.assertEqual(keep((0, 0), (50, 50), texts=("ab", "")), {0})


class Bars(Base):
    def test_up_and_down(self):
        """Duas partes empilhadas até 20 e uma que desce a 10: a escala vai de -10 a 20, e o zero fica a um terço de baixo."""
        got = self.C.bars(["a", "b"], [[(10, "x"), (10, "z"), (0, "nada")], [(-10, "r")]], 136, PLAIN, ["20", "-10"], 1)
        scale = []
        for v, y in (("-10", 116), ("0", 82.67), ("10", 49.33), ("20", 16)):
            scale += [("lin", 23, y, 354, y, "linha", 1, False), ("txt", 17, y + 4, v, 11, "mut", "direita", False)]
        self.same(got, *scale, ("ret", 94.75, 49.33, 22, 33.33, "x", 0, 1), ("ret", 94.75, 16, 22, 33.33, "z", 0, 1), ("txt", 105.75, 12, "20", 10, "txt", "centro", True, True), ("txt", 105.75, 130, "a", 11, "mut", "centro", False),
                  ("ret", 260.25, 82.67, 22, 33.33, "r", 0, 1), ("txt", 271.25, 78.67, "-10", 10, "txt", "centro", True, True), ("txt", 271.25, 130, "b", 11, "txt", "centro", True))
        self.assertEqual((got["w"], got["h"]), (360, 136))

    def test_the_number_below(self):
        """Na que desce o número vai embaixo; se ali ficaria por cima do mês, vai em cima do zero. Com as duas coisas, em cima da barra."""
        got = self.C.bars(["a", "b", "c"], [[(-10, "r")], [(-10, "r"), (-10, "s")], [(10, "x"), (-10, "r")]], 136, PLAIN, ["p", "q", "r"])
        numbers = {s[3]: round(s[2], 2) for s in got["formas"] if s[0] == "txt" and s[3] in "pqr"}
        self.assertEqual(numbers, {"p": 94.67, "q": 45.33, "r": 12})
        self.assertEqual([(round(s[2], 2), round(s[4], 2)) for s in got["formas"] if s[0] == "ret"], [(49.33, 33.33), (49.33, 33.33), (82.67, 33.33), (16, 33.33), (49.33, 33.33)])

    def test_the_number_beside_a_tall_bar(self):
        """Três meses, 112 entre um e outro, e a barra com 22: o número do meio (o do último fica sempre) vai até 101 para cada lado."""
        for stacks in ((30, 5, 1), (1, 5, 30)):
            for letters, want in ((30, True), (40, False)):
                got = self.C.bars(["a", "b", "c"], [[(v, "x")] for v in stacks], 136, PLAIN, ["", "n" * letters, "z"])
                self.assertEqual(any(str(s[3]).startswith("nn") for s in got["formas"]), want, (stacks, letters))

    def test_cents(self):
        """Uma barra de menos de um real aparece, para cima e para baixo, e o número fica em cima dela."""
        got = self.C.bars(["a", "b"], [[(0.5, "x")], [(-0.5, "r")]], 136, PLAIN, ["p", "q"])
        self.assertEqual([(round(s[2], 2), round(s[4], 2), s[5]) for s in got["formas"] if s[0] == "ret"], [(49.33, 33.33, "x"), (82.67, 33.33, "r")])
        self.assertEqual([round(s[2], 2) for s in got["formas"] if s[0] == "txt" and s[3] in "pq"], [45.33, 78.67])

    def test_an_empty_month(self):
        """O mês sem nada não tem barra, e o número dele fica em cima do zero."""
        got = self.C.bars(["a"], [[]], 136, PLAIN, ["p"])
        self.assertEqual([s for s in got["formas"] if s[0] == "ret"], [])
        self.assertEqual([s[2] for s in got["formas"] if s[0] == "txt" and s[3] == "p"], [112])

    def test_twelve_months(self):
        """Com doze, a barra ocupa 62% do lugar do mês, e no cartão largo ela engorda junto."""
        for wid, want in ((360, (360 - 18 - 6) / 12 * 0.62), (720, (720 - 18 - 6) / 12 * 0.62), (1400, (1400 - 24) / 12 * 0.62)):
            got = self.C.bars(["a"] * 12, [[(10, "x")]] * 12, 136, PLAIN, wid=wid)
            self.assertEqual({round(s[3], 2) for s in got["formas"] if s[0] == "ret"}, {round(min(want, 22 * wid / 360), 2)}, wid)
        self.assertEqual({s[3] for s in self.C.bars(["a"], [[(10, "x")]], 136, PLAIN, wid=180)["formas"] if s[0] == "ret"}, {11})


class Lines(Base):
    def test_two_lines(self):
        """O mês sem dado fica sem ponto, e a linha liga os vizinhos; quem só tem um ponto não tem linha."""
        got = self.C.rows(["a", "b", "c"], [([10, None, 30], "t"), ([20, None, None], "e")], 132, PLAIN)
        scale = []
        for v, y in (("10", 112), ("20", 62), ("30", 12)):
            scale += [("lin", 18, y, 352, y, "linha", 1, False), ("txt", 12, y + 4, v, 11, "mut", "direita", False)]
        x = (73.67, 185, 296.33)
        self.same(got, *scale, ("cam", ((x[0], 112), (x[2], 12)), "t", 2), ("cir", x[0], 112, 3.4, "t"), ("cir", x[2], 12, 3.4, "t"), ("cir", x[0], 62, 3.4, "e"),
                  *(("txt", x[i], 126, "abc"[i], 11, "mut", "centro", False) for i in range(3)))

    def test_always_the_same_price(self):
        """O preço que não muda fica no meio, com a escala de perto dele."""
        got = self.C.rows(["a", "b"], [([11, 11], "t")], 132, PLAIN)
        self.assertEqual([s[3] for s in got["formas"] if s[0] == "txt"][:2], ["10", "12"])
        self.assertEqual({s[2] for s in got["formas"] if s[0] == "cir"}, {62})
        self.assertEqual([s[3] for s in self.C.rows(["a"], [([20], "t")], 132, PLAIN)["formas"] if s[0] == "txt"][:2], ["20", "22"])

    def test_always_on_the_scale(self):
        """O preço que não muda e cai justo numa marca: a escala abre para cima, sem ficar de ponta-cabeça."""
        got = self.C.rows(["a"], [([20], "t")], 132, PLAIN)
        self.assertEqual([(s[2], s[3]) for s in got["formas"] if s[0] == "txt"][:2], [(116, "20"), (16, "22")])

    def test_the_months_that_do_not_fit(self):
        """Doze meses em 252 de largura: 18,8 para cada um, e «jan» pede 19."""
        got = self.C.rows(["jan"] * 12, [([10, 30], "t")], 132, PLAIN, 252)
        self.assertEqual(len([s for s in got["formas"] if s[0] == "txt" and s[3] == "jan"]), 6)
        self.assertEqual(len([s for s in self.C.rows(["jan"] * 12, [([10, 30], "t")], 132, PLAIN, 255)["formas"] if s[0] == "txt" and s[3] == "jan"]), 12)


class Pairs(Base):
    ITEMS = [{"nome": "ab", "real": 10, "plano": 20, "estado": "antes"}, {"nome": "abcd", "real": 40, "plano": 20, "estado": "depois"}]

    def test_real_and_planned(self):
        """A barra do real, a marca do planejado e os dias, em vermelho no que acaba antes."""
        got = self.C.pairs(self.ITEMS, 200)
        self.assertEqual((got["w"], got["h"]), (200, 60))
        self.same(got, ("txt", 0, 21, "ab", 12, "txt", "esquerda", False), ("ret", 32, 12, 106, 10, "linha", 3, 1), ("ret", 32, 12, 26.5, 10, "ruim", 3, 1), ("lin", 85, 8, 85, 26, "txt", 2, False), ("txt", 200, 21, "10 de 20 d", 11, "ruim", "direita", True),
                  ("txt", 0, 47, "abcd", 12, "txt", "esquerda", False), ("ret", 32, 38, 106, 10, "linha", 3, 1), ("ret", 32, 38, 106, 10, "a", 3, 1), ("lin", 85, 34, 85, 52, "txt", 2, False), ("txt", 200, 47, "40 de 20 d", 11, "mut", "direita", True))
        self.assertEqual({s[4] for s in self.C.pairs(self.ITEMS, 200, 14)["formas"] if s[0] == "txt"}, {14})
        self.assertEqual(self.C.pairs([], 200)["h"], 8)

    def test_a_long_name(self):
        """O nome comprido vai inteiro, em mais linhas, e a barra dele fica no meio delas."""
        long = self.C.pairs([{**self.ITEMS[0], "nome": "detergente de coco para roupa delicada"}], 200)
        words = [s[3] for s in long["formas"] if s[0] == "txt" and s[6] == "esquerda"]
        self.assertEqual(" ".join(words), "detergente de coco para roupa delicada")
        self.assertGreater(len(words), 1)
        self.assertGreater(long["h"], self.C.pairs(self.ITEMS[:1], 200)["h"])


if __name__ == "__main__":
    unittest.main()
