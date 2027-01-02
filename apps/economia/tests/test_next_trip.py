"""O que está acabando olha 7 dias à frente; na véspera e no dia da compra, até a compra seguinte. A tela e o servidor fazem a mesma conta."""
import unittest
from datetime import date, timedelta

from page_functions import HAS_NODE, on_screen
from support import OneServer

WEEK = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")


def ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


def day_name(ahead):
    return WEEK[(date.today() + timedelta(days=ahead)).weekday()]


def trips(*days):
    return [{"produto": p, "compras": [ago(d) for d in days]} for p in ("Arroz", "Feijão", "Óleo")]


class NextTrip(OneServer):
    def looks(self, **cfg):
        cfg = {"lista": [], **cfg}
        here = self.S.next_trip.window(cfg)
        if HAS_NODE:
            self.assertEqual(on_screen({"cfg": cfg, "run": "lookAhead()"})[0], here, cfg)
        return here

    def test_by_the_days_of_the_house(self):
        self.assertEqual(self.looks(), 7, "sem saber quando é a compra, 7 dias")
        self.assertEqual(self.looks(cotidiano={"mercado": [day_name(1)]}), 8, "amanhã é dia: até a da outra semana")
        self.assertEqual(self.looks(cotidiano={"mercado": [day_name(2)]}), 9)
        self.assertEqual(self.looks(cotidiano={"mercado": [day_name(4)]}), 7, "longe da compra, os 7 dias de sempre")
        self.assertEqual(self.looks(cotidiano={"mercado": [day_name(0), day_name(3)]}), 7)
        self.assertEqual(self.looks(cotidiano={"mercado": ["nunca"]}), 7)

    def test_by_the_rhythm(self):
        self.assertEqual(self.looks(lista=trips(29, 59, 89)), 31, "quem compra por mês: amanhã é dia, e olha o mês inteiro")
        self.assertEqual(self.looks(lista=trips(10, 40, 70)), 7)
        self.assertEqual(self.looks(historico=trips(40, 70, 100)), 30, "a compra atrasada é hoje")
        self.assertEqual(self.looks(lista=trips(89, 180, 270)), 45, "até um mês e meio")
        self.assertEqual(self.looks(lista=trips(29, 59, 89)[:2]), 7, "duas coisas por vez é uma ida rápida")
        self.assertEqual(self.looks(lista=trips(29, 59)), 7)

    def test_what_runs_out_before_it(self):
        cfg = {"lista": trips(29, 59, 89), "reposicao": [{"id": "r1", "nome": "Filtro", "cada": 40, "unidade": "dia", "desde": ago(20)}]}
        self.assertEqual([x["nome"] for x in self.S.running_out(cfg) if x["nome"] == "Filtro"], ["Filtro"])
        self.assertEqual([x["nome"] for x in self.S.running_out({**cfg, "lista": []})], [])
        if HAS_NODE:
            self.assertEqual(on_screen({"cfg": cfg, "run": "restockInNowList().map(r => r.nome)"}, {"cfg": {**cfg, "lista": []}, "run": "restockInNowList().map(r => r.nome)"}), [["Filtro"], []])


if __name__ == "__main__":
    unittest.main()
