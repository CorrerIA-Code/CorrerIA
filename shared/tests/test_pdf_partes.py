"""As peças iguais dos relatórios em PDF: a parte do total, os gráficos em duas colunas, o cartão do alto e o pé."""
import unittest

from fakes import ler_pdf

from shared import pdf, pdf_partes as P

COR = pdf.cor_rgb("#C83C0A")


class TestPartes(unittest.TestCase):
    def test_a_parte_do_total(self):
        self.assertEqual([P.parte(*x) for x in ((26, 100), (1, 3), (8.24, 100), (1, 40), (1, 0), (0, 0))], ["26%", "33%", "8,2%", "2,5%", "0%", "0%"])

    def test_mosaico(self):
        """Cada cartão na coluna mais curta; no fim, o último de cada coluna estica até o fundo do outro."""
        self.assertEqual(P.mosaico([100, 50, 60], 100, 700, 66), [(0, 0, 100, 122), (0, 1, 100, 50), (0, 1, 162, 60)])
        self.assertEqual([p[0] for p in P.mosaico([500, 500, 300], 100, 700, 66)], [0, 0, 1], "o que não cabe vai para a página seguinte")

    def test_o_alto_e_o_pe(self):
        doc = pdf.Documento("t")
        icones = []
        fim = P.alto(doc, 40, 500, COR, COR, "Casa", "a casa", "Relatório", ["12 itens", "28/12/2026"], lambda *a: icones.append(a[1:4]))
        self.assertEqual((fim, icones), (32 + 88 + 13, [(58, 50, 52)]))
        P.pe(doc, 40, 540, COR, COR)
        so_uma = ler_pdf(doc.bytes())
        self.assertEqual(so_uma, [["Casa", "IA", "· a casa", "Relatório", "12 itens", "28/12/2026", "Correr", "IA", " Code", P.OFICIO]], "uma página só: sem o número")
        doc.nova_pagina()
        P.pe(doc, 40, 540, COR, COR)
        self.assertIn("página 2 de 2", ler_pdf(doc.bytes())[1])


if __name__ == "__main__":
    unittest.main()
