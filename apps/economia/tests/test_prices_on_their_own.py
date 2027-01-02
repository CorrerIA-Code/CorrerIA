"""A busca que ninguém pediu: a cada tantos dias, de madrugada, só com o que não gasta a IA nem tem limite no mês."""
import json
import time
import unittest
from datetime import datetime, timezone

from page_functions import on_screen
from support import OneServer, Scenario, prod

DAY = 86400


class OnTheirOwn(Scenario):
    def setUp(self):
        super().setUp()
        self.S.on_its_own.TRIED["dia"] = ""
        self.stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café")]
        self.S.write_json(self.S.SITE_STORES, {"giassi": {"nome": "Giassi", "base": self.stores.base + "/giassi", "em": time.time()}})

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    swap = OneServer.swap

    def dawn(self, minute=200):
        """Um instante de hoje em que, na casa, é esse minuto do dia."""
        now = time.time()
        return now + (minute - self.S.house_minute(now)) * 60

    def test_when_it_is_time(self):
        S, now = self.S, self.dawn()
        self.swap(S.on_its_own, MINUTE=190)
        ago = lambda days, at=now: datetime.fromtimestamp(at - days * DAY, timezone.utc).isoformat()
        cfg = {"cep": "01001-000"}
        self.assertTrue(S.is_time(cfg, ago(3), now), "de início, de 3 em 3 dias")
        self.assertFalse(S.is_time(cfg, ago(2), now))
        self.assertTrue(S.is_time(dict(cfg, busca_cada=1), ago(1), now))
        self.assertFalse(S.is_time(dict(cfg, busca_cada=0), ago(90), now), "Nunca")
        noon = self.dawn(720)
        self.assertFalse(S.is_time(cfg, ago(3, noon), noon), "de dia, espera a madrugada")
        self.assertTrue(S.is_time(cfg, ago(4, noon), noon), "o aparelho que dorme de noite não fica sem busca")
        self.assertFalse(S.is_time({}, ago(9), now), "antes de a casa dizer onde fica, nada")
        self.assertFalse(S.is_time(cfg, None, noon), "a primeira também é de madrugada")
        self.assertEqual([S.on_its_own.every({"busca_cada": v}) for v in (None, True, "x", -1, 400, 10)], [3, 3, 3, 3, 3, 10])

    def test_once_a_day_and_only_with_a_list(self):
        S, asked = self.S, []
        self.swap(S.on_its_own, MINUTE=190)
        self.swap(S.queue, request_search=lambda kind: asked.append(kind) or "agora")
        self.config()
        S.prices_on_the_spot(self.dawn())
        self.assertEqual(asked, [], "sem item na lista, não há o que procurar")
        self.config(lista=[{"produto": "Café Pilão 500 g"}])
        S.prices_on_the_spot(self.dawn())
        S.prices_on_the_spot(self.dawn())
        self.assertEqual(asked, ["sozinha"])

    def test_it_spends_nothing(self):
        S, serp = self.S, []
        self.stores.route_list["/serpapi"] = lambda p: serp.append(1) or {"shopping_results": []}
        S.write_secrets({"serpapi": {"key": "k"}})
        self.config(lista=[{"produto": "Café Pilão 500 g"}], usar_ia=True, categorias=["mercados", "online"], online={"marketplaces": ["amazon", "mercadolivre"], "mercados_entrega": False})
        self.offers({"relatorio": {"google_shopping": 2, "folhetos": [], "sem_preco": []}})
        S.fetch(alone=True)
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual((serp, self.ha.requests_of("ai_task"), S.SEARCH["chamadas_ia"]), ([], [], 0))
        self.assertEqual(S.read_json(S.OFFERS)["relatorio"].get("google_shopping"), 2, "o que só a busca pedida traz continua dito na tela Lojas")

    def test_the_days_by_the_assistant(self):
        self.config(correria=True)
        self.assertEqual(json.loads(self.uses("opcoes"))["buscar_precos_a_cada_dias"], 3)
        self.uses("mudar_opcoes", buscar_precos_a_cada_dias=7)
        self.assertEqual(self.S.load_config()["busca_cada"], 7)
        self.uses("mudar_opcoes", buscar_precos_a_cada_dias=0)
        self.assertEqual(self.S.on_its_own.every(self.S.load_config()), 0)

    def test_the_page_keeps_it(self):
        self.assertEqual([on_screen({"cfg": c, "run": "state.busca_cada"})[0] for c in ({}, {"busca_cada": 0}, {"busca_cada": 7})], [3, 0, 7])


if __name__ == "__main__":
    unittest.main()
