"""A pergunta «Já há Leite integral 1 L. É o mesmo?», que nunca junta sozinha: na IA, na tela e no que chega do Home Assistant. Casa inventada."""
import json
import unittest

from page_functions import HAS_NODE, on_screen
from test_item_names import House
from test_sync import SyncBase


class Question(House):
    def test_a_ia_pergunta_antes(self):
        self.house("Leite integral 1 L")
        text = self.uses("por_na_lista", produto="Leite")
        self.assertIn("Nada entrou: já há Leite integral 1 L na lista. Pergunte se Leite é o mesmo.", text)
        self.assertEqual(self.names(), ["Leite integral 1 L"])
        self.assertIn("já está na lista", self.uses("por_na_lista", produto="Leite", e_o_mesmo="Leite integral 1 L"))
        self.assertEqual(self.names(), ["Leite integral 1 L"])
        self.assertIn("Pus Leite na lista", self.uses("por_na_lista", produto="Leite", sao_dois=True))
        self.assertEqual(self.names(), ["Leite integral 1 L", "Leite"])
        self.assertNotIn("parecido_com", self.S.load_config()["lista"][1], "já respondida")

    def test_sem_parecido_nao_pergunta(self):
        self.house("Vitamina D", "Salame")
        for name in ("Vitamina C", "Sal"):
            self.assertIn(f"Pus {name} na lista", self.uses("por_na_lista", produto=name))

    def test_e_o_mesmo_de_um_que_ja_entrou(self):
        self.house("Leite integral 1 L", "Leite", opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal", "comprados": ["leite integral 1 l"]}, {"id": "mes", "nome": "Mensal"}])
        cfg = self.S.load_config()
        cfg["lista"][0].update(listas=["sem"], compras=["2026-10-01"])
        cfg["lista"][1].update(listas=["sem", "mes"], compras=["2026-10-20"], parecido_com="Leite integral 1 L")
        self.S.write_config(cfg)
        self.assertIn("pode ser o mesmo que Leite integral 1 L: pergunte", self.uses("lista"))
        self.assertEqual(self.uses("por_na_lista", produto="Leite", e_o_mesmo="Leite integral 1 L"), "Leite é Leite integral 1 L: ficou um item só.")
        after = self.S.load_config()
        self.assertEqual([(i["produto"], i["listas"], i["compras"]) for i in after["lista"]], [("Leite integral 1 L", ["sem", "mes"], ["2026-10-01", "2026-10-20"])])
        self.assertEqual(after["listas"][0]["comprados"], [], "volta a faltar")
        if HAS_NODE:
            joined = on_screen({"cfg": cfg, "run": "(function(){ joinItems(state.lista[1], state.lista[0]); return {l:state.lista, c:state.listas[0].comprados}; })()"})[0]
            self.assertEqual([(i["produto"], i["listas"], i["compras"]) for i in joined["l"]], [("Leite integral 1 L", ["sem", "mes"], ["2026-10-01", "2026-10-20"])])
            self.assertEqual(joined["c"], [])

    def test_sao_dois_de_um_que_ja_entrou(self):
        self.house("Leite integral 1 L", "Leite")
        cfg = self.S.load_config()
        cfg["lista"][1]["parecido_com"] = "Leite integral 1 L"
        self.S.write_config(cfg)
        self.assertEqual(self.uses("por_na_lista", produto="Leite", sao_dois=True), "Leite continua na lista como outro item.")
        self.assertNotIn("parecido_com", self.S.load_config()["lista"][1])

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_pergunta_do_mesmo_jeito(self):
        self.house("Leite integral 1 L", "Vitamina D")
        cfg = self.S.load_config()
        names = ["Leite", "leite integral 1 l", "Vitamina C", "Leite integral 500 ml", "Pão"]
        asks = on_screen({"cfg": cfg, "run": f"{json.dumps(names)}.map(likeOnList)"})[0]
        self.assertEqual(asks, ["Leite integral 1 L", "", "", "Leite integral 1 L", ""])
        for name, like in zip(names, asks, strict=True):
            there = self.S.already_there(cfg, name) if name != "leite integral 1 l" else None
            self.assertEqual((there or {}).get("produto", ""), like, name)
        entered = on_screen({"cfg": cfg, "run": "(goesOnList('Leite'), goesOnList('Leite em pó', '', 0, true), normalizes(state).lista.map(function(i){ return i.parecido_com || ''; }))"})[0]
        self.assertEqual(entered, ["", "", "Leite integral 1 L", ""], "sem ninguém para responder, o item leva a pergunta, e ela passa pelo que se grava")


class FromHomeAssistant(SyncBase):
    def test_o_parecido_que_chega_entra_com_a_pergunta(self):
        S = self.S
        self.config(sync=self.sync(), lista=[{"produto": "Pão francês", "compras": []}])
        S.sync_list()
        self.ha.item(self.ENT, "Pão")
        S.sync_list()
        self.assertEqual(self.item_list()["Pão"]["parecido_com"], "Pão francês")
        S.sync_list()
        self.assertEqual(sorted(self.item_list()), ["Pão", "Pão francês"], "nunca junta sozinho")
        cfg = S.load_config()
        S.same_question.same(cfg, cfg["lista"][1], cfg["lista"][0])
        S.write_config(cfg)
        S.sync_list()
        self.assertEqual([n for n, _ in self.in_ha() if n.startswith("Pão")], ["Pão francês"], "e sai de lá também")


del House, SyncBase

if __name__ == "__main__":
    unittest.main()
