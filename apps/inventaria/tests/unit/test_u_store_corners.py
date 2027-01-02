"""O que se guarda de um item, no limite de cada campo: criar, mudar, mudar vários, o Desfazer e os gostos. Casa de teste, hoje 04/11/2026."""
import unittest

from _boot import UnitBase

from data import files

TV, SOUND = "sal-007", "sal-009"
OLD = "2026-01-02T03:04:05-03:00"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, consumiveis=True)
        self.area = self.store.create_room({"kind": "consumiveis"})["id"]

    def consumable(self, name="Café", **more):
        it = self.store.create_items([{"room": self.area, "name": name}], "Ana")[0]
        it.update(more)
        return it


class Create(Base):
    def test_a_serial_number_never_stays(self):
        """O IMEI digitado não fica; o Desfazer devolve o item como estava."""
        body = {"room": "sala", "name": "Celular", "details": "Preto. IMEI 490154203237518"}
        self.assertNotIn("490154203237518", self.store.create_items([dict(body)], "Ana")[0]["details"])
        self.assertIn("490154203237518", self.store.create_items([dict(body)], "Ana", restore=True)[0]["details"])

    def test_when_the_package_was_read(self):
        """Com a validade ou com o lote, guarda o dia em que foram lidos; sem nenhum dos dois, não."""
        make = lambda **b: self.store.create_items([{"room": self.area, "name": "Café", **b}], "Ana")[0]  # noqa: E731
        self.assertEqual([bool(make(**b).get("valAt")) for b in ({"validade": "2027-01-10"}, {"lote": "L1"}, {})], [True, True, False])

    def test_what_undo_gives_back(self):
        """O Desfazer devolve o número 1, e um arquivado com o substituto torto volta sem ele."""
        first = self.store.item("sal-001")
        self.store.delete_item("sal-001")
        self.assertEqual(self.store.create_items([dict(first)], "Ana", restore=True)[0]["seq"], 1)
        for other, kept in ((5, None), ("con-009", "con-009")):
            it = self.store.create_items([{"room": self.area, "name": "Sal", "archived": OLD, "replacedBy": other}], "Ana", restore=True)[0]
            self.assertEqual((it["archived"], it.get("replacedBy")), (OLD, kept))


class Whole(unittest.TestCase):
    def test_what_is_an_inventory(self):
        """Os cômodos e os itens em listas; o resto não passa por inventário."""
        good = {"rooms": [], "items": []}
        self.assertEqual([files.inventory_ok(d) for d in (good, {}, [], None, {"rooms": []}, {"items": []}, {"rooms": {}, "items": []})], [True] + [False] * 6)


class Change(Base):
    def change(self, iid, **body):
        return self.store.update_item(iid, body, "Ana")

    def test_the_number_zero_is_nobody(self):
        """O número pedido vale de 1 em diante; o zero vira o próximo livre, num item e em vários."""
        self.assertEqual(self.change("sal-012", room="cozinha", seq=0)["seq"], 8)
        self.assertEqual(self.store.update_items([{"id": "sal-011", "room": "cozinha", "seq": 0}], "Ana")[0]["seq"], 9)
        self.assertEqual(self.store.update_items([{"id": "sal-010", "room": "quarto", "seq": 0}], "Ana")[0]["seq"], 7)

    def test_the_old_name(self):
        """Mudar os detalhes não inventa um nome antigo; mudar o nome guarda o de antes."""
        it = self.consumable("Café", createdAt=OLD)
        self.store.name_since.clear()
        self.assertNotIn("oldNames", self.change(it["id"], details="Torrado"))
        self.assertEqual(self.change(it["id"], name="Café forte")["oldNames"], ["Café"])

    def test_the_day_of_the_value(self):
        """A data da compra vale até hoje."""
        self.assertEqual(self.change(TV, valueAt="2026-11-04")["valueAt"][:10], "2026-11-04")
        self.assertApiError(400, self.change, TV, valueAt="2026-11-05")

    def test_the_card_when_it_is_off(self):
        """Com a Garantia do cartão desligada, o cartão mandado não entra nem dá erro."""
        self.store.settings["garantia_cartao"] = False
        self.assertNotIn("card", self.change(TV, warranty="2027-01-10", card={"id": "azul"}))

    def test_when_it_was_checked(self):
        """O conferido de novo fica com o dia da primeira vez, e desmarcar tira o dia."""
        self.item(TV).update(checked=True, checkedAt=OLD)
        self.assertEqual(self.change(TV, checked=True)["checkedAt"], OLD)
        self.assertNotIn("checkedAt", self.change(TV, checked=False))
        self.assertNotIn("checkedAt", self.change(TV, checked=False))
        self.assertNotEqual(self.change(TV, checked=True)["checkedAt"], OLD)

    def test_many_at_once(self):
        """Até dois mil de uma vez; um a mais é recusado, e a categoria dos consumíveis que veio junto fica."""
        same = [{"id": TV, "zone": "Parede"}]
        self.assertEqual(len(self.store.update_items(same * 2000, "Ana")), 1)
        self.assertApiError(400, self.store.update_items, same * 2001, "Ana")
        self.assertEqual(self.store.update_items([{"id": "lav-004", "room": self.area, "cat": "c-limpeza"}], "Ana")[0]["cat"], "c-limpeza")
        self.assertEqual(self.store.update_items([{"id": "lav-005", "room": self.area}], "Ana")[0]["cat"], "c-outros")


class Tastes(Base):
    def test_archiving_twice(self):
        """Arquivar de novo não muda o dia, e voltar a usar o que já está em uso não arquiva."""
        it = self.consumable(archived=OLD)
        self.assertEqual(self.store.archive_item(it["id"], True, "Ana")["archived"], OLD)
        self.assertNotIn("archived", self.store.archive_item(it["id"], False, "Ana"))
        self.assertNotIn("archived", self.store.archive_item(it["id"], False, "Ana"))

    def test_since_when(self):
        """O mesmo gosto fica com o dia de antes; o outro conta de agora."""
        it = self.consumable(gosto={"v": "amei", "at": OLD, "by": "Beto"})
        g = self.store.set_taste(it["id"], {"gosto": "amei"}, "Ana")["gosto"]
        self.assertEqual((g["at"], g["by"]), (OLD, "Beto"))
        g = self.store.set_taste(it["id"], {"gosto": "odiei"}, "Ana")["gosto"]
        self.assertNotEqual(g["at"], OLD)
        self.assertEqual(g["by"], "Ana")

    def test_from_the_shopping(self):
        """O gosto que vem do EconomIA: no que está em uso antes do arquivado; o mesmo porquê de novo não muda nada, e outro muda."""
        old, new = self.consumable("Café", archived=OLD), self.consumable("Café")
        taste = lambda **b: self.store.outside_taste({"nome": "Café", "gosto": "amei", **b}, "EconomIA")["mudou"]  # noqa: E731
        self.assertEqual([taste(porque="forte"), taste(porque="forte"), taste(), taste(porque="suave")], [True, False, False, True])
        self.assertEqual((new["gosto"]["por"], "gosto" in old), ("suave", False))

    def test_without_the_consumables(self):
        """Numa casa sem a área dos consumíveis, o gosto vai para os amados."""
        self.store.data["rooms"] = [r for r in self.store.data["rooms"] if r["id"] != self.area]
        self.assertTrue(self.store.outside_taste({"nome": "Smart TV 55 polegadas", "gosto": "amei"}, "EconomIA")["mudou"])
        self.assertEqual([o["nome"] for o in self.store.loved()], ["Smart TV 55 polegadas"])

    def test_the_one_that_takes_its_place(self):
        """O novo herda os cômodos onde o antigo era usado."""
        old = self.consumable("Café", usedIn=["cozinha"])
        r = self.store.substitute(old["id"], {"name": "Café forte"}, "Ana")
        self.assertEqual((r["novo"].get("usedIn"), r["antigo"]["replacedBy"]), (["cozinha"], r["novo"]["id"]))


if __name__ == "__main__":
    unittest.main()
