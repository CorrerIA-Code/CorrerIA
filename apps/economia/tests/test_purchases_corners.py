"""O que os outros módulos perguntam e pedem ao EconomIA, nos cantos: que item é, o que está na hora de repor, o intervalo que a duração dá e o que volta
para a lista. Casa inventada (Ana, Beto), hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class Purchases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P = importlib.import_module("integrations.purchases")

    def setUp(self):
        self.synced, self.sync = [], True
        self.swap(self.P.dates, "today_br", lambda: TODAY)
        self.swap(self.P, "_inv_names", lambda cfg: {})
        self.swap(self.P.list_sync, "sync_enabled", lambda cfg: self.sync)
        self.swap(self.P.list_sync, "_sync_soon", lambda: self.synced.append(1))
        self.P._REMOVED_ITEMS.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def house(self, *items, **more):
        self.S.write_config({"lista": [{"produto": n} for n in items], **more})

    def names(self):
        return [i["produto"] for i in self.S.load_config()["lista"]]

    def test_the_closest_name(self):
        """O de todas as palavras vale antes do que tem uma a mais, e, dos incompletos, o que tem mais delas."""
        self.assertIsNone(importlib.import_module("matching.same_item").closest("Pera", ["Peru"]))
        self.assertEqual(importlib.import_module("matching.same_item").closest("Creme de mãos", ["Creme de mãos Sol", "Creme de mão 50 g"]), "Creme de mão 50 g")
        self.assertEqual(importlib.import_module("matching.same_item").closest("Creme de mãos Sol", ["Creme", "Creme de mãos"]), "Creme de mãos")
        self.assertEqual(self.P.consumable_of("Creme de mãos", ["estragado", {"detalhe": "sem nome"}, {"nome": "Creme de mão"}]), {"nome": "Creme de mão"})

    def test_how_often_it_is_bought(self):
        for days, each in ((180, (6, "meses")), (14, (2, "semanas")), (45, (45, "dias")), (1, (1, "dias")), (365, (365, "dias")), (366, (12, "meses")), (730, (24, "meses")), (0, None), (True, None), (3651, None), ("x", None)):
            self.assertEqual(self.P._days_in_each(days), each, days)

    def test_due_today(self):
        """O que vence hoje já está na hora."""
        item = {"id": "1", "nome": "Sabão", "cada": 7, "unidade": "dia"}
        self.swap(self.P.restock, "restock_items", lambda cfg: [item])
        given = []
        self.swap(self.P.cleaning_products, "still_missing", lambda here, due, in_list, until, similar: given.append((due, until)) or [])
        for due, now in ((TODAY, True), ("2026-06-21", False)):
            self.swap(self.P.restock, "restock_next", lambda r, due=due: due)
            self.assertEqual(self.P.purchases_of("Sabão", {})["reposicao"]["na_hora"], now)
            self.P.cleanup_missing({})
            self.assertEqual(given.pop(), (["Sabão"] if now else [], "2026-06-27"))

    def test_what_is_known_of_an_item(self):
        cfg = {"lista": [{"produto": "Café", "compras": ["2026-06-01", "torta", "2026-06-10"]}], "historico": ["estragado", {"compras": []}, {"produto": "Chá", "compras": ["2026-05-01"]}],
               "opcoes": {"listas": True}, "listas": [{"id": "a", "nome": "Semanal"}, {"nome": "Sem id"}, {"id": "b"}]}
        known = self.P.purchases_of("Chá", cfg)
        self.assertEqual((known["item"], known["na_lista"], known["compras"], known["listas"]), ("Chá", False, ["2026-05-01"], []))
        self.assertEqual(self.P.purchases_of("Café", cfg)["compras"], ["2026-06-10", "2026-06-01"])

    def test_a_name_of_two_letters(self):
        self.house("Pó")
        self.assertEqual(self.P.purchases_in_list(["Pó", "P", "Café"])["na_lista"], ["Pó"])
        self.assertEqual([x["nome"] for x in self.P.purchases_many("saber_varios", ["Pó", "P", "pó"], "InventarIA")["itens"]], ["Pó"])

    def test_back_to_the_list_once(self):
        """O Desfazer devolve como era; quem já entrou de novo não entra duas vezes."""
        self.S.write_config({"lista": [{"produto": "Arroz"}, {"produto": "Café", "qtd": 3}, {"produto": "Pão"}]})
        for again in (False, True):
            self.P.shopping_do({"acao": "tirar_lista", "nome": "Café"})
            self.assertEqual(self.names(), ["Arroz", "Pão"])
            if again:
                self.P.shopping_do({"acao": "lista", "nome": "Café"})
            self.P.shopping_do({"acao": "lista", "nome": "Café", "desfazer": True})
            self.assertEqual(self.names().count("Café"), 1)
            if not again:
                self.assertEqual(self.S.load_config()["lista"][1]["qtd"], 3)

    def test_the_offers_go_along(self):
        """A ferramenta que põe na lista recebe as ofertas guardadas, e não um vazio."""
        self.house("Café")
        offers = {"categorias": [{"id": "mercados"}]}
        self.S.write_json(self.S.OFFERS, offers)
        seen = []
        self.swap(self.P.list_tools, "_tool_put", lambda a, cfg, of, asked=None: seen.append(of.get("categorias")) or ("", None))
        self.P.shopping_do({"acao": "lista", "nome": "Chá"})
        self.P.purchases_many("lista_varios", ["Chá"], "InventarIA")
        self.assertEqual(seen, [offers["categorias"]] * 2)

    def test_the_other_list_hears_only_of_a_change(self):
        """A lista do Home Assistant é avisada só quando a nossa mudou, e só com a ligação ligada."""
        self.house("Café", "Chá")
        self.P.purchases_many("tirar_varios", ["Vassoura"], "InventarIA")
        self.P.shopping_do({"acao": "tirar_lista", "nome": "Vassoura"})
        self.P.shopping_do({"acao": "repor", "nome": "Café", "dias": 30})
        self.assertEqual(self.synced, [])
        self.P.purchases_many("tirar_varios", ["Café"], "InventarIA")
        self.P.shopping_do({"acao": "tirar_lista", "nome": "Chá"})
        self.assertEqual(self.synced, [1, 1])
        self.sync = False
        self.P.shopping_do({"acao": "lista", "nome": "Pão"})
        self.P.purchases_many("lista_varios", ["Leite"], "InventarIA")
        self.assertEqual(self.synced, [1, 1])
        self.assertEqual(self.names(), ["Pão", "Leite"])

    def test_which_list_it_went_to(self):
        """O nome da lista só quando há mais de uma para confundir, e com as listas ligadas."""
        two = [{"id": "a", "nome": "Semanal"}, {"id": "b", "nome": "Festa"}]
        for lists, on, name in ((two, True, "Semanal"), (two[:1], True, ""), (two, False, "")):
            self.house("Café", listas=lists, opcoes={"listas": on})
            self.assertEqual(self.P.purchases_many("lista_varios", ["Chá"], "InventarIA")["lista"], name)


if __name__ == "__main__":
    unittest.main()
