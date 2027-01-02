"""Os números dos Gráficos nos cantos: o combustível de cada mês, o que vai para a conta e o tipo da loja de um gasto. Lojas e preços inventados, hoje
20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import category, clean, server

TODAY = "2026-06-20"


class Numbers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.N = importlib.import_module("services.numbers")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def fuel(self, months, *prices):
        self.S.write_json(self.N.COMB_MONTH, {"versao": 1, "cidade": "Exemplópolis", "uf": "EX", "meses": months})
        self.N.comb_month_record("Exemplópolis", "EX", [{"produto": "gasolina", "data": "2026-06-10", "preco": p} for p in prices])
        return self.S.read_json(self.N.COMB_MONTH, {})["meses"]

    def test_the_month_with_more_stations(self):
        """A leitura com mais postos fica; a estragada sai."""
        for had, kept in (([5.5, 3], [5.5, 3]), ([5.5, 2], [6, 2]), ([5.5], [6, 2]), ("torto", [6, 2])):
            self.assertEqual(self.fuel({"2026-06": {"gasolina": had}}, 5.9, 6.1)["2026-06"]["gasolina"], kept)

    def test_how_many_months_stay(self):
        """1.110 dias são 37 meses; e nunca menos de três anos."""
        months = {f"{2020 + i // 12}-{i % 12 + 1:02d}": {"gasolina": [5, 1]} for i in range(60)}
        for days, count in ((1110, 37), (365, 36), (0, 61)):
            self.swap(self.N, "number", lambda name, days=days: days)
            self.assertEqual(len(self.fuel(dict(months), 6)), count)

    def test_what_goes_to_the_charts(self):
        paid, prices, comb = {"cafe": [[TODAY, 10]]}, {"cafe": {"nome": "Café", "dias": {TODAY: [10, "Sol"]}}}, {"cidade": "x", "meses": {}}
        self.S.write_json(self.N.spending.PAID_ALL, paid)
        self.S.write_json(self.N.price_history.DAY_PRICES, prices)
        self.S.write_json(self.N.COMB_MONTH, comb)
        given = []
        self.swap(self.N.charts, "data", lambda *a, **k: given.append((a[0], a[1], k["comb"])))
        self.N.charts_data({}, {}, TODAY)
        self.N.charts_data({"postos": False}, {}, TODAY)
        self.assertEqual(given, [(paid, prices, comb), (paid, prices, None)])

    def test_what_kind_of_store(self):
        """A loja conhecida, pelo nome inteiro dentro do da nota ou o contrário; depois, as palavras do nome."""
        of = {"categorias": [category("farmacias", [("farm-sol", "Sol", 1)]), category("petshops", [("pets-lua", "Lua Mar Animais", 1)]), category("mercados", [("merc-oi", "Oi", 1)]), category("online", [("onli-rio", "Mercado Rio Livre", None)])]}
        kind = self.N.store_kind({}, of)
        for name, is_kind in (("SOL LTDA", "farmacia"), ("Lua Mar", "petshop"), ("Solar", None), ("Oi Farma", "farmacia"), ("Mercado", "mercado"), ("Mercado Rio Livre", None), ("Padaria do Beto", "mercado"), ("", None)):
            self.assertEqual(kind(name), is_kind, name)
        self.assertEqual(self.N.store_kind(None, of)("Sol"), "farmacia", "sem as opções")


if __name__ == "__main__":
    unittest.main()
