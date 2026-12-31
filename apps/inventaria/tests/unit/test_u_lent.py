"""IN-R04: Emprestado para (com quem o item está, desde quando), os últimos nomes, o que entra e sai do inventário com ele e as ferramentas do
CorrerIA. A casa é a de teste; as pessoas são inventadas. Hoje: 04/11/2026 (o INV_HOJE)."""
import csv
import io
import json
from datetime import date, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
TODAY = "2026-11-04"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.it = self.items_in("sala")[0]

    def lend(self, who, since=None, it=None):
        return self.store.update_item((it or self.it)["id"], {"lentTo": who, **({} if since is None else {"lentAt": since})}, "Ana")

    def who(self, it=None):
        i = self.item((it or self.it)["id"])
        return i.get("lentTo"), i.get("lentAt")

    def consumable(self, name="Creme de exemplo"):
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        return self.store.create_items([{"room": area["id"], "name": name, "dur": 30}], "Ana")[0]


class TheField(Base):
    def test_emprestar_e_devolver(self):
        self.lend("  Beto   da  Silva ", "2026-10-20")
        self.assertEqual(self.who(), ("Beto da Silva", "2026-10-20"), "o nome sem espaço sobrando")
        self.lend("")
        self.assertEqual(self.who(), (None, None), "devolvido: nada do empréstimo fica no item")
        self.assertNotIn("lentTo", self.item(self.it["id"]))

    def test_sem_o_dia_conta_de_hoje(self):
        self.lend("Beto")
        self.assertEqual(self.who(), ("Beto", TODAY))
        self.lend("Beto", "01/11/2026")
        self.assertEqual(self.who(), ("Beto", "2026-11-01"), "a data escrita como a gente escreve")
        self.lend("beto")
        self.assertEqual(self.who(), ("beto", "2026-11-01"), "a mesma pessoa: fica o dia que já valia")
        self.lend("Carla")
        self.assertEqual(self.who(), ("Carla", TODAY), "outra pessoa: de hoje")

    def test_so_o_dia(self):
        self.store.update_item(self.it["id"], {"lentAt": "2026-11-01"}, "Ana")
        self.assertEqual(self.who(), (None, None), "sem ninguém, o dia não vale nada")
        self.lend("Beto")
        self.store.update_item(self.it["id"], {"lentAt": "2026-11-02"}, "Ana")
        self.assertEqual(self.who(), ("Beto", "2026-11-02"))

    def test_o_dia_que_nao_vale(self):
        self.lend("Beto", "2026-11-01")
        for day, sentence in (("amanhã", "Emprestado desde: uma data, como 20/12/2026."), ("31/02/2026", "Emprestado desde: uma data, como 20/12/2026."),
                           ("1999-12-31", "Emprestado desde: um ano a partir de 2000."),
                           ((date.today() + timedelta(days=800)).isoformat(), "O dia do empréstimo não pode ser no futuro.")):
            with self.subTest(dia=day), self.assertRaises(S.ApiError) as e:
                self.lend("Carla", day)
            self.assertEqual((e.exception.status, e.exception.msg), (400, sentence))
        self.assertApiError(400, self.lend, "x" * 201, msg_part="Emprestado para passou do limite de 200")
        self.assertEqual((self.who(), self.store.data["lentNames"]), (("Beto", "2026-11-01"), ["Beto"]), "nada mudou, nem as sugestões")

    def test_o_resto_do_editar_nao_mexe(self):
        self.lend("Beto", "2026-10-20")
        self.store.update_item(self.it["id"], {"name": "Outro nome", "value": 10}, "Ana")
        self.assertEqual(self.who(), ("Beto", "2026-10-20"))

    def test_os_ultimos_nomes(self):
        for n in ("Beto", "Carla", "Ana", "beto"):
            self.lend(n)
        self.lend("")
        self.assertEqual(self.store.public()["lentNames"], ["beto", "Ana", "Carla"], "o mais novo primeiro, sem repetir, também depois de devolver")
        for n in range(12):
            self.lend(f"Pessoa {n}")
        self.assertEqual(self.store.public()["lentNames"], [*(f"Pessoa {n}" for n in range(11, -1, -1)), "beto", "Ana", "Carla"], "todos, o mais novo primeiro")
        self.store.data["lentNames"] = "estragado"
        self.assertEqual(self.store.public()["lentNames"], [])
        self.lend("Davi")
        self.assertEqual(self.store.data["lentNames"], ["Davi"])

    def test_o_nome_sem_numero_de_ninguem(self):
        body = {"lentTo": "Beto, tel. 11 98765-4321"}
        self.assertEqual((S.remove_ids([body], before=self.it), body["lentTo"]), ("Tirei o telefone do Emprestado para.", "Beto"))
        self.lend("Carla (11) 98765-4321")
        self.assertEqual(self.who()[0], "Carla", "também quem chama o Store direto")
        with self.assertRaises(S.ApiError) as e:
            self.lend("Tel. 11 98765-4321")
        self.assertEqual(e.exception.msg, "O Emprestado para só tinha o telefone. Escreva o nome.")

    def test_um_consumivel_nao_se_empresta(self):
        c = self.consumable()
        self.lend("Beto", it=c)
        self.assertEqual(self.who(c), (None, None))
        self.lend("Beto")
        self.store.update_item(self.it["id"], {"room": c["room"]}, "Ana")
        self.assertEqual(self.who(), (None, None), "levado para os Consumíveis, sai como a garantia e a venda")
        self.lend("Beto", it=self.items_in("sala")[0])
        other = self.items_in("sala")[0]
        self.store.update_items([{"id": other["id"], "room": c["room"]}], "Ana")
        self.assertEqual(self.who(other), (None, None), "no Alterar vários também")


class MoveUndo(Base):
    """O item levado para os Consumíveis perde o que não vale lá, e o Desfazer devolvia só o cômodo."""

    def carry(self, iid, room):
        was = dict(self.item(iid))
        was_done = dict(self.store.update_item(iid, {"room": room, "zone": "", "_base": was["updatedAt"]}, "Ana"))
        back = {"room": was["room"], "zone": was.get("zone") or "", "seq": was["seq"], "_base": was_done["updatedAt"]}
        return was, was_done, back

    def is_equal(self, iid, was):
        without = lambda i: {k: v for k, v in i.items() if k not in ("updatedAt", "updatedBy")}  # noqa: E731
        self.assertEqual(without(self.item(iid)), without(was))

    def test_da_casa_para_os_consumiveis(self):
        c = self.consumable()
        iid = self.it["id"]
        self.store.update_item(iid, {"lentTo": "Beto", "lentAt": "2026-10-20", "sale": {"price": 50, "note": "com a capa"}, "warranty": "2027-01-10",
                                     "brand": "Marca X", "model": "AB123"}, "Ana")
        was, was_done, back = self.carry(iid, c["room"])
        self.assertFalse({"lentTo", "sale", "warranty", "brand"} & set(was_done), "nos Consumíveis, nada disso vale")
        self.store.update_item(iid, back, "Ana")
        self.is_equal(iid, was)

    def test_dos_consumiveis_para_a_casa(self):
        c = self.consumable()
        self.store.set_taste(c["id"], {"gosto": "amei"}, "Ana")
        was, was_done, back = self.carry(c["id"], "sala")
        self.assertNotIn("gosto", was_done)
        self.store.update_item(c["id"], back, "Ana")
        self.is_equal(c["id"], was)

    def test_so_o_desfazer(self):
        c = self.consumable()
        iid = self.it["id"]
        self.lend("Beto")
        was, was_done, back = self.carry(iid, c["room"])
        self.store.update_item(iid, {**back, "name": "Outro nome"}, "Ana")
        self.assertEqual((self.item(iid)["name"], self.who()), ("Outro nome", (None, None)), "uma edição de verdade não traz o de antes")
        self.lend("Beto")
        _was, _went, back = self.carry(iid, c["room"])
        self.carry(c["id"], "sala")
        self.store.update_item(iid, back, "Ana")
        self.assertEqual((self.item(iid)["room"], self.who()), ("sala", (None, None)), "depois de outro Mover, só o cômodo volta")


class ComesAndGoes(Base):
    def test_o_desfazer_do_apagar_e_os_apagados(self):
        self.lend("Beto", "2026-10-20")
        outside = self.store.delete_item(self.it["id"])
        self.store.create_items([dict(outside)], "Ana", restore=True)
        self.assertEqual(self.who(), ("Beto", "2026-10-20"))
        self.store.delete_item(self.it["id"])
        S.bring_back(S.deleted_list()[0]["id"])
        self.assertEqual(self.who(), ("Beto", "2026-10-20"))

    def test_vendido_e_desfeito(self):
        self.lend("Beto", "2026-10-20")
        self.store.sell_item(self.it["id"], 100, "", "Ana")
        self.store.unsell_item(self.it["id"])
        self.assertEqual(self.who(), ("Beto", "2026-10-20"))

    def test_a_copia_nasce_em_casa(self):
        self.lend("Beto")
        F.call_fn("duplicar_item", {"id": self.it["id"]}, ANA, "Claude")
        backup = self.store.data["items"][-1]
        self.assertEqual((backup["name"], self.who(backup)), (self.it["name"], (None, None)))

    def test_exportar_e_importar(self):
        self.lend("Beto", "2026-10-20")
        d = json.loads(json.dumps(self.store.data))
        self.lend("")
        self.store.replace_all(d, "import")
        self.assertEqual((self.who(), self.store.data["lentNames"]), (("Beto", "2026-10-20"), ["Beto"]))

    def test_importar_o_que_alguem_mexeu_na_mao(self):
        for who, since, stays in ((["Beto"], TODAY, (None, None)), ("  ", TODAY, (None, None)), ("Beto", "ontem", ("Beto", TODAY)), ("Beto", "2999-01-01", ("Beto", TODAY)),
                                  ("B" * 290, "2026-10-20", ("B" * 200, "2026-10-20"))):
            d = json.loads(json.dumps(self.store.data))
            next(i for i in d["items"] if i["id"] == self.it["id"]).update(lentTo=who, lentAt=since)
            d["lentNames"] = ["Beto", 7, "", "  Ana  ", "ana"]
            with self.subTest(quem=who, desde=since):
                self.store.replace_all(d, "import")
                self.assertEqual((self.who(), self.store.data["lentNames"]), (stays, ["Beto", "Ana"]))
        d["lentNames"] = {"a": 1}
        self.store.replace_all(d, "import")
        self.assertNotIn("lentNames", self.store.data)

    def test_comecar_do_zero(self):
        self.lend("Beto")
        h = mock.Mock(read_body=lambda: {"confirm": True})
        S.r_erase(h, {})
        self.assertEqual(self.store.public()["lentNames"], [])

    def test_a_planilha(self):
        hdr = lambda: next(csv.reader(io.StringIO(S.export_csv_bytes().decode("utf-8-sig")), delimiter=";"))  # noqa: E731
        before = hdr()
        self.assertNotIn("Emprestado para", before, "sem uso, a planilha é a de sempre")
        self.lend("Beto", "2026-10-20")
        self.assertEqual(hdr(), [*before, "Emprestado para", "Emprestado desde"])
        rows = list(csv.DictReader(io.StringIO(S.export_csv_bytes().decode("utf-8-sig")), delimiter=";"))
        by = {x["Código"]: (x["Emprestado para"], x["Emprestado desde"]) for x in rows}
        self.assertEqual(by.pop(self.store.tag(self.it)), ("Beto", "20/10/2026"))
        self.assertEqual(set(by.values()), {("", "")})
        self.assertIn("lentTo (emprestado para)", S.README_ZIP)

    def test_a_conversa_sabe_com_quem_esta(self):
        self.assertNotIn("Emprestados", S.chat_context({}))
        self.lend("Beto", "2026-10-20")
        self.assertIn(f"Emprestados (1): {self.store.tag(self.it)} {self.it['name']} (com Beto desde 20/10/2026).", S.chat_context({}))
        self.assertEqual((S.lent_txt(None), S.lent_txt({})), ("", ""))


class InCorrerIA(Base):
    def call_fn(self, name, args=None):
        return F.call_fn(name, args or {}, ANA, "Claude")

    def error(self, name, args, sentence):
        with self.assertRaises(values.ToolError) as e:
            self.call_fn(name, args)
        self.assertEqual(str(e.exception), sentence)

    def test_emprestar_trocar_e_devolver(self):
        iid = self.it["id"]
        r = self.call_fn("editar_item", {"id": iid, "emprestado_para": "Beto", "emprestado_desde": "2026-10-20"})
        self.assertTrue(r.endswith("emprestado para: ninguém → Beto; emprestado desde: (sem) → 20/10/2026."), r)
        r = self.call_fn("editar_item", {"id": iid, "emprestado_para": "Beto"})
        self.assertTrue(r.startswith("Nada mudou: "), r)
        r = self.call_fn("editar_item", {"id": iid, "emprestado_desde": "2026-10-22"})
        self.assertTrue(r.endswith("emprestado desde: 20/10/2026 → 22/10/2026."), r)
        self.assertEqual(self.who(), ("Beto", "2026-10-22"))
        r = self.call_fn("editar_item", {"id": iid, "emprestado_para": "Carla"})
        self.assertTrue(r.endswith("emprestado para: Beto → Carla; emprestado desde: 22/10/2026 → 04/11/2026."), r)
        r = self.call_fn("editar_item", {"id": iid, "emprestado_para": ""})
        self.assertTrue(r.endswith("emprestado para: Carla → ninguém."), r)
        self.assertEqual(self.who(), (None, None))

    def test_ver_e_buscar(self):
        self.assertNotIn("emprestado_para", self.call_fn("ver_item", {"id": self.it["id"]}))
        self.lend("Beto", "2026-10-20")
        v = json.loads(self.call_fn("ver_item", {"id": self.it["id"]}))
        self.assertEqual((v["emprestado_para"], v["emprestado_desde"]), ("Beto", "2026-10-20"))
        r = json.loads(self.call_fn("buscar_itens", {"emprestados": True}))
        self.assertEqual([(i["id"], i["emprestado_para"], i["emprestado_desde"]) for i in r["itens"]], [(self.it["id"], "Beto", "2026-10-20")])
        self.assertIn(self.it["id"], [i["id"] for i in json.loads(self.call_fn("buscar_itens", {"texto": "beto"}))["itens"]], "o nome também acha")
        all_items = json.loads(self.call_fn("buscar_itens", {}))["itens"]
        self.assertEqual([i["id"] for i in all_items if "emprestado_para" in i], [self.it["id"]])

    def test_os_erros(self):
        iid = self.it["id"]
        self.error("editar_item", {"id": iid, "emprestado_desde": "2026-10-20"}, "Diga com quem está em emprestado_para.")
        self.error("editar_item", {"id": iid, "emprestado_para": "Beto", "emprestado_desde": "logo"}, "Emprestado desde: uma data, como 20/12/2026.")
        c = self.consumable()
        self.error("editar_item", {"id": c["id"], "emprestado_para": "Beto"}, "emprestado_para só vale num item da casa ou num bem.")

    def test_so_com_o_que_se_empresta_ligado(self):
        self.store.settings.update(itens=False, bens=False, consumiveis=True)
        fs = {f["nome"]: f for f in definitions.item_list(only_enabled=True)}
        self.assertFalse({"emprestado_para", "emprestado_desde"} & set(fs["editar_item"]["entrada"]["properties"]))
        self.assertNotIn("emprestados", fs["buscar_itens"]["entrada"]["properties"])
        self.assertNotIn("Emprestado", fs["editar_item"]["descricao"])
        self.store.settings.update(itens=True)
        fs = {f["nome"]: f for f in definitions.item_list(only_enabled=True)}
        self.assertLessEqual({"emprestado_para", "emprestado_desde"}, set(fs["editar_item"]["entrada"]["properties"]))


if __name__ == "__main__":
    import unittest
    unittest.main()
