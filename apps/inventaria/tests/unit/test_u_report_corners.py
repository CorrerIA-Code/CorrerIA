"""O desenho do Relatório em PDF e as contas dele no limite. As medidas, à mão: margem de 40, folha de 515,28 entre as margens, duas colunas de 251,64 com
12 no meio. Para contar nos dedos, toda letra tem metade do tamanho dela de largura. Nomes inventados."""
import contextlib
import unittest
from datetime import datetime
from unittest import mock

import _boot  # noqa: F401

from reports import report_inventaria as report

RIGHT = 555.28  # a margem da direita: 595,28 - 40
TOP = 100  # onde o cabeçalho imitado acaba
NOW = datetime(2026, 11, 4, 9, 5)
SECOND = 303.64  # a segunda coluna: 40 + 251,64 + 12


def rounded(*v):
    return tuple(round(x, 2) for x in v)


class Seen(report.pdf.Document):
    """O documento que também anota o que se desenhou: (a página, o quê, x, y, …)."""

    def __init__(self, *a):
        self.seen, self.marks = [], []
        super().__init__(*a)
        real = self.tag

        @contextlib.contextmanager
        def tag(name, *a, **k):
            self.marks.append(name)
            with real(name, *a, **k):
                yield
            self.marks.pop()
        self.tag = tag

    def note(self, *what):
        self.seen.append((self.current + 1, *what))

    def text(self, x, y, s, size=10, bold=False, color=(0, 0, 0), align="esquerda", space=0, tag=None):
        self.note(s, *rounded(x, y), align, round(size, 2), tag or "")
        return super().text(x, y, s, size, bold, color, align, space, tag)

    def rectangle(self, x, y, w, h, **k):
        self.note("[quadro]", *rounded(x, y, w, h))

    def board_icon(self, x, y, side, *_):
        self.note("[ícone]", *rounded(x, y, side))

    def row(self, x1, y1, x2, y2, color=(0, 0, 0), esp=0.5):
        self.note("[linha]", *rounded(x1, y1, x2, y2), esp)

    def polygon(self, points, background=(0, 0, 0)):
        xs, ys = zip(*points, strict=True)
        self.note("[ponto]", *rounded(sum(xs) / len(xs), sum(ys) / len(ys), max(xs) - min(xs), max(ys) - min(ys)), len(points), "cinza" if background == report.MUT else "")

    def image(self, x, y, w, h, jpg, radius=0):
        self.note("[foto]", *rounded(x, y, w, h))
        return True


class Base(unittest.TestCase):
    def setUp(self):
        self.end = 778
        for p in (mock.patch.object(report.pdf, "width", lambda t, size, bold=False: len(t) * size / 2), mock.patch.object(report.pdf, "Document", self.document),
                  mock.patch.object(report, "header", lambda *a: TOP), mock.patch.object(report, "page_end", lambda doc: self.end), mock.patch.object(report.pdf_parts, "foot", self.foot)):
            p.start()
            self.addCleanup(p.stop)

    def document(self, *a):
        self.doc = Seen(*a)
        return self.doc

    def foot(self, _doc, *a):
        self.foot_at = rounded(*a[:2])

    def draw(self, end=778, read_photo=lambda name: b"jpg", **d):
        self.end = end
        report.generate_pdf({"contagem": "", "quando": "", "numeros": [], "graficos": [], "valor": [], "secoes": [], "cartoes": ["x"], "fotos": True, "vazio": False, "vazio_diz": "Nada.", **d},
                            read_photo=read_photo)
        return self.doc.seen

    def has(self, seen, *wants):
        for want in wants:
            self.assertTrue(any(x[:len(want)] == want for x in seen), f"{want} não está em {seen}")


def chart(*rows, **more):
    return {"id": "x", "titulo": "Som", "linhas": list(rows), "total": 200, **more}


def line(name, v, **more):
    return {"nome": name, "v": v, **more}


class Charts(Base):
    def test_the_height(self):
        """34 do título, 12 por linha da frase mais 4, 24 por barra mais 4; a depreciação tem 112 mais 6."""
        two = [line("a", 1), line("b", 2)]
        self.assertEqual([report.height(g) for g in (chart(*two), chart(*two, frase="Bom dia"), {"serie": []}, {"serie": [], "frase": "Bom dia"})], [86, 102, 152, 168])

    def test_a_chart_longer_than_a_page(self):
        """O que cabe justo fica inteiro; o maior vai em partes, com as barras na escala do gráfico todo."""
        g = chart(*(line(str(k), k) for k in range(4)))
        self.assertEqual(report.parts(g, 134), [g])
        out = report.parts(g, 86)
        self.assertEqual([(p["titulo"], [x["v"] for x in p["linhas"]], p["mx"]) for p in out], [("Som", [0, 1], 3), ("Som (continuação)", [2, 3], 3)])

    def test_the_bars(self):
        """O cartão, o título, a frase e, de cada linha, o nome, o cômodo ao lado, o valor e a parte na margem do cartão, e a barra."""
        seen = self.draw(graficos=[chart(line("TV", 50, sub="Sala", tag="SAL"), line("Rack", 100), line("Fio", 0), frase="Bom dia", sinal="bom")])
        self.has(seen, (1, "[quadro]", 40, 100, 251.64, 126), (1, "[ícone]", 52, 107, 17), (1, "Som", 76, 120, "esquerda", 12.5, "H2"), (1, "Bom dia", 52, 141),
                 (1, "SAL  TV", 52, 157), (1, "Sala", 91.25, 157), (1, "R$ 50", 279.64, 157, "direita"), (1, "25%", 279.64, 166.5, "direita"),
                 (1, "[quadro]", 52, 161.5, 192.64, 4), (1, "[quadro]", 52, 161.5, 96.32, 4),
                 (1, "Rack", 52, 181), (1, "R$ 100", 279.64, 181), (1, "[quadro]", 52, 185.5, 187.64, 4), (1, "Fio", 52, 205), (1, "[quadro]", 52, 209.5, 2, 4))
        self.assertEqual(self.foot_at, (40, RIGHT))

    def test_what_fits_beside_the_name(self):
        """O cômodo só aparece se couber antes do valor; o nome para 4 antes dele."""
        for size, shown in ((38, True), (39, False)):
            self.assertEqual(any(x[1] == "s" * size for x in self.draw(graficos=[chart(line("TV", 50, sub="s" * size, tag="SAL"), line("Rack", 100))])), shown)
        value = "1" * 15  # 75 de largura e 10 de folga: sobram 138,64 para o nome, 29 letras de 4,75
        for size, whole in ((29, True), (30, False)):
            self.assertEqual(any(x[1] == "n" * size for x in self.draw(graficos=[chart(line("n" * size, 50, txt=value, pv="5%"))])), whole)
        self.has(self.draw(graficos=[chart(line("TV", 5, pv="metade do total"), conta=True)]), (1, "5", 279.64, 141), (1, "[quadro]", 52, 145.5, 161.39, 4))

    def test_a_long_title(self):
        """O título do cartão é cortado antes da margem dele: 32 letras de 6,25 cabem."""
        self.assertEqual([any(x[1] == "t" * n for x in self.draw(graficos=[chart(line("a", 1), titulo="t" * n)])) for n in (32, 33)], [True, False])

    def test_two_columns_and_what_comes_after(self):
        """O segundo gráfico vai para a outra coluna; o que vem depois começa 18 abaixo do mais alto."""
        seen = self.draw(graficos=[chart(line("a", 1)), chart(line("b", 1), line("c", 1))], vazio=True)
        self.has(seen, (1, "[quadro]", 40, 100, 251.64, 86), (1, "[quadro]", SECOND, 100, 251.64, 86), (1, "Nada.", 40, 216))

    def test_the_next_page(self):
        """Os gráficos que não cabem vão para as páginas seguintes, uma de cada vez, do 66 em diante."""
        seen = self.draw(end=170, graficos=[chart(line("a", 1))] * 6, vazio=True)
        self.has(seen, (1, "[quadro]", SECOND, 100), (2, "[quadro]", 40, 66, 251.64, 62), (2, "[quadro]", SECOND, 66), (3, "[quadro]", SECOND, 66), (3, "Nada.", 40, 158))

    def test_the_depreciation(self):
        """A linha vai do maior valor no alto à base; até hoje na cor, a previsão em cinza, com o valor em cima e o mês embaixo."""
        serie = [{"rotulo": "jan", "v": 100}, {"rotulo": "fev", "v": 50}, {"rotulo": "mar", "v": 0, "previsao": True}]
        seen = self.draw(graficos=[{"id": "x", "titulo": "Bens", "serie": serie}])
        self.has(seen, (1, "[quadro]", 40, 100, 251.64, 152), (1, "[linha]", 52, 214, 279.64, 214, 0.8), (1, "[linha]", 56, 146, 165.82, 180, 1.8), (1, "[linha]", 165.82, 180, 275.64, 214, 1.2),
                 (1, "[ponto]", 56, 146, 5.2, 5.2, 8, ""), (1, "[ponto]", 165.82, 180, 5.2, 5.2, 8, ""), (1, "[ponto]", 275.64, 214, 5.2, 5.2, 8, "cinza"),
                 (1, "R$ 100", 56, 140, "esquerda"), (1, "R$ 50", 165.82, 174, "centro"), (1, "R$ 0", 275.64, 208, "direita"),
                 (1, "jan", 56, 225, "esquerda"), (1, "hoje", 165.82, 225, "centro"), (1, "mar", 275.64, 225, "direita"), (1, "Depois de hoje, a previsão (a linha cinza).", 52, 238))

    def test_the_depreciation_without_a_forecast(self):
        """Sem a previsão, hoje é o último ponto."""
        seen = self.draw(graficos=[{"id": "x", "titulo": "Bens", "serie": [{"rotulo": "jan", "v": 100}, {"rotulo": "fev", "v": 100}]}])
        self.has(seen, (1, "hoje", 275.64, 225, "centro"), (1, "hoje", 275.64, 225, "direita"), (1, "[linha]", 56, 146, 275.64, 146, 1.8))

    def test_where_the_value_is(self):
        """O título na largura toda nunca fica sozinho no pé: vai junto do primeiro gráfico."""
        g = chart(line("a", 1))
        for end, page, top in ((196, 1, 100), (195, 2, 66)):
            seen = self.draw(end=end, cartoes=["valor"], valor=[g])
            self.has(seen, (page, "[ícone]", 40, top + 2, 20), (page, "Onde está o valor", 68, top + 17, "esquerda", 15, "H2"), (page, "[quadro]", 40, top + 34, 251.64, 62),
                     (page, "Som", 76, top + 54, "esquerda", 12.5, "H3"))

    def test_the_cards_hidden_or_empty(self):
        """Com os cartões escondidos, diz onde mostrar; a casa sem nada diz que não há nada."""
        hidden = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."
        self.has(self.draw(), (1, hidden, 40, 112))
        self.assertEqual([x[1] for x in self.draw(vazio=True)], ["Nada."])
        for d in ({"graficos": [chart(line("a", 1))]}, {"cartoes": ["kpis"], "numeros": [("Itens", "3")]}, {"cartoes": ["valor"], "valor": [chart(line("a", 1))]}):
            self.assertNotIn(hidden, [x[1] for x in self.draw(**d)])
        self.has(self.draw(cartoes=["valor"]), (1, hidden))


class Numbers(Base):
    def test_the_boards(self):
        """Dois quadros de 252,64 com 10 no meio: o ícone, o nome e o valor embaixo; o que vem depois, 74 abaixo."""
        seen = self.draw(cartoes=["kpis"], numeros=[("Itens", "3"), ("Bens", "R$ 5")], vazio=True)
        self.has(seen, (1, "[quadro]", 40, 100, 252.64, 60), (1, "[quadro]", 302.64, 100, 252.64, 60), (1, "[ícone]", 50, 109, 17), (1, "[ícone]", 312.64, 109, 17),
                 (1, "Itens", 73, 121), (1, "Bens", 335.64, 121), (1, "3", 52, 147, "esquerda", 17), (1, "R$ 5", 314.64, 147, "esquerda", 17), (1, "Nada.", 40, 186))

    def test_a_value_that_does_not_fit(self):
        """A letra diminui igual em todos, até o valor mais comprido caber inteiro; o nome comprido é cortado."""
        seen = self.draw(cartoes=["kpis"], numeros=[("n" * 46, "3"), ("n" * 47, "9" * 30)])
        self.has(seen, (1, "3", 52, 147, "esquerda", 15.24), (1, "9" * 30, 314.64, 147, "esquerda", 15.24), (1, "n" * 46, 73, 121))
        self.assertNotIn("n" * 47, [x[1] for x in seen])

    def test_the_boards_at_the_foot(self):
        """Com 60 justos, ficam na página."""
        for end, want in ((160, (1, "[quadro]", 40, 100)), (159, (2, "[quadro]", 40, 66))):
            self.has(self.draw(end=end, cartoes=["kpis"], numeros=[("Itens", "3")]), want)


def section(*items, **more):
    return {"codigo": "SAL", "nome": "Sala", "bens": False, "cons": False, "zonas": False, "total": 150, "resumo": "R$ 150", "itens": list(items), **more}


def item(name="TV", **more):
    return {"codigo": "SAL-001", "nome": name, "detalhes": "", "zona": "", "qtd": "2", "valor": 100, "foto": None, **more}


class Tables(Base):
    def room(self, *items, end=778, photos=True, **more):
        return self.draw(end=end, cartoes=["comodos"], secoes=[section(*items, **more)], fotos=photos)

    def test_a_room_with_photos(self):
        """O título com o código, as colunas, a foto de 30, cada linha com 38 e o total embaixo."""
        seen = self.room(item(detalhes="Preta", foto="a.jpg"), item("Rack", codigo="SAL-002"))
        self.has(seen, (1, "[quadro]", 40, 102, 23.5, 15), (1, "SAL", 45, 113), (1, "Sala", 70.5, 114), (1, "R$ 150", RIGHT, 114, "direita"), (1, "[linha]", 40, 122, RIGHT, 122),
                 (1, "CÓDIGO", 80, 136), (1, "ITEM", 136, 136), (1, "QTD.", 463.28, 136, "direita"), (1, "VALOR", RIGHT, 136, "direita"),
                 (1, "[foto]", 40, 144, 30, 30), (1, "SAL-001", 80, 155), (1, "TV", 136, 155), (1, "Preta", 136, 166), (1, "2", 463.28, 155, "direita"), (1, "R$ 100", RIGHT, 155, "direita"),
                 (1, "[linha]", 80, 178, RIGHT, 178), (1, "[quadro]", 40, 182, 30, 30), (1, "Rack", 136, 193), (1, "[linha]", 80, 216, RIGHT, 216),
                 (1, "Subtotal", 40, 232), (1, "R$ 150", RIGHT, 232, "direita"))
        self.assertEqual(sum(x[1] == "[foto]" for x in seen), 1)

    def test_a_room_without_photos(self):
        """Sem as fotos, o código encosta na margem e a linha tem 27; o próximo começa 36 abaixo do total."""
        seen = self.draw(cartoes=["comodos"], secoes=[section(item()), section(item(), nome="Quarto")], fotos=False)
        self.has(seen, (1, "CÓDIGO", 40, 136), (1, "ITEM", 96, 136), (1, "TV", 96, 155), (1, "[linha]", 40, 167, RIGHT, 167), (1, "Subtotal", 40, 183), (1, "Quarto", 70.5, 217))

    def test_long_names_and_details(self):
        """Um nome de duas linhas e os detalhes de duas: 13 por linha do nome, 10,5 por linha dos detalhes."""
        name, det = f"{'n' * 50} {'m' * 50}", f"{'d' * 60} {'e' * 60}"
        seen = self.room(item(name, detalhes=det), item("Rack"))
        self.has(seen, (1, "n" * 50, 136, 155), (1, "m" * 50, 136, 168), (1, "d" * 60, 136, 179), (1, "e" * 60, 136, 189.5), (1, "[linha]", 80, 201, RIGHT, 201), (1, "Rack", 136, 216))

    def test_how_wide_a_name_may_be(self):
        """O nome para 22 antes da quantidade (58 letras de 5,25 em 305,28), da zona ou da categoria."""
        fits = lambda n, **more: any(x[1] == "n" * (n - 3) + " mm" for x in self.room(item("n" * (n - 3) + " mm", cat="", dur="", fim=""), **more))  # noqa: E731
        self.assertEqual([fits(58), fits(59)], [True, False])
        self.assertEqual([fits(41, zonas=True), fits(42, zonas=True)], [True, False])
        self.assertEqual([any(x[1] == "n" * (n - 3) + " mm" for x in self.consumables(item("n" * (n - 3) + " mm", cat="", dur="", fim=""))) for n in (45, 46)], [True, False])

    def test_the_zone(self):
        """A zona tem a coluna dela, 86 antes da quantidade, e o nome comprido é cortado em 80 (17 letras de 4,5)."""
        seen = self.room(item(zona="Estante"), item("Rack", zona="z" * 17), item("Som", zona="y" * 18), zonas=True)
        self.has(seen, (1, "ZONA", 377.28, 136), (1, "Estante", 377.28, 155), (1, "z" * 17, 377.28, 193))
        self.assertNotIn("y" * 18, [x[1] for x in seen])

    def consumables(self, *items, photos=True):
        return self.draw(cartoes=["cons"], secoes=[section(*items, cons=True, resumo="2 consumíveis")], fotos=photos)

    def test_the_consumables(self):
        """A categoria, quanto dura e, embaixo, até quando; com a data, a linha tem ao menos 32."""
        seen = self.consumables(item("Café", cat="Mercado", dur="1 mês", fim="01/12/2026"), item("Sal", cat="c" * 25, dur="–", fim=""), photos=False)
        self.has(seen, (1, "CONSUMÍVEL", 96, 136), (1, "CATEGORIA", 463.28, 136, "direita"), (1, "DURAÇÃO", RIGHT, 136, "direita"), (1, "Mercado", 463.28, 155, "direita"),
                 (1, "1 mês", RIGHT, 155, "direita"), (1, "01/12/2026", RIGHT, 166, "direita"), (1, "[linha]", 40, 172, RIGHT, 172), (1, "Sal", 96, 187),
                 (1, "Total dos consumíveis", 40, 215), (1, "2 consumíveis", RIGHT, 215, "direita"))
        self.assertNotIn("c" * 25, [x[1] for x in seen])

    def test_when_the_page_turns(self):
        """O título leva o primeiro item, e o total fica com o último: nenhum dos dois sozinho na folha."""
        first = lambda n, end: next(x[:4] for x in self.room(*[item()] * n, end=end, photos=False) if x[1] == "Sala")  # noqa: E731
        here, there = (1, "Sala", 70.5, 114), (2, "Sala", 70.5, 80)
        self.assertEqual([first(1, 193), first(1, 192)], [here, there])  # 40 do título, 27 do item e 26 do total
        self.assertEqual([first(2, 180), first(2, 179)], [here, there])  # 80 ao menos
        tall = item(f"{'n' * 50} {'m' * 50}", detalhes=f"{'d' * 60} {'e' * 60}")
        second = lambda end, *items: self.room(*items, end=end, photos=False)  # noqa: E731
        self.assertEqual([next(x[0] for x in second(end, tall, item()) if x[1] == "Sala") for end in (201, 200)], [1, 2])  # 40 e 61
        row = lambda end: [x[:4] for x in second(end, item(), item("Rack")) if x[1] in ("Rack", "Sala (continuação)", "Subtotal")]  # noqa: E731
        self.assertEqual(row(220), [(1, "Rack", 96, 182), (1, "Subtotal", 40, 210)])
        self.assertEqual(row(219), [(2, "Sala (continuação)", 70.5, 80), (2, "Rack", 96, 121), (2, "Subtotal", 40, 149)])
        three = [x[:2] for x in second(194, item(), item("Rack"), item("Som")) if x[1] in ("Rack", "Som")]
        self.assertEqual(three, [(1, "Rack"), (2, "Som")], "só o último leva o total")

    def test_the_order_of_the_house(self):
        """Os cômodos, os bens e os consumíveis, cada um no cartão dele, na ordem que a casa escolheu."""
        sections = [section(item()), section(item(), nome="Bens", bens=True), section(item(cat="", dur="", fim=""), nome="Consumíveis", cons=True)]
        seen = self.draw(cartoes=["cons", "x", "bens", "comodos"], secoes=sections, graficos=[chart(line("a", 1))], fotos=False)
        self.assertEqual([x[1] for x in seen if x[1] in ("Sala", "Bens", "Consumíveis", "Som", "Total dos bens", "Subtotal", "Total dos consumíveis")],
                         ["Consumíveis", "Total dos consumíveis", "Som", "Bens", "Total dos bens", "Sala", "Subtotal"])


class Paper(unittest.TestCase):
    """As partes que os dois relatórios dividem."""

    def test_the_colors(self):
        """A cor do texto em destaque é a do app escurecida (62%), se a casa não deu outra."""
        self.assertEqual([tuple(round(c, 2) for c in x) for x in report.app_colors("#ffffff", None)], [(1, 1, 1), (0.62, 0.62, 0.62)])
        self.assertEqual(report.app_colors("torta", "#000000")[1], (0, 0, 0))

    def test_a_new_page(self):
        """O nome no alto, na margem, e o que vem embaixo, 26 depois dela; o pé guarda 64."""
        doc = Seen("t", "a")
        self.assertEqual(report.new_page(doc), 66)
        self.assertEqual(doc.seen, [(2, "Relatório · InventarIA", 40, 50, "esquerda", 9, "")])
        self.assertAlmostEqual(report.page_end(doc), doc.page_height - 64)

    def test_the_header(self):
        """O cabeçalho vai de margem a margem, e o resto começa 14 abaixo dele. O ícone: a etiqueta, o furo e o R$."""
        doc, calls = Seen("t", "a"), []
        with mock.patch.object(report.pdf_parts, "top_edge", lambda *a: calls.append(a) or 128):
            self.assertEqual(report.header(doc, "3 itens", (1, 0, 0), (0, 0, 0)), 142)
        args = calls[0]
        self.assertEqual((rounded(*args[1:3]), args[-1], args[8]), ((40, 515.28), 40, ["3 itens"]))
        with mock.patch.object(Seen, "polygon", lambda s, points, color: s.note([rounded(*p) for p in points])):
            args[9](doc, 10, 20, 64, None)
        tag, hole, letter = doc.seen
        self.assertEqual(tag[1], [(30, 36), (66, 36), (71, 41), (71, 67), (66, 72), (30, 72), (16, 58), (16, 50)])
        xs, ys = zip(*hole[1], strict=True)
        self.assertEqual((len(hole[1]), round(sum(xs) / 10, 1), round(sum(ys) / 10, 1), hole[1][0], round(max(ys) - min(ys), 1), round(max(xs) - min(xs), 1)),
                         (10, 24, 54, (28.6, 54), 8.7, 9.2))
        self.assertEqual(letter[1:6], ("R$", 51, 62.4, "centro", 19.32))


class Values(unittest.TestCase):
    def test_the_value_in_few_letters(self):
        """R$ 999, R$ 1 mil, R$ 1,2 mil, R$ 12 mil e, de um milhão em diante, mi."""
        self.assertEqual([report.brl_k(v) for v in (999, 1000, 1200, 9955, 10_000, 12_400, 900_000, 1_000_000, 1_250_000)],
                         ["R$ 999", "R$ 1 mil", "R$ 1,2 mil", "R$ 10 mil", "R$ 10 mil", "R$ 12 mil", "R$ 900 mil", "R$ 1 mi", "R$ 1,2 mi"])

    def test_how_long_it_lasts(self):
        """Em anos, meses, semanas ou dias, o que der uma conta redonda, até 10 anos."""
        self.assertEqual([report._dur_txt(d) for d in (0, -7, 1, 2, 7, 14, 15, 30, 60, 365, 730, 3650, 3651)],
                         ["", "", "1 dia", "2 dias", "1 semana", "2 semanas", "15 dias", "1 mês", "2 meses", "1 ano", "2 anos", "10 anos", ""])

    def data(self, **more):
        rooms = [{"id": "b", "name": "Cozinha", "code": "COZ", "order": 2}, {"id": "a", "name": "Sala", "code": "SAL", "order": 1}, {"id": "bens", "name": "Bens", "kind": "bens", "order": 3}]
        items = [{"id": "3", "name": "Som", "room": "a", "seq": 2, "value": 1, "cat": "x", "zone": "Estante"}, {"id": "1", "name": "TV", "room": "a", "seq": 1, "value": 0, "cat": "x"},
                 {"id": "2", "name": "Fogão", "room": "b", "seq": 1, "value": 900, "cat": "x"}, {"id": "4", "name": "Barco", "room": "bens", "seq": 1, "value": 50, "cat": "barcos"},
                 {"id": "5", "name": "Casa", "room": "bens", "seq": 2, "value": 90, "cat": "imoveis"}]
        return report.data(rooms, items, {"x": "Eletro", "barcos": "Barcos"}, now=NOW, **more)

    def test_the_order_and_the_codes(self):
        """Os cômodos na ordem da casa e os itens pelo número, com o código de cada um."""
        d = self.data(zone_list=True)
        self.assertEqual([(s["codigo"], s["nome"], s["zonas"], [i["nome"] for i in s["itens"]]) for s in d["secoes"]],
                         [("SAL", "Sala", True, ["TV", "Som"]), ("COZ", "Cozinha", True, ["Fogão"]), ("", "Bens", False, ["Barco", "Casa"])])
        self.assertEqual([i["zona"] for i in d["secoes"][0]["itens"]], ["", "Estante"])
        self.assertEqual([s["zonas"] for s in self.data()["secoes"]], [False] * 3)

    def test_the_charts_of_the_value(self):
        """Os mais valiosos contam de R$ 1; cada cômodo leva o código, e cada bem, o que ele é."""
        rooms, _cats, top, assets = self.data()["valor"]
        self.assertEqual([(x["nome"], x["tag"]) for x in rooms["linhas"]], [("Cozinha", "COZ"), ("Sala", "SAL")])
        self.assertEqual([x["nome"] for x in top["linhas"]], ["Fogão", "Som"])
        self.assertEqual([(x["nome"], x["sub"]) for x in assets["linhas"]], [("Casa", "Imóvel"), ("Barco", "Barcos")])

    def test_a_house_without_assets(self):
        """A área dos Bens vazia não vira uma seção; sem a área, também não."""
        rooms = [{"id": "a", "name": "Sala", "code": "SAL"}]
        for more in ([], [{"id": "bens", "name": "Bens", "kind": "bens"}]):
            self.assertEqual([s["nome"] for s in report.data(rooms + more, [{"room": "a", "name": "TV"}], {}, now=NOW)["secoes"]], ["Sala"])

    def test_the_consumables(self):
        """Os consumíveis pelo número, com o código da área deles ou CON."""
        cons = [{"name": "Arroz", "seq": 2}, {"name": "Café", "seq": 1}]
        for room, codes in (({"code": "MER"}, ["MER-001", "MER-002"]), (None, ["CON-001", "CON-002"])):
            out = self.data(consumables=cons, cons_room=room)["secoes"][-1]
            self.assertEqual(([i["codigo"] for i in out["itens"]], [i["nome"] for i in out["itens"]]), (codes, ["Café", "Arroz"]))


if __name__ == "__main__":
    unittest.main()
