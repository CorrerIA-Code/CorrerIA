"""Regras pequenas no limite: a nota dividida em categorias, os apagados, os prazos da lei e as pessoas que recebem. Casa de teste, hoje 04/11/2026."""
import os
import unittest
import unittest.mock as mock
from datetime import date

from _ask import ask
from _boot import UnitBase

from data import tables
from integrations import notebook
from routes import manual
from services import deleted, news_settings, photos, product_codes, split_receipt as split, year_inventaria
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

    def test_the_fiscal_codes(self):
        """O nome de um código fiscal vale a partir de uma letra."""
        table = lambda name: {"tipos": {"casa": {f"{n:04d}": name for n in range(1000, 1000 + product_codes.LEAST)}}}  # noqa: E731
        self.assertIsNone(product_codes.check_table(table("A")))
        self.assertIsNone(product_codes.check_table(table("A" * product_codes.MAX_NAME)))
        for bad in ("", "A" * (product_codes.MAX_NAME + 1), 5):
            with self.assertRaises(ValueError):
                product_codes.check_table(table(bad))

    def test_a_room_without_a_code(self):
        """Num arquivo feito à mão, o cômodo sem código ganha um livre; o torto é recusado sem derrubar."""
        room = lambda **r: {"id": "sala", "name": "Sala", **r}  # noqa: E731
        d = self.store.check_inventory({"rooms": [room(), {"id": "s2", "name": "Outra", "code": "SAL"}], "items": []})
        self.assertEqual([r["code"] for r in d["rooms"]], ["SAL2", "SAL"])
        self.assertApiError(400, self.store.check_inventory, {"rooms": [room(), "torto"], "items": []})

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

    def test_a_photo_for_the_report(self):
        """Até 8 MB justos; maior que isso, a foto não entra no Relatório."""
        name = "20261104-100000-abcdef.jpg"
        for size, goes in ((8 * 1024 * 1024, True), (8 * 1024 * 1024 + 1, False)):
            with open(os.path.join(settings.PHOTOS_DIR, name), "wb") as f:
                f.truncate(size)
            self.assertEqual(bool(photos.photo_path(name)), goes, size)

    def test_the_manual_with_the_search_off(self):
        """Com a procura desligada, a resposta guardada não aparece; ligada, sim, menos a do item sem modelo."""
        item = {"brand": "Orion", "model": "X1"}
        kept = {"em": "2026-11-01T10:00:00", "r": {"manual": {}}, "fonte": "correria"}
        with mock.patch.object(manual.manual_recall, "search_item", lambda iid: item), mock.patch.object(manual.web_search, "do_cache", lambda *a: dict(kept)):
            for mode, model, found in (("correria", "X1", True), ("desligado", "X1", False), ("correria", "", False)):
                item["model"] = model
                with mock.patch.object(manual.manual_recall, "search_mode", lambda mode=mode: mode):
                    self.assertEqual(ask("GET", "/api/manual?item=sal-007")[1], {**kept, "cache": True} if found else {"r": None}, (mode, model))


class Year(unittest.TestCase):
    def year(self, rooms, sold=()):
        """Um item por cômodo dito, cadastrado em 2026, e as vendas do ano."""
        names = {"a": "Sala", "b": "Cozinha"}
        return year_inventaria.of_home([{"id": k, "name": v} for k, v in names.items()], [{"room": r, "createdAt": "2026-03-01"} for r in rooms], [{"soldAt": d} for d in sold], 2026, date(2026, 11, 4))["mais"]

    def test_one_or_many(self):
        self.assertEqual(self.year("ab", ["2026-01-02"]), ["Onde mais entrou coisa foi Cozinha: 1 item.", "1 item vendido."])
        self.assertEqual(self.year("aab", ["2026-01-02", "2026-02-02", "2025-12-31"]), ["Onde mais entrou coisa foi Sala: 2 itens.", "2 itens vendidos."])
        self.assertEqual(self.year("aa"), [], "um cômodo só não é notícia")


if __name__ == "__main__":
    unittest.main()
