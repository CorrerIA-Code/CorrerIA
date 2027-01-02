"""O que mudou fora da tela entra na página que gravou com a revisão de antes, nos cantos: nada repetido e nada perdido. Casa inventada (Ana, Beto), hoje
20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class Journal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, _ = server()
        cls.addClassCleanup(clean, folder)
        cls.J = importlib.import_module("data.journal")

    def setUp(self):
        p = mock.patch.object(self.J.dates, "today_br", lambda: TODAY)
        p.start()
        self.addCleanup(p.stop)

    def apply(self, cfg, **change):
        self.J.apply_daily(cfg, change)
        return cfg

    def test_as_many_as_are_kept(self):
        """Com todas as revisões no diário, junta; com uma a mais do que cabe nele, a página recebe o que está gravado."""
        most = self.J.state.JOURNAL_MAX
        for name, new in (("JOURNAL", [{"rev": i} for i in range(1, most + 2)]), ("JOURNAL_CUTOFF", {"rev": 0}), ("REV_PAGE", {})):
            p = mock.patch.object(self.J.state, name, new)
            p.start()
            self.addCleanup(p.stop)
        for base, cur, refuses in ((0, most, False), (0, most + 1, True), (5, 5, False), (most, most + 3, True)):
            self.assertEqual(self.J._without_merging(base, cur, ""), refuses, (base, cur))

    def test_a_new_ready_list(self):
        """A mesma lista, pelo id ou pelo nome, não entra duas vezes; a nova padrão tira o título da outra."""
        new = {"id": "b", "nome": "Festa"}
        for had in ({"id": "b", "nome": "Outra"}, {"id": "x", "nome": "festa"}):
            self.assertEqual(len(self.apply({"listas": [dict(had)]}, tipo="nova_lista", lista_pronta=new)["listas"]), 1)
        cfg = self.apply({"listas": [{"id": "a", "nome": "Semanal", "padrao": True}, "estragada"]}, tipo="nova_lista", lista_pronta={**new, "padrao": True})
        self.assertEqual([x["nome"] for x in cfg["listas"] if isinstance(x, dict) and x.get("padrao")], ["Festa"])
        self.assertEqual(self.apply({}, tipo="nova_lista", lista_pronta=new)["listas"][0]["nome"], "Festa")

    def test_a_coupon_and_a_restocking(self):
        cup, item = {"id": "c1", "beneficio": "R$ 10"}, {"id": "r1", "nome": "Café", "cada": 2}
        self.assertEqual(self.apply({"cupons_meus": [dict(cup)]}, tipo="cupom", cupom=cup)["cupons_meus"], [cup])
        self.assertEqual(self.apply({"cupons_meus": [{"id": "c0"}]}, tipo="cupom", cupom=cup)["cupons_meus"], [{"id": "c0"}, cup])
        for had in ({"id": "r1", "nome": "Café antigo"}, {"id": "x", "nome": "café"}):
            self.assertEqual(self.apply({"reposicao": [dict(had), {"id": "r2", "nome": "Chá"}]}, tipo="repor", item=item)["reposicao"], [{"id": "r2", "nome": "Chá"}, item])

    def test_an_item_that_left(self):
        cfg = self.apply({"lista": [{"produto": "Café"}]}, tipo="saiu", produto="Café", data="2026-06-10")
        self.assertEqual((cfg["lista"], cfg["historico"][0]["saiu"]), ([], "2026-06-10"))

    def test_an_item_that_came_back(self):
        """Ele sai do histórico, e os outros ficam; numa lista pronta, volta a faltar nela."""
        cfg = {"historico": ["estragado", {"produto": "Chá"}, {"produto": "Café"}], "listas": ["estragada", {"id": "s", "nome": "Semanal", "comprados": ["cafe"]}, {"id": "b", "nome": "Festa", "comprados": ["cafe"]}]}
        self.apply(cfg, tipo="novo", produto="Café", item={"produto": "Café", "compras": []}, lista="s")
        self.assertEqual((cfg["historico"], cfg["lista"]), (["estragado", {"produto": "Chá"}], [{"produto": "Café", "compras": [], "listas": ["s"]}]))
        self.assertEqual([x.get("comprados") for x in cfg["listas"][1:]], [[], ["cafe"]])
        self.apply(cfg, tipo="compra", produto="Café")
        self.assertEqual(cfg["lista"][0]["compras"], [], "sem o dia, nenhuma compra")


if __name__ == "__main__":
    unittest.main()
