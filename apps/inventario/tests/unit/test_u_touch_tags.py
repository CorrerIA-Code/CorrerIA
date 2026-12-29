"""A etiqueta de encostar de um cômodo ou de uma zona: de quem ela é, o que muda de lugar, o que vem de um arquivo. A casa de teste (inventada)."""
import copy

from _boot import UnitBase, server as S

from services import touch_tags as T

A, B, C = ("etiqueta-de-teste-000" + x for x in "abc")


class TheRules(UnitBase):
    def test_a_code_is_only_ours(self):
        for good in (A, "abcDEF0123456789_-abcd"):
            self.assertTrue(T.is_code(good))
        for bad in (None, 5, "", "x", A + "x", A[:-1] + "é", A[:-1] + "\n", A[:-3] + "../"):
            self.assertFalse(T.is_code(bad), bad)

    def test_what_comes_from_a_file(self):
        self.assertEqual(T.clean_tags([{"codigo": A, "zona": ""}, {"codigo": A, "zona": "Rack"}, {"codigo": "x", "zona": ""}, {"codigo": B, "zona": 3}, "lixo", None, {"codigo": C}, {"codigo": B, "zona": "Rack", "mais": 1}]),
                         [{"codigo": C, "zona": ""}, {"codigo": B, "zona": "Rack"}])
        for bad in (None, "x", {}, 3):
            self.assertEqual(T.clean_tags(bad), [])
        rooms = [{"id": "a", "etiquetas": [{"codigo": A, "zona": ""}]}, {"id": "b", "etiquetas": [{"codigo": A, "zona": ""}]}, {"id": "c", "etiquetas": "x"}, {"id": "d"}]
        T.clean_rooms(rooms)
        self.assertEqual(rooms, [{"id": "a", "etiquetas": [{"codigo": A, "zona": ""}]}, {"id": "b"}, {"id": "c"}, {"id": "d"}])


class InTheStore(UnitBase):
    def link(self, room="sala", zone="", code=A):
        return self.store.link_tag(room, zone, code)

    def place(self, code=A):
        found = self.store.place_of_tag(code)
        return found and (found[0]["id"], found[1])

    def test_one_place_one_tag(self):
        updated = self.store.room("sala").get("updatedAt")
        room, before = self.link()
        self.assertEqual((room["etiquetas"], before, room.get("updatedAt")), ([{"codigo": A, "zona": ""}], "", updated))
        self.assertEqual(self.link(zone="Rack", code=B)[1], "")
        self.assertEqual([self.place(), self.place(B), self.place(C)], [("sala", ""), ("sala", "Rack"), None])
        self.assertEqual(self.link("cozinha", "Mesa", B)[1], "Rack, em Sala de estar")
        self.assertEqual(self.link("cozinha", "Mesa", B)[1], "", "o mesmo lugar outra vez")
        self.assertEqual(self.link("cozinha", "Mesa", C)[1], "", "a nova entra no lugar da de antes")
        self.assertEqual([self.place(B), self.place(C)], [None, ("cozinha", "Mesa")])
        self.assertEqual(self.link("cozinha", "Mesa", "")[1], "")
        self.assertNotIn("etiquetas", self.store.room("cozinha"), "tirada, não sobra nada no cômodo")
        S.STORE = S.Store()
        S.STORE.load()
        self.assertEqual(S.STORE.place_of_tag(A)[0]["id"], "sala", "fica guardada")

    def test_a_zone_that_changed_opens_the_room(self):
        self.link(zone="Rack")
        for item in self.store.data["items"]:
            if item.get("zone") == "Rack":
                item["zone"] = "rack"
        self.assertEqual(self.place(), ("sala", "rack"))
        for item in self.store.data["items"]:
            if item.get("zone") == "rack":
                item["zone"] = "Aparador"
        self.assertEqual(self.place(), ("sala", ""))

    def test_what_is_not_there(self):
        for args, msg in ((("nao-ha", "", A), "Este cômodo não existe mais."), (("sala", "Garagem", A), "Esta zona não existe mais neste cômodo.")):
            with self.assertRaises(S.ApiError) as cm:
                self.store.link_tag(*args)
            self.assertEqual((cm.exception.status, cm.exception.msg), (404, msg))
        area = self.store.create_room({"kind": "bens"})
        with self.assertRaises(S.ApiError):
            self.link(area["id"])

    def test_with_the_house_items_off_it_opens_nothing(self):
        self.link()
        self.store.settings["itens"] = False
        self.assertIsNone(self.place())

    def test_goes_with_the_backup_and_comes_back(self):
        self.link(zone="Rack")
        saved = copy.deepcopy(self.store.data)
        self.link("cozinha", "", A)
        self.store.replace_all(saved)
        self.assertEqual(self.place(), ("sala", "Rack"))
