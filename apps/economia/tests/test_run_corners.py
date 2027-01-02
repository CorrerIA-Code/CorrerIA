"""Uma busca inteira nos cantos: o que se diz quando ninguém trouxe preço, de que lojas se lê o encarte e quantas. Lojas inventadas, sem internet."""
import importlib
import unittest
from unittest import mock

from support import CEP, clean, server


def shop(name, km):
    return {"rede": f"Mercado {name}", "distancia_km": km, "site": f"https://www.mercado{name.lower()}.com.br", "fontes": ["Site"]}


class RunHouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R = importlib.import_module("search.run")

    def setUp(self):
        self.read, self.map, self.notice, self.scripts = [], {}, [], ([], {}, {})
        nothing = lambda *a, **k: None  # noqa: E731
        for thing, name, new in ((self.R.region, "region_groceries", nothing), (self.R.map_mod, "map_stores", lambda cfg, cats: self.map), (self.R.map_mod, "silent_notice", lambda *a: self.notice), (self.R.without_ai, "search_scripts", lambda *a, **k: self.scripts),
                                 (self.R.weekly, "flyer_stores", lambda *a: []), (self.R.weekly, "merge_flyer_status", nothing), (self.R.site_age, "check_sites", nothing), (self.R.price_drop, "notify_what_dropped", nothing), (self.R.queue, "_release", nothing),
                                 (self.R.store_site, "read_flyer", self.flyer)):
            self.swap(thing, name, new)
        self.S.write_json(self.S.OFFERS, {})
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def flyer(self, store, cfg):
        self.read.append((store["nome"], store["site"], self.R.state.SEARCH["atual"]))
        return {"id": "mercados", "redes": [], "lojas": [], "cupons": [], "contas": [], "ofertas": [{"rede": "merc-x", "produto": "Café", "id": "x"}]}, {}

    def run_it(self, ai, **cfg):
        self.swap(self.R.options, "is_ai_enabled", lambda cfg=None: ai)
        self.S.write_config({"cep": CEP, "categorias": ["mercados"], "lista": [], **cfg})
        self.R.fetch()
        return self.R.state.SEARCH


class Run(RunHouse):
    def test_nobody_brought_a_price(self):
        """O mapa só «atualizou as lojas» quando ele respondeu."""
        said = "Nenhum site trouxe preço agora"
        for found, notice, tells, logs in (({"mercados": []}, [], [said + "; as lojas foram atualizadas pelo mapa."], "nenhum site trouxe preço, mapa atualizado"), ({}, [], [said + "."], "nenhum site trouxe preço"),
                                           ({"mercados": []}, ["O mapa não respondeu."], [said + ".", "O mapa não respondeu."], "nenhum site trouxe preço")):
            self.map, self.notice = found, notice
            self.assertEqual(self.run_it(False)["avisos"], tells)
            self.assertIn("busca sem IA: " + logs, self.log)
        self.scripts = ([], {"sites": ["Mercado Sol"]}, {})
        self.run_it(False)
        self.assertIn("busca sem IA: sites", self.log)

    def test_nobody_replied(self):
        self.swap(self.R.silent_stores, "_nobody_replied", lambda result: True)
        for lista, said in ((["estragado", {"produto": "Café", "precos": {"merc-sol": 10}}], "As lojas não responderam. Os preços de antes continuam."), ([{"produto": "Café"}], self.R.queue.DID_NOT_REPLY)):
            self.S.write_json(self.S.OFFERS, {"lista": lista})
            self.assertEqual(self.run_it(False)["erro"], said)

    def ask(self, **cfg):
        """Quatro mercados com site; o Lua já tem oferta, e o Mar está fora dos 5 km."""
        answer = {"lojas": [shop("Sol", 5), shop("Lua", 1), shop("Mar", 5.5), shop("Rio", 2)], "ofertas": [{"rede": "Mercado Lua", "produto": "Arroz", "preco": 20}], "lista": []}
        self.swap(self.R.requests, "call_ai_task", lambda *a, **k: answer)
        self.swap(self.R.search_prompts, "online_via_ai", lambda cfg: True)
        state = self.run_it(True, raio_km=5, **cfg)
        self.assertIsNone(state["erro"], self.log[-3:])
        return state

    def test_which_flyers_are_read(self):
        """Os do raio, com site e ainda sem preço nenhum; o que foi lido diz isso na loja."""
        self.ask()
        self.assertEqual([(n, u) for n, u, _ in self.read], [("Mercado Rio", "https://www.mercadorio.com.br"), ("Mercado Sol", "https://www.mercadosol.com.br")])
        stores = {l["rede"]: l for l in self.S.read_json(self.S.OFFERS, {})["categorias"][0]["lojas"]}
        self.assertEqual((stores["merc-mercado-sol"]["encarte_auto"], stores["merc-mercado-sol"]["fontes"]), (True, ["Encarte", "Site"]))
        self.assertNotIn("encarte_auto", stores["merc-mercado-lua"])

    def test_as_many_as_the_house_wants(self):
        self.ask(opcoes={"encartes_busca": 1})
        self.assertEqual([n for n, *_ in self.read], ["Mercado Rio"])
        self.read.clear()
        self.ask(opcoes={"encartes_auto": False})
        self.assertEqual(self.read, [])

    def test_not_from_the_online_ones(self):
        self.ask(categorias=["online"])
        self.assertEqual(self.read, [])

    def test_the_store_the_person_gave(self):
        """Ela conta no andamento da busca: uma categoria e uma loja são duas etapas."""
        state = self.ask(lojas={"adicionar": ["estragada", {"nome": "Empório Davi, Centro", "site": "https://emporiodavi.com.br", "categoria": "mercados"}]}, opcoes={"encartes_auto": False})
        self.assertEqual((self.read, state["total"]), ([("Empório Davi", "https://emporiodavi.com.br", 2)], 2))


if __name__ == "__main__":
    unittest.main()
