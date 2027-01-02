"""O ano da casa (services/year_correria.py) no limite: o número torto que um módulo manda, a ronda do ano, quem entra na lista e o PDF em duas colunas, conferido pelo que se desenha."""
import unittest
import unittest.mock as mock
from datetime import date, datetime

from services import year_correria as Y
from tests import test_report_drawing as D
from tests import test_year as T

APP = {"app": "resolvia", "nome": "ResolvIA"}
LEFT, RIGHT = D.LEFT, D.RIGHT
WIDE = (RIGHT - LEFT - 14) / 2  # a largura de uma coluna, com 14 entre as duas


class TheYear(unittest.TestCase):
    def test_which_year(self):
        today = date(2026, 12, 26)
        self.assertEqual([Y.check(v, today) for v in (None, "", 2000, "2000", 2026)], [2026, 2026, 2000, 2000, 2026])
        for v in (1999, 2027, "26", "abc", True):
            self.assertRaises(ValueError, Y.check, v, today)

    def test_what_a_module_sends(self):
        """Só número inteiro de zero para cima conta; o um conta, o «verdadeiro» e o texto não."""
        for n, good in ((0, True), (1, True), (-1, False), (True, False), ("5", False), (1.5, False), (None, False)):
            self.assertEqual(Y.clear({"ano": 2026, "feito": {"n": n, "um": "a", "muitos": "b"}}, APP, 2026) is not None, good, n)
        c = Y.clear({"ano": 2026, "feito": {"n": 3, "um": "a", "muitos": "b"}, "pessoas": {"Ana": 2, "Beto": "9", "Davi": 0, "": 5, "Caio": 1}, "meses": {"2026-01": 1, "2026-02": "9", "2026-03": True, "2026-04": 2}}, APP, 2026)
        self.assertEqual((c["pessoas"], c["meses"][:4], c["campeao"]), ([["Ana", 2], ["Caio", 1]], [1, 0, 0, 2], ["abril", 2]))

    def test_the_round_of_the_year(self):
        """A mais feita, com mais de um tipo de ronda; no empate, a primeira pelo nome. Uma ronda sem data não conta."""
        row = lambda kind, day="2026-05-01", **k: {"ronda": kind, "em": day, **k}  # noqa: E731
        more = lambda *rows, names=None: Y.own(rows, names or {}, 2026, date(2026, 12, 26))["mais"]  # noqa: E731
        self.assertEqual(more(row("casa"), row("casa")), [])
        self.assertEqual(more(row("casa"), row("casa"), row("noite"), names={"casa": "Ronda da casa"}), ["A ronda do ano foi Ronda da casa: 2 vezes."])
        self.assertEqual([more(row("b"), row("a")), more(row("a"), row("b"), names={"a": "Zelo", "b": "Aurora"}), more(row("a"), row("b"), names={"b": "Aurora"})], [[f"A ronda do ano foi {n}: 1 vez."] for n in ("a", "Aurora", "Aurora")])
        r = Y.own([row("casa", "2026-05-01T10:00"), {"ronda": "casa"}], {}, 2026, date(2026, 12, 26))
        self.assertEqual((r["feito"]["n"], r["desde"]), (1, "2026-01-01"))
        self.assertEqual(Y.own([row("casa", "2026-05-01T10:00")], {}, 2026, date(2026, 12, 26))["desde"], "2026-05-01")

    def test_who_has_a_card(self):
        """Com número, com uma frase ou com dinheiro; sem nada disso, vai para os vazios. «O ano de antes» só quando um conta desde janeiro."""
        made = lambda n, **k: {**T.of_year(n), "mais": [], "desde": "2026-03-01", **k}  # noqa: E731
        _, y = T.the_year(resolvia=(T.FIELDS, made(5)), gerencia=(T.FIELDS, made(0, mais=["Uma frase."])), memoria=(T.FIELDS, made(0)), odisseia=(T.FIELDS, made(0, dinheiro=["R$ 10"])))
        r = y.all_items(2026)
        self.assertEqual(([c["nome"] for c in r["apps"]], r["vazios"], r["antes"]), (["ResolvIA", "GerencIA", "OdisseIA"], ["MemorIA"], False))
        _, y = T.the_year(resolvia=(T.FIELDS, made(5)), gerencia=(T.FIELDS, made(5, desde="2026-01-01")))
        self.assertTrue(y.all_items(2026)["antes"])

    def test_since_when(self):
        """Só se diz desde quando se ele não conta do começo do ano."""
        for since, said in (("2026-03-05", ["Contado desde 05/03/2026."]), ("2026-01-01", []), ("", [])):
            self.assertEqual([t for k, t in Y.rows({"mais": [], "dinheiro": [], "pessoas": [], "desde": since})], said)


def card(n=12, months=(), lines=0, name="ResolvIA", **k):
    return {"app": "resolvia", "nome": name, "n": n, "unidade": "tarefas feitas", "meses": [*months, *[0] * (12 - len(months))], "pessoas": [], "mais": [f"Uma frase sobre o ano número {i}." for i in range(lines)], "dinheiro": [], "desde": "", **k}


class ThePaper(D.Base):
    TOP = 130

    def draw(self, *cards, top=TOP):
        with mock.patch.object(Y.pdf, "Document", D.Drawing), mock.patch.object(Y.report, "top_edge", lambda *a: top), mock.patch.object(Y.pdf_parts, "foot"):
            Y.generate_pdf({"ano": 2026, "apps": list(cards)}, D.COLOR, datetime(2026, 12, 26, 10, 0))
        return D.Drawing.last

    def test_the_cards_in_two_columns(self):
        """Duas colunas iguais, com 14 entre elas; cada cartão vai para a que está mais curta, e a folha nova começa do alto."""
        cards = [card(name=f"Módulo{i}IA", months=[3, 5, 1] if i % 2 else [4], lines=i % 4, pessoas=[["Ana", 5], ["Beto", 3]] if i % 3 else []) for i in range(23)]
        for top in (130, 200, 400, 600):
            doc = self.draw(*cards, top=top)
            self.check(doc, 60)
            self.assertEqual(len(doc.found("card")), 23)
            self.assertGreater(len(doc.pages), 2)
            for n, page in enumerate(doc.pages):
                low = [top if n == 0 else LEFT + 26] * 2
                for c in (x for x in page if x["kind"] == "card"):
                    column = 0 if low[0] <= low[1] else 1
                    self.near((c["left"], c["right"] - c["left"], c["top"]), (LEFT + column * (WIDE + 14), WIDE, low[column]))
                    low[column] = c["bottom"] + 14
            for page in doc.pages[1:]:
                self.assertEqual((page[0]["text"], page[0]["left"]), ("O ano da casa · 2026 · CorrerIA", LEFT))

    def test_inside_a_card(self):
        """O ícone e o nome em cima, com o IA mais escuro; o número e o que ele conta na mesma linha; e o texto embaixo, sem sobra nem falta."""
        doc = self.draw(card(1234, [3, 6], 2))
        (box,), (icon,) = doc.found("card"), doc.found("icon")
        name, ia, number, unit, first, second = (doc.says(t) for t in ("Resolv", "IA", "1.234", "tarefas feitas", "Uma frase sobre o ano número 0.", "Uma frase sobre o ano número 1."))
        self.near((icon["left"], number["left"], first["left"]), (box["left"] + 14,) * 3)
        self.near(icon["color"] + icon["background"] + ia["color"], D.DARK + D.LIGHT + D.DARK)
        self.near((ia["left"], ia["base"], unit["base"]), (name["right"], name["base"], number["base"]))
        self.assertTrue(icon["right"] + 3 < name["left"] < icon["right"] + 10 and icon["top"] < name["top"] and name["bottom"] < icon["bottom"])
        self.assertTrue(number["right"] + 3 < unit["left"] < number["right"] + 10)
        self.near(second["base"] - first["base"], 13.5)
        self.assertTrue(6 < box["bottom"] - second["bottom"] < 16, "a sobra embaixo")

    def test_the_months(self):
        """Doze barras iguais com a letra embaixo, no meio de cada uma; a altura é a conta do mês, e o mês sem nada é um risco."""
        doc = self.draw(card(40, [30, 15, 0, 1]))
        (box,), bars = doc.found("card"), doc.found("bar")
        self.assertEqual(len(bars), 12)
        self.near((bars[0]["left"], bars[-1]["right"]), (box["left"] + 14, box["right"] - 14))
        for a, b in zip(bars, bars[1:]):
            self.near((b["left"] - a["right"], b["right"] - b["left"], b["bottom"]), (4, a["right"] - a["left"], a["bottom"]))
        self.near(tuple(b["bottom"] - b["top"] for b in bars[:5]), (30, 15, 1, 2, 1))
        self.near(bars[0]["color"] + bars[1]["color"], D.RGB + D.RGB)
        self.assertNotEqual(bars[2]["color"], bars[0]["color"])
        letters = [x for x in doc.found("text") if len(x["text"]) == 1]
        self.assertEqual("".join(x["text"] for x in letters), "JFMAMJJASOND")
        for letter, bar in zip(letters, bars):
            self.near(letter["left"] + letter["right"], bar["left"] + bar["right"])
            self.assertTrue(bar["bottom"] + 2 < letter["top"] < bar["bottom"] + 8)
            self.assertLessEqual(bar["radius"], (bar["bottom"] - bar["top"]) / 2 + 0.01)
        self.assertGreater(doc.says("40")["left"], LEFT)
        self.assertTrue(doc.says("40")["bottom"] < bars[0]["top"])

    def test_when_the_months_appear(self):
        """Com um mês só não há o que comparar; com dois, sim."""
        self.assertEqual([len(self.draw(card(5, months)).found("bar")) for months in ([], [5], [5, 1])], [0, 0, 12])

    def test_a_year_with_nothing(self):
        doc = self.draw()
        self.near(doc.says("Nada registrado em 2026.")["left"], LEFT)
        self.assertGreaterEqual(doc.says("Nada registrado em 2026.")["top"], self.TOP)
        self.check(doc)

    def test_a_long_sentence(self):
        """A frase comprida quebra antes da borda do cartão, e usa a largura toda dele."""
        doc = self.draw(card(5, mais=[D.LONG + " " + D.LONG]))
        self.check(doc)
        (box,) = doc.found("card")
        self.assertGreater(max(x["right"] for x in doc.found("text")), box["right"] - 60)


if __name__ == "__main__":
    unittest.main()
