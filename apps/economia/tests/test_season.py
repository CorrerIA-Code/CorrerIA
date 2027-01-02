"""A fruta e a verdura da época, pelo estado da casa, na tela e no servidor. Itens inventados, com a tabela de verdade."""
import copy
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario

NAMES = ("Morango 250 g", "Abacaxi pérola", "Manga Palmer", "Banana prata 1 kg", "Suco de manga 1 L", "Tomate pelado lata", "Iogurte de morango", "Batata doce", "Batatas", "Couve manteiga", "Couve-flor", "Quiabo", "Sabão em pó", "")


class Season(Scenario):
    def test_dentro_fora_e_o_que_nao_e_fruta(self):
        of = self.S.season.season_of
        self.assertEqual([of("Morango 250 g", "SP", f"2027-{m}-10") for m in ("01", "06", "07", "09")], ["fora", "", "dentro", ""], "o mês do lado ainda não é fora")
        self.assertEqual((of("Abacaxi pérola", "SP", "2027-01-10"), of("Quiabo", "SP", "2027-01-10"), of("Suco de manga", "SP", "2027-01-10"), of("Tomate pelado", "SP", "2027-01-10")), ("dentro", "dentro", "", ""))
        self.assertEqual(of("Morango", "AC", "2027-01-10"), "", "o estado que a tabela não tem fica sem aviso")

    def test_as_ferramentas(self):
        self.config(lista=[{"produto": "Morango 250 g"}, {"produto": "Sabão em pó"}])
        self.S.home_state_code = lambda cfg: "SP"
        self.assertIn("Na época em SP, no mês 7: morango, mexerica", self.S.use_tool("na_epoca", {"mes": 7}, "Claude"))
        self.S.today_br = lambda: "2027-01-10"
        self.assertIn("fora da época: costuma custar mais", self.S.use_tool("lista", {}, "Claude"))
        self.S.home_state_code = lambda cfg: ""
        self.assertIn("Falta o CEP", self.S.use_tool("na_epoca", {}, "Claude"))

    def test_a_tabela_ruim_e_recusada(self):
        from shared.live_tables import bundled
        good = bundled("produce-season")
        self.S.season.check_season(good)
        def broken(change):
            data = copy.deepcopy(good)
            change(data)
            with self.assertRaises(ValueError):
                self.S.season.check_season(data)
        broken(lambda d: d["estados"]["SP"]["meses"].pop("03"))
        broken(lambda d: d["estados"]["SP"]["meses"]["03"].append("parafuso"))
        broken(lambda d: d["produtos"][0].update(palavras="(a+)+"))
        broken(lambda d: d["estados"].update({"sp": d["estados"]["SP"]}))
        broken(lambda d: d.update(estados={}))

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_mesma_conta_na_tela(self):
        S, days = self.S, [f"2027-{m:02d}-15" for m in range(1, 13)]
        run = "(setCare({epoca:%s}), %s.map(function(d){ return [%s.map(function(n){ return seasonOf(n, d); }), seasonNames(d)]; }))" % (json.dumps(S.season.season_for_screen("SP")), json.dumps(days), json.dumps(NAMES))
        for day, (each, names) in zip(days, on_screen({"cfg": {"lista": []}, "run": run})[0], strict=True):
            self.assertEqual(each, [S.season.season_of(n, "SP", day) for n in NAMES], day)
            self.assertEqual(names, S.season.in_season("SP", day[5:7])[:10])


if __name__ == "__main__":
    unittest.main()
