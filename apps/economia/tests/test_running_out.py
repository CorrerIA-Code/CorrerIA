"""Acabando quer dizer uma coisa só (93): a Reposição, o InventarIA e o ritmo das compras, na tela, nos sensores e na IA. E o Já tenho, por mais quanto tempo (75).
Casa inventada."""
import random
import unittest
from datetime import datetime, timedelta
from unittest import mock

from page_functions import HAS_NODE, on_screen
from support import Scenario

TODAY = "2026-11-02"


def day(n, start=TODAY):
    return (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


class RunningOut(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.cons = [{"id": "p1", "nome": "Pilhas AA", "dura_ate": day(2), "dias": 180}, {"id": "s1", "nome": "Sabonete", "dura_ate": day(40), "dias": 30}]
        read = mock.patch.object(self.S.inventory, "_inv_read", lambda: {"itens": self.cons})
        read.start()
        self.addCleanup(read.stop)
        self.config(correria=True, repor={"inventario": True}, lista=[
            {"produto": "Café Lume", "compras": [day(-20), day(-10), day(-4)]},          # o ritmo: acaba em 4 dias
            {"produto": "Arroz Doce Lar", "compras": [day(-60), day(-30), day(-1)]},     # em 29
            {"produto": "Filtro de água", "compras": [day(-500), day(-499)]}],           # o ritmo diz que acabou; a Reposição, que volta amanhã
            reposicao=[{"id": "aaaa1", "nome": "Filtro de água", "cada": 90, "unidade": "dia", "desde": day(-89)},
                       {"id": "bbbb2", "nome": "Ração Rex", "cada": 30, "unidade": "dia", "desde": day(-35)}])

    def names(self):
        return [(x["nome"], x["quando"], x["de"]) for x in self.S.running_out(self.S.load_config())]

    def test_uma_conta_olha_os_tres(self):
        self.assertEqual(self.names(), [("Ração Rex", day(-5), "reposicao"), ("Filtro de água", day(1), "reposicao"), ("Pilhas AA", day(2), "inventario"), ("Café Lume", day(4), "ritmo")])
        cfg = self.S.load_config()
        self.assertEqual([self.S.days_left(cfg, i) for i in cfg["lista"]], [4, 29, 1], "o que alguém escreveu vale mais que o ritmo")

    def test_o_que_dura_pouco_nao_acaba_no_dia_da_compra(self):
        self.config(lista=[{"produto": "Pão", "compras": [day(-4), day(-2), TODAY]}])
        self.assertEqual(self.names(), [])

    def test_os_sensores_e_a_ia_dizem_o_mesmo(self):
        state = self.S.restock_time_state(self.S.load_config())
        self.assertEqual((state["state"], state["attributes"]["itens"]), (1, [{"nome": "Ração Rex", "desde": day(-5)}]))
        self.assertEqual(state["attributes"]["proximos_7_dias"], [{"nome": "Pilhas AA", "quando": day(2)}], "os nomes de antes, para as automações")
        with mock.patch.object(self.S.inventory, "consumiveis_inventaria", lambda: {"itens": self.cons, "aviso": ""}):
            text = self.S.use_tool("reposicao", {}, "Claude")
            self.assertIn("Acabando pelo ritmo das compras, já na lista (1): Café Lume (acaba em 06/11)", text)
            self.assertIn("Acabando no InventarIA (1): Pilhas AA", text)
            self.assertIn("Pus 2 itens na lista: Ração Rex, Pilhas AA.", self.S.use_tool("por_acabando", {}, "Claude"))
        cfg = self.S.load_config()
        self.assertEqual(next(r for r in cfg["reposicao"] if r["id"] == "bbbb2")["desde"], day(-35), "a contagem só recomeça na compra")
        self.assertEqual(self.S.restock_time_state(cfg)["state"], 0)

    def test_ja_tenho_por_mais_uma_semana(self):
        text = self.S.use_tool("reposto", {"item": "Ração Rex", "por_mais_dias": 7}, "Claude")
        self.assertEqual(text, "Ração Rex: dura mais 7 dias; volta em 09/11/2026.")
        self.assertNotIn("Ração Rex", [n for n, _, _ in self.names()], "quieto até o dia")
        self.S.today_br = lambda: day(7)
        self.assertIn(("Ração Rex", day(7), "reposicao"), self.names())
        self.S.use_tool("reposto", {"item": "Ração Rex"}, "Claude")
        r = next(r for r in self.S.load_config()["reposicao"] if r["id"] == "bbbb2")
        self.assertEqual((r["desde"], r.get("adiado")), (day(7), None), "está cheio: recomeça a conta inteira")
        with self.assertRaisesRegex(self.S.ToolError, "por_mais_dias vale de 1 a 365"):
            self.S.use_tool("reposto", {"item": "Ração Rex", "por_mais_dias": 0}, "Claude")


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnScreen(Scenario):
    def test_a_tela_e_o_servidor_dizem_o_mesmo(self):
        rnd, today, items, entries = random.Random(93), self.S.today_br(), [], []
        for k in range(150):
            name = f"Coisa {chr(65 + k // 26)}{chr(97 + k % 26)}x"
            items.append({"produto": name, "compras": sorted({day(-rnd.randint(0, 60), today) for _ in range(rnd.randint(0, 5))})})
            if rnd.random() < 0.4:
                entries.append({"id": f"r{k:04d}", "nome": name, "cada": rnd.randint(1, 40), "unidade": "dia", "desde": day(-rnd.randint(0, 50), today),
                                **({"adiado": day(rnd.randint(0, 9), today)} if rnd.random() < 0.3 else {})})
        cfg = self.config(lista=items, reposicao=entries)
        screen = on_screen({"cfg": cfg, "run": "state.lista.map(function(it){ return [daysLeft(it), isRunningOut(it)]; })"})[0]
        mine = [[self.S.days_left(cfg, i), self.S.is_ending(self.S.item_end(cfg, i), today)] for i in cfg["lista"]]
        self.assertEqual(*([(i, a) for i, a in zip(cfg["lista"], side)] for side in (screen, mine)))
        self.assertGreater(sum(x[1] for x in mine), 20)

    def test_o_cartao_e_o_ja_tenho(self):
        today = self.S.today_br()
        cfg = self.config(lista=[{"produto": "Café Lume"}], reposicao=[{"id": "aaaa1", "nome": "Café Lume", "cada": 30, "unidade": "dia", "desde": day(-31, today)},
                                                                      {"id": "bbbb2", "nome": "Ração Rex", "cada": 30, "unidade": "dia", "desde": day(-35, today)}])
        run = """(function(){ var before = toRestock().map(function(x){ return [x.nome, inSelList(x.nome)]; });
          stillHave('Ração Rex', 7); return [before, toRestock().map(function(x){ return x.nome; }), restockOf('bbbb2').adiado]; })()"""
        before, after, until = on_screen({"cfg": cfg, "run": run})[0]
        self.assertEqual((before, after, until), ([["Ração Rex", False], ["Café Lume", True]], ["Café Lume"], day(7, today)))


if __name__ == "__main__":
    unittest.main()
