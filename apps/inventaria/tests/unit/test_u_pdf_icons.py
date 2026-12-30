"""Os ícones da tela no PDF: o pdf.py desenha um ícone de traço de 24 x 24 (path com os arcos, circle, ellipse, rect, line, polyline, polygon) em
curvas do PDF. O mesmo teste nos apps em Python que fazem PDF (o CorrerIA, o GerencIA e o InventarIA)."""
import importlib
import math
import unittest

importlib.import_module("_boot")  # o caminho do app, também com este arquivo sozinho
from shared import pdf


def point_list(ops):
    """Os pontos de chegada de cada operação (m, l, c), na ordem."""
    return [(round(v[-2], 3), round(v[-1], 3)) for op, v in ops if op != "h"]


def bezier(p0, c):
    """O ponto do meio de uma curva cúbica (p0, c1, c2, p3)."""
    x = (p0[0] + 3 * c[0] + 3 * c[2] + c[4]) / 8
    y = (p0[1] + 3 * c[1] + 3 * c[3] + c[5]) / 8
    return x, y


class TestShapes(unittest.TestCase):
    def test_as_formas_simples(self):
        (row, full_screen, dash), = pdf.svg_shapes('<line x1="3" x2="21" y1="9" y2="9"/>')
        self.assertEqual(row, [("m", (3.0, 9.0)), ("l", (21.0, 9.0))], "os atributos com número no nome (x1, y2)")
        self.assertEqual((full_screen, dash), (False, True), "de início, só o traço")
        (poli, _, _), = pdf.svg_shapes('<polyline points="1,2 3,4 5,6"/>')
        self.assertEqual(point_list(poli), [(1, 2), (3, 4), (5, 6)])
        (pg, _, _), = pdf.svg_shapes('<polygon points="1 2 3 4 5 6"/>')
        self.assertEqual(pg[-1], ("h", ()), "o polígono fecha")
        (ret, _, _), = pdf.svg_shapes('<rect x="3" y="3" width="18" height="18"/>')
        self.assertEqual(point_list(ret), [(3, 3), (21, 3), (21, 21), (3, 21)])
        (round_one, _, _), = pdf.svg_shapes('<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/>')
        self.assertEqual(sum(1 for op, _ in round_one if op == "c"), 4, "os quatro cantos em curva")
        (circ, _, _), = pdf.svg_shapes('<circle cx="12" cy="12" r="10"/>')
        self.assertEqual(point_list(circ), [(22, 12), (12, 22), (2, 12), (12, 2), (22, 12)])
        (eli, _, _), = pdf.svg_shapes('<ellipse cx="12" cy="12" rx="10" ry="5"/>')
        self.assertEqual(point_list(eli)[1], (12, 17))
        self.assertEqual(pdf.svg_shapes(""), [])

    def test_cheia_e_sem_traco(self):
        (_, full_screen, dash), = pdf.svg_shapes('<circle cx="16" cy="13.5" r="1.3" fill="currentColor" stroke="none"/>')
        self.assertEqual((full_screen, dash), (True, False))
        (_, full_screen, dash), = pdf.svg_shapes('<path d="M1 1h2" fill="none"/>')
        self.assertEqual((full_screen, dash), (False, True))

    def test_o_caminho_relativo_e_os_atalhos(self):
        ops = pdf.svg_path("M2 2h4v4H2V2zm10 0l2 2 2-2")
        self.assertEqual(point_list(ops), [(2, 2), (6, 2), (6, 6), (2, 6), (2, 2), (12, 2), (14, 4), (16, 2)])
        self.assertEqual(ops[5], ("h", ()), "o z fecha e o m seguinte é relativo ao começo")
        ops = pdf.svg_path("M0 0 10 0 10 10")
        self.assertEqual([op for op, _ in ops], ["m", "l", "l"], "os pares depois do primeiro de um M são linhas")
        ops = pdf.svg_path("M0 0C0 5 5 10 10 10S20 5 20 0")
        self.assertEqual(ops[2][1][:2], (15.0, 10.0), "o S reflete o controle de antes")
        ops = pdf.svg_path("M0 0s5 10 10 10")
        self.assertEqual(ops[1][1][:2], (0.0, 0.0), "um S sem C antes começa no ponto")
        ops = pdf.svg_path("M0 0Q5 10 10 0T20 0")
        self.assertEqual(point_list(ops), [(0, 0), (10, 0), (20, 0)])
        self.assertAlmostEqual(ops[2][1][0], 10 + 2 / 3 * 5, 3, msg="o T reflete o controle da Q")
        ops = pdf.svg_path("M0 0q5 10 10 0t10 0c1 1 2 2 3 3")
        self.assertEqual(point_list(ops)[-1], (23, 3))
        self.assertEqual(point_list(pdf.svg_path("M0 0t10 0")), [(0, 0), (10, 0)], "um T sem Q antes")

    def test_os_arcos(self):
        ops = pdf.svg_path("M2 12A10 10 0 0 1 22 12")
        self.assertEqual(point_list(ops)[-1], (22, 12))
        middle = bezier((2, 12), ops[1][1])
        self.assertAlmostEqual(math.dist(middle, (12, 12)), 10, 1, "o arco fica no círculo")
        ops2 = pdf.svg_path("M2 12A10 10 0 0 0 22 12")
        self.assertGreater(bezier((2, 12), ops2[1][1])[1], 12, "o outro sentido passa embaixo")
        self.assertLess(bezier((2, 12), ops[1][1])[1], 12)
        # o arco grande: mais de meio círculo, em mais de uma curva
        big = pdf.svg_path("M12 2a10 10 0 1 1-7.07 2.93")
        self.assertGreaterEqual(sum(1 for op, _ in big if op == "c"), 3)
        # o raio pequeno demais cresce até caber; o zero vira uma linha; o mesmo ponto, nada
        self.assertEqual(point_list(pdf.svg_path("M0 0A1 1 0 0 1 10 0"))[-1], (10, 0))
        self.assertEqual(pdf.svg_path("M0 0A0 5 0 0 1 10 0")[-1], ("c", (0.0, 0.0, 10.0, 0.0, 10.0, 0.0)))
        self.assertEqual(len(pdf.svg_path("M3 3A5 5 0 0 1 3 3")), 1)
        rotated = pdf.svg_path("M0 0A10 5 30 0 1 10 10")
        self.assertEqual(point_list(rotated)[-1], (10, 10), "a elipse girada também chega no ponto")


class TestIcon(unittest.TestCase):
    def ops(self, doc):
        return b" ".join(doc.pages[doc.current]).decode()

    def test_o_icone_no_pdf(self):
        doc = pdf.Document("t")
        doc.icon_name(10, 20, 24, '<path d="M20 6 9 17l-5-5"/>', (1, 0, 0))
        s = self.ops(doc)
        self.assertTrue(s.startswith(f"q 1.0000 0 0 -1.0000 10.00 {doc.page_height - 20:.2f} cm"), "a escala e o y de cima")
        self.assertIn("1.000 0.000 0.000 RG", s)
        self.assertIn("1 J 1 j", s, "as pontas e as juntas redondas")
        self.assertTrue(s.endswith("20 6 m 9 17 l 4 12 l S Q"), s)

    def test_cheio_sem_traco_e_vazio(self):
        doc = pdf.Document("t")
        doc.icon_name(0, 0, 12, '<circle cx="12" cy="12" r="2" fill="currentColor" stroke="none"/><rect x="1" y="1" width="2" height="2" fill="#000"/>', (0, 0, 0))
        s = self.ops(doc)
        self.assertIn(" f ", s + " ", "a forma cheia sem o traço")
        self.assertIn(" B ", s, "cheia e com o traço")
        doc2 = pdf.Document("t")
        doc2.icon_name(0, 0, 12, '<path d="M1 1" fill="none" stroke="none"/>', (0, 0, 0))
        self.assertTrue(self.ops(doc2).endswith("j Q"), "sem nada para pintar, só o q e o Q")

    def test_o_quadrado(self):
        doc = pdf.Document("t")
        doc.board_icon(10, 10, 20, '<path d="M1 1h2"/>', (0, 0, 1), (0.9, 0.9, 1))
        s = self.ops(doc)
        self.assertIn("0.900 0.900 1.000 rg", s, "o fundo claro")
        self.assertIn("0.000 0.000 1.000 RG", s, "o ícone na cor")
        self.assertIn("0.5000 0 0 -0.5000 14.00", s, "o ícone com 60% do lado, no meio")


class TestInReport(unittest.TestCase):
    """Os números com o ícone num quadrado e os gráficos com o ícone deles, os mesmos do viewReport."""

    def test_os_icones_do_relatorio(self):
        from reports import report_inventaria as report
        from test_u_report import NOW, HOME, CATS
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
        drawings, orig = [], pdf.Document.icon_name
        pdf.Document.icon_name = lambda doc, x, y, size, svg, *a, **k: (drawings.append(svg), orig(doc, x, y, size, svg, *a, **k))[1]
        try:
            report.generate_pdf(d)
        finally:
            pdf.Document.icon_name = orig
        I = report.ICON_SET
        for name in ("wallet", "package", "rooms", "grid", "gem"):
            self.assertIn(I[name], drawings, name)
        self.assertEqual(report.icon_of("Cômodos (continuação)", report.IC_CHART), I["rooms"])
        self.assertEqual(report.icon_of("Outro", report.IC_NUMBER), I["package"], "um título de fora")


class TestSignals(unittest.TestCase):
    """O que a letra do PDF não tem, e que antes virava «?»: a seta e os sinais de conta saem na Symbol, um parecido entra no
    lugar do que não há, e o emoji sai com o espaço dele."""

    def ops(self, doc):
        return b" ".join(doc.pages[doc.current]).decode("latin-1")

    def test_o_emoji_sai_com_o_espaco_dele(self):
        for before, after in (("Comprar 🎂 para a Ana", "Comprar para a Ana"), ("Casa 🏠", "Casa"), ("🏠 Casa", "Casa"), ("a🎂b", "ab"),
                              ("a 🎂🎉 🎂 b", "a b"), (" 🎂 meio", " meio"), ("1️⃣ Leite 🇧🇷 👨‍👩‍👧 fim", "1 Leite fim"), ("🎂", "")):
            self.assertEqual(pdf.readable(before), after)
            self.assertEqual(pdf.readable(after), after, "já legível, fica como está")
            self.assertEqual(pdf.width(before, 10), pdf.width(after, 10), "a medida é a do que sai no papel")

    def test_um_parecido_no_lugar_do_que_nao_ha(self):
        self.assertEqual(pdf.readable("−2 ≈ 3 · ◦ item · ⅓ · ș · a\tb · re\xadal · Ana\u0301"), "–2 ~ 3 · • item · 1/3 · s · a b · real · Aná")
        self.assertEqual(pdf.readable("Привет"), "??????", "a letra de outro alfabeto")

    def test_a_seta_sai_na_symbol(self):
        doc = pdf.Document("t")
        doc.text(10, 20, "Ana → sábado", 10)
        self.assertTrue(self.ops(doc).endswith("Td (Ana ) Tj /F3 10.00 Tf (\xae) Tj /F1 10.00 Tf ( s\xe1bado) Tj ET"), self.ops(doc))
        self.assertAlmostEqual(pdf.width("→", 10), 9.87)
        doc.text(10, 40, "≥≤", 10, True)
        self.assertTrue(self.ops(doc).endswith("Td /F3 10.00 Tf (\xb3\xa3) Tj /F2 10.00 Tf ET"), "a letra volta para o negrito")
        self.assertIn(b"/BaseFont /Symbol", doc.bytes())

    def test_so_um_emoji_nao_escreve_nada(self):
        doc = pdf.Document("t")
        doc.text(10, 20, "🎂")
        self.assertEqual(self.ops(doc), "")


if __name__ == "__main__":
    unittest.main()
