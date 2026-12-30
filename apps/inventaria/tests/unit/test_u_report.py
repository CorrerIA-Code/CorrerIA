"""O Relatório em PDF (o nome só Relatório): os números, os gráficos da tela Gráficos, os cômodos na ordem da casa, os bens por último, as fotos (ou
sem elas), o cabeçalho dos relatórios dos apps e a marca CorrerIA Code no pé; o pdf.py (o mesmo do GerencIA) com as fotos JPG e o espaço entre
as letras."""
import json
import os
import re
import unittest
import zlib
from datetime import datetime

from _boot import helpers  # noqa: F401  (põe o app no caminho)
from pdf_reader import problems, read
from shared import pdf
from reports import report_inventaria as report

with open(os.path.join(helpers.FIXTURE, "inventario.json"), encoding="utf-8") as _f:
    HOME = json.load(_f)
CATS = {"eletronicos": "Eletrônicos", "moveis": "Móveis", "cozinha": "Cozinha e bar", "utilidades": "Utilidades", "outros": "Outros",
        "tapetes": "Tapetes e têxteis", "decoracao": "Decoração e arte", "livros": "Livros e jogos", "plantas": "Plantas",
        "imoveis": "Imóveis", "veiculos": "Veículos"}
NOW = datetime(2026, 11, 7, 17, 5)


def thumb(name):
    p = os.path.join(helpers.FIXTURE, "thumbs", name or "")
    if not (name and os.path.isfile(p)):
        return None
    with open(p, "rb") as f:
        return f.read()


def texts(raw):
    """Os textos de todas as páginas (os conteúdos vêm comprimidos)."""
    out = []
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        try:
            out.append(zlib.decompress(m.group(1)).decode("latin-1"))
        except zlib.error:
            pass  # uma foto
    return "\n".join(out)


class Data(unittest.TestCase):
    def setUp(self):
        self.d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)

    def test_cabecalho_e_numeros(self):
        d = self.d
        self.assertEqual(d["quando"], "07/11/2026 às 17:05")
        self.assertEqual(d["contagem"], "38 itens em 6 cômodos")
        total = sum(i["value"] for i in HOME["items"])
        self.assertEqual(d["numeros"], [("Patrimônio", report.brl(total, False)), ("Itens", "38"), ("Cômodos", "6")])
        self.assertEqual(report.file_name(d), "inventario-2026-11-07.pdf")

    def test_categorias_na_cor_delas(self):
        """O PADROES.md ("Categorias com cor"): no gráfico das Categorias, a barra de cada uma na cor dela; sem a cor, a do app."""
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW, colors={"moveis": "#62b5ff", "eletronicos": "#ff77a9"})
        cats = {l["nome"]: l.get("cor") for l in next(g for g in d["valor"] if g["titulo"] == "Categorias")["linhas"]}
        self.assertEqual((cats["Móveis"], cats["Eletrônicos"]), ("#62b5ff", "#ff77a9"))
        self.assertTrue(any(v is None for v in cats.values()), "sem a cor, a do app")
        raw = report.generate_pdf(d, color="#f5c400", read_photo=thumb)
        self.assertEqual(problems(raw), [], "marcado para o leitor de tela")
        self.assertLessEqual({"H1", "H2", "Table", "TH", "Figure"}, read(raw).roles)
        self.assertTrue(raw.startswith(b"%PDF"))
        content = texts(raw)
        self.assertIn("0.384 0.710 1.000 rg", content, "a barra azul de Móveis")
        self.assertIn("1.000 0.467 0.663 rg", content, "a rosa de Eletrônicos")

    def test_graficos_como_na_tela(self):
        """Os que só repartem o valor em Onde está o valor (d["valor"]), depois dos que levam a uma ação (d["graficos"], os novos); as Faixas de
        valor saíram."""
        self.assertEqual(self.d["graficos"], [], "sem os novos (o graficos.para_pdf), nenhum")
        g = {x["titulo"]: x for x in self.d["valor"]}
        self.assertEqual(list(g), ["Cômodos", "Categorias", "Itens mais valiosos"])
        vs = [l["v"] for l in g["Cômodos"]["linhas"]]
        self.assertEqual(vs, sorted(vs, reverse=True), "do maior para o menor")
        self.assertEqual(sum(vs), self.d["casa_total"])
        self.assertEqual(g["Cômodos"]["linhas"][0]["sub"], "12 itens")
        self.assertEqual(len(g["Itens mais valiosos"]["linhas"]), 10)
        self.assertEqual(g["Itens mais valiosos"]["linhas"][0]["nome"], max(HOME["items"], key=lambda i: i["value"])["name"])

    def test_comodos_na_ordem_da_casa_e_os_itens_pelo_codigo(self):
        order = [r["name"] for r in sorted(HOME["rooms"], key=lambda r: r.get("order") or 0)]
        self.assertEqual([s["nome"] for s in self.d["secoes"]], order)
        codes = [i["codigo"] for i in self.d["secoes"][0]["itens"]]
        self.assertEqual(codes, sorted(codes))
        self.assertTrue(codes[0].endswith("-001"))

    def test_bens_por_ultimo_e_sem_fotos(self):
        rooms = HOME["rooms"] + [{"id": "bens", "name": "Bens", "code": "BEN", "kind": "bens", "order": 0}]
        items = HOME["items"] + [{"id": "b1", "room": "bens", "seq": 1, "name": "Terreno na serra", "cat": "imoveis", "value": 90000, "qty": "1"}]
        d = report.data(rooms, items, CATS, photos=False, now=NOW)
        self.assertEqual(d["secoes"][-1]["nome"], "Bens")
        self.assertTrue(d["secoes"][-1]["bens"])
        self.assertEqual(d["numeros"][0][0], "Na casa")
        self.assertEqual(d["numeros"][-1], ("Bens", "R$ 90.000"))
        self.assertEqual(d["valor"][-1]["titulo"], "Bens")
        self.assertTrue(all(i["foto"] is None for s in d["secoes"] for i in s["itens"]), "sem fotos")

    def test_sem_os_itens_da_casa(self):
        """Só com os bens e os consumíveis, nada de «0 itens em 0 cômodos» nem dos quadros zerados."""
        area = [{"id": "bens", "name": "Bens", "code": "BEN", "kind": "bens", "order": 0}]
        land = [{"id": "b1", "room": "bens", "seq": 1, "name": "Terreno na serra", "cat": "imoveis", "value": 90000, "qty": "1"}]
        soap = [{"id": "c1", "room": "cons", "seq": 1, "name": "Sabão", "cat": "c-outros"}]
        for rooms, items, consumables, count, numbers in ((area, land, None, "1 bem", [("Bens", "R$ 90.000")]), (area, land, soap, "1 bem", [("Bens", "R$ 90.000"), ("Consumíveis", "1")]),
                                                          ([], [], soap, "1 consumível", [("Consumíveis", "1")]), (area, [], None, "0 bens", [("Bens", "R$ 0")])):
            d = report.data(rooms, items, CATS, now=NOW, consumables=consumables, has_items=False)
            self.assertEqual((d["contagem"], d["numeros"]), (count, numbers))
            text = texts(report.generate_pdf(d, read_photo=thumb))
            self.assertNotRegex(text, r"\([^)]*(?:[Ii]te(?:m|ns)|c\xf4modo|C\xf4modo)[^)]*\) Tj")
        self.assertIn("(Nenhum bem cadastrado.) Tj", text)

    def test_formatos(self):
        self.assertEqual(report.brl(1234.5), "R$ 1.234,50")
        self.assertEqual(report.brl(28795), "R$ 28.795")
        self.assertEqual(report.brl(10.4, False), "R$ 10")
        self.assertEqual(report.brl_k(5100), "R$ 5,1 mil")
        self.assertEqual(report.brl_k(20400), "R$ 20 mil")
        self.assertEqual(report.brl_k(1_250_000), "R$ 1,2 mi")
        self.assertEqual(report.qty_count("~ 3"), "3")


class Pdf(unittest.TestCase):
    def test_o_relatorio(self):
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
        raw = report.generate_pdf(d, color="#b48cf6", ink="#7f56bb", read_photo=thumb)
        self.assertTrue(raw.startswith(b"%PDF-1.4") and raw.rstrip().endswith(b"%%EOF"))
        t = texts(raw)
        for s in ("(Inventar) Tj", "(IA) Tj", "(Relat\xf3rio) Tj", "(38 itens em 6 c\xf4modos \xb7 07/11/2026 \xe0s 17:05) Tj",
                  "(Onde est\xe1 o valor) Tj", "(Itens mais valiosos) Tj", "(Sala de estar) Tj", "(SAL-001) Tj", "(Subtotal) Tj",
                  "(Correr) Tj", "( Code) Tj", "(DESENVOLVIMENTO DE SOFTWARES) Tj", "0.90 Tc"):
            self.assertIn(s, t)
        self.assertNotIn("(Bens) Tj", t)
        self.assertNotIn("(Faixas de valor) Tj", t, "1.182.0: as Faixas de valor saíram")
        self.assertLess(t.index("(Onde est\xe1 o valor) Tj"), t.index("(Itens mais valiosos) Tj"), "o título antes das partes (o Cômodos de cima é o número)")
        pages = int(re.search(rb"/Count (\d+)", raw).group(1))
        self.assertGreaterEqual(pages, 2)
        self.assertIn(f"(p\xe1gina {pages} de {pages}) Tj", t)
        self.assertEqual(raw.count(b"/Subtype /Image"), len({i["photos"][0] for i in HOME["items"] if i.get("photos")}), "cada foto uma vez só")
        self.assertIn("0.706 0.549 0.965 rg", t, "a cor do módulo")

    def test_sem_fotos(self):
        d = report.data(HOME["rooms"], HOME["items"], CATS, photos=False, now=NOW)
        raw = report.generate_pdf(d, read_photo=thumb)
        self.assertNotIn(b"/Subtype /Image", raw)

    def test_o_valor_aparece_inteiro(self):
        """Com cinco números, «R$ 33.797» saía «R$ 33.…»: a letra diminui até caber, igual em todos."""
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
        big = [("Na casa", "R$ 33.797"), ("Itens", "38"), ("Cômodos", "6"), ("Consumíveis", "12"), ("Bens", "R$ 1.529.680")]
        letters = []
        for numbers in (big[:2], big[:1] + big[4:], big):
            t = texts(report.generate_pdf(dict(d, numeros=numbers)))
            did_find = [float(m.group(1)) for _, v in numbers for m in re.finditer(r"/F2 ([\d.]+) Tf[^\n]*\(" + re.escape(v) + r"\) Tj", t)]
            self.assertGreaterEqual(len(did_find), len(numbers), "nenhum valor cortado")
            letters.append(did_find[0])
            self.assertEqual({x for x in did_find if x > 11}, {did_find[0]}, "a mesma letra nos números")
        self.assertEqual(letters[:2], [17, 17], "cabendo, a letra de sempre")
        self.assertTrue(11 < letters[2] < 13, letters)

    def test_o_total_vai_com_a_ultima_linha(self):
        """O Subtotal caía sozinho na folha seguinte, sem dizer de qual cômodo era; e o nome do cômodo nunca fica sem item."""
        def sheets(raw):
            out = []
            for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
                try:
                    out.append(zlib.decompress(m.group(1)).decode("latin-1"))
                except zlib.error:
                    pass  # uma foto
            return [f for f in out if " Tj" in f]
        rooms = [{"id": "r1", "name": "Quarto azul", "code": "AZU", "order": 0}, {"id": "r2", "name": "Escritório", "code": "ESC", "order": 1}]
        for n in range(1, 46):
            items = [{"id": f"a{k}", "room": "r1", "seq": k, "name": f"Caixa {k}", "cat": "outros", "value": 10, "qty": "1"} for k in range(1, n + 1)]
            items += [{"id": "b1", "room": "r2", "seq": 1, "name": "Mesa", "cat": "moveis", "value": 50, "qty": "1"}]
            for photos in (True, False):
                d = report.data(rooms, items, CATS, photos=photos, now=NOW)
                for f in sheets(report.generate_pdf(d)):
                    chunks = f.split("(Subtotal) Tj")
                    for p in chunks[:-1]:
                        self.assertRegex(p, r"\((AZU|ESC)-\d{3}\) Tj", f"{n} itens: o Subtotal sozinho na folha")
                    if "(ITEM) Tj" in chunks[-1]:
                        self.assertRegex(chunks[-1].split("(ITEM) Tj")[-1], r"\((AZU|ESC)-\d{3}\) Tj", f"{n} itens: o título sem nenhum item")

    def test_casa_vazia(self):
        d = report.data([], [], CATS, now=NOW)
        t = texts(report.generate_pdf(d))
        self.assertIn("(Nenhum item cadastrado.) Tj", t)
        self.assertEqual(d["graficos"], [])


class Document(unittest.TestCase):
    def test_jpeg_info(self):
        self.assertIsNone(pdf.jpeg_info(b"nada"))
        wid, alt, comp = pdf.jpeg_info(thumb("cozinha-1.jpg"))
        self.assertTrue(wid > 0 and alt > 0 and comp == 3)

    def test_imagem_e_espaco(self):
        doc = pdf.Document("t", "InventarIA")
        self.assertFalse(doc.image(10, 10, 30, 30, b"x"))
        self.assertTrue(doc.image(10, 10, 30, 30, thumb("cozinha-1.jpg"), radius=4))
        doc.text(10, 60, "ABC", 8, True, space=1)
        doc.text(10, 80, "depois", 8)
        raw = doc.bytes()
        t = texts(raw)
        self.assertIn("/Im1 Do Q", t)
        self.assertRegex(t, r"q BT /F2 8\.00 Tf 1\.00 Tc .* Tj ET Q", "o espaço entre as letras só neste texto")
        self.assertRegex(raw.decode("latin-1"), r"/XObject << /Im1 \d+ 0 R >>")
        # a tabela de posições aponta para cada objeto
        s = raw.decode("latin-1")
        at = s.index("\nxref\n") + 1
        offs = [int(m.group(1)) for m in re.finditer(r"^(\d{10}) 00000 n $", s[at:], re.M)]
        for k, o in enumerate(offs, 1):
            self.assertTrue(s[o:].startswith(f"{k} 0 obj"))


if __name__ == "__main__":
    unittest.main()
