"""A tabela da Anvisa no limite: o dia do arquivo, a planilha lida aos pedaços, a dose, o código de barras, e o remédio que não pode ser trocado por outro.
Laboratórios, marcas e preços inventados."""
import io
import os
import unittest
import zipfile
from unittest import mock

from support import OneServer

COM30 = "50 MG COM REV CT BL AL PLAS OPC X 30"


def row(subst, product, lab="LUME", kind="Genérico", apres=COM30, cnpj="11.111.111/0001-11", stripe="Tarja Vermelha", **more):
    return {"subst": subst, "produto": product, "lab": lab, "cnpj": cnpj, "tipo": kind, "regime": "Regulado", "apres": apres, "tarja": stripe, "ean1": "", "pmc 18": "20,00", **more}


class Base(OneServer):
    def setUp(self):
        from integrations import cmed
        self.C = cmed
        self.made = 0

    def base(self, *rows):
        """A base de verdade, feita destas linhas da planilha."""
        self.made += 1
        path = os.path.join(self.folder, f"{self.id()}-{self.made}.db")
        with mock.patch.object(self.C, "read_spreadsheet", lambda _: iter(rows)):
            self.assertEqual(self.C.assemble("x", path), len(rows))
        b = self.C.Base(path)
        self.addCleanup(b.closes)
        return b


class Sheet(Base):
    def test_the_real_one_fits(self):
        """A planilha tem uns 13 MB, e a maior parte dela, aberta, uns 70 MB: as duas cabem com folga."""
        self.assertTrue(26 << 20 < self.C.LOW_MAX < 200 << 20)
        self.assertTrue(140 << 20 < self.C.OPEN_MAX < 1000 << 20)

    def test_the_day_in_the_name(self):
        """O dia 1º, o 31 e dezembro valem; o mês 13 e o dia 32 não são um dia."""
        for file, want in (("lista_20261201_0930.xlsx", "202612010930"), ("lista_20260131.xlsx", "20260131"), ("lista_20261305.xlsx", "x"), ("lista_20261132.xlsx", "x"), ("lista_20261100.xlsx", "x"), ("lista.xlsx", "x")):
            got = self.C._version(file, "")
            self.assertEqual(got if want != "x" else got[:1], want, file)
        self.assertEqual(self.C._version("lista.xlsx", "atualizada em 05/12/2026"), "20261205")

    def book(self, sheet, texts=()):
        f = io.BytesIO()
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{t}</t></si>" for t in texts) + "</sst>")
            z.writestr("xl/worksheets/sheet1.xml", "<sheetData>" + sheet + "</sheetData>")
        f.seek(0)
        return f

    def test_in_small_bites(self):
        """O acento partido no meio de dois pedaços chega inteiro; o número não é tomado por um texto; e o primeiro texto é o de número 0."""
        sheet = '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>1</v></c><c r="C1" t="s"><v>1</v></c><c r="D1" t="s"><v>2</v></c><c r="E1" t="inlineStr"><is><t>ção</t></is></c></row>'
        for size in (7, 8, 9, 10, 11):
            with mock.patch.object(self.C, "CHUNK", size), zipfile.ZipFile(self.book(sheet, ("ação é", "ênio"))) as z:
                texts = self.C._Texts(z)
            self.assertEqual([texts[i] for i in range(-1, 3)], ["", "ação é", "ênio", ""], size)
        with zipfile.ZipFile(self.book(sheet, ("ação é", "ênio"))) as z:
            self.assertEqual(list(self.C._rows(z, "xl/worksheets/sheet1.xml", self.C._Texts(z))), [{"A": "ação é", "B": "1", "C": "ênio", "D": "", "E": "ção"}])

    def test_the_header_comes_after_the_title(self):
        """A planilha traz linhas de título antes do cabeçalho; e uma lista sem a coluna do preço ao consumidor não é a da farmácia."""
        names = ["SUBSTÂNCIA", "LABORATÓRIO", "EAN 1", "PRODUTO", "APRESENTAÇÃO", "TIPO DE PRODUTO", "REGIME DE PREÇO"]
        line = lambda cells: dict(zip("ABCDEFGH", cells))
        self.assertIsNone(self.C._header(line(names)))
        self.assertEqual(self.C._header(line([*names, "PMC 17,5 %"]))["H"], "pmc 17.5")
        rows = [line(["CMED"]), line(["Lista"]), line([*names, "PMC 18 %"]), line(["LOSARTANA", "LUME", "1", "P", "A", "Novo", "Regulado", "20,00"])]
        self.swap(self.C, _rows=lambda z, tab, texts: iter(rows))
        self.assertEqual([r["pmc 18"] for r in self.C.read_spreadsheet(self.book(""))], ["20,00"])


class Reading(Base):
    def test_numbers(self):
        """«2.5» é dois e meio; «1.000» é mil; «0.125» é menos de um."""
        for text, want in (("2.5", 2.5), ("1.000", 1000), ("0.125", 0.125), ("1.000,5", 1000.5), ("12,5", 12.5)):
            self.assertEqual(self.C._number(text), want, text)

    def test_shapes(self):
        """O pó para solução é a solução; o pó que não diz isso continua pó, e o comprimido também."""
        for text, want in (("po sol or", "sol po"), ("po liof", "po liof"), ("com sol", "com sol"), ("po sus or", "sus"), ("com rev", "com")):
            self.assertEqual(self.C._shape(text), want, text)

    def test_how_many(self):
        """Uma cartela de 30 tem 30; com duas, o total não está escrito, e fica sem quantidade."""
        for text, want in ((COM30, "30"), ("50 MG COM CT 1 BL AL X 30", "30"), ("50 MG COM CT 2 BL AL X 30", "")):
            self.assertEqual(self.C.presents(text)["quant"], want, text)

    def test_cents_and_codes(self):
        for v, want in (("0,85", 85), ("1,00", 100), ("1.234,50", 123450), ("-", 0), ("0", 0), ("38.2", 3820)):
            self.assertEqual(self.C._cents(v), want, v)
        for v, want in (("7891234567895", "7891234567895"), ("01234565", "0000001234565"), ("123456", ""), ("17891234567892", "17891234567892"), ("178912345678921", "")):
            self.assertEqual(self.C._ean(v), want, v)

    def test_the_way_it_is_released(self):
        """«XR» na loja é o «retard» da planilha; mastigável, não. Sem dizer nada, vale o comum."""
        pick = lambda ways, *shapes: self.C._choose_method({"jeitos": set(ways), "formas": []}, set(shapes))
        self.assertEqual(pick({"prol"}, "cap lib retard", "cap"), "cap lib retard")
        self.assertIsNone(pick({"mast"}, "cap lib retard", "cap"))
        self.assertEqual(pick((), "com", "com film", "com lib prol"), "com")
        self.assertIsNone(pick((), "com film", "com past"))


class Medicine(Base):
    def test_each_laboratory_counts_once(self):
        """O CNPJ diz qual é o laboratório; sem ele, o nome."""
        b = self.base(row("LOSARTANA", "LOSARTANA", "LUME UM"), row("LOSARTANA", "LOSARTANA", "LUME DOIS"), row("LOSARTANA", "LOSARTANA", "SERRA", cnpj=""), row("LOSARTANA", "LOSARTANA", "MAR", cnpj=None))
        self.assertEqual(sorted({r["cnpj"] for r in b._ap("1=1")}), ["11111111000111", "MAR", "SERRA"])
        self.assertEqual(b.query("Losartana 50 mg 30 comprimidos")["genericos"], 3)

    def test_what_is_a_brand(self):
        """O nome de três letras é marca; o de duas, o que é só um número e o que é o nome da própria substância, não."""
        b = self.base(row("IBUPROFENO", "IBUPROFENO"), row("LOSARTANA POTÁSSICA", "LOSARTANA POTÁSSICA", kind="Similar"), row("LOSARTANA POTÁSSICA", "ZUL", kind="Novo"), row("LOSARTANA POTÁSSICA", "ZU", kind="Novo"), row("LOSARTANA POTÁSSICA", "123", kind="Novo"))
        self.assertEqual(sorted(b.brands), ["zul"])

    def test_the_brand_in_the_name(self):
        """De duas marcas que começam igual, a que está escrita; da curta e da comprida, a comprida."""
        b = self.base(row("LOSARTANA", "NEOLUME SOL", kind="Novo"), row("IBUPROFENO", "NEOLUME MAR", kind="Novo"), row("OMEPRAZOL", "NEOLUME", kind="Novo"))
        for name, want in (("neolume sol", ("neolume", "sol")), ("neolume mar", ("neolume", "mar")), ("neolume 50", ("neolume",)), ("remedio neolume mar", ("neolume", "mar"))):
            self.assertEqual(b._brand(name.split())[0], want, name)
        self.assertEqual({r["subst"] for r in b._by_name("Neolume Mar 50 mg 30 comprimidos")[0]}, {"ibuprofeno"})

    def test_another_salt_is_another_medicine(self):
        """O diclofenaco sódico não é o potássico: na dúvida, o app não diz nada."""
        b = self.base(row("DICLOFENACO POTÁSSICO", "DICLOFENACO POTÁSSICO"))
        self.assertIsNone(b._by_name("Diclofenaco sódico 50 mg 30 comprimidos"))
        self.assertEqual(len(b._by_name("Diclofenaco potássico 50 mg 30 comprimidos")[0]), 1)

    def test_without_a_generic(self):
        """Sem genérico, o nome da substância acha o que houver; e a associação não toma o lugar da substância sozinha."""
        b = self.base(row("LOSARTANA", "ZARTALUME", kind="Similar"), row("LOSARTANA;IBUPROFENO", "DUALUME", kind="Similar", apres="50 MG + 50 MG COM REV CT BL AL PLAS OPC X 30"))
        self.assertEqual([r["produto"] for r in b._by_name("Losartana 50 mg 30 comprimidos")[0]], ["ZARTALUME"])

    def test_two_medicines_in_one_name(self):
        """O nome cabe em duas substâncias: não escolhe uma."""
        b = self.base(row("AMBROXOL", "AMBROXOL"), row("DOMPERIDONA", "DOMPERIDONA"))
        self.assertEqual([len(b._by_name(f"{n} 50 mg 30 comprimidos")[0]) for n in ("Ambroxol", "Domperidona")], [1, 1])
        self.assertIsNone(b._by_name("Ambroxol Domperidona 50 mg 30 comprimidos"))

    def test_does_it_need_a_prescription(self):
        """Metade sem tarja ainda pede a receita; só a maioria sem tarja a dispensa."""
        free, red = "Tarja Sem Tarja", "Tarja Vermelha"
        for stripes, want in (((free, red), True), ((free, free, red), False), ((free, free, red, red, red), True), ((free,), False)):
            b = self.base(*(row("LOSARTANA", "LOSARTANA", stripe=s) for s in stripes))
            self.assertIs(b.query("Losartana 50 mg 30 comprimidos")["receita"], want, stripes)


if __name__ == "__main__":
    unittest.main()
