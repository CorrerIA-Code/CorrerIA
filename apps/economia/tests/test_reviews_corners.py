"""A avaliação de um produto e a idade do site de uma loja, nos cantos: a nota cheia, o que fica guardado e o site novo. Produtos e lojas inventados, hoje
20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import category, clean, server

TODAY = "2026-06-20"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R, cls.A = importlib.import_module("services.reviews"), importlib.import_module("stores.site_age")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Reviews(Base):
    def source(self, **more):
        return {"site": "Sol", "link": "https://sol.example/cafe", **more}

    def test_how_many_people(self):
        for said, n in ((0, 0), (12.7, 12), (-1, None), (True, None), ("1.250 avaliações", 1250), ("nenhuma", None)):
            self.assertEqual(self.R._qty_ratings(said), n, said)

    def test_the_sources_that_count(self):
        """A nota máxima vale; sem nota mas com avaliações, também; maior que a máxima, não é nota."""
        got = self.R.clean_rating({"fontes": [self.source(nota=5, de=5, avaliacoes=3), self.source(nota=None, avaliacoes=10), self.source(nota=11, de=10), self.source(nota=8, de=10, avaliacoes=1)]}, "Café")
        self.assertEqual([(f["nota"], f["avaliacoes"]) for f in got["fontes"]], [(5, 3), (None, 10), (4, 1)])
        self.assertEqual((got["media"], got["total"], got["nada"]), (4.8, 14, False))

    def test_when_nothing_came(self):
        for answer, nothing in (({}, True), ({"pros": [{"texto": "Rende bem", "link": "https://sol.example"}]}, False), ({"alertas": [{"texto": "Falso à venda", "link": "https://sol.example"}]}, False), ({"fontes": [self.source(nota=4)]}, False)):
            self.assertEqual(self.R.clean_rating(answer, "Café")["nada"], nothing, answer)

    def test_the_newest_stay(self):
        """A memória cheia perde a mais velha; a estragada e a de mais de um mês saem."""
        self.swap(self.R, "RATE_MAX", 2)
        self.swap(self.R.options, "is_ai_enabled", lambda cfg=None: True)
        self.swap(self.R.requests, "call_ai_task", lambda *a, **k: {"fontes": []})
        self.S.write_json(self.R.RATINGS, {"nova": {"em": "2099-01-01T00:00:00+00:00"}, "antiga": {"em": "2020-01-01T00:00:00+00:00"}, "estragada": "x", "outra": {"em": "2098-01-01T00:00:00+00:00"}})
        self.R.rate_now("Café")
        self.assertEqual(set(self.S.read_json(self.R.RATINGS, {})), {"nova", "outra"})
        self.swap(self.R, "RATE_MAX", 3)
        self.R.rate_now("Café")
        self.assertEqual(set(self.S.read_json(self.R.RATINGS, {})), {"nova", "outra", self.R.rating_key("Café", None)})

    def test_asking_for_one(self):
        self.swap(self.R.options, "is_ai_enabled", lambda cfg=None: True)
        self.swap(self.R, "stored_rating", lambda product, current: {"produto": product})
        self.assertEqual([self.R.request_rating(n)[0] for n in ("Pó", "P", "")], [200, 400, 400])
        self.swap(self.R, "stored_rating", lambda product, current: None)
        self.assertEqual(self.R.rating_state("Café Sol", "Café Lua"), {"produto": "Café Sol", "atual": "Café Lua", "estado": "novo"})
        self.assertEqual(self.R.rating_state("Café Sol", "café sol"), {"produto": "Café Sol", "estado": "novo"})


class SiteAge(Base):
    def setUp(self):
        self.swap(self.A.dates, "today_br", lambda: TODAY)
        self.swap(self.A, "_SITES", {"falta": True, "de_novo": 0.0})
        self.S.write_json(self.A.SITES_SINCE, {})

    def test_for_how_long_it_is_known(self):
        """O site antigo, por um ano; o novo e o que o registro não disse, por 30 dias."""
        for g, valid in (({"desde": "2010-01-01", "em": "2025-06-21"}, True), ({"desde": "2010-01-01", "em": "2025-06-20"}, False), ({"desde": "2026-05-01", "em": "2026-05-22"}, True), ({"desde": "2026-05-01", "em": "2026-05-21"}, False), ({"desde": None, "em": "2026-05-22"}, True), (None, False)):
            self.assertEqual(bool(self.A._site_is_valid(g, TODAY)), valid, g)

    def test_the_oldest_leaves(self):
        self.swap(self.A, "SITES_MAX", 2)
        self.swap(self.A, "REGISTRY", mock.Mock(created=lambda d: "2010-01-01"))
        self.S.write_json(self.A.SITES_SINCE, {"nova.example": {"desde": "2010-01-01", "em": "2026-06-19"}, "antiga.example": {"desde": "2010-01-01", "em": "2026-01-01"}})
        self.A.site_since("sol.example")
        self.assertEqual(set(self.A.sites_since()), {"nova.example", "sol.example"})

    def test_a_registry_that_does_not_answer(self):
        """Depois do silêncio, dez minutos sem insistir; o que recusou, seis horas."""
        now = [1000.0]
        self.swap(self.A.time, "time", lambda: now[0])
        self.swap(self.A, "site_since", mock.Mock(side_effect=self.A.MutedSite("caiu")))
        self.swap(self.A, "check_sites", lambda most: ["perguntou"])
        self.swap(self.A.queue, "_is_busy", lambda: False)
        self.assertEqual(self.A.ask_sites(["sol.example"], 3), [])
        for later, asks in ((1, False), (599, False), (601, True)):
            now[0] = 1000.0 + later
            self.assertEqual(bool(self.A.sites_on_the_spot()), asks)
        self.assertEqual(self.A.REGISTRY.wait, 6 * 3600)

    def test_which_sites_to_ask(self):
        """Os das lojas da internet, na lista, nas ofertas e no Comparar; um registro estragado não atrapalha."""
        link = "https://{}.example/x".format
        of = {"lista": ["estragado", {"produto": "Café", "links": {"onli-a": link("a"), "merc-b": link("b")}, "tamanhos": ["estragado", {"rede": "onli-c", "fonte": link("c")}], "similares": [{"rede": "merc-d", "fonte": link("d")}]}],
              "categorias": [{"ofertas": ["estragado", {"rede": "onli-e", "fonte": link("e")}]}]}
        self.swap(self.A.compare, "comparisons", lambda: {"x": {"precos": ["estragado", {"online": True, "fonte": link("f")}, {"fonte": link("g")}]}, "y": {}})
        self.assertEqual(self.A._offer_sites(of), ["a.example", "c.example", "e.example", "f.example"])
        self.assertEqual(self.A._offer_sites(of, ["Café"]), ["a.example", "c.example"])

    def test_the_price_of_a_new_site(self):
        """Ele fica à parte, como novo; os outros são comparados de novo sem ele, e o «sem tamanho» só de quem ainda tem preço."""
        self.S.write_json(self.A.SITES_SINCE, {"novo.example": {"desde": "2026-05-01", "em": TODAY}})
        link = {"onli-novo": "https://novo.example/x"}
        item = lambda prices, apart: {"produto": "Café", "precos": prices, "links": link, "base": {"quantidade": 1, "unidade": "kg"}, "a_parte": apart}  # noqa: E731
        of = {"categorias": [category("online", [("onli-novo", "Novo", None)], ["estragada", {"rede": "onli-novo", "produto": "Chá", "fonte": link["onli-novo"]}])],
              "lista": ["estragado", item({"onli-novo": 1, "merc-a": 20, "merc-b": 22}, {"merc-a": "tamanho", "merc-b": "kit", "merc-saiu": "tamanho"}), item({"onli-novo": 1, "merc-a": 20}, {"merc-a": "tamanho"})]}
        got = self.A.mark_new_sites(of)
        self.assertEqual([i["a_parte"] for i in got["lista"][1:]], [{"merc-a": "tamanho", "onli-novo": "novo"}, {"onli-novo": "novo"}])
        self.assertEqual(got["lista"][1]["sites_novos"], {"onli-novo": "2026-05-01"})
        self.assertEqual(got["categorias"][0]["ofertas"][1]["site_novo"], "2026-05-01")
        self.assertNotIn("sites_novos", of["lista"][1], "o guardado não muda")
        self.S.write_json(self.A.SITES_SINCE, {})
        self.assertIs(self.A.mark_new_sites(of), of)


if __name__ == "__main__":
    unittest.main()
