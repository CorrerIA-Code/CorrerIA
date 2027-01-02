"""A casa viajou: os dias fora não contam na Reposição nem no ritmo das compras, e o Para repor espera a volta. A tela e o servidor fazem a mesma conta."""
import json
import os
import unittest
from datetime import date, timedelta

from page_functions import HAS_NODE, on_screen
from support import OneServer


def day(n):
    return (date.today() + timedelta(days=n)).isoformat()


FILTER = {"id": "r1", "nome": "Filtro", "cada": 10, "unidade": "dia", "desde": day(-8)}


class Away(OneServer):
    def config(self, *trips, **kw):
        return self.S.write_config({"cep": "01001-000", "correria": True, "lista": [{"produto": "Café", "compras": [day(-30), day(-20), day(-5)]}], "reposicao": [dict(FILTER)],
                                    "repor": {"fora": [{"de": a, "ate": b} for a, b in trips]}, **kw})

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def same(self, cfg):
        """(quando o filtro volta, quando o café acaba, de quantos em quantos dias) nos dois lados."""
        entry = self.S.restock_items(cfg)[0]
        rhythm = self.S.item_record.pace(cfg["lista"][0])
        here = [self.S.restock_next(entry), rhythm["volta"], rhythm["media"]]
        if HAS_NODE:
            self.assertEqual(on_screen({"cfg": cfg, "run": "[restockUpcoming(state.reposicao[0]), pace(state.lista[0]).volta, pace(state.lista[0]).media]"})[0], here)
        return here

    def test_the_days_away_do_not_count(self):
        self.assertEqual(self.same(self.config()), [day(2), day(8), 13])
        self.assertEqual(self.same(self.config((day(-6), day(-2)))), [day(6), day(10), 12], "quem ficou 4 dias fora tem 4 dias a mais de filtro")
        self.assertEqual(self.same(self.config((day(-18), day(-10)))), [day(2), day(4), 9], "a viagem de antes não estica o ritmo")
        self.assertEqual(self.same(self.config((day(1), day(11)))), [day(12), day(18), 13])
        self.assertEqual(self.same(self.config((day(5), day(11))))[0], day(2), "acaba antes de a casa sair")
        self.assertEqual(self.same(self.config((day(-7), day(-5)), (day(1), day(4))))[0], day(7), "duas viagens")
        self.assertEqual(self.same(self.config((day(3), day(-3))))[0], day(2), "o que não é um período não conta")

    def test_nothing_is_due_while_nobody_is_home(self):
        for trips, want in (((), ["Filtro"]), (((day(-1), day(5)),), []), (((day(2), day(5)),), ["Filtro"])):
            cfg = self.config(*trips, reposicao=[dict(FILTER, desde=day(-40), entra=True)])
            self.assertEqual([x["nome"] for x in self.S.running_out(cfg) if x["nome"] == "Filtro"], want, trips)
            self.assertEqual(self.S.put_due(cfg), want, trips)
            if HAS_NODE:
                self.assertEqual(on_screen({"cfg": self.config(*trips, reposicao=[dict(FILTER, desde=day(-40))]), "run": "toRestock().map(x => x.nome)"})[0], want)

    def test_saying_it(self):
        self.config()
        self.assertIn("espera a volta", self.uses("viagem", ate=day(6)))
        self.assertEqual(self.S.load_config()["repor"]["fora"], [{"de": day(0), "ate": day(6)}])
        self.uses("viagem", de=day(2), ate=day(9))
        self.assertEqual(self.S.load_config()["repor"]["fora"], [{"de": day(2), "ate": day(9)}], "a que ainda não acabou dá lugar à nova")
        self.uses("viagem", voltamos=True)
        self.assertEqual(self.S.load_config()["repor"]["fora"], [])
        for bad in ({"ate": day(-1)}, {"ate": "amanhã"}, {"de": day(5), "ate": day(4)}, {"ate": day(500)}):
            with self.assertRaisesRegex(self.S.ToolError, "AAAA-MM-DD"):
                self.uses("viagem", **bad)
        if HAS_NODE:
            early = on_screen({"cfg": self.config((day(-4), day(6))), "run": "[awayTxt(), (putAway(), state.repor.fora), awayTxt()]"})[0]
            self.assertEqual(early[1:], [[{"de": day(-4), "ate": day(0)}], ""], "quem voltou antes conta só os dias em que ficou fora")
            self.assertTrue(early[0].startswith("Vocês estão fora até"))

    def test_the_cronologia_says_it(self):
        told = os.path.join(self.S.settings.SHARE_HOME, "cronologia", "integracao.json")
        os.makedirs(os.path.dirname(told), exist_ok=True)

        def says(**kw):
            with open(told, "w", encoding="utf-8") as f:
                json.dump({"app": "cronologia", **kw}, f)
            self.S.follow_cronologia()
            return self.S.load_config()["repor"]["fora"]
        self.config((day(20), day(25)))
        mine, trip = {"de": day(20), "ate": day(25)}, {"de": day(-2), "ate": day(3), "origem": "cronologia"}
        self.assertEqual(says(), [mine], "o CronologIA de antes não diz nada")
        self.assertEqual(says(fora={"de": day(-2), "ate": day(3)}), [trip, mine])
        self.assertEqual(says(fora={"de": day(-2), "ate": day(8)}), [dict(trip, ate=day(8)), mine], "mudou a volta")
        self.assertEqual(says(fora=None), [dict(trip, ate=day(0)), mine], "encerraram antes")
        self.assertEqual(says(fora={"de": "ontem"}), [dict(trip, ate=day(0)), mine])


if __name__ == "__main__":
    unittest.main()
