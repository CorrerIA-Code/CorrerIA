"""O Alterar de vários bens: o update_items (o POST api/items/bulk da tela) muda o Tipo (a categoria: Imóveis, Veículos ou Outros) e a Garantia até
de vários de uma vez ("" tira), tudo ou nada, e o Desfazer volta como era. Com a Garantia desligada, a data gravada fica. A ferramenta
alterar_itens do CorrerIA faz o mesmo (tipo e garantia). Bens inventados."""
import unittest

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}


class UpdateAssets(UnitBase):
    def setUp(self):
        super().setUp()
        area = self.store.create_room({"kind": "bens"})
        self.home, self.car, self.motorcycle = self.store.create_items([
            {"room": area["id"], "name": "Casa de praia", "cat": "imoveis", "value": 300000},
            {"room": area["id"], "name": "Carro de passeio", "cat": "veiculos", "value": 40000, "warranty": "2027-03-10"},
            {"room": area["id"], "name": "Moto pequena", "cat": "outros", "value": 9000},
        ], "Ana")

    def test_a_garantia_de_varios(self):
        out = self.store.update_items([{"id": self.home["id"], "warranty": "2028-01-31"}, {"id": self.motorcycle["id"], "warranty": "31/12/2027"}], "Beto")
        self.assertEqual([i["warranty"] for i in out], ["2028-01-31", "2027-12-31"], "a data, também como DD/MM/AAAA")
        self.assertEqual(self.item(self.home["id"])["updatedBy"], "Beto")
        self.store.update_items([{"id": self.car["id"], "warranty": ""}], "Beto")
        self.assertNotIn("warranty", self.item(self.car["id"]), "vazio tira a garantia")

    def test_o_tipo_de_varios_e_o_desfazer(self):
        before = [{"id": i["id"], "cat": i["cat"], "warranty": i.get("warranty", "")} for i in (self.home, self.car)]
        self.store.update_items([{"id": self.home["id"], "cat": "veiculos", "warranty": "2029-06-01"}, {"id": self.car["id"], "cat": "outros"}], "Ana")
        self.assertEqual((self.item(self.home["id"])["cat"], self.item(self.car["id"])["cat"]), ("veiculos", "outros"))
        self.store.update_items(before, "Ana")  # o Desfazer da tela manda o de antes
        self.assertEqual((self.item(self.home["id"])["cat"], self.item(self.car["id"])["cat"]), ("imoveis", "veiculos"))
        self.assertNotIn("warranty", self.item(self.home["id"]), "a casa volta sem garantia")
        self.assertEqual(self.item(self.car["id"])["warranty"], "2027-03-10", "o carro volta com a dele")

    def test_uma_data_errada_nao_muda_nenhum(self):
        with self.assertRaises(S.ApiError) as e:
            self.store.update_items([{"id": self.home["id"], "warranty": "2028-01-31"}, {"id": self.motorcycle["id"], "warranty": "amanhã"}], "Ana")
        self.assertEqual(e.exception.status, 400)
        self.assertNotIn("warranty", self.item(self.home["id"]), "tudo ou nada")

    def test_com_a_garantia_desligada_a_data_fica(self):
        self.store.settings["garantia"] = False
        self.store.update_items([{"id": self.car["id"], "warranty": ""}, {"id": self.home["id"], "warranty": "2028-01-31"}], "Ana")
        self.assertEqual(self.item(self.car["id"])["warranty"], "2027-03-10")
        self.assertNotIn("warranty", self.item(self.home["id"]))

    def test_um_consumivel_nao_ganha_garantia(self):
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        c = self.store.create_items([{"room": area["id"], "name": "Pilhas", "dur": 30}], "Ana")[0]
        self.store.update_items([{"id": c["id"], "warranty": "2028-01-31"}], "Ana")
        self.assertNotIn("warranty", self.item(c["id"]))


class ToolUpdateAssets(UpdateAssets.__base__):
    def setUp(self):
        super().setUp()
        self.store.settings["garantia"] = True
        area = self.store.create_room({"kind": "bens"})
        self.home, self.car = self.store.create_items([
            {"room": area["id"], "name": "Casa de praia", "cat": "imoveis", "value": 300000},
            {"room": area["id"], "name": "Carro de passeio", "cat": "veiculos", "value": 40000, "warranty": "2027-03-10"}], "Ana")

    def call_fn(self, args):
        return F.call_fn("alterar_itens", args, ANA, "Claude")

    def error(self, args, part):
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn(args)
        self.assertIn(part, str(cm.exception))

    def test_o_tipo_e_a_garantia_de_varios(self):
        ids = [self.home["id"], self.store.tag(self.car)]
        self.assertEqual(self.call_fn({"ids": ids, "tipo": "veiculo", "garantia": "2028-05-31"}), "2 bens alterados (tipo Veículo e garantia até 31/05/2028).")
        self.assertEqual([(self.item(i["id"])["cat"], self.item(i["id"])["warranty"]) for i in (self.home, self.car)], [("veiculos", "2028-05-31")] * 2)
        self.assertEqual(self.item(self.home["id"])["updatedBy"], "Ana")
        self.assertEqual(self.call_fn({"ids": ids, "garantia": ""}), "2 bens alterados (sem garantia).")
        self.assertFalse(any("warranty" in self.item(i["id"]) for i in (self.home, self.car)))
        self.call_fn({"ids": [self.home["id"]], "tipo": "outro"})
        self.assertEqual(self.item(self.home["id"])["cat"], "outros")

    def test_os_erros_dizem_o_que_vale(self):
        self.error({"ids": [self.home["id"]]}, "Diga o que muda")
        self.error({"ids": [self.home["id"]], "tipo": "barco"}, "tipo: imovel, veiculo ou outro.")
        self.error({"ids": [self.home["id"]], "categoria": "Outros"}, "a categoria de um bem é o tipo")
        self.error({"ids": [self.home["id"]], "garantia": "amanhã"}, "garantia")
        sofa = next(i for i in self.store.data["items"] if i.get("name", "").startswith("Sofá"))
        self.error({"ids": [self.home["id"], sofa["id"]], "tipo": "imovel"}, "um lado só")
        self.error({"ids": [sofa["id"]], "tipo": "imovel"}, "só nos bens")
        self.store.settings["garantia"] = False
        self.error({"ids": [self.home["id"]], "garantia": "2028-01-01"}, "A garantia está desligada")
        input_data = next(f for f in definitions.item_list() if f["nome"] == "alterar_itens")["entrada"]["properties"]
        self.assertEqual(input_data["tipo"]["enum"], ["imovel", "veiculo", "outro"])


if __name__ == "__main__":
    unittest.main()
