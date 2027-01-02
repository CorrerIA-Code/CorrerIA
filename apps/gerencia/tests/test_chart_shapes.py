"""O desenho dos Gráficos do Relatório, medido: a barra, a linha e o anel do tamanho do número, na altura da escala, e cada nome embaixo do seu. Números
inventados e contas feitas à mão."""
import unittest
from unittest import mock

from tests.base import import_server
S = import_server()
from services import charts_gerencia as G  # noqa: E402
from shared import pdf  # noqa: E402

MONTHS = ["jan", "fev", "mar", "abr"]


def of(g, kind):
    return [f for f in g["formas"] if f[0] == kind]


def scale(g):
    """A escala lida do próprio desenho: {o valor escrito: a altura da linha dele}, e a função do valor para a altura."""
    lines = {f[2] for f in of(g, "lin") if not f[7]}
    marks = {}
    for f in of(g, "txt"):
        if f[6] == "direita" and not f[7]:
            value = float(f[3].replace("−", "-").replace(",", ".").replace("%", "").replace(" h", "").replace(" mil", "e3"))
            marks[value] = f[2] - 4
    assert set(marks.values()) <= lines and len(marks) >= 2, "cada número na altura da linha dele"
    edges = [f[1] + 6 for f in of(g, "txt") if f[6] == "direita" and not f[7]]
    assert {round(x - of(g, "lin")[0][1], 6) for x in edges} == {0}, "e a seis pontos do começo do gráfico"
    (v0, y0), (v1, y1) = min(marks.items()), max(marks.items())
    at = lambda v: y0 + (v - v0) / (v1 - v0) * (y1 - y0)  # noqa: E731
    assert all(abs(at(v) - y) < 1e-6 for v, y in marks.items()), marks
    return marks, at


class Near(unittest.TestCase):
    def near(self, got, want, places=6):
        self.assertEqual(len(got), len(want))
        for a, b in zip(got, want):
            self.assertAlmostEqual(a, b, places)


class Numbers(Near):
    def test_the_steps_of_the_scale(self):
        self.assertEqual([G.step(v) for v in (1, 1.1, 2, 2.1, 2.5, 2.6, 5, 5.1, 30)], [1, 2, 2, 2.5, 2.5, 5, 5, 10, 50])

    def test_short_numbers(self):
        self.assertEqual([G.compact(v) for v in (999.4, 999.5, 1000, 1049, 1051, -1500, -0.4, 999949, 1e9)], ["999", "1 mil", "1 mil", "1 mil", "1,1 mil", "−1,5 mil", "0", "999,9 mil", "1 bi"])
        self.assertEqual([G.axis(v, s) for v, s in ((0.25, 0.25), (0.125, 0.125), (-5, 5), (0, 5), (1000, 1000), (12.5, 12.5), (-1e-12, 1))], ["0,25", "0,125", "−5", "0", "1 mil", "12,5", "0"])

    def test_cut_sentences(self):
        self.assertEqual([G._cut(t, 6) for t in ("abcdef", "abcdefg", "abcd efgh")], ["abcdef", "abcde.", "abcd."])

    def test_how_many_fit_side_by_side(self):
        wide = pdf.width("dezembro", 12, True)
        self.assertEqual([G._jump(["dezembro", "", "x"], gap, 12) for gap in (wide + 5, wide + 4, wide + 3, (wide + 4) / 2, (wide + 4) / 3 + 0.1)], [1, 1, 2, 2, 3])
        self.assertEqual(G._jump([], 10, 12), 1)
        self.assertEqual(G._margin([(0, "0"), (1, "100%")], 12), -(-pdf.width("100%", 12) // 1) + 8)


class Bars(Near):
    def draw(self, batteries, labels=MONTHS, **more):
        return G.bars(labels, batteries, **{"W": 360, "letter": 12, **more})

    def test_each_bar_is_as_tall_as_its_number(self):
        g = self.draw([[(30, "a"), (20, "b~")], [(0, "a"), (60, "a")], [(0.01, "a")], []], dash_line=(1,))
        marks, at = scale(g)
        self.assertEqual(sorted(marks), [0, 20, 40, 60], "de 20 em 20 até o maior")
        self.near([marks[60], marks[0]], [16, 150])
        bars = of(g, "ret")
        self.near([b[2] for b in bars], [at(30), at(50), at(60), at(0.01)])
        self.near([b[4] for b in bars], [at(0) - at(30), at(0) - at(20), at(0) - at(60), 0.5])
        self.assertEqual([(b[5], b[7]) for b in bars], [("a", 1), ("b", 0.45), ("a", 0.45), ("a", 1)], "a parte prevista, mais clara")
        line = next(f for f in of(g, "lin"))
        left, right = line[1], line[3]
        self.near([left, right], [pdf.width("60", 12) // 1 + 1 + 8, 354])
        strip = (right - left) / 4
        self.near([b[1] + b[3] / 2 for b in bars], [left + strip * (k + 0.5) for k in (0, 0, 1, 2)])
        self.assertEqual({b[3] for b in bars}, {22})
        names = [f for f in of(g, "txt") if f[6] == "centro"]
        self.assertEqual([(f[3], f[2], f[5]) for f in names], [(m, 164, "mut") for m in MONTHS])
        self.near([f[1] for f in names], [left + strip * (k + 0.5) for k in range(4)])

    def test_a_thin_bar_leaves_air_between_two(self):
        g = self.draw([[(5, "a")]] * 12, [str(k) for k in range(12)], W=200)
        line = of(g, "lin")[0]
        self.near({b[3] for b in of(g, "ret")}, [(line[3] - line[1]) / 12 * 0.62])

    def test_the_line_of_reference_and_its_number(self):
        g = self.draw([[(30, "a")], [(60, "a")]], ["jan", "fev"], ref=(41, "41", "ruim"), axis=G.axis_pct)
        marks, at = scale(g)
        self.assertEqual(sorted(marks), [0, 20, 60], "o 40 encostaria no 41")
        ref, text = next(f for f in of(g, "lin") if f[7]), next(f for f in of(g, "txt") if f[3] == "41")
        line = of(g, "lin")[0]
        self.near([ref[2], ref[4], ref[1], ref[3], text[2], text[1]], [at(41), at(41), line[1], line[3], at(41) + 4, line[1] - 6])
        self.assertEqual((ref[5], text[5:8], sum(1 for f in of(g, "lin") if not f[7])), ("ruim", ("ruim", "direita", True), 4))
        high = self.draw([[(1, "a")]], ["jan"], ref=(100, "100", "mut"))
        self.assertEqual(max(scale(high)[0]), 50, "a escala vai até a referência")
        self.assertEqual(G.bars([], [])["formas"][0][0], "lin", "sem mês nenhum, só a escala")

    def test_the_number_on_top_and_the_month_of_now(self):
        g = self.draw([[(30, "a"), (20, "a")], [(60, "a")], [(10, "a")], [(40, "a")]], top=["50", "60", "", "40"], emphasis=2)
        _, at = scale(g)
        tops = [f for f in of(g, "txt") if f[8:]]
        self.assertEqual([(f[3], f[5:8]) for f in tops], [(t, ("txt", "centro", True)) for t in ("50", "60", "40")])
        self.near([f[2] for f in tops], [at(v) - 4 for v in (50, 60, 40)])
        names = [f for f in of(g, "txt") if f[6] == "centro" and not f[8:]]
        self.assertEqual([(f[3], f[5], f[7]) for f in names], [("jan", "mut", False), ("fev", "mut", False), ("mar", "txt", True), ("abr", "mut", False)])

    def test_what_does_not_fit_is_skipped_but_never_the_month_of_now(self):
        labels = [f"m{k:02d}" for k in range(12)]
        for emphasis, last in ((None, 11), (7, 7)):
            g = self.draw([[(5, "a")]] * 12, labels, W=130, top=["1,25 mil"] * 12, emphasis=emphasis)
            strip = (124 - of(g, "lin")[0][1]) / 12
            for group, text in (([f for f in of(g, "txt") if f[6] == "centro" and not f[8:]], "m00"), ([f for f in of(g, "txt") if f[8:]], "1,25 mil")):
                shown = [round((f[1] - of(g, "lin")[0][1]) / strip - 0.5) for f in group]
                each = -(-(pdf.width(text, 12, True) + 4) // strip)
                self.assertGreater(each, 2)
                self.assertEqual(shown, [k for k in range(12) if (k - last) % each == 0], text)

    def test_what_the_screen_reader_says(self):
        say = lambda axis: self.draw([[(30, "a"), (20, "a")], [(7.5, "a")]], ["jan", "fev"], axis=axis)["numbers"]  # noqa: E731
        self.assertEqual([say(a) for a in (G.axis, G.axis_pct, G.axis_h)], ["jan, R$ 50; fev, R$ 8", "jan, 50%; fev, 8%", "jan, 50 h; fev, 7,5 h"])


class Rows(Near):
    def draw(self, values, labels=MONTHS, **more):
        return G.row(labels, values, **{"W": 360, "letter": 12, **more})

    def test_each_point_is_at_the_height_of_its_number(self):
        g = self.draw([30, -20, None, 10], colors={1: "ruim"})
        marks, at = scale(g)
        self.assertEqual(sorted(marks), [-20, 0, 20, 40])
        self.near([marks[40], marks[-20]], [12, 150])
        left, right = of(g, "lin")[0][1], of(g, "lin")[0][3]
        self.near([left, right], [pdf.width("−20%", 12) // 1 + 1 + 8, 352])
        x = lambda k: left + (right - left) / 4 * (k + 0.5)  # noqa: E731
        dots = of(g, "cir")
        self.assertEqual([(d[3], d[4]) for d in dots], [(3.6, "a"), (3.6, "ruim"), (3.6, "a")])
        self.near([c for d in dots for c in d[1:3]], [x(0), at(30), x(1), at(-20), x(3), at(10)])
        path, = of(g, "cam")
        self.near([c for p in path[1] for c in p], [x(0), at(30), x(1), at(-20)])
        zero = [(f[5], f[6]) for f in of(g, "lin") if abs(f[2] - marks[0]) < 1e-6]
        self.assertEqual((zero, {(f[5], f[6]) for f in of(g, "lin") if abs(f[2] - marks[0]) > 1}), ([("mut", 1.2)], {("linha", 1)}), "a linha do zero é mais forte")
        names = [f for f in of(g, "txt") if f[6] == "centro"]
        self.assertEqual([(f[3], f[2]) for f in names], [(m, 164) for m in MONTHS])
        self.near([f[1] for f in names], [x(k) for k in range(4)])

    def test_the_good_band(self):
        g = self.draw([5, 25], ["jan", "fev"], band=(10, 20))
        _, at = scale(g)
        band, = of(g, "ret")
        line = of(g, "lin")[0]
        self.near([band[1], band[2], band[1] + band[3], band[2] + band[4]], [line[1], at(20), line[3], at(10)])
        self.assertEqual((band[5], band[7]), ("bom", 0.14))
        self.assertEqual(max(scale(self.draw([5, 6], ["jan", "fev"], band=(10, 40)))[0]), 40, "a escala vai até o alto da faixa")
        self.assertEqual(min(scale(self.draw([5, 6], ["jan", "fev"], band=(-10, 40)))[0]), -20)

    def test_a_flat_line_and_an_empty_one(self):
        self.assertEqual(sorted(scale(self.draw([0, 0], ["jan", "fev"]))[0]), [0, 0.5, 1])
        self.assertEqual(of(self.draw([None, None], ["jan", "fev"]), "cir"), [])
        self.assertEqual(G.row([], [])["w"], 360)

    def test_the_last_month_is_never_skipped(self):
        labels = [f"m{k:02d}" for k in range(12)]
        g = self.draw([5] * 12, labels, W=150)
        shown = [f[3] for f in of(g, "txt") if f[6] == "centro"]
        each = -(-(pdf.width("m00", 12, True) + 4) // ((142 - of(g, "lin")[0][1]) / 12))
        self.assertGreater(each, 2)
        self.assertEqual(shown, [x for k, x in enumerate(labels) if (k - 11) % each == 0])


class Rose(Near):
    def test_to_the_right_when_it_went_up(self):
        """Mercado subiu 100, Luz caiu 50, Lazer subiu 5 (pouco), e a Água ficou igual."""
        items = [{"nome": n, "atual": a, "anterior": b} for n, a, b in (("Mercado", 300, 200), ("Luz", 50, 100), ("Lazer", 105, 100), ("Água", 80, 80))]
        g = G.diverging(items, W=360, letter=12)
        self.assertEqual((g["h"], g["w"]), (4 + 24 * 4 + 4, 360))
        middle = of(g, "lin")[0]
        names, sums = ([f for f in of(g, "txt") if f[6] == al] for al in ("esquerda", "direita"))
        self.assertEqual([f[3] for f in names], ["Mercado", "Luz", "Lazer", "Água"])
        self.assertEqual([(f[3], f[5], f[1]) for f in sums], [("+R$ 100", "ruim", 360), ("−R$ 50", "bom", 360), ("+R$ 5", "mut", 360), ("R$ 0", "mut", 360)])
        self.near([f[2] for f in names], [4 + 24 * k + 16 for k in range(4)])
        self.near([f[2] for f in sums], [f[2] for f in names])
        left, right = pdf.width("Mercado", 12) + 12, 360 - pdf.width("+R$ 100", 12, True) - 12
        self.near([middle[1], middle[3], middle[2], middle[4]], [(left + right) / 2, (left + right) / 2, 4, 100])
        bars, half = of(g, "ret"), (right - left) / 2
        self.near([c for b in bars for c in (b[1], b[3])], [middle[1], half, middle[1] - half / 2, half / 2, middle[1], half / 20])
        self.assertEqual([(b[5], b[4], b[6]) for b in bars], [("ruim", 12, 3), ("bom", 12, 3), ("mut", 12, 3)])
        self.near([b[2] for b in bars], [f[2] - 10 for f in names[:3]])
        self.assertEqual(g["numbers"], "Mercado, +R$ 100; Luz, −R$ 50; Lazer, +R$ 5; Água, R$ 0")

    def test_a_long_name_takes_at_most_forty_percent(self):
        items = [{"nome": "Uma categoria com um nome comprido demais para caber", "atual": 1.4, "anterior": 1}, {"nome": "x", "atual": 2, "anterior": 1}]
        g = G.diverging(items, W=360, letter=12)
        name = of(g, "txt")[0]
        self.assertTrue(name[3].endswith("…") and 120 < pdf.width(name[3], 12) <= 148, "até 360 × 0,4 + 12 − 8")
        bar = of(g, "ret")[1]
        self.near([bar[3]], [(360 - pdf.width("+R$ 1", 12, True) - 12 - 156) / 2])


class Ring(Near):
    def test_the_ring(self):
        g = G.ring(76.7, "ruim")
        back, full, text = g["formas"]
        self.assertEqual((back, full), (("anel", 33, 33, 26, 7, 100, "linha"), ("anel", 33, 33, 26, 7, 76.7, "ruim")))
        self.assertEqual((text[1:4], g["w"], g["h"]), ((33, 38, "76,7%"), 66, 66))
        self.assertEqual([G.ring(p, "a")["formas"][1][5] for p in (0.5, 100, 130)], [0.5, 100, 100])
        self.assertEqual([G.ring(p, "a")["formas"][-1][3] for p in (None, 50, 130)], ["0%", "50%", "130%"])


class Blocks(Near):
    """Cada gráfico do Relatório com os meses, as cores e as frases certas."""

    def blocks(self, usage=None, **change):
        """abril, maio e junho: 30%, 60% e 75% de R$ 1.000 comprometidos; sobraram −10%, 5% e 15%."""
        income = [{"mes": f"2026-0{m}", "renda": 1000, "fixos": a, "parcelas": b, "assinaturas": c, "comprometido": a + b + c, "pct": (a + b + c) / 10} for m, a, b, c in ((4, 200, 80, 20), (5, 400, 150, 50), (6, 500, 200, 50))]
        left = [{"mes": f"2026-0{m}", "sobrou": p * 10, "pct": p, "renda": 1000, "gastos": 0, "aportes": 0} for m, p in ((3, -10), (4, 5), (5, 15))]
        g = {"renda": {"meses": income, "pct": 75, "sinal": "ruim", "motivo": "passou", "linha": 70}, "sobra": {"meses": left, "seguidos": 2, "sinal": "neutro", "meta": [10, 20], "pct": 15},
             "subiu": {"mes": "2026-06", "dia": 20, "linha": (20, 10), "itens": [], "sinal": "neutro"}, "horas": None, "cartoes": {"cartoes": [], "linha": 70, "sinal": "neutro"}, **change}
        return {b["id"]: b for b in G.blocks({}, g, None, usage, W=360, letter=12)}

    def names(self, g):
        return [(f[3], f[5]) for f in of(g, "txt") if f[6] == "centro" and not f[8:]]

    def test_the_income(self):
        b = self.blocks()["renda"]
        g = b["desenho"]
        self.assertEqual((b["vazio"], self.names(g)), ("", [("abr", "mut"), ("mai", "mut"), ("jun", "txt")]), "o mês de agora em destaque")
        _, at = scale(g)
        for bar, (start, size, color) in zip(of(g, "ret"), ((0, 20, "fixos"), (20, 8, "parcelas"), (28, 2, "assinaturas"), (0, 40, "fixos"), (40, 15, "parcelas"), (55, 5, "assinaturas"), (0, 50, "fixos"), (50, 20, "parcelas"), (70, 5, "assinaturas")), strict=True):
            self.near([bar[2], bar[2] + bar[4]], [at(start + size), at(start)])
            self.assertEqual(bar[5], color)
        self.assertEqual([f[3] for f in of(g, "txt") if f[8:]], ["30%", "60%", "75%"])
        empty = {"mes": "2026-05", "renda": 0, "fixos": 5, "parcelas": 0, "assinaturas": 0, "comprometido": 5, "pct": None}
        full = dict(empty, mes="2026-06", renda=100, pct=5)
        income = lambda *ms: self.blocks(renda={"meses": list(ms), "pct": 5, "sinal": "neutro", "motivo": "", "linha": 70})["renda"]  # noqa: E731
        self.assertEqual([bool(income(*ms)["vazio"]) for ms in ((full, full), (empty, full), (full,))], [False, True, True], "dois meses com renda bastam")
        self.assertEqual(len(of(income(empty, full)["desenho"], "ret")), 1)

    def test_what_was_left(self):
        b = self.blocks()["sobra"]
        self.assertEqual((b["vazio"], self.names(b["desenho"]), [d[4] for d in of(b["desenho"], "cir")]), ("", [("mar", "mut"), ("abr", "mut"), ("mai", "mut")], ["ruim", "a", "a"]), "dois seguidos ainda não são três")
        months = [{"mes": f"2026-0{m}", "sobrou": v, "pct": v / 10, "renda": 1000, "gastos": 0, "aportes": 0} for m, v in ((1, 0), (2, 0.5), (3, 90), (4, 90), (5, 90))]
        b = self.blocks(sobra={"meses": months, "seguidos": 3, "sinal": "bom", "meta": [10, 20], "pct": 9})["sobra"]
        self.assertEqual([d[4] for d in of(b["desenho"], "cir")], ["a", "a", "bom", "bom", "bom"], "os três últimos em verde; o zero não é vermelho")
        one = [{**months[4]}, {**months[3], "pct": None}]
        self.assertTrue(self.blocks(sobra={"meses": one, "seguidos": 0, "sinal": "neutro", "meta": [10, 20], "pct": 9})["sobra"]["vazio"])

    def rose(self, *items):
        return self.blocks(subiu={"mes": "2026-06", "dia": 20, "linha": (20, 10), "itens": [{"nome": n, "atual": a, "anterior": b, "media": b} for n, a, b in items], "sinal": "neutro"})["subiu"]

    def test_what_went_up(self):
        b = self.rose(("Casa", 1000, 1000.4), ("Lazer", 300, 200), ("Luz", 105, 100), ("Mercado", 1000, 990), ("Pet", 20, 90))
        self.assertEqual([x[0] for x in b["tabela"]], ["Lazer", "Mercado", "Luz", "Pet"], "de quem mais subiu a quem mais caiu, sem o que ficou igual")
        self.assertEqual((b["legenda"], b["sinal"]), ([("ruim", "Subiu"), ("mut", "Subiu pouco"), ("bom", "Caiu")], "ruim"))
        self.assertEqual(b["texto"], "1 categoria subiu: Lazer +R$ 100")
        self.assertTrue(b["nota"].startswith("Junho até o dia 20, contra o mês anterior"))
        self.assertEqual(self.rose(("Lazer", 300, 200), ("Pet", 20, 90))["legenda"], [("ruim", "Subiu"), ("bom", "Caiu")], "ninguém subiu pouco")
        up = lambda n: self.rose(*((f"C{k}", 200 + 10 * k, 100) for k in range(n)))["texto"]  # noqa: E731
        self.assertEqual([up(2)[:21], "maiores" in up(3), up(4)[:38]], ["2 categorias subiram:", False, "4 categorias subiram. As 3 maiores: C3"])
        self.assertIn("gastos de junho até o dia 20", self.rose()["vazio"])
        many = self.rose(*((f"C{k:02d}", 100 + 10 * k, 100) for k in range(1, 7)), *((f"D{k:02d}", 1000, 1000 + 14 * k) for k in range(1, 7)))["tabela"]
        self.assertEqual([x[0] for x in many], ["C06", "C05", "C04", "C03", "D03", "D04", "D05", "D06"], "as oito que mais mudaram: 84, 70, 60, 56, 50, 42, 40 e 30")

    def test_the_hours(self):
        hours = {"meses": [{"mes": "2026-05", "horas": 150}, {"mes": "2026-06", "horas": 90, "previsao": 160}], "sinal": "neutro", "estimativa": 155, "valor": 50, "previsao": 160, "fonte": "media", "para": "2026-07", "dif_h": 5, "dif_valor": 250}
        g = self.blocks(horas=hours)["horas"]["desenho"]
        _, at = scale(g)
        self.assertEqual((self.names(g), [(b[5], b[7]) for b in of(g, "ret")]), ([("mai", "mut"), ("jun", "txt")], [("a", 1), ("a", 1), ("a", 0.45)]))
        self.near([of(g, "ret")[2][2], of(g, "ret")[2][2] + of(g, "ret")[2][4]], [at(160), at(90)])

    def test_the_cards(self):
        bills = [{"mes": f"2026-0{m}", "total": 100 * m} for m in range(2, 8)]
        card = lambda pct: {"id": f"k{pct}", "nome": "Banco Sol", "pct": pct, "usado": 10, "limite": 100, "faturas": bills}  # noqa: E731
        usage = {"meses": {"2026-05": {"k70": {"pct": 50}}, "2026-06": {"k70": {"pct": 71}}}}
        b = self.blocks(usage, cartoes={"cartoes": [card(70), card(71), card(0), card(None)], "pior": 71, "linha": 70, "sinal": "ruim"})["cartoes"]
        self.assertEqual([c["anel"] and [f[6] for f in of(c["anel"], "anel")][1:] for c in b["aneis"]], [["a"], ["ruim"], [], None])
        g = b["aneis"][0]["faturas"]
        self.assertEqual(self.names(g), [("fev", "mut"), ("mar", "mut"), ("abr", "mut"), ("mai", "mut"), ("jun", "txt"), ("jul", "mut")], "a de agora em destaque")
        self.assertEqual([x[7] for x in of(g, "ret")], [1, 1, 1, 1, 1, 0.45], "e a que vem, prevista")
        history = b["aneis"][0]["historico"]
        self.assertEqual((self.names(history), [d[4] for d in of(history, "cir")]), ([("mai", "mut"), ("jun", "mut")], ["a", "ruim"]))
        self.assertEqual(self.blocks(cartoes={"cartoes": [card(None)], "pior": None, "linha": 70, "sinal": "neutro"})["cartoes"]["texto"], "Cadastre o limite em Bancos para ver o uso")

    def test_the_balance_and_the_net_worth(self):
        with mock.patch.object(G, "month_cash", lambda d, today: {"mes": "2026-06", "fim": -5, "sinal": "ruim", "texto": "x"}):
            g = G.balance_block({}, None, {"2026-04": 10, "2026-05": 0}, W=360, letter=12)["desenho"]
        self.assertEqual((self.names(g), [d[4] for d in of(g, "cir")]), ([("abr", "mut"), ("mai", "mut"), ("jun", "mut")], ["a", "a", "ruim"]))
        g = G.evolution_block({"historico": [{"d": "2026-05-31", "meu": 100}, {"d": "2026-06-10", "meu": 120}]}, W=360, letter=12)["desenho"]
        self.assertEqual(self.names(g), [("mai", "mut"), ("jun", "mut")])


if __name__ == "__main__":
    unittest.main()
