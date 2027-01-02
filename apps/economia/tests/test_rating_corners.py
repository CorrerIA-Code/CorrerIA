"""A nota da loja no Reclame Aqui, nos cantos: o domínio que é dela, por quanto tempo vale e quais ficam guardadas. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from support import clean, server

DAY = 86400


class Rating(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, _ = server()
        cls.addClassCleanup(clean, folder)
        cls.N = importlib.import_module("integrations.store_rating")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_domain(self):
        for site, domain in (("https://www.sol.com.br/x", "sol.com.br"), ("www.sol.com", "sol.com"), ("www.sol.io", "sol.io"), ("sol.com.ar", "sol.com.ar"), ("loja.sol.co.uk", "sol.co.uk"), ("sol", ""), ("http://[torto", "")):
            self.assertEqual(self.N.domain_of(site), domain, site)

    def test_for_a_month(self):
        now, asked = [1_000_000_000.0], []
        self.S.write_json(self.N.RECLAME_AQUI, {})
        self.swap(self.N.time, "time", lambda: now[0])
        self.swap(self.N.serpapi, "serpapi_key", lambda: "x")
        self.swap(self.N.serpapi, "serpapi_search", lambda q: asked.append(q["q"]) or {"companies": []})
        for days, times in ((0, 1), (29.9, 1), (30.5, 2)):
            now[0] = 1_000_000_000.0 + days * DAY
            self.assertIsNone(self.N.reclame_aqui("Mercado Sol")["empresa"])
            self.assertEqual(len(asked), times)

    def test_the_oldest_leaves(self):
        """Cheia a memória, sai a perguntada há mais tempo."""
        self.swap(self.N, "RECLAME_MAX", 2)
        self.swap(self.N.serpapi, "serpapi_key", lambda: "x")
        self.swap(self.N.serpapi, "serpapi_search", lambda q: {})
        self.S.write_json(self.N.RECLAME_AQUI, {"nova": {"hora": 2_000_000_000}, "antiga": {"hora": 5}})
        self.N.reclame_aqui("Mercado Sol")
        self.assertEqual(set(self.S.read_json(self.N.RECLAME_AQUI, {})), {"nova", "mercado sol"})


if __name__ == "__main__":
    unittest.main()
