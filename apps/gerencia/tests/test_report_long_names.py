"""Os três Relatórios em PDF com um nome e um número maiores que o lugar: cada um é cortado dentro do cartão dele, e o resto fica onde estava. Casa inventada."""
import unittest
from datetime import date, datetime
from unittest import mock

from tests.base import import_server
from tests.pdf_measure import at, drawn
S = import_server()
from reports import charts as chart_report, opportunities, wealth  # noqa: E402
from tests.test_report_goals_rows import home  # noqa: E402
from tests.test_report_measures import LONG, full_house  # noqa: E402
from services.chosen_cards import REL_CARDS  # noqa: E402

TODAY, NOW = date(2026, 12, 13), datetime(2026, 12, 13, 10, 30)


class LongNames(unittest.TestCase):
    def cards(self, pieces, n):
        """Os cartões de número: o ícone, o nome ao lado dele e o número embaixo, com doze pontos de folga dos lados."""
        boxes = [p for p in pieces if p.kind == "rect" and p.h == 62]
        self.assertEqual(len(boxes), n)
        for b in boxes:
            inside = [p for p in pieces if p.page == b.page and p is not b and b.x <= p.x < b.r and b.y <= p.y < b.b]
            icon, name, number = (next(p for p in inside if p.kind == "icon"), *sorted((p for p in inside if p.kind == "text"), key=lambda p: p.base))
            self.assertEqual([round(v, 3) for v in (icon.x - b.x, icon.y - b.y, icon.r - icon.x, name.x - b.x, name.base - b.y, name.size, number.x - b.x, number.base - b.y, number.size)], [12, 9, 17, 35, 21, 8.5, 12, 49, 15], at(b))
            self.assertEqual((name.bold, number.bold), (False, True))
            for p in (name, number):
                self.assertTrue(p.text.endswith("…"), p.text)
                self.assertTrue(b.r - 24 <= p.r <= b.r - 12 + 0.01, f"{at(p)} passa de {b.r:.1f}")

    def test_the_numbers_of_each_report(self):
        (d, usage), (goals, ins) = full_house(), home(TODAY)
        for module, what, make, value in ((chart_report, "report_charts_data", lambda: chart_report.generate_charts_report_pdf(d, usage), "R$ 1" + "0" * 120), (opportunities, "ob_report_data", lambda: opportunities.generate_ob_report_pdf(goals, inputs_data=ins), "R$ 1" + "0" * 120),
                                          (wealth, "report_data", lambda: wealth.generate_report_pdf(d, None), 10 ** 99)):
            original, seen = getattr(module, what), []

            def longer(*a, original=original, seen=seen, value=value, **k):
                r = original(*a, **k, now=NOW)
                r["resumo"] = [(LONG * 4, value) for _ in r["resumo"]]
                seen.append(len(r["resumo"]))
                return r
            with mock.patch.object(module, what, longer):
                self.cards([p for p in drawn(make) if p.part == ""], seen[-1])

    def test_the_name_of_a_card_in_the_charts(self):
        """O nome do cartão ao lado do anel acaba quatro pontos antes do fim da coluna."""
        d, usage = full_house()
        for bank in d["bancos"]:
            bank["nome"] = LONG
        pieces = drawn(lambda: chart_report.generate_charts_report_pdf(d, usage))
        column = (pieces[0].sheet[0] - 72 - 24) / 2
        names = [p for p in pieces if p.kind == "text" and p.size == 10.5 and p.bold and p.text.startswith(LONG[:10])]
        self.assertTrue(names)
        for p in names:
            start = 36 if p.x < 36 + column else 36 + column + 24
            self.assertEqual(round(p.x - start, 3), 76)
            self.assertTrue(p.text.endswith("…") and column - 20 <= p.r - start <= column - 4 + 0.01, at(p))

    def test_the_tax_and_the_hours(self):
        """No imposto, o nome e a observação acabam antes do valor; nas horas, a observação acaba seis pontos antes do fim da coluna."""
        d, usage = full_house()
        with mock.patch.object(chart_report.income_tax, "rows", lambda ir: [("pessoa", LONG, LONG, "R$ 5,00"), ("item", LONG, LONG, "R$ 5,00")]):
            pieces = [p for p in drawn(lambda: chart_report.generate_charts_report_pdf(d, usage, True, 2026)) if p.part == ""]
        values = [p for p in pieces if p.text == "R$ 5,00"]
        self.assertEqual(len(values), 2)
        for v in values:
            left = v.r + 4 - (pieces[0].sheet[0] - 96) / 2
            for p in (p for p in pieces if p.kind == "text" and p.page == v.page and p.text.startswith(LONG[:10]) and abs(p.base - v.base) < 11 and left <= p.x < v.r):
                self.assertEqual(round(p.x - left, 3), 4)
                self.assertTrue(p.text.endswith("…") and v.r - 110 <= p.r <= v.r - 82 + 0.01, at(p))

    def changed(self, change, d, usage=None, *ids):
        """O corpo do Relatório dos Gráficos com os dados mudados por change(r), só com os cartões ids, nesta ordem."""
        original = chart_report.report_charts_data
        d["ajustes"] |= {"relatorio_ordem": list(ids), "relatorio_ocultos": [x for x in REL_CARDS["graficos"] if x not in ids]}

        def other(*a, **k):
            r = original(*a, **{**k, "today": TODAY, "now": NOW})
            change(r)
            return r
        with mock.patch.object(chart_report, "report_charts_data", other):
            return [p for p in drawn(lambda: chart_report.generate_charts_report_pdf(d, usage, True)) if p.part == ""]

    def room(self, body):
        """O espaço entre o fim do cartão e os números de baixo."""
        first = next(p for p in body if p.kind == "rect" and p.h == 62)
        return first.y - max(p.b for p in body if p.page == first.page and p.b <= first.y and p.size != 9)

    def test_the_room_below_the_cards_and_a_long_sentence(self):
        d, _ = full_house()
        cards = [c for b in d["bancos"] for c in b["contas"] if c.get("cartao")]
        for c in cards[1:]:
            c["cartao"] = False
        self.assertTrue(26 <= self.room(self.changed(lambda r: None, d, None, "cartoes", "g_resumo")) <= 36)

        def talk(r):
            next(b for b in r["blocos"] if b["id"] == "saldo" or b["id"] == "renda")["texto"] = LONG * 3
        self.assertTrue(26 <= self.room(self.changed(talk, full_house()[0], None, "renda", "g_resumo")) <= 36, "com quatro linhas de texto")

    def test_the_sentence_of_a_chart_with_nothing(self):
        """Embaixo da linha do título, e não em cima dela."""
        def nothing(r):
            b = next(b for b in r["blocos"] if b["id"] == "renda")
            b.update(vazio="O gráfico aparece depois", texto="", nota="")
        body = self.changed(nothing, full_house()[0], None, "renda", "saldo")
        said = next(p for p in body if p.text == "O gráfico aparece depois")
        line = next(p for p in body if p.kind == "row" and p.page == said.page and p.x == said.x)
        self.assertEqual(round(said.base - line.y, 2), 24)

    def test_the_note_of_an_hour(self):
        d, _ = full_house()
        for h in d["horas"]:
            h["obs"] = LONG
        body = self.changed(lambda r: None, d, None, "apontamento")
        notes = [p for p in body if p.text.startswith(LONG[:6])]
        wide = (body[0].sheet[0] - 96) / 2
        self.assertEqual(len(notes), 44)
        for p in notes:
            end = 36 + wide if p.x < 36 + wide else 60 + 2 * wide
            self.assertTrue(p.text.endswith("…") and p.r <= end - 6 + 0.01, at(p))

    def test_one_benefit_out_or_two(self):
        for n, said in ((1, "1 benefício encerrado ficou de fora: vencido,"), (2, "2 benefícios encerrados ficaram de fora: vencidos,")):
            d = S.empty()
            d["beneficios"] = [{"id": "ok", "nome": "Sala", "tipo": "vantagem"}] + [{"id": f"b{k}", "nome": "Vale", "tipo": "contagem", "total": 2, "renova": "nunca", "desde": "2025-01-01", "validade": "2025-06-01"} for k in range(n)]
            notes = " ".join(opportunities.ob_report_data(d, "tudo", inputs_data={}, now=NOW)["notas"])
            self.assertIn(said, notes)


if __name__ == "__main__":
    unittest.main()
