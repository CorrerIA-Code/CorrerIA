"""O que a IA manda, conferido campo a campo: o cômodo, a categoria, o item, o número de dias e o cartão. Casa de teste, hoje 04/11/2026."""
import unittest
import unittest.mock as mock

from _boot import UnitBase

from assistant import definitions_inventaria as D, values_inventaria as V

TV, SOUND = "sal-007", "sal-009"
CARDS = [{"id": "azul", "nome": "Banco Azul", "meses": 12}, {"id": "lua", "nome": "Banco Lua", "meses": 12}]


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, garantia_cartao=True, consumiveis=True, zones=False)

    def refused(self, part, fn, *a, **k):
        with self.assertRaises(V.ToolError) as e:
            fn(*a, **k)
        self.assertIn(part, str(e.exception))
        return str(e.exception)


class Rooms(Base):
    def test_finding_a_room(self):
        """Pelo id, pelo código e pelo nome inteiro, mesmo com outro que tem o nome dentro."""
        for name, code in (("Despensa", "ZZT"), ("Sótão da Ana", "QAN"), ("Sótão", "STT")):
            self.store.create_room({"name": name, "code": code})
        self.store.room("varanda")["id"], self.store.room("sotao")["id"] = "x9", "x8"
        self.assertEqual([V._find_room(v)["name"] for v in ("x9", "zzt", "sotao", "sotao da")], ["Varanda", "Despensa", "Sótão", "Sótão da Ana"])
        for nothing in (None, {}, [], " "):
            self.refused("Falta o cômodo", V._find_room, nothing)

    def test_the_two_areas(self):
        """A área que não existe ainda: quem grava a cria; quem só lê recebe o erro. A que existe é ela mesma."""
        for word, kind in (("bem", "bens"), ("consumo", "consumiveis")):
            self.assertEqual(V._find_room(word, create_assets=True), "@" + kind)
            self.refused("Cômodo não encontrado", V._find_room, word)
            area = self.store.create_room({"kind": kind})
            self.assertEqual([V._find_room(word, create_assets=c)["id"] for c in (True, False)], [area["id"]] * 2)

    def test_the_names_it_offers(self):
        """Cada área aparece uma vez, e só com a chave dela ligada."""
        said = lambda: V._room_names(self.store.data["rooms"])  # noqa: E731
        self.assertEqual((said().count("Bens"), said().count("Consumíveis")), (1, 1))
        for kind in ("bens", "consumiveis"):
            self.store.create_room({"kind": kind})
        self.assertEqual((said().count("Bens"), said().count("Consumíveis")), (1, 1))
        self.store.data["rooms"] = [r for r in self.store.data["rooms"] if not r.get("kind")]
        self.store.settings.update(bens=False, consumiveis=False)
        self.assertEqual((said().count("Bens"), said().count("Consumíveis")), (0, 0))


class Fields(Base):
    def test_texts_and_days(self):
        self.refused("precisa ser um texto", V._text, True, 20, "nome")
        self.assertEqual([V._duration(n) for n in (0, 1, 3650)], [0, 1, 3650])
        for bad in (True, -1, 3651, 1.5, "7"):
            self.refused("duracao_dias", V._duration, bad)

    def test_a_consumable_has_no_value(self):
        for ok in ({}, {"valor": 0}, {"quantidade": 1}, {"valor": True}):
            self.assertIsNone(V._strip_value(ok))
        for bad in ({"valor": 1}, {"valor": 0.5}, {"quantidade": "2"}):
            self.refused("não tem valor nem quantidade", V._strip_value, bad)

    def test_finding_a_category(self):
        """O id inteiro vale mesmo com outra categoria que o tem dentro."""
        self.store.data["cats"] = [{"id": "casa-2", "name": "Casa antiga"}, {"id": "casa", "name": "Lar"}, {"id": "outros", "name": "Outros"}]
        self.assertEqual([V._find_category(v) for v in ("casa", "lar", "antiga")], ["casa", "casa", "casa-2"])

    def test_finding_an_item(self):
        """O id exato antes do que só muda na maiúscula."""
        self.item(TV)["id"], self.item(SOUND)["id"] = "Abc-1", "abc-1"
        self.assertEqual([V._find_item(v)["name"] for v in ("abc-1", "Abc-1", "ABC-1")], ["Soundbar", "Smart TV 55 polegadas", "Smart TV 55 polegadas"])
        for nothing in (None, [], {}, True, ""):
            self.refused("Falta o id", V._find_item, nothing)

    def test_the_names_it_had(self):
        """Os nomes de quem foi juntado, sem o dele mesmo."""
        it = {"name": "Café", "joined": [{"id": "a", "name": "CAFÉ"}, {"id": "b", "name": "Café velho"}, {"id": "c", "name": ""}]}
        self.assertEqual(V._previous(it), ["Café velho"])
        self.assertEqual(V._previous({"name": None, "joined": [{"id": "b", "name": "Café velho"}]}), ["Café velho"])

    def test_the_zone_in_the_list(self):
        for on, zone, shown in ((True, "Rack", True), (False, "Rack", False), (True, "", False)):
            self.store.settings["zones"], self.item(TV)["zone"] = on, zone
            self.assertEqual("zona" in V._row(self.item(TV)), shown, (on, zone))


class Told(unittest.TestCase):
    """O que a IA lê de cada ferramenta muda com o que está ligado."""
    ON = {"areas": True, "bens": False, "consumiveis": False, "patrimonio": True, "garantia": False, "consumiveis_por_comodo": False}

    def test_one_side_or_more(self):
        one, two = self.ON, {**self.ON, "bens": True}
        self.assertTrue(D._d_register(one).startswith("Cadastra um ou mais itens num cômodo. Cada item"))
        self.assertTrue(D._d_register(two).startswith("Cadastra um ou mais itens num cômodo (ou em Bens: casa, terreno, carro). Cada item"))
        self.assertIn("Selecionar. Para levar", D._d_update(one))
        self.assertIn("Selecionar: todos do mesmo lado (só itens da casa ou só bens). Para levar", D._d_update(two))

    def test_what_is_missing(self):
        """O item de R$ 1 ou de cinquenta centavos tem valor; o de zero, não."""
        self.assertEqual(["valor" in D.missing_in({"value": v}) for v in (1, 0.5, 0, None)], [False, False, True, True])


class Card(Base):
    def card(self, before=None, has=CARDS, **a):
        with mock.patch.object(V.gerencia, "gerencia_cards", lambda: has):
            return V._card(a, before)

    def test_which_card(self):
        """O que não existe diz os que há; o nome que serve para dois diz os dois."""
        self.assertTrue(self.refused("Não achei", self.card, cartao="Sol").endswith("Os de agora: Banco Azul, Banco Lua."))
        self.assertTrue(self.refused("Mais de um", self.card, cartao="banco", has=[*CARDS, {"id": "sol", "nome": "Sol", "meses": 1}]).endswith("Os de agora: Banco Azul, Banco Lua."))
        self.assertTrue(self.refused("Não achei", self.card, cartao="Sol", has=None).endswith("Os de agora: nenhum."))

    def test_the_day_and_the_ticket(self):
        """O dia e o bilhete novos entram, vazio e false tiram, e o bilhete que já estava guarda o dia dele, no mesmo cartão."""
        before = {"id": "azul", "nome": "Banco Azul", "meses": 12, "em": "2026-10-01", "bilhete": "2026-10-05"}
        self.assertEqual(self.card(before, comprado_em="02/11/2026")["em"], "2026-11-02")
        self.assertNotIn("em", self.card(before, comprado_em=""))
        self.assertNotIn("bilhete", self.card(before, bilhete_emitido=False))
        self.assertEqual(self.card(before, bilhete_emitido=True)["bilhete"], "2026-10-05")
        self.assertEqual(self.card(before, cartao="lua", bilhete_emitido=True)["bilhete"], "2026-11-04")
        self.assertEqual(self.card(cartao="lua", bilhete_emitido=True), {"id": "lua", "nome": "Banco Lua", "meses": 12, "bilhete": "2026-11-04"})


if __name__ == "__main__":
    unittest.main()
