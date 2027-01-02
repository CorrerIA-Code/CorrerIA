"""As peças iguais dos relatórios em PDF: a parte do total, os gráficos em duas colunas, o cartão do alto e o pé."""
import unittest

from fakes import read_pdf

from shared import pdf, pdf_parts as P

COLOR = pdf.rgb_color("#C83C0A")


class TestParts(unittest.TestCase):
    def test_a_parte_do_total(self):
        self.assertEqual([P.part(*x) for x in ((26, 100), (1, 3), (8.24, 100), (1, 40), (1, 0), (0, 0))], ["26%", "33%", "8,2%", "2,5%", "0%", "0%"])

    def test_the_half_goes_up_as_on_the_screen(self):
        self.assertEqual([P.part(*x) for x in ((12.5, 100), (13.5, 100), (2.25, 100), (1, 3))], ["13%", "14%", "2,3%", "33%"])
        self.assertEqual((P.half_up(2.5), P.half_up(1.005, 2), P.half_up(-0.5)), (3, 1.01, -1))

    def test_mosaico(self):
        """Cada cartão na coluna mais curta; no fim, o último de cada coluna estica até o fundo do outro."""
        self.assertEqual(P.mosaic([100, 50, 60], 100, 700, 66), [(0, 0, 100, 122), (0, 1, 100, 50), (0, 1, 162, 60)])
        self.assertEqual([p[0] for p in P.mosaic([500, 500, 300], 100, 700, 66)], [0, 0, 1], "o que não cabe vai para a página seguinte")

    def test_o_alto_e_o_pe(self):
        doc = pdf.Document("t")
        icon_list = []
        end = P.top_edge(doc, 40, 500, COLOR, COLOR, "Casa", "a casa", "Relatório", ["12 itens", "28/12/2026"], lambda *a: icon_list.append(a[1:4]))
        self.assertEqual((end, icon_list), (32 + 88 + 13, [(58, 50, 52)]))
        P.foot(doc, 40, 540, COLOR, COLOR)
        one_only = read_pdf(doc.bytes())
        self.assertEqual(one_only, [["Casa", "IA", "· a casa", "Relatório", "12 itens", "28/12/2026", "Correr", "IA", " Code", P.OFFICIAL_LETTER]], "uma página só: sem o número")
        doc.add_new_page()
        P.foot(doc, 40, 540, COLOR, COLOR)
        self.assertIn("página 2 de 2", read_pdf(doc.bytes())[1])


if __name__ == "__main__":
    unittest.main()
