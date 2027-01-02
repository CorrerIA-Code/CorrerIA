"""A nota fiscal contra a lista, nos cantos: a linha que só parece o item, a loja de nome curto e a compra do mesmo dia. Casa inventada (Ana, Beto), hoje
20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import category, clean, server

TODAY = "2026-06-20"


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.N = importlib.import_module("services.receipt")

    def setUp(self):
        self.swap(self.N.dates, "today_br", lambda: TODAY)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_first_word_comes_early(self):
        for item, line, yes in (("Café Sol", "CAF SOL TRAD", True), ("Café Sol", "CAFE LUA", False), ("Café Sol", "LEITE PAO CAFE SOL", False), ("de", "CAFE", False)):
            self.assertEqual(self.N._has_abbreviation(item, line), yes, (item, line))

    def test_what_the_rule_already_refused(self):
        """Com as mesmas palavras, nada está abreviado: se a regra disse que é outro, é outro."""
        self.swap(self.N.offers, "offers_for_item", lambda item, rows: ([], []))
        rows = [([n], "") for n in ("CAFE LUME", "CAFE", "CAF LUME")]
        self.assertEqual(self.N._invoice_home("Café Lume", rows), [0, 1, 1])

    def test_a_name_of_two_letters(self):
        self.S.write_config({"lista": [{"produto": "Pó"}]})
        self.assertEqual(self.N.invoice_view({"itens": [{"nome": "x"}, {"nome": "PÓ"}]})["certos"], [{"produto": "Pó", "linhas": [1]}])

    def buys(self, item, **more):
        cfg = {"lista": [{"produto": "Café", **item}], **more}
        return self.N._invoice_purchase(cfg, 0, TODAY), cfg

    def test_the_purchase_of_today(self):
        """A compra já anotada hoje ainda marca o item nas listas; a de uma nota antiga, com outra depois, só entra no histórico."""
        (done, mud), cfg = self.buys({"compras": [TODAY], "listas": ["s"]}, opcoes={"listas": True}, listas=[{"id": "s", "nome": "Semanal"}])
        self.assertEqual((done["nova"], done["listas"], mud["marca"]), (False, ["s"], True))
        (done, mud), cfg = self.buys({"compras": ["2026-06-25"]})
        self.assertEqual((done["nova"], mud["produto"], cfg["lista"][0]["compras"]), (True, "Café", [TODAY, "2026-06-25"]))

    def test_the_restocking_starts_again(self):
        for since, starts in (("2026-06-01", True), (TODAY, False)):
            (done, mud), cfg = self.buys({}, reposicao=[{"id": "r1", "nome": "Café", "cada": 1, "unidade": "mes", "desde": since}])
            self.assertEqual((done.get("rep"), done.get("desde")), ("r1", since) if starts else (None, None))
            self.assertEqual(cfg["reposicao"][0]["id"], "r1")

    def test_the_store_with_the_name_we_know(self):
        self.S.write_json(self.S.OFFERS, {"categorias": [category("mercados", [("merc-sol", "Sol", 1)])]})
        self.S.write_config({"categorias": ["mercados"], "lista": [{"produto": "Café"}]})
        paid = []
        self.swap(self.N.spending, "store_paid", lambda d, source: paid.append((d["loja"], d["total"], d["itens"])) or {"id": "x"})
        self.N.invoice_bought({"data": TODAY, "loja": "SUPERMERCADO SOL LTDA", "itens": [{"produto": "Café", "valor": 20, "qtd": 2}]})
        self.assertEqual(paid, [("Sol", 20, [{"produto": "Café", "preco": 10}])])


if __name__ == "__main__":
    unittest.main()
