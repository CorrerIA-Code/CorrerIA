"""O Relatório do patrimônio linha por linha e o PDF medido: as colunas, o total de cada seção, a barra de cada banco, a folha que continua e as notas. Casa inventada."""
import functools
import unittest
from datetime import datetime
from unittest import mock

from tests.base import import_server
from tests.pdf_measure import Measured, drawn, fits
S = import_server()
from reports import wealth  # noqa: E402
from services import calc  # noqa: E402
from services.chosen_cards import REL_CARDS  # noqa: E402

NOW = datetime(2026, 12, 6, 9, 5)
LONG = "um nome comprido que não cabe na coluna e tem de ser cortado antes de chegar à coluna do lado, com reticências no fim da linha"
NOTICE = "Não consegui ler o InventarIA: os bens da casa ficaram de fora."


def house(mine=3, banks=2, others=2, **settings):
    """mine investimentos da casa em banks bancos, others do Beto e um carro em duas partes, sem índice nenhum (o valor é sempre o informado)."""
    d = S.empty()
    d["ajustes"] |= settings
    d["bancos"] = [{"id": f"b{k}", "nome": f"Banco {chr(65 + k // 26)}{chr(97 + k % 26)}" + (" " + LONG if k % 3 == 0 else ""), "contas": [{"id": f"k{k}a", "pessoa": "Ana"}, {"id": f"k{k}b", "pessoa": "Beto"}]} for k in range(banks)]
    inv = lambda k, **more: {"id": f"i{k}", "nome": f"CDB {chr(65 + k // 26)}{chr(97 + k % 26)}" + (" " + LONG if k % 4 == 0 else ""), "tipo": "cdb", "indexador": "nenhum", "valor": 1000 + k, "data_valor": "2026-12-01", "banco": f"b{k % banks}" if banks else "",  # noqa: E731
                             "conta": f"k{k % banks}a" if banks else "", "liquidez": "diaria" if k % 2 else "", "vencimento": "2031-01-10" if k % 2 == 0 else "", **more}
    d["investimentos"] = [inv(k) for k in range(mine)] + [inv(100 + k, titular="terceiros", terceiro="Davi") for k in range(others)]
    if settings.get("relatorio_ocultos") is None:
        d["investimentos"].append({"id": "carro", "nome": "Carro", "tipo": "bens", "indexador": "nenhum", "valor": 30000, "data_valor": "2026-12-01", "categoria_bem": "veiculos"})
    return d


class TheRows(unittest.TestCase):
    def test_the_home_goods_in_two_lines(self):
        """O apartamento valoriza 0,5% ao ano, o terreno mantém; o sofá perde 10%."""
        goods = lambda *xs: {"itens": [{"nome": n, "categoria": c, "categoria_nome": c, "comodo_nome": "Sala", "hoje": v, "taxa": t, "valor_em": ""} for n, c, v, t in xs], "categorias": {}}  # noqa: E731
        rows = lambda inv: {l["nome"]: (l["tipo"], l["rendimento"], l["valor"]) for s in wealth.report_data(S.empty(), NOW, inv)["secoes"] for l in s["linhas"]}  # noqa: E731
        self.assertEqual(rows(goods(("Apartamento", "imoveis", 1000, -0.5), ("Sofá", "moveis", 100, 10))), {"Imóveis": ("1 item", "valoriza 0,5% a.a.", 1000), "Bens": ("1 item", "perde 10% a.a.", 100)})
        self.assertEqual(rows(goods(("Terreno", "imoveis", 1000, 0)))["Imóveis"][1], "mantém o valor")
        titles = lambda inv: [s["titulo"] for s in wealth.report_data(S.empty(), NOW, inv)["secoes"]]  # noqa: E731
        self.assertEqual([titles(goods(("Terreno", "imoveis", v, 0), ("Sofá", "moveis", 100, 10))) for v in (0, 0.5, 9)], [["Bens"], ["Bens e imóveis"], ["Bens e imóveis"]])

    def test_the_kind_of_a_good_in_parts(self):
        part = lambda *cs: {"id": "x", "nome": "Casa", "tipo": "bens", "indexador": "deprecia", "valor": 10, "data_valor": "2026-12-01", "partes": [{"categoria": c, "valor": 5, "taxa": 0} for c in cs]}  # noqa: E731
        d, kinds = S.empty(), []
        for cs in (("meu",), ("meu", "outros"), ("que-nao-existe",)):
            d["investimentos"] = [part(*cs)]
            kinds.append(wealth.report_data(d, NOW, {"categorias": {"meu": "Instrumentos"}}, show_detail=True)["secoes"][0]["linhas"][0]["tipo"])
        self.assertEqual(kinds, ["Instrumentos", "2 categorias", "Outros"], "o nome que a casa deu no InventarIA")

    def test_the_inventory_that_answers(self):
        with mock.patch.object(wealth.apps, "ASSETS", mock.Mock(connection=lambda: True, read=lambda: {"itens": [], "categorias": {"meu": "Instrumentos"}})):
            self.assertEqual(wealth.assets_report(S.empty())["categorias"], {"meu": "Instrumentos"})


class ThePaper(Measured):
    TEXTS, NUMBERS = (42, 220, 316, 408), (262, 182, 94, 6)

    def paper(self, d, goods=None, **options):
        with mock.patch.object(wealth, "report_data", functools.partial(wealth.report_data, now=NOW)):
            everything = drawn(lambda: wealth.generate_report_pdf(d, goods, **options))
        body = self.measure(everything)
        self.right = everything[0].sheet[0] - 36
        self.color = next(p.color for p in everything if p.part == "top" and p.kind == "rect" and p.w == 5)
        end = everything[0].sheet[1] - 62  # onde o corpo acaba: só as notas passam, até a linha do pé
        self.assertEqual([p.text or p.kind for p in body if p.b > end and not (p.kind == "text" and p.size == 8 and not p.bold)], [])
        for band in (p for p in body if p.kind == "rect" and p.h == 19):
            texts = [t for t in body if t.kind == "text" and t.page == band.page and t.y < band.b and band.y < t.b]
            self.assertTrue(texts and all(t.y >= band.y + 2 and t.b <= band.b - 2 and t.bold for t in texts), "o texto no meio da faixa: " + texts[0].text)
            self.assertEqual((band.x, round(band.r - self.right, 2)), (36, 0))
            if texts[0].text == "Total":
                for got, c in zip(band.color, self.color, strict=True):
                    self.assertAlmostEqual(got, 1 - 0.10 * (1 - c), 4)
        return body

    def rows(self, body):
        """As linhas das tabelas: [(o nome, o que está na linha, o que está embaixo)], cada coisa na coluna dela."""
        texts, out = [p for p in body if p.kind == "text"], []
        for name in (p for p in texts if p.x == 42 and p.size in (9.5, 9)):
            line = [p for p in texts if p.page == name.page and abs(p.base - name.base) < 0.01 and p is not name]
            below = [p for p in texts if p.page == name.page and p.size == 7 and abs(p.base - name.base - 10) < 0.01]
            numbers = [p for p in line if p.align == "direita"]
            self.assertEqual([round(self.right - p.r, 2) for p in numbers], list(self.NUMBERS), name.text)
            self.assertTrue(all(round(p.x, 2) in self.TEXTS for p in line + below if p not in numbers), name.text)
            self.assertTrue(all(p.r <= b.x for p, b in zip(sorted(line + [name], key=lambda p: p.x), sorted(line + [name], key=lambda p: p.x)[1:])))
            out.append((name, line, below))
        return out

    def test_the_whole_house(self):
        d = house(30, 9, 4)
        body = self.paper(d, {"itens": [], "categorias": {}, "aviso": NOTICE}, show_detail=True, user_id="Ana")
        rows = self.rows(body)
        names = [n.text for n, _, _ in rows]
        self.assertEqual((names.count("Total"), sum(1 for n in names if n.startswith("CDB")), names.count("Carro")), (3, 34, 1), "nenhuma linha se perde")
        for name, line, below in rows:
            rule = min((p for p in body if p.kind == "row" and p.page == name.page and p.y > name.base), key=lambda p: p.y, default=None)
            if name.text != "Total":
                self.assertTrue(rule.y > max(p.b for p in [name, *line, *below]) and rule.y - name.base < 18, name.text)
                self.assertEqual(len(below), 2 if name.text.startswith("CDB") else 1, "o tipo embaixo do nome e a pessoa embaixo do banco")
        total = next(line for n, line, _ in rows if n.text == "Total")
        self.assertEqual(total[0].text, calc.fmt_brl(sum(1000 + k for k in range(30))))
        for title in (p for p in body if p.size == 12.5 and p.align == "esquerda"):
            self.assertEqual(title.x, 61)
            self.assertTrue(next(p for p in body if p.kind == "icon" and p.page == title.page and p.x == 36 and abs(p.y - title.base + 13) < 0.01))
            line = next(p for p in body if p.kind == "row" and p.page == title.page and abs(p.y - title.base - 6) < 0.01)
            self.assertEqual((line.x, round(line.r - self.right, 2)), (36, 0))
        notice = next(p for p in body if p.text == NOTICE)
        boxes = [p for p in body if p.kind == "rect" and p.h == 62]
        self.assertTrue(4 < notice.y - boxes[0].b < 20, "o aviso embaixo dos números")
        first = next(p for p in body if p.kind == "icon" and p.x == 36)
        self.assertTrue(4 < first.y - notice.b < 30, first.y - notice.b)

    def test_the_numbers(self):
        for others in (0, 2):
            body = self.paper(house(others=others))
            boxes = [p for p in body if p.kind == "rect" and p.h == 62]
            self.assertEqual(len(boxes), 4 if others else 3)
            for k, c in enumerate(boxes):
                self.assertAlmostEqual(c.x, 36 + k * (c.w + 10), 2)
                icon, name, value = [p for p in body if p is not c and fits(p, c)]
                self.assertTrue(icon.r < name.x and abs((icon.y + icon.b) / 2 - (name.y + name.b) / 2) < 3 and value.y > icon.b and abs(value.x - icon.x) < 2)
                self.assertEqual(bool(c.color), k == 0, "só o patrimônio na cor do app")
                for got, share in ((icon.color, 0.24 if k == 0 else 0.14), *(((c.border, 0.45), (c.color, 0.12)) if k == 0 else ())):
                    for a, b in zip(got, self.color, strict=True):
                        self.assertAlmostEqual(a, 1 - share * (1 - b), 4)
            self.assertAlmostEqual(boxes[-1].r, self.right, 2)

    def banks(self, body):
        """As linhas do Por banco: [(o nome, a barra inteira, a cheia ou None, o valor, a parte)]."""
        out = []
        for name in (p for p in body if p.kind == "text" and p.x == 36 and p.size == 9.5):
            bars = [p for p in body if p.kind == "rect" and p.h == 7 and p.page == name.page and p.y < name.b and name.y < p.b]
            value, part = [p for p in body if p.kind == "text" and p.page == name.page and p.base == name.base and p is not name]
            self.assertTrue(all(abs((b.y + b.b) / 2 - (name.y + name.b) / 2) < 2 for b in bars), "a barra na altura do nome")
            self.assertEqual((bars[0].x, round(self.right - 170 - bars[0].r, 2)), (216, 0), "a barra cabe entre o nome e o valor")
            self.assertEqual((round(self.right - value.r, 2), round(self.right - part.r, 2)), (58, 0))
            out.append((name, bars[0], bars[1] if len(bars) > 1 else None, value, part))
        return out

    def test_the_bar_of_each_bank(self):
        d = house(0, 4, 0, relatorio_ocultos=["p_resumo"])
        d["investimentos"] = [{"id": f"i{k}", "nome": "x", "tipo": "cdb", "indexador": "nenhum", "valor": v, "data_valor": "2026-12-01", "banco": f"b{k}"} for k, v in enumerate((750, 240, 10, 0))]
        got = self.banks(self.paper(d))
        self.assertEqual([p.text for *_, p in got], ["75%", "24%", "1%", "0%"])
        for (_, whole, full, _, _), share in zip(got, (0.75, 0.24, 0.01, 0), strict=True):
            self.assertEqual(full and round(full.w, 2), round(max(7, whole.w * share), 2) if share else None)
            self.assertTrue(full is None or (full.x == whole.x and full.color == self.color))
        d["investimentos"] = d["investimentos"][:1]
        (_, whole, full, _, _), = self.banks(self.paper(d))
        self.assertAlmostEqual(full.w, whole.w, 2)

    def test_the_sheet_that_goes_on(self):
        """De 1 a 45 investimentos: o título nunca fica sozinho, a última linha vai com o total, e a folha nova repete as colunas."""
        for n in range(1, 46, 3):
            body = self.paper(house(n, 2, 0, relatorio_ordem=["dinheiro", "p_resumo"], relatorio_ocultos=["bancos", "bens", "terceiros"]))
            rows, texts = self.rows(body), [p for p in body if p.kind == "text"]
            self.assertEqual(len(rows), n + 1)
            heads, goes_on = [p for p in texts if p.text == "Investimento" and p.size == 8], [p for p in texts if p.text == "Seu dinheiro (continuação)"]
            self.assertEqual(len(heads), len(goes_on) + 1)
            for h in heads:
                self.assertTrue(any(name.page == h.page and name.text != "Total" and name.y > h.b for name, _, _ in rows), "embaixo das colunas há uma linha, e não só o total")
            self.assertTrue(all(p.x == 36 and any(h.page == p.page and 0 < h.y - p.b < 20 for h in heads) for p in goes_on))
            self.assertEqual(rows[-1][0].page, rows[-2][0].page)
            boxes = [p for p in body if p.kind == "rect" and p.h == 62]
            if boxes[0].page == rows[-1][0].page:
                self.assertTrue(8 < boxes[0].y - rows[-1][0].b < 30)
            self.notes_last(body, boxes[-1])

    def notes_last(self, body, last):
        notes = [p for p in body if p.kind == "text" and p.size == 8 and not p.bold]
        self.assertTrue(notes and all(p.page == last.page and p.y > last.b for p in notes), "as notas vão com o último cartão")
        self.assertEqual([round(b.base - a.base, 2) for a, b in zip(notes, notes[1:])], [11] * (len(notes) - 1))
        self.assertLess(notes[0].y - last.b, 50)

    def test_the_notes_go_with_the_total_or_with_the_last_banks(self):
        for n in range(1, 46, 3):
            body = self.paper(house(n, 2, 0, relatorio_ordem=["p_resumo", "dinheiro"], relatorio_ocultos=["bancos", "bens", "terceiros"]))
            self.notes_last(body, self.rows(body)[-1][0])
            body = self.paper(house(n, n, 0, relatorio_ordem=["p_resumo", "bancos"], relatorio_ocultos=["dinheiro", "bens", "terceiros"]))
            banks = self.banks(body)
            self.assertEqual(len(banks), n)
            self.notes_last(body, banks[-1][0])
            self.assertEqual(len({name.page for name, *_ in banks[-3:]}), 1, "as três últimas juntas")
            title = next(p for p in body if p.text == "Por banco")
            self.assertEqual(title.page, banks[0][0].page, "o título com a primeira linha")
            for page in {name.page for name, *_ in banks} - {title.page}:
                self.assertTrue(any(p.text == "Por banco (continuação)" and p.page == page for p in body))

    def test_the_same_room_between_the_sections(self):
        ids, rooms = ["bancos", "dinheiro", "terceiros", "bens"], {}
        for a, b in (("dinheiro", "terceiros"), ("bancos", "dinheiro"), ("bancos", "bens"), ("bancos", "p_resumo"), ("dinheiro", "p_resumo"), ("dinheiro", "bancos")):
            d = house(relatorio_ordem=[a, b], relatorio_ocultos=[x for x in [*ids, "p_resumo"] if x not in (a, b)])
            d["investimentos"].append({"id": "carro", "nome": "Carro", "tipo": "bens", "indexador": "nenhum", "valor": 30000, "data_valor": "2026-12-01"})
            body = self.paper(d)
            second = [p for p in body if p.kind == "rect" and p.h == 62][0] if b == "p_resumo" else [p for p in body if p.kind == "icon" and p.x == 36][1]
            rooms[a, b] = second.y - max(p.b for p in body if p.page == 0 and p.y < second.y and p.b <= second.y + 1)
        self.assertTrue(all(7 <= v <= 20 for v in rooms.values()), rooms)

    def test_without_the_numbers_the_notice_comes_first(self):
        body = self.paper(house(relatorio_ocultos=["p_resumo"]), {"itens": [], "categorias": {}, "aviso": NOTICE})
        self.assertEqual(body[0].text, NOTICE)
        self.assertTrue(4 < next(p for p in body if p.kind == "icon").y - body[0].b < 20)

    def test_the_new_home_and_the_one_that_hid_everything(self):
        self.assertEqual([p.text for p in self.paper(S.empty()) if p.kind == "text" and p.size == 10.5], ["Nenhum investimento cadastrado."])
        body = self.paper(house(relatorio_ocultos=list(REL_CARDS["patrimonio"])))
        self.assertEqual([p.text for p in body], [wealth.NO_CARDS], "nem as notas")
        self.assertTrue(132 < body[0].y < 150)
