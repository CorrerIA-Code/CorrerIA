"""As marcas de acessibilidade do PDF (pdf_tags.py): a língua, o título, os títulos em níveis, as tabelas com cabeçalho, as figuras com texto e o que é
enfeite. O desenho continua o mesmo. Textos inventados."""
import re
import unittest
import zlib

from pdf_reader import flat, read
from shared import pdf, pdf_partes


def report():
    doc = pdf.Documento("Relatório de teste")
    doc.retangulo(30, 30, 500, 60, fundo=(1, 1, 1))
    doc.texto(40, 60, "Relatório", 22, True, tag="H1")
    doc.texto(40, 80, "Dezembro de 2026")
    doc.texto(40, 110, "Compras", 14, True, tag="H2")
    with doc.tag("Table"):
        with doc.tag("TR", cell="TH"):
            doc.texto(40, 130, "Item", 9, True)
            doc.texto(300, 130, "Valor", 9, True)
        doc.linha(40, 134, 400, 134)
        with doc.tag("TR"):
            with doc.tag("TD"):
                doc.texto(40, 150, "Café")
                doc.texto(80, 150, "(500 g)")
            doc.texto(300, 150, "R$ 20")
        doc.nova_pagina()
        with doc.tag("TR"):
            doc.texto(40, 60, "Leite")
            doc.texto(300, 60, "R$ 6 → 7")
        doc.begin("TR")
        doc.texto(40, 80, "")
        doc.texto(300, 80, "R$ 26")
        doc.end()
    doc.begin("L", "LI", "LBody")
    doc.texto(40, 90, "Pão")
    doc.texto(80, 90, "2 x")
    doc.end(3)
    with doc.tag("Figure", alt="Gastos: novembro, R$ 10; dezembro, R$ 26"):
        doc.retangulo(40, 80, 10, 60, fundo=(0, 0, 0))
        doc.texto(40, 150, "nov")
    with doc.artifact():
        doc.texto(500, 800, "página 2 de 2")
        with doc.tag("P"):
            doc.texto(400, 800, "marca")
    return doc


class Marks(unittest.TestCase):
    def test_a_arvore_na_ordem_de_leitura(self):
        tree = read(report().bytes()).tree
        self.assertEqual(tree, [
            ("H1", "Relatório"), ("P", "Dezembro de 2026"), ("H2", "Compras"),
            ("Table", [("TR", [("TH", "Item"), ("TH", "Valor")]), ("TR", [("TD", "Café (500 g)"), ("TD", "R$ 20")]), ("TR", [("TD", "Leite"), ("TD", "R$ 6  \xae  7")]), ("TR", [("TD", ""), ("TD", "R$ 26")])]),
            ("L", [("LI", [("LBody", "Pão 2 x")])]),
            ("Figure", "Gastos: novembro, R$ 10; dezembro, R$ 26")])

    def test_a_lingua_o_titulo_e_nada_solto(self):
        got = read(report().bytes())
        for piece in ("/Lang (pt-BR)", "/MarkInfo << /Marked true >>", "/DisplayDocTitle true"):
            self.assertIn(piece, got.catalog)
        self.assertEqual(got.loose, [])
        self.assertNotIn("página 2 de 2", str(got.tree), "o pé é enfeite")

    def test_o_cabecalho_da_tabela_diz_que_e_da_coluna(self):
        data = report().bytes()
        self.assertEqual(len(re.findall(rb"/S /TH .*?/Scope /Column", data)), 2)

    def test_o_desenho_e_o_mesmo(self):
        doc = report()
        for k, ops in enumerate(doc.paginas):
            stream = [x for x in doc.tags.content(k, ops).split(b"\n") if not re.fullmatch(rb"EMC|/\w+ (BMC|<</MCID \d+>> BDC)", x)]
            self.assertEqual(b"\n".join(stream), b"\n".join(ops))

    def test_cada_pagina_acha_a_marca_de_cada_numero(self):
        data = report().bytes()
        self.assertEqual(sorted(re.findall(rb"/StructParents (\d+)", data)), [b"0", b"1"])
        self.assertIn(b"/ParentTree << /Nums [0 ", data)

    def test_um_documento_vazio(self):
        got = read(pdf.Documento("Nada").bytes())
        self.assertEqual((flat(got.tree), got.loose), ([("P", "")], []))


class SharedParts(unittest.TestCase):
    def test_o_cartao_do_alto_tem_o_titulo_e_o_pe_e_enfeite(self):
        doc = pdf.Documento("Relatório")
        pdf_partes.alto(doc, 40, 500, (0, 0, 0), (0, 0, 0), "Gerenc", "finanças", "Relatório", ["12 itens"], lambda d, x, y, t, c: d.icone(x, y, t, '<path d="M2 2L20 20"/>', c))
        doc.nova_pagina()
        doc.texto(40, 60, "Fim")
        pdf_partes.pe(doc, 40, 540, (0, 0, 0), (0, 0, 0))
        self.assertEqual(flat(read(doc.bytes()).tree), [("P", "Gerenc IA · finanças"), ("H1", "Relatório"), ("P", "12 itens"), ("P", "Fim")])


if __name__ == "__main__":
    unittest.main()
