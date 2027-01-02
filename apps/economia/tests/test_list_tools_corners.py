"""A lista pelas ferramentas da IA e pela lista do Home Assistant, nos cantos: quantas unidades, a lista pronta que muda, o que sumiu de lá e o que não se
manda duas vezes. Casa inventada (Ana, Beto), hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import category, clean, server

TODAY, ENT = "2026-06-20", "todo.compras"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.T, cls.Y = importlib.import_module("assistant.list_tools"), importlib.import_module("services.list_sync")

    def setUp(self):
        self.swap(self.T.dates, "today_br", lambda: TODAY)
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def refuses(self, error, tool, cfg=None, **a):
        with self.assertRaisesRegex(ValueError, error):
            tool(a, {} if cfg is None else cfg, {})


class Tools(Base):
    def test_two_of_it(self):
        of = {"categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1)])], "lista": [{"produto": "Café", "precos": {"merc-sol": 10}}, {"produto": "Pão", "precos": {"merc-sol": 3}}]}
        cfg = {"categorias": ["mercados"], "opcoes": {"listas": True}, "listas": [{"id": "s", "nome": "Semanal", "padrao": True}, {"nome": "Sem id"}, "estragada"],
               "lista": [{"produto": "Café", "qtd": 2, "listas": ["s"]}, {"produto": "Pão", "listas": ["s"]}]}
        text = self.T._tool_list({}, cfg, of)
        self.assertIn("\nListas prontas: Semanal (padrão).\n", text)
        self.assertRegex(text, r"(?m)^- 2 × Café: em Semanal; mais barato no Mercado Sol, R\$ 10,00.*esse é o preço de cada uma, e as 2 unidades dão R\$ 20,00")
        self.assertRegex(text, r"(?m)^- Pão: ")
        self.assertEqual(text.count("o preço de cada uma"), 1)

    def test_back_from_the_history(self):
        for bought, said in (([], "Pus Café na lista. O preço"), (["2026-06-01"], "Pus Café na lista, de volta do histórico com 1 compra(s). O preço")):
            cfg = {"historico": [{"produto": "Café", "compras": bought}]}
            self.assertTrue(self.T._tool_put({"produto": "Café"}, cfg, {})[0].startswith(said))

    def test_how_many(self):
        cfg = {"lista": [{"produto": "Café"}]}
        for q in (True, 0, 100, 1.5):
            self.refuses("^quantidade: de 1 a 99", self.T._tool_change, cfg, produto="Café", quantidade=q)
        for q, said in ((1, "1 unidade"), (2, "2 unidades"), (99, "99 unidades")):
            text = self.T._tool_change({"produto": "Café", "quantidade": q}, cfg, {})[0]
            self.assertRegex(text, rf"\b{said}\b")
            self.assertEqual(cfg["lista"][0].get("qtd", 1), q)

    def test_the_id_of_a_new_list(self):
        cfg = {"opcoes": {"listas": True}}
        self.T._tool_new_list({"nome": "Festa Junina"}, cfg, {})
        self.assertRegex(cfg["listas"][0]["id"], r"^festa-junina-[0-9a-f]{4}$")

    def lists(self):
        return {"opcoes": {"listas": True}, "listas": [{"id": "a", "nome": "Semanal"}, {"id": "b", "nome": "Festa"}, {"nome": "Sem id"}, "estragada"], "lista": [{"produto": "Café", "listas": ["a", "b"]}], "roteiro": {"listas": ["a", "b"]}}

    def test_a_list_that_goes_away(self):
        cfg = self.lists()
        said, redo = self.T._tool_edit_list({"lista": "Festa", "apagar": True}, cfg, {})
        self.assertEqual((cfg["lista"][0]["listas"], cfg["roteiro"]["listas"]), (["a"], ["a"]))
        self.assertEqual(redo["produto"], "Festa")

    def test_a_list_with_another_name(self):
        """O nome de outra lista não vale; o dela mesma, escrito de outro jeito, vale."""
        cfg = self.lists()
        self.refuses("^Já tem uma lista semanal", self.T._tool_edit_list, cfg, lista="Festa", novo_nome="semanal")
        said, redo = self.T._tool_edit_list({"lista": "Festa", "novo_nome": "FESTA"}, cfg, {})
        self.assertEqual((said, redo["produto"], cfg["listas"][1]["nome"]), ("Lista FESTA: agora se chama FESTA.", "FESTA", "FESTA"))

    def test_bought_without_the_inventory(self):
        """Com a Reposição do InventarIA desligada, ninguém pergunta nada a ele."""
        asked = []
        self.swap(self.T.inventory, "consumiveis_inventaria", lambda: asked.append(1) or {"itens": []})
        for on, times in ((False, 0), (True, 1)):
            self.swap(self.T.restock, "restock_enabled", lambda cfg, src, on=on: on)
            self.swap(self.Y.restock, "restock_enabled", lambda cfg, src, on=on: on)
            self.T._tool_i_bought({"produto": "Café"}, {"lista": [{"produto": "Café"}]}, {})
            self.assertEqual(len(asked), times)
            self.Y._outside_consumables({})
            self.assertEqual(len(asked), times * 2)
        self.Y._outside_consumables({"data": "2026-06-19"})
        self.assertEqual(len(asked), 2)

    def test_up_to_two_hundred(self):
        for had, after in ((199, 200), (200, 200)):
            cfg = {"lista": [{"produto": "Café"}]}
            reps = [{"id": f"r{i}", "nome": f"Coisa{i}", "cada": 1, "unidade": "mes", "desde": TODAY} for i in range(had)]
            self.swap(self.T.restock, "restock_items", lambda cfg, reps=reps: list(reps))
            self.T._tool_i_bought({"produto": "Café", "dura_dias": 30}, cfg, {})
            self.assertEqual(len(cfg.get("reposicao") or reps), after)

    def test_the_others_of_the_purchase(self):
        cfg = {"lista": [{"produto": "Café"}]}
        text = self.T._tool_i_bought({"produto": "Café", "outros": [5, " "]}, cfg, {})[0]
        self.assertIn("Café", text)
        self.assertEqual(cfg["lista"][0]["compras"], [TODAY])


class FromHomeAssistant(Base):
    def setUp(self):
        super().setUp()
        self.sent, self.there = [], []
        self.swap(self.Y.home_assistant, "items_ha", lambda ent: self.there)
        self.swap(self.Y.home_assistant, "ha_api", lambda method, path, body=None: self.sent.append((path.rsplit("/", 1)[1], body["item"])))

    def go(self, here, there, status=None, **more):
        """`here` na nossa lista; `there` na do Home Assistant, a fazer; `status`, o que já se sabia de lá."""
        self.S.write_config({"lista": [{"produto": n} for n in here], "sync": {"ativo": True, "entidade": ENT}})
        self.there = [{"uid": n, "summary": n, "status": "needs_action"} for n in there]
        norm = self.Y.text.norm
        self.S.write_json(self.S.SYNC_FILE, {"entidade": ENT, "status": status or {}, "nomes": {n: norm(n) for n in status or {}}, "enviados": [norm(n) for n in here], "acabando": {}, **more})
        self.Y.sync_list()
        return [i["produto"] for i in self.S.load_config()["lista"]]

    def test_short_names(self):
        self.assertEqual(self.go([], ["Pó", "Mé", "Ki", "x", "🍞"]), ["Pó", "Mé", "Ki", "🍞"])

    def test_gone_from_there(self):
        """Até três, ou até a metade, foi alguém que apagou; quase tudo de uma vez, foi a lista que não respondeu direito."""
        names = [f"Item {c}" for c in "abcdefgh"]
        for had, gone, leaves in ((8, 4, True), (3, 3, True), (4, 4, False), (8, 5, False)):
            know = names[:had]
            got = self.go(know, know[gone:], dict.fromkeys(know, "needs_action") | {"Feito": "completed"})
            self.assertEqual(got, know[gone:] if leaves else know, (had, gone))

    def test_what_is_running_out(self):
        """Vai para lá um dia antes; o que já está lá não vai de novo."""
        for ends, there, sent in (("2026-06-21", [], [("add_item", "Café")]), ("2026-06-22", [], []), ("2026-06-21", ["Café"], [])):
            self.sent.clear()
            self.swap(self.Y.running_out, "item_end", lambda cfg, item, ends=ends: {"quando": ends, "desde": TODAY, "de": "ritmo"})
            self.go(["Café"], there, {"Café": "needs_action"} if there else {})
            self.assertEqual(self.sent, sent, (ends, there))

    def test_only_what_was_bought_today(self):
        self.go(["Café", "Chá"], ["Café", "Chá"], {"Café": "needs_action", "Chá": "needs_action"}, comprado={"cafe": TODAY, "cha": "2026-06-19", "saiu": TODAY}, de_la={"cafe": {"dia": "2026-06-19"}, "cha": {"dia": TODAY}})
        kept = self.S.read_json(self.S.SYNC_FILE, {})
        self.assertEqual((kept["comprado"], kept["de_la"]), ({"cafe": TODAY}, {"cha": {"dia": TODAY}}))

    def test_reopened_with_an_old_record_beside(self):
        """O registro gravado por uma versão de antes ainda desfaz a compra de lá."""
        done = self.Y._done_there({"dia": TODAY, "rep": "r1", "desde": "2026-06-01"}, "Café")
        cfg = {"lista": [{"produto": "Café", "compras": [TODAY]}], "reposicao": [{"id": "r1", "nome": "Café", "cada": 30, "unidade": "dia", "desde": TODAY}]}
        self.assertTrue(self.Y.purchase_record.undo(cfg, done, [self.Y._done_there(TODAY, "Chá")]))
        self.assertEqual((cfg["reposicao"][0]["desde"], cfg["lista"][0]["compras"]), ("2026-06-01", []))

    def test_turned_off(self):
        for conf, on in (({"ativo": True, "entidade": ENT}, True), ({"ativo": False, "entidade": ENT}, False), ({"ativo": True, "entidade": "light.sala"}, False), ({"ativo": True}, False)):
            self.assertEqual(self.Y.sync_enabled({"sync": conf}), on)


if __name__ == "__main__":
    unittest.main()
