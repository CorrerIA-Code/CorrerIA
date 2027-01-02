"""O Relatório em PDF, medido: os Gráficos, o Financeiro e as Oportunidades. Nada sai da folha, nenhum texto cai em cima de outro, as colunas não se
misturam, e as formas dos gráficos têm o tamanho do número. Casa inventada."""
import functools
import math
import unittest
from datetime import date, datetime
from unittest import mock

from tests import house_charts
from tests.base import import_server
from tests.pdf_measure import Measured, at, drawn, fits
S = import_server()
from reports import charts as chart_report, common  # noqa: E402
from services import chart_output  # noqa: E402
from services.chosen_cards import REL_CARDS  # noqa: E402
from shared import pdf  # noqa: E402

TODAY, NOW = date(2026, 12, 13), datetime(2026, 12, 13, 10, 30)
LONG = "Uma coisa com um nome bem comprido, que não cabe na linha e tem de ser cortada antes de chegar ao número do lado direito"


def home(**settings):
    d = S.empty()
    d.update(house_charts.all_lists())
    d["ajustes"] = {**d["ajustes"], **house_charts.SETTINGS, **settings}
    return d


def charts_pdf(d, usage=None, **options):
    """O Relatório › Gráficos de 13/12/2026."""
    with mock.patch.object(chart_report, "report_charts_data", functools.partial(chart_report.report_charts_data, today=TODAY, now=NOW)):
        return drawn(lambda: chart_report.generate_charts_report_pdf(d, usage, **options))


def full_house():
    """Com dois cartões, as horas de dois meses com observação comprida, e o imposto de duas pessoas."""
    d = home(hora_on=True, hora_fixo="r-sal", hora_valor=50)
    d["horas"] = [{"id": f"h{k}", "data": f"2026-{11 + k // 22}-{1 + k % 22:02d}", "horas": 6, "ini": "08:00", "fim": "15:00", "pausa": 60, "obs": LONG} for k in range(44)]
    d["lancamentos"] += [house_charts.l(f"ir{k}", "despesa", LONG if k % 3 else f"Consulta {k}", 100 + k, f"2026-{1 + k % 11:02d}-10", "c-saude") | {"ir": {"quem": "Ana" if k % 2 else "Beto", "doc": "00002220202" if k % 4 == 0 else "", "volta": 10}}
                         for k in range(40)]
    return d, {"meses": {"2026-11": {"k-lua": {"pct": 72.0}}, "2026-12": {"k-lua": {"pct": 76.7}}}}


class TheShapes(unittest.TestCase):
    """As formas de um gráfico no papel, com o canto em (100, 50) e o dobro do tamanho."""

    def shapes(self, *forms, scale=2):
        out = []

        def make():
            doc = pdf.Document("x")
            chart_output.no_pdf(doc, {"w": 50, "h": 50, "formas": forms}, 100, 50, "#b99bff", "x", scale)
        for p in drawn(make):
            out += p.inside if p.kind == "figure" else []
        return out

    def near(self, got, want, places=4):
        for a, b in zip(got, want, strict=True):
            self.assertAlmostEqual(a, b, places)

    def test_a_line(self):
        p, = self.shapes(("lin", 1, 2, 4, 6, "ruim", 1.5, False))
        self.near([*p.points[0], *p.points[1], p.esp], [102, 54, 108, 62, 2.4])
        self.near(p.color, [0xcf / 255, 0x22 / 255, 0x2e / 255])

    def test_a_dashed_line_goes_to_the_end(self):
        """De (0, 0) a (12, 16) são 20: traços de 5 com espaços de 4, e o último acaba no fim: 0 a 5, 9 a 14 e 18 a 20."""
        ps = self.shapes(("lin", 0, 0, 12, 16, "a", 1, True))
        self.assertEqual(len(ps), 3)
        for p, (start, end) in zip(ps, ((0, 5), (9, 14), (18, 20))):
            self.near([*p.points[0], *p.points[1]], [100 + 1.2 * start, 50 + 1.6 * start, 100 + 1.2 * end, 50 + 1.6 * end])
            self.near([p.esp], [1.6])
        self.near(ps[0].color, [0xb9 / 255, 0x9b / 255, 1])
        self.near([x for p in self.shapes(("lin", 5, 5, 5, 5, "a", 1, True)) for x in p.points[0]], [110, 60])

    def test_a_number_with_paper_behind(self):
        paper, text = self.shapes(("txt", 10, 20, "1,2 mil", 12, "txt", "centro", True, True))
        self.near([text.size, text.base, (text.x + text.r) / 2], [22.08, 90, 120])
        self.near([(paper.x + paper.r) / 2, paper.w - (text.r - text.x), paper.y, paper.h], [120, 3, 90 - 18.24, 22.08])
        self.assertTrue(paper.x < text.x and paper.r > text.r and paper.color == (1, 1, 1))
        self.assertEqual([p.kind for p in self.shapes(("txt", 10, 20, "1", 12, "txt", "centro", True))], ["text"])

    def test_a_bar_lighter_by_its_opacity(self):
        p, = self.shapes(("ret", 3, 4, 10, 20, "#ff3300", 2, 0.25))
        self.near([p.x, p.y, p.w, p.h, p.radius, *p.color], [106, 58, 20, 40, 4, 1, 0.8, 0.75])

    def test_a_path_of_many_points(self):
        ps = self.shapes(("cam", [(0, 0), (5, 10), (15, 5)], "bom", 2))
        self.assertEqual([p.points for p in ps], [[(100, 50), (110, 70)], [(110, 70), (130, 60)]])
        self.near([p.esp for p in ps], [4, 4])

    def test_a_dot_is_round(self):
        p, = self.shapes(("cir", 20, 10, 3, "fixos"))
        self.assertEqual(len(set((round(x, 3), round(y, 3)) for x, y in p.points)), 16)
        for x, y in p.points:
            self.assertAlmostEqual(math.hypot(x - 140, y - 70), 6, 4)
        self.near([p.x, p.r, p.y, p.b], [134, 146, 64, 76])

    def test_a_ring_has_the_size_of_its_number(self):
        """O anel de raio 15 e 4 de grossura: de 13 a 17, do alto para a direita, com a área da parte dele."""
        for pct in (5, 25, 50, 76.7, 100):
            p, = self.shapes(("anel", 20, 20, 15, 4, pct, "a"))
            radii = [math.hypot(x - 140, y - 90) for x, y in p.points]
            half = len(radii) // 2
            self.near(radii, [34] * half + [26] * half, 3)
            self.near(p.points[0], (140, 90 - 34), 3)
            self.near(p.points[-1], (140, 90 - 26), 3)
            turn = 2 * math.pi * pct / 100
            self.near(p.points[half - 1], (140 + 34 * math.sin(turn), 90 - 34 * math.cos(turn)), 3)
            area = abs(sum(a * d - b * c for (a, b), (c, d) in zip(p.points, p.points[1:] + p.points[:1]))) / 2
            self.assertAlmostEqual(area / (math.pi * (34 ** 2 - 26 ** 2)), pct / 100, 2)
            steps = [math.dist(a, b) for a, b in zip(p.points[: half - 1], p.points[1:half])]
            self.assertLess(max(steps), 34 * 2 * math.pi / 50 if pct > 20 else 3, "redondo, e não quadrado")
            self.assertAlmostEqual(min(steps), max(steps), 3)


class TheCharts(Measured):
    def columns(self, everything):
        """O corpo medido, em duas colunas de 372,9 pontos com 24 no meio; fora delas, só o nome da folha e os números."""
        body = self.measure(everything)
        width = everything[0].sheet[0]
        wide = (width - 72 - 24) / 2
        for p in body:
            if p.text != "Relatório · GerencIA" and not (p.kind == "rect" and p.h == 62) and not any(c.kind == "rect" and c.h == 62 and fits(p, c) for c in body):
                left = p.x < 36 + wide
                self.assertTrue(p.r <= 36 + wide + 0.6 if left else p.x >= 36 + wide + 24 - 0.6, "no meio das colunas: " + at(p))
        return body

    def app_color(self, everything):
        """A cor do app: a da faixa no alto da primeira folha."""
        return next(p.color for p in everything if p.part == "top" and p.kind == "rect" and p.w == 5)

    def heads(self, body):
        """Os títulos, com o ícone e a linha de cada um."""
        out = [p for p in body if p.kind == "text" and p.size == 12.5]
        for t in out:
            icon = next(p for p in body if p.kind == "icon" and p.page == t.page and abs(p.x - (t.x - 25)) < 0.1 and abs(p.y - (t.base - 13)) < 0.1)
            line = next(p for p in body if p.kind == "row" and p.page == t.page and abs(p.x - icon.x) < 0.1 and abs(p.y - (t.base + 6)) < 0.1)
            self.assertEqual((icon.r - icon.x, round(line.r - line.x, 2)), (18, round((t.sheet[0] - 96) / 2, 2)), t.text)
        return out

    def test_the_whole_house(self):
        d, usage = full_house()
        body = self.columns(charts_pdf(d, usage, with_hours=True, tax_year=2026))
        names = [t.text for t in self.heads(body)]
        for name in ("Renda comprometida", "Fluxo de caixa mensal", "Saldo em caixa", "Evolução do patrimônio", "Horas de novembro de 2026", "Horas de dezembro de 2026", "Imposto de renda 2027", "Cartões"):
            self.assertIn(name, names)
        self.assertGreater(len([1 for p in body if p.kind == "figure"]), 6)

    def only(self, *ids, house=None, usage=None, **options):
        """Só estes cartões, nesta ordem."""
        d = house or full_house()[0]
        d["ajustes"] |= {"relatorio_ordem": list(ids), "relatorio_ocultos": [x for x in REL_CARDS["graficos"] if x not in ids]}
        return charts_pdf(d, usage, **{"with_hours": True, "tax_year": 2026, **options})

    def test_the_room_below_each_one(self):
        """Entre o fim de um cartão e os números de baixo ficam uns 30 pontos (10 numa tabela), nem mais (um buraco) nem menos (em cima)."""
        ids, seen = REL_CARDS["graficos"][1:], []
        for name in ids:
            body = self.columns(self.only(name, "g_resumo", usage=full_house()[1]))
            boxes = [p for p in body if p.kind == "rect" and p.h == 62]
            above = [p for p in body if p.page == boxes[0].page and p.text != "Relatório · GerencIA" and not any(fits(p, c) for c in boxes)]
            if above:
                seen.append(name)
                room = boxes[0].y - max(p.b for p in above)
                self.assertTrue((6 if name in ("fluxo", "imposto", "apontamento") else 26) <= room <= 36, f"{name}: {room:.1f}")
        self.assertTrue({"renda", "subiu", "sobra", "horas", "fluxo", "saldo", "evolucao"} <= set(seen), seen)

    def test_every_neighbor_fits(self):
        ids = list(REL_CARDS["graficos"])
        for k in range(len(ids)):
            self.columns(self.only(*ids[k:], *ids[:k], usage=full_house()[1]))

    def test_the_numbers(self):
        everything = charts_pdf(*full_house())
        boxes = [p for p in everything if p.kind == "rect" and p.h == 62]
        color, line = self.app_color(everything), common.PDF_LIN
        self.assertEqual(len(boxes), 5)
        for k, c in enumerate(boxes):
            self.assertAlmostEqual(c.x, 36 + k * (c.w + 10), 2)
            icon, name, value = (next(p for p in everything if p is not c and p.kind == kind and p.size == size and fits(p, c)) for kind, size in (("icon", 0), ("text", 8.5), ("text", 15)))
            self.assertTrue(icon.r < name.x and abs((icon.y + icon.b) / 2 - (name.y + name.b) / 2) < 3, "o ícone do lado do nome, na mesma altura")
            self.assertTrue(value.y > icon.b and value.y > name.b and abs(value.x - icon.x) < 2, "e o número embaixo, na margem do ícone")
            share = (0.45, 0.12, 0.24) if k == 0 else (None, None, 0.14)
            tint = lambda a: tuple(round(1 - a * (1 - x), 4) for x in color)  # noqa: E731
            self.assertEqual(tuple(round(x, 4) for x in icon.color), tint(share[2]))
            self.assertEqual((tuple(round(x, 4) for x in c.border), c.color and tuple(round(x, 4) for x in c.color)), (tint(share[0]), tint(share[1])) if k == 0 else (tuple(round(x, 4) for x in line), None), "só o primeiro na cor do app")
        self.assertAlmostEqual(boxes[-1].r, boxes[0].sheet[0] - 36, 2, "o último acaba na margem")

    def test_the_signal_and_the_legend_have_their_colors(self):
        everything = charts_pdf(*full_house())
        words = {p.text: p.color for p in everything if p.text in ("Atenção", "Bom")}
        self.assertEqual(words, {"Atenção": pdf.rgb_color("#cf222e"), "Bom": pdf.rgb_color("#1a7f37")})
        legend = {}
        for c in (p for p in everything if p.kind == "rect" and p.h == 8 and p.w == 8):
            t = next(t for t in everything if t.page == c.page and t.size == 8.5 and 0 < t.x - c.r < 8 and t.y < c.b and c.y < t.b)
            self.assertLess(abs((t.y + t.b) / 2 - (c.y + c.b) / 2), 3, t.text)
            legend[t.text] = tuple(round(x, 3) for x in c.color)
        own = self.app_color(everything)
        want = {"Fixos": "#62B5FF", "Parcelas": "#FFA23E", "Assinaturas": "#B99BFF", "Subiu": "#cf222e", "Subiu pouco": "#5b6573", "Caiu": "#1a7f37"}
        self.assertEqual({k: legend[k] for k in want}, {k: tuple(round(x, 3) for x in pdf.rgb_color(h)) for k, h in want.items()})
        self.assertEqual((legend["Horas"], legend["Previsão"]), (tuple(round(x, 3) for x in own), tuple(round(1 - 0.45 * (1 - x), 3) for x in own)), "a parte prevista, mais clara")

    def test_the_card_ring_has_its_name_beside_it(self):
        everything = self.only("cartoes", usage=full_house()[1])
        ring, bills = [p for p in everything if p.kind == "figure"][:2]
        name, used = (next(p for p in everything if p.size == s and p.x > ring.r and p.y > ring.y) for s in (10.5, 9))
        self.assertTrue(ring.y < name.y < name.b <= used.y < used.b < ring.b, "o nome em cima do uso, os dois na altura do anel")
        self.assertLess(name.x - ring.r, 14)
        self.assertEqual((name.x, 4 < bills.y - ring.b < 14), (used.x, True))

    def test_the_tax_of_any_size(self):
        """De 1 a 60 gastos: nenhum se perde, o valor fica na linha do nome, e a nota vai uma vez, no fim."""
        for n in range(1, 61, 3):
            d = home()
            d["lancamentos"] = [house_charts.l(f"ir{k}", "despesa", f"Consulta {chr(97 + k // 26)}{chr(97 + k % 26)} {LONG if k % 5 == 0 else ''}", 100 + k, f"2026-{1 + k % 11:02d}-10", "c-saude")
                                | {"ir": {"quem": "Ana" if k % 2 else "Beto", "doc": ""}} for k in range(n)]
            body = self.columns(self.only("imposto", house=d))
            texts = [p for p in body if p.kind == "text"]
            values = [p for p in texts if p.text.startswith("R$") and p.align == "direita"]
            names = [next(t for t in texts if t.page == v.page and abs(t.base - v.base) < 0.1 and t is not v and t.r < v.x and v.r - t.x < 380) for v in values]
            self.assertEqual(sum(1 for t in names if t.text.startswith("Consulta")), n)
            heads = [t for t in names if t.bold]
            self.assertTrue(all(t.size == 10.5 for t in heads) and {t.text for t in heads} == ({"Ana", "Beto"} if n > 1 else {"Beto"}), [t.text for t in heads])
            notes = [p for p in body if p.text.startswith("Os gastos de 2026")]
            last = max((p for p in body if p.size in (8, 9, 10.5)), key=lambda p: (p.page, p.x > 400, p.y))
            self.assertEqual(len(notes), 1)
            self.assertEqual((notes[0].page, notes[0].x < 400), (last.page, last.x < 400), "a nota embaixo da última linha")

    def test_the_hours_of_any_size(self):
        for n in (1, 20, 21, 22, 23, 24, 25, 30, 48):
            d = full_house()[0]
            d["horas"] = [{"id": f"h{k}", "data": f"2026-11-{1 + k % 30:02d}", "horas": 1, "obs": LONG, "ini": "08:00", "fim": "10:00", "pausa": 60} for k in range(n)]
            body = self.columns(self.only("apontamento", house=d))
            self.assertEqual(sum(1 for p in body if p.text == "1 h"), n)
            self.assertEqual(sum(1 for p in body if p.text.startswith("Total: ")), 1)
            self.assertEqual([p.text for p in self.heads(body)], ["Horas de novembro de 2026"] + ["Horas de novembro de 2026 (continuação)"] * (len([p for p in body if p.text == "Dia"]) - 1))

    def test_the_new_home_and_the_one_that_hid_everything(self):
        new = self.measure(charts_pdf(S.empty()))
        text = next(p for p in new if p.text == chart_report.CHART_EMPTY)
        self.assertGreater(text.y - max(p.b for p in new if p is not text), 4)
        nothing = self.measure(self.only())
        self.assertEqual([p.text for p in nothing if p.kind == "text"], [chart_report.wealth.NO_CARDS])
        self.assertNotIn(chart_report.CHART_EMPTY, [p.text for p in charts_pdf(*full_house())])
        d = S.empty()
        d["lancamentos"] = [house_charts.l("a", "despesa", "Mercado Sol", 40, "2026-12-03", "c-compras")]
        self.columns(charts_pdf(d))


class ThePage(unittest.TestCase):
    """A mesma coisa na tela."""

    def test_the_colors_of_the_legend(self):
        self.assertEqual([chart_report._legend_color(c) for c in ("a", "ruim", "fixos", "#123456", "fixos~")],
                         ["var(--a)", "var(--poor-tone)", "#62B5FF", "#123456", "color-mix(in srgb,#62B5FF 45%,transparent)"])

    def test_what_the_page_says(self):
        d, usage = full_house()
        r = chart_report.report_charts_data(d, TODAY, usage, NOW, True, 2026)
        page = chart_report._charts_part(r, lambda s: str(s))
        self.assertNotIn(chart_report.CHART_EMPTY, page)
        self.assertEqual(page.count("<tr class=footers>"), 2, "uma linha forte para cada pessoa do imposto")
        self.assertIn("<th>Dia</th><th>Horário</th><th class=n>Horas</th><th>Observação</th>", page)
        flux = [dict(r, fluxo=[("nov", 0.0, 0.4, v, 0.0)]) for v in (0.0, 0.4, -5.0)]
        self.assertEqual([chart_report._charts_part(x, str).count("−<span") for x in flux], [0, 0, 1], "o zero não tem sinal")
        self.assertEqual(chart_report.report_charts_data(S.empty(), TODAY)["vazio"], True)
        only_hours = {"sobra": {"meses": [], "pct": None}, "renda": {"meses": [1], "pct": None}, "cartoes": {"cartoes": [], "pior": None}, "horas": None}
        with mock.patch.object(chart_report.charts, "data", lambda *a: only_hours), mock.patch.object(chart_report.charts, "blocks", lambda *a, **k: []), mock.patch.object(chart_report.charts, "balance_block", lambda *a, **k: None):
            self.assertFalse(chart_report.report_charts_data(S.empty(), TODAY)["vazio"], "com a renda de um mês já há o que mostrar")

    def test_one_signal_or_two(self):
        for n, text in ((0, "Nenhum sinal vermelho"), (1, "1 sinal pede atenção"), (2, "2 sinais pedem atenção")):
            blocks = [{"id": i, "sinal": "ruim" if k < n else "bom"} for k, i in enumerate(("renda", "subiu", "sobra"))]
            with mock.patch.object(chart_report.charts, "blocks", lambda *a, blocks=blocks, **k: blocks), mock.patch.object(chart_report.charts, "balance_block", lambda *a, **k: None), \
                    mock.patch.object(chart_report.charts, "evolution_block", lambda *a, **k: None):
                self.assertEqual(chart_report.report_charts_data(home(), TODAY)["contagem"], text)

    def test_the_dark_page_is_dark(self):
        css = {theme: chart_report.generate_charts_report(home(), theme, part=True).decode() for theme in ("claro", "escuro")}
        self.assertIn("--bg:var(--ha-bg-dark", css["escuro"])
        self.assertIn("--bg:var(--ha-bg-light", css["claro"])
