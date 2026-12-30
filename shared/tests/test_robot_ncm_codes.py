"""Os códigos fiscais do InventarIA na lista oficial do NCM (tools/tables/robot/ncm_codes.py): o que saiu, o que mudou de nome, a posição nova e a lista que não é a de sempre."""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import ncm_codes as N  # noqa: E402

ROWS = [("23.09", "Preparações para a alimentação de animais.", "01/04/2022"), ("2309.10.00", "- Alimentos para cães ou gatos", "01/04/2022"), ("4201.00", "Artigos de seleiro.", "01/04/2022"),
        ("4201.00.10", "De couro", "01/04/2022"), ("33.07", "Preparações para barbear.", "01/04/2022"), ("3307.4", "- Preparações para perfumar ambientes:", "01/04/2022"), ("3307.49.00", "-- Outras", "01/04/2022"),
        ("34.01", "Sabões.", "01/04/2022"), ("3401.20", "- Sabões sob <i>outras</i> formas", "01/04/2022"), ("3401.20.10", "De toucador", "01/04/2022"), ("57", "Tapetes.", "01/04/2022"), ("57.01", "Tapetes nodados.", "01/04/2022")]
TABLE = {"updated": "2026-12-29", "data": {"tipos": {"pets": {"2309": "Preparações para a alimentação de animais", "4201": "Artigos de seleiro"}, "casa": {"57": "Tapetes"},
                                                    "limpeza": {"330749": "Preparações para barbear › Preparações para perfumar ambientes › Outras"}, "higiene": {"3401201": "Sabões › Sabões sob outras formas › De toucador"}}}}


def official(rows):
    return json.dumps({"Data_Ultima_Atualizacao_NCM": "Vigente", "Nomenclaturas": [{"Codigo": c, "Descricao": d, "Data_Inicio": s, "Data_Fim": "31/12/9999"} for c, d, s in rows]}).encode()


class NcmCodes(unittest.TestCase):
    def setUp(self):
        few = mock.patch.object(N, "LEAST", 5)
        few.start()
        self.addCleanup(few.stop)

    def news(self, rows=None):
        return N.compare(TABLE, N.read_list(lambda url: official(ROWS if rows is None else rows)))

    def test_all_in_place(self):
        self.assertEqual(self.news(), [], "com os zeros do fim, sem uma linha própria e com o nome dos de cima")

    def test_a_code_that_left_and_one_with_another_name(self):
        rows = [r for r in ROWS if not r[0].startswith("4201")]
        self.assertEqual(self.news(rows), ["saiu: 4201 (Artigos de seleiro)"])
        rows = [(c, "- Preparações para veículos:" if c == "3307.4" else d, s) for c, d, s in ROWS]
        self.assertEqual(self.news(rows), ["mudou de nome: 330749, de «Preparações para barbear › Preparações para perfumar ambientes › Outras» para «Preparações para barbear › Preparações para veículos › Outras»"],
                         "o de cima mudou: o «Outras» já é de outra coisa")
        self.assertEqual(self.news([(c, d.upper(), s) for c, d, s in ROWS]), [], "só as maiúsculas")

    def test_a_new_heading_opens_an_issue_and_a_new_code_inside_an_old_one_does_not(self):
        rows = [*ROWS, ("88.06", "Aeronaves não tripuladas.", "01/01/2028"), ("8806.10.00", "- Para passageiros", "01/01/2028"), ("2309.10.20", "Petiscos", "01/01/2028"), ("57.99", "Tapete novo", "01/01/2028")]
        self.assertEqual(self.news(rows), ["posição nova, desde 2028-01-01: 5799 (Tapete novo)", "posição nova, desde 2028-01-01: 8806 (Aeronaves não tripuladas)"])

    def test_the_review(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "product-codes.json"), "w", encoding="utf-8") as f:
                json.dump(TABLE, f)
            self.assertEqual(N.review(folder, "2027-01-06", lambda url: official(ROWS)), ([], "todos no lugar"))
            (issue,), said = N.review(folder, "2027-01-06", lambda url: official(ROWS[2:]))
        self.assertEqual(said, "1 mudanças")
        self.assertIn("saiu: 2309", issue["body"])
        self.assertTrue(issue["mark"].startswith("ncm "))

    def test_what_is_not_the_list(self):
        with self.assertRaises(fetch.FetchError, msg="a manutenção passa: tenta de novo amanhã"):
            N.read_list(lambda url: "<!DOCTYPE html>\n<title>Manutenção - Portal Único Siscomex</title>".encode())
        for body in (b"<html>outra pagina</html>", b"{}", b"[]", official(ROWS[:2]), official(ROWS).replace(b"Descricao", b"Texto"), official([(c, d, None) for c, d, _ in ROWS])):
            with self.subTest(body=body[:40]), self.assertRaises(fetch.WrongPage):
                N.read_list(lambda url, body=body: body)

    def test_the_table_of_the_module(self):
        with open(os.path.join(ROOT, "shared", "tables", "product-codes.json"), encoding="utf-8") as f:
            table = json.load(f)
        codes = [code for codes in table["data"]["tipos"].values() for code in codes]
        self.assertEqual((len(set(codes)), len(codes) > 100), (len(codes), True))
        self.assertTrue(fetch.allowed(N.SOURCE))


if __name__ == "__main__":
    unittest.main()
