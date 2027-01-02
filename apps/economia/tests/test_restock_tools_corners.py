"""A Reposição na Conversa, nos cantos: quantos itens ela diz e até onde vai o intervalo. Itens inventados."""
import importlib
import unittest

from support import clean, server


class RestockTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R = importlib.import_module("assistant.restock_tools")

    def cfg(self, *names, every=30):
        return {"reposicao": [{"nome": n, "cada": every, "unidade": "dia", "desde": "2026-06-01"} for n in names]}

    def test_how_many_it_says(self):
        for names, start in ((["Café"], "Reposição (1 item; "), (["Café", "Sal"], "Reposição (2 itens; ")):
            self.assertEqual(self.R._tool_restocking({}, self.cfg(*names), {})[:len(start)], start)

    def test_up_to_a_year(self):
        cfg = self.cfg("Café", every=364)
        text, change = self.R._tool_restock_days({"item": "Café", "dias": 1}, cfg, {})
        self.assertEqual((change["item"]["cada"], change["item"]["unidade"]), (365, "dia"))
        with self.assertRaisesRegex(self.R.schema.ToolError, "o intervalo vai até 365"):
            self.R._tool_restock_days({"item": "Café", "dias": 1}, cfg, {})

    def test_what_is_removed(self):
        """O item pedido e o repetido dele, pelo id ou pelo nome; os outros ficam."""
        cfg = {"reposicao": [{"id": i, "nome": n, "cada": 30, "unidade": "dia", "desde": "2026-06-01"} for i, n in (("r1", "Café"), ("r2", "café"), ("r3", "Sal"), ("r4", "Arroz"))] + ["torto"]}
        self.R._tool_remove_restock({"item": "Sal"}, cfg, {})
        self.assertEqual([r if isinstance(r, str) else r["id"] for r in cfg["reposicao"]], ["r1", "r2", "r4", "torto"])


if __name__ == "__main__":
    unittest.main()
