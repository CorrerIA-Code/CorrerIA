"""Regras pequenas no limite: a nota dividida em categorias, os apagados, os prazos da lei e as pessoas que recebem. Casa de teste, hoje 04/11/2026."""
import os
import unittest
import unittest.mock as mock

from _boot import UnitBase

from data import tables
from integrations import notebook
from services import deleted, news_settings, split_receipt as split
import settings


class Split(unittest.TestCase):
    def parts(self, total, **values):
        return {p["categoria"]: round(p["valor"] * 100) for p in split.sum_([(c, v / 100) for c, v in values.items()], total / 100)}

    def test_a_big_discount(self):
        """Dez e cinco centavos: o desconto sai da maior enquanto sobra um centavo nela; quando ela zeraria, é dividido entre as duas."""
        self.assertEqual(self.parts(15, a=10, b=5), {"a": 10, "b": 5})
        self.assertEqual(self.parts(6, a=10, b=5), {"a": 1, "b": 5})
        self.assertEqual(self.parts(5, a=10, b=5), {"a": 4, "b": 1}, "5 x 10/15 = 3, 5 x 5/15 = 1, e o centavo que sobra vai para a maior")
        self.assertEqual(self.parts(3, a=10, b=5), {"a": 2, "b": 1})
        self.assertEqual(self.parts(17, a=10, b=5), {"a": 12, "b": 5}, "o acréscimo também vai para a maior")


class Small(UnitBase):
    def test_the_terms_of_the_law(self):
        """Um prazo vale de um dia a dez anos."""
        for n, ok in ((1, True), (3650, True), (0, False), (3651, False), (True, False), ("7", False)):
            law = {"desistir": n, "reclamar_duravel": 90, "reclamar_nao_duravel": 30}
            if ok:
                self.assertIsNone(tables.check_law(law))
            else:
                with self.assertRaises(ValueError):
                    tables.check_law(law)

    def test_where_it_was(self):
        """O apagado diz o cômodo com o nome de agora; o vendido, o de quando saiu."""
        self.store.delete_item("sal-007")
        self.store.sell_item("sal-009", 100, "2026-11-01", "Ana")
        self.store.delete_sold(self.store.sold()[0]["id"])
        self.store.update_room("sala", {"name": "Sala nova"})
        self.assertEqual({x["tipo"]: x["comodo"] for x in deleted.deleted_list()}["item"], "Sala nova")
        with mock.patch.object(self.store.deleted, "outside", lambda: [{"id": "1", "tipo": "vendido", "em": 0, "comodo": "Sala velha", "dado": {"id": "x", "name": "TV", "room": "sala"}}]):
            self.assertEqual(deleted.deleted_list()[0]["comodo"], "Sala velha")

    def test_who_receives(self):
        """Só pessoas do Home Assistant, uma vez cada."""
        self.store.settings["garantia_para"] = ["person.ana", 5, "todos", "mobile_app_ana", "person.ana", "person.beto"]
        self.assertEqual(news_settings.people_of("garantia_para"), ["person.ana", "person.beto"])

    def test_the_state_of_the_notebook(self):
        """O estado do Notebook é o do CorrerIA, na pasta que os módulos dividem."""
        self.assertEqual(notebook.NB_STATE_FILE, os.path.join(os.path.dirname(settings.SHARE_DIR.rstrip("/")), "correria", "notebook", "estado.json"))


if __name__ == "__main__":
    unittest.main()
