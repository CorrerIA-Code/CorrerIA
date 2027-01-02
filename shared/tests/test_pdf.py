"""O PDF feito à mão (pdf.py), usado pelo Relatório de patrimônio: a estrutura (objetos, xref, páginas) que os leitores
de PDF exigem, os acentos em WinAnsi, os caracteres que precisam de escape, as medidas do texto (largura, cortar com
"…", quebrar linhas), as formas e as páginas. Textos inventados."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import zlib

from fakes import read_pdf
from shared import pdf


def content(doc, k=0):
    """Os comandos do desenho da página k, já descompactados (sem as marcas do leitor de tela, que são do test_pdf_tags)."""
    b = doc.bytes()
    streams = [zlib.decompress(b[m.end():m.end() + int(m.group(1))])
               for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", b)]
    return "\n".join(x for x in streams[k].decode("latin-1").split("\n") if not re.fullmatch(r"EMC|/\w+ (BMC|<</MCID \d+>> BDC)", x))


class WithFolder(unittest.TestCase):
    def folder(self):
        p = tempfile.mkdtemp(prefix="pdf-teste-")
        self.addCleanup(shutil.rmtree, p, ignore_errors=True)
        return p


class TestStructure(WithFolder):
    def doc(self):
        d = pdf.Document("Relatório de teste")
        d.text(40, 60, "Olá, Ana!", 12, True)
        d.add_new_page()
        d.text(40, 60, "Segunda página", 10)
        return d

    def test_cabecalho_e_fim(self):
        b = self.doc().bytes()
        self.assertTrue(b.startswith(b"%PDF-1.4\n"))
        self.assertTrue(b.endswith(b"%%EOF\n"))

    def test_xref_aponta_para_cada_objeto(self):
        """Cada posição da tabela xref cai exatamente no começo do objeto (senão o leitor reclama ou não abre)."""
        b = self.doc().bytes()
        start = int(re.search(rb"startxref\n(\d+)\n", b).group(1))
        self.assertTrue(b[start:].startswith(b"xref\n0 "))
        n = int(re.search(rb"xref\n0 (\d+)\n", b).group(1))
        positions = re.findall(rb"(\d{10}) 00000 n \n", b)
        self.assertEqual(len(positions), n - 1)
        for i, p in enumerate(positions, 1):
            self.assertTrue(b[int(p):].startswith(b"%d 0 obj\n" % i), f"objeto {i}")
        self.assertIn(b"/Size %d /Root 1 0 R" % n, b)

    def test_paginas_e_fontes(self):
        b = self.doc().bytes()
        self.assertIn(b"/Type /Pages /Kids [", b)
        self.assertIn(b"/Count 2", b)
        self.assertEqual(b.count(b"/Type /Page /Parent 2 0 R"), 2)
        self.assertIn(b"/BaseFont /Helvetica /Encoding /WinAnsiEncoding", b)
        self.assertIn(b"/BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding", b)
        self.assertIn(b"/MediaBox [0 0 595.28 841.89]", b, "A4")

    def test_titulo_nos_dados_do_arquivo(self):
        self.assertIn(b"/Title (Relat\xf3rio de teste) /Producer (GerencIA)", self.doc().bytes())

    def test_texto_de_cada_pagina(self):
        self.assertEqual(read_pdf(self.doc().bytes()), [["Olá, Ana!"], ["Segunda página"]])

    @unittest.skipUnless(shutil.which("qpdf"), "precisa do qpdf")
    def test_qpdf_nao_acha_erro(self):
        file = self.folder() + "/t.pdf"
        with open(file, "wb") as f:
            f.write(self.doc().bytes())
        r = subprocess.run(["qpdf", "--check", file], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which("pdftotext"), "precisa do pdftotext (poppler)")
    def test_um_leitor_de_verdade_le_os_acentos(self):
        file = self.folder() + "/t.pdf"
        with open(file, "wb") as f:
            f.write(self.doc().bytes())
        r = subprocess.run(["pdftotext", "-enc", "UTF-8", file, "-"], capture_output=True)
        self.assertIn("Olá, Ana!", r.stdout.decode("utf-8"))
        self.assertIn("Segunda página", r.stdout.decode("utf-8"))


class TestText(unittest.TestCase):
    def test_acentos_em_winansi(self):
        d = pdf.Document()
        d.text(0, 0, "Patrimônio · Mãe · ação · R$ 1.000,00")
        self.assertEqual(read_pdf(d.bytes())[0], ["Patrimônio · Mãe · ação · R$ 1.000,00"])
        self.assertIn("Patrim\xf4nio \xb7 M\xe3e", content(d))

    def test_parenteses_e_barra_com_escape(self):
        d = pdf.Document()
        d.text(0, 0, r"LCI (ação) \ fim")
        self.assertIn(r"(LCI \(a", content(d))
        self.assertIn(r"\) \\ fim) Tj", content(d))
        self.assertEqual(read_pdf(d.bytes())[0], [r"LCI (ação) \ fim"])

    def test_menos_e_aproximadamente_viram_parecidos(self):
        """O "−" e o "≈" dos rótulos do app não existem na WinAnsi: viram "–" e "~" (e medem como eles)."""
        d = pdf.Document()
        d.text(0, 0, "−R$ 5 · ≈ 9% a.a.")
        self.assertEqual(read_pdf(d.bytes())[0], ["–R$ 5 · ~ 9% a.a."])
        self.assertEqual(pdf.width("−", 10), pdf.width("–", 10))

    def test_texto_vazio_nao_escreve_nada(self):
        d = pdf.Document()
        d.text(0, 0, "")
        d.text(0, 0, None)
        self.assertEqual(read_pdf(d.bytes()), [[]])

    def test_o_que_nao_cabe_em_winansi_vira_interrogacao_e_o_emoji_sai(self):
        """O emoji sai com o espaço dele (a letra do PDF não tem o desenho); outra letra de fora diz em que língua está."""
        d = pdf.Document()
        d.text(0, 0, "Casa 🏠")
        d.text(0, 20, "Casa 家")
        self.assertEqual(read_pdf(d.bytes())[0], ["Casa", "Casa (em chinês)"])

    def test_negrito_cor_e_posicao(self):
        d = pdf.Document()
        d.text(40, 100, "Ana", 12, True, (1, 0, 0))
        c = content(d)
        self.assertIn("/F2 12.00 Tf 1.000 0.000 0.000 rg 40.00 741.89 Td (Ana) Tj", c, "y conta de cima: 841.89 - 100")
        d.text(40, 100, "Beto")
        self.assertIn("/F1 10.00 Tf", content(d))

    def test_alinhar_a_direita_e_no_centro(self):
        d = pdf.Document()
        w = pdf.width("Beto", 10)
        d.text(100, 0, "Beto", align="direita")
        d.text(100, 0, "Beto", align="centro")
        c = content(d)
        self.assertIn(f"{100 - w:.2f} 841.89 Td (Beto)", c)
        self.assertIn(f"{100 - w / 2:.2f} 841.89 Td (Beto)", c)


class TestMeasures(unittest.TestCase):
    def test_largura_pelas_metricas_da_helvetica(self):
        self.assertAlmostEqual(pdf.width("Hello", 10), (722 + 556 + 222 + 222 + 556) / 100)
        self.assertAlmostEqual(pdf.width("Hello", 10, True), (722 + 556 + 278 + 278 + 611) / 100)
        self.assertEqual(pdf.width("", 10), 0)

    def test_letra_acentuada_mede_como_sem_acento(self):
        self.assertEqual(pdf.width("ação", 10), pdf.width("acao", 10))
        self.assertEqual(pdf.width("Ã", 10, True), pdf.width("A", 10, True))

    def test_simbolos(self):
        self.assertAlmostEqual(pdf.width("…", 10), 10)
        self.assertAlmostEqual(pdf.width("·", 10), 2.78)
        self.assertAlmostEqual(pdf.width("R$\xa01", 10), pdf.width("R$ 1", 10), msg="o espaço que não parte mede como o comum")
        self.assertEqual(pdf.width("中", 10), pdf.width("(em chinês)", 10), "o que não dá para escrever mede como o que sai no lugar")

    def test_cortar(self):
        self.assertEqual(pdf.cut("CDB Azul", 200, 10), "CDB Azul", "cabe: inteiro")
        t = pdf.cut("CDB do Banco Azul com um nome bem comprido", 80, 10)
        self.assertTrue(t.endswith("…"))
        self.assertLessEqual(pdf.width(t, 10), 80)
        self.assertNotIn(" …", t, "sem espaço antes do …")
        self.assertEqual(pdf.cut(12345, 200, 10), "12345")

    def test_cortar_numa_largura_minima(self):
        self.assertEqual(pdf.cut("Ana", 2, 10), "…")

    def test_quebrar(self):
        text = "Valores de hoje estimados a partir do último valor informado e dos índices. Antes do imposto de renda."
        rows = pdf.break_text(text, 150, 8)
        self.assertGreater(len(rows), 1)
        self.assertEqual(" ".join(rows), text)
        for l in rows:
            self.assertLessEqual(pdf.width(l, 8), 150)

    def test_quebrar_respeita_as_linhas_do_texto(self):
        self.assertEqual(pdf.break_text("Ana\nBeto", 500, 10), ["Ana", "Beto"])

    def test_palavra_maior_que_a_linha_fica_inteira(self):
        self.assertEqual(pdf.break_text("Supercalifragilístico", 20, 10), ["Supercalifragilístico"])

    def test_cor(self):
        self.assertEqual(pdf.rgb_color("#ff0000"), (1, 0, 0))
        self.assertEqual(pdf.rgb_color("56AEFF"), (0x56 / 255, 0xAE / 255, 1))
        self.assertEqual(pdf.rgb_color("#fff"), (0, 0, 0), "só #rrggbb")
        self.assertEqual(pdf.rgb_color("#zzzzzz"), (0, 0, 0))
        self.assertEqual(pdf.rgb_color(None), (0, 0, 0))


class TestShapes(unittest.TestCase):
    def test_linha(self):
        d = pdf.Document()
        d.row(40, 100, 200, 100, (0, 0, 1), 1.5)
        self.assertIn("0.000 0.000 1.000 RG 1.50 w 40.00 741.89 m 200.00 741.89 l S", content(d))

    def test_retangulo_com_borda_fundo_ou_os_dois(self):
        d = pdf.Document()
        d.rectangle(10, 20, 100, 50, border=(0, 0, 0))
        d.rectangle(10, 20, 100, 50, background=(1, 1, 1))
        d.rectangle(10, 20, 100, 50, border=(0, 0, 0), background=(1, 1, 1))
        rows = content(d).splitlines()
        self.assertEqual(rows[0], "0.000 0.000 0.000 RG 0.60 w 10.00 771.89 100.00 50.00 re S")
        self.assertEqual(rows[1], "1.000 1.000 1.000 rg 10.00 771.89 100.00 50.00 re f")
        self.assertTrue(rows[2].endswith("re B"))

    def test_retangulo_arredondado(self):
        d = pdf.Document()
        d.rectangle(10, 20, 100, 50, background=(1, 1, 1), radius=6)
        c = content(d)
        self.assertEqual(c.count(" c "), 4, "um arco em cada canto")
        self.assertTrue(c.endswith(" h f"))
        self.assertIn("16.00 771.89 m", c, "começa depois do arco de baixo")

    def test_raio_maior_que_a_metade_vira_pilula(self):
        d = pdf.Document()
        d.rectangle(0, 0, 100, 10, background=(0, 0, 0), radius=50)
        self.assertIn("5.00 831.89 m 95.00 831.89 l", content(d), "o raio fica na metade da altura")


class TestPages(unittest.TestCase):
    def test_ir_para_uma_pagina_anterior(self):
        d = pdf.Document()
        d.text(0, 0, "Um")
        d.add_new_page()
        d.text(0, 0, "Dois")
        d.go_to_pos(0)
        d.text(0, 0, "Pé da primeira")
        self.assertEqual(read_pdf(d.bytes()), [["Um", "Pé da primeira"], ["Dois"]])

    def test_nova_pagina_desenha_na_nova(self):
        d = pdf.Document()
        d.go_to_pos(0)
        d.add_new_page()
        self.assertEqual(d.current, 1)

    def test_medidas_da_pagina(self):
        d = pdf.Document()
        self.assertEqual((d.page_width, d.page_height), pdf.A4)

    def test_pagina_deitada(self):
        d = pdf.Document(horizontal=True)
        self.assertEqual((d.page_width, d.page_height), (pdf.A4[1], pdf.A4[0]))
        d.text(40, 100, "Ana")
        d.row(0, 10, 50, 10)
        d.rectangle(0, 0, 10, 10, background=(0, 0, 0))
        b = d.bytes()
        self.assertIn(b"/MediaBox [0 0 841.89 595.28]", b)
        c = content(d)
        self.assertIn("40.00 495.28 Td (Ana)", c, "y conta de cima na página deitada (595.28 - 100)")
        self.assertIn("0.00 585.28 m 50.00 585.28 l", c)
        self.assertIn("0.00 585.28 10.00 10.00 re f", c)


def jpg(wid, alt, comp=3, marker=0xC0, extras=b""):
    """Um JPG mínimo (só os cabeçalhos que o pdf.py lê): SOI, segmentos extras, o SOF com as medidas e EOI."""
    sof = bytes([0xFF, marker]) + (8 + 3 * comp).to_bytes(2, "big") + b"\x08" + alt.to_bytes(2, "big") + wid.to_bytes(2, "big") + bytes([comp]) + b"\x01\x11\x00" * comp
    return b"\xff\xd8" + extras + sof + b"\x00" * 8 + b"\xff\xd9"


class TestPhotos(WithFolder):
    """As fotos do relatório (o mesmo pdf.py do InventarIA): só JPG, cobrindo a caixa, com os cantos arredondados."""
    APP0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"

    def test_medidas_do_jpg(self):
        self.assertEqual(pdf.jpeg_info(jpg(40, 30)), (40, 30, 3))
        self.assertEqual(pdf.jpeg_info(jpg(40, 30, comp=1, marker=0xC2, extras=self.APP0)), (40, 30, 1), "progressivo, depois de um APP0")
        self.assertEqual(pdf.jpeg_info(b"\xff\xd8\x00\x00" + jpg(8, 6)[2:]), (8, 6, 3), "pula o que não é marcador")
        self.assertEqual(pdf.jpeg_info(b"\xff\xd8\xff\xff" + jpg(8, 6)[2:]), (8, 6, 3), "o enchimento 0xFF também")
        self.assertEqual(pdf.jpeg_info(b"\xff\xd8\xff\xd0" + jpg(8, 6)[2:]), (8, 6, 3), "os marcadores sem tamanho (RST)")

    def test_o_que_nao_e_jpg(self):
        for nothing_val in (None, b"", b"\x89PNG\r\n\x1a\n" + b"\x00" * 20, b"\xff\xd8\xff\xd9"):
            with self.subTest(nada=nothing_val[:4] if nothing_val else nothing_val):
                self.assertIsNone(pdf.jpeg_info(nothing_val))
        self.assertIsNone(pdf.jpeg_info(jpg(0, 30)), "sem largura")
        self.assertIsNone(pdf.jpeg_info(jpg(40, 30, comp=2)), "nem cinza, nem RGB, nem CMYK")
        self.assertIsNone(pdf.jpeg_info(jpg(40, 30, marker=0xC4)), "C4 é a tabela de Huffman, não as medidas")

    def test_foto_cobre_a_caixa_e_entra_uma_vez(self):
        d = pdf.Document()
        photo = jpg(200, 100)
        self.assertTrue(d.image(10, 20, 50, 50, photo, radius=6))
        self.assertTrue(d.image(70, 20, 50, 50, photo), "a mesma foto de novo")
        self.assertFalse(d.image(0, 0, 10, 10, b"nada"))
        c = content(d)
        # 200x100 numa caixa 50x50: escala 0,5 pela altura, 100 de largura, centrada (sobra 25 de cada lado)
        self.assertIn("100.00 0 0 50.00 -15.00 771.89 cm /Im1 Do Q", c)
        self.assertIn("100.00 0 0 50.00 45.00 771.89 cm /Im1 Do Q", c, "a mesma imagem, sem copiar")
        self.assertRegex(c, r"q 16\.00 771\.89 m .* c h W n", "o recorte com os cantos arredondados (raio 6)")
        self.assertIn("q 70.00 771.89 50.00 50.00 re W n", c, "sem raio, um retângulo")
        b = d.bytes()
        self.assertEqual(b.count(b"/Subtype /Image"), 1)
        self.assertIn(b"/Width 200 /Height 100 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode", b)
        self.assertIn(b"/XObject << /Im1 ", b)
        self.assertIn(photo, b, "o JPG vai inteiro")

    def test_cinza_e_cmyk(self):
        d = pdf.Document()
        d.image(0, 0, 10, 10, jpg(4, 4, comp=1))
        d.image(0, 0, 10, 10, jpg(4, 4, comp=4))
        b = d.bytes()
        self.assertIn(b"/ColorSpace /DeviceGray", b)
        self.assertIn(b"/ColorSpace /DeviceCMYK /Decode [1 0 1 0 1 0 1 0]", b, "o CMYK do Photoshop vem invertido")

    def test_foto_de_verdade(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "apps", "gerencia", "tests", "e2e", "fixtures", "print.jpg"), "rb") as f:
            photo = f.read()
        wid, alt, comp = pdf.jpeg_info(photo)
        self.assertTrue(wid > 0 and alt > 0 and comp in (1, 3))
        d = pdf.Document()
        d.image(40, 40, 120, 80, photo, radius=8)
        if shutil.which("qpdf"):
            file = os.path.join(self.folder(), "foto.pdf")
            with open(file, "wb") as f:
                f.write(d.bytes())
            r = subprocess.run(["qpdf", "--check", file], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_poligono(self):
        d = pdf.Document()
        d.polygon([(0, 0), (10, 0)])
        d.polygon([(0, 0), (10, 0), (5, 8)], background=(1, 0, 0))
        c = content(d)
        self.assertEqual(c.count(" h f"), 1, "com menos de 3 pontos, nada")
        self.assertIn("1.000 0.000 0.000 rg 0.00 841.89 m 10.00 841.89 l 5.00 833.89 l h f", c)
