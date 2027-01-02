"""A tabela dos postos (ANP) e a da Farmácia Popular, nos cantos: os limites de preço e de tamanho, a linha cortada e a dose escrita de vários jeitos.
Cidade, postos e preços inventados."""
import importlib
import unittest
from unittest import mock

from support import clean, server

HEAD = "ESTADO;MUNICIPIO;REVENDA;PRODUTO;DATA DA COLETA;VALOR DE VENDA;BANDEIRA"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)


class Fuel(Base):
    def setUp(self):
        self.A = importlib.import_module("integrations.anp")

    def test_how_much_is_read(self):
        """Quarenta megas do arquivo e quatro da página."""
        self.assertEqual((self.A.LIMIT, self.A.MAX_PAGE), (41_943_040, 4_194_304))
        line = (HEAD + "\n").encode()
        for limit, fits in ((len(line), True), (len(line) - 1, False)):
            answer = mock.MagicMock(length=None)
            answer.__enter__.return_value = answer
            answer.__iter__.side_effect = lambda: iter([line])
            with mock.patch.object(self.A, "LIMIT", limit), mock.patch.object(self.A.urllib.request, "urlopen", lambda *a, answer=answer, **k: answer):
                if fits:
                    self.assertEqual(self.A.download("https://anp.example/a.csv", "Exemplópolis", "EX"), [])
                else:
                    with self.assertRaisesRegex(ValueError, "grande demais"):
                        self.A.download("https://anp.example/a.csv", "Exemplópolis", "EX")

    def test_a_price_that_can_be(self):
        """De cinquenta centavos a R$ 50 o litro."""
        self.assertEqual([self.A._price(v) for v in ("0,50", "0,49", "50", "50,01", "5,999", "1", "torto", None)], [0.5, 0, 50, 0, 5.999, 1, 0, 0])

    def test_the_lines_of_the_city(self):
        """A linha sem o fim vale pelo que traz, e o combustível que a tela não conhece fica com o nome do arquivo."""
        rows = [HEAD, "EXEMPLO;EXEMPLÓPOLIS;POSTO SOL;GASOLINA COMUM;10/06/2026;5,99", "EXEMPLO;EXEMPLÓPOLIS;POSTO SOL;QUEROSENE;10/06/2026;4,99;LUME", "EXEMPLO;AURORA;POSTO LUA;ETANOL;10/06/2026;3,99;LUME"]
        got = self.A.read(rows, "Exemplópolis", "Exemplo")
        self.assertEqual([(r["produto"], r["preco"], r["bandeira"]) for r in got], [("gasolina", 5.99, ""), ("querosene", 4.99, "Lume")])


class Medicine(Base):
    def setUp(self):
        self.F = importlib.import_module("services.farmacia_popular")

    def test_a_number_in_a_dose(self):
        for text, number in (("50.000", 50_000), ("2.5", 2.5), ("0.125", 0.125), ("1,5", 1.5), ("1.000,5", 1000.5), ("20", 20)):
            self.assertEqual(self.F.read_doses(text + " mg")[0][0][0] / 1000, number, text)

    def test_the_dose_of_a_liquid(self):
        """Por um mililitro é a própria dose; por dois, não dá para comparar."""
        self.assertEqual(self.F._doses("gotas 20 mg/1 ml")[0], [("mcg", 20_000)])
        self.assertEqual(self.F._doses("gotas 20 mg/ml")[0], [("mcg", 20_000)])
        self.assertIsNone(self.F._doses("gotas 20 mg/2 ml")[0])

    def test_the_salt_and_what_it_is(self):
        """O sal fica à parte; quando só há ele, é o próprio remédio."""
        table = {"remedios": [{"nome": "Maleato de Enalapril 10 mg", "codigos": ["1"]}, {"nome": "Alendronato de sódio 70 mg", "codigos": ["2"]}]}
        with mock.patch.object(self.F.official_tables.TABLES, "data", lambda name: table):
            self.F._prepare.cache_clear()
            self.addCleanup(self.F._prepare.cache_clear)
            known = self.F._prepare("2026-06-01")["por_codigo"]
        self.assertEqual([(known[c]["ativos"], known[c]["sais"]) for c in "12"], [({"enalapril"}, {"maleato"}), ({"alendronato"}, {"alendronato"})])


if __name__ == "__main__":
    unittest.main()
