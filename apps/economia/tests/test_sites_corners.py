"""O site de cada loja, nos cantos: o resultado que é dela, a cidade que vai na pergunta, o que a IA responde torto e quantas faltam. Lojas inventadas."""
import importlib
import io
import json
import unittest
from unittest import mock

from support import CEP, clean, server


class Sites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.W = importlib.import_module("stores.sites")

    def setUp(self):
        self.swap(self.W.time, "sleep", lambda s: None)
        self.S.write_json(self.W.AI_SITES, {})
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_only_the_whole_results(self):
        good = {"url": "https://sol.example"}
        answer = io.BytesIO(json.dumps({"web": {"results": ["https://torto.example", {"title": "sem url"}, good]}}).encode())
        answer.headers = {}
        self.swap(self.W.key_domains, "open_with_key", lambda service, req, timeout: answer)
        self.swap(self.W.quotas, "count_quota", lambda *a, **k: None)
        self.assertEqual(self.W.brave_search("x", "k"), [good])

    def brave(self, name, *results):
        asked = []
        self.swap(self.W, "brave_search", lambda q, key: asked.append(q) or [dict(r) for r in results])
        return self.W.site_via_brave(name, "Exemplópolis", "k"), asked

    def test_the_result_that_is_hers(self):
        """O nome no endereço, mesmo grudado, ou só no título; quatro letras já bastam."""
        other = {"url": "https://outra.example", "title": "Outra loja"}
        for good in ({"url": "https://mercadosolo.example"}, {"url": "https://compre.example", "title": "Mercado Solo"}, {"url": "https://www.solo.example", "title": ""}):
            self.assertEqual(self.brave("Mercado Solo", other, good)[0], good["url"])
        self.assertEqual(self.brave("Mercado Solo", other), (None, ["Mercado Solo Exemplópolis"]))
        self.assertEqual(self.brave("Supermercado Exemplópolis", other), (None, []), "só palavras que servem para qualquer uma")

    def find(self, key, ai, answer=None):
        given = []
        self.S.write_json(self.S.FLYERS, {"cidade": "guardada"})
        self.swap(self.W, "brave_key", lambda: key)
        self.swap(self.W.options, "is_ai_enabled", lambda cfg: ai)
        self.swap(self.W.postal_code, "cep_city", lambda cep, kept: given.append(kept) or ("Exemplópolis", "EX"))
        self.swap(self.W, "site_via_brave", lambda name, city, ch: given.append(city) or ("https://sol.example" if "Sol" in name else None))
        self.swap(self.W, "site_instructions", lambda stores, city, uf: given.append((city, uf)) or "")
        self.swap(self.W.requests, "call_ai_task", lambda *a, **k: answer)
        return self.W.sites_by_ai({"cep": CEP}, [{"nome": "Mercado Sol"}, {"nome": "Mercado Lua"}]), given

    def test_first_without_the_ai(self):
        got, given = self.find("k", False)
        self.assertEqual((got, given), ({"mercado sol": "https://sol.example"}, [{"cidade": "guardada"}, "Exemplópolis", "Exemplópolis"]))
        self.assertEqual(self.log[-2:], ["site de Mercado Sol pelo Brave: https://sol.example", "site de Mercado Lua pelo Brave: não achei"])

    def test_what_the_ai_says(self):
        got, given = self.find("", True, {"lojas": ["1", {"n": 2, "site": "https://lua.example"}, {"site": "https://sem-numero.example"}]})
        self.assertEqual((got, given), ({"mercado lua": "https://lua.example"}, [{"cidade": "guardada"}, ("Exemplópolis", "EX")]))
        self.assertEqual(self.log[-1], "sites das lojas pela IA: Mercado Sol → sem site, Mercado Lua → https://lua.example")

    def test_how_many_are_left(self):
        stores = [{"nome": f"Loja {i}"} for i in range(self.W.SITES_A_TURN + 3)]
        for key, ai, left in (("k", False, 3), ("", True, 3), ("k", True, 3), ("", False, 0)):
            self.swap(self.W, "brave_key", lambda key=key: key)
            self.swap(self.W.options, "is_ai_enabled", lambda cfg, ai=ai: ai)
            self.assertEqual(self.W.left_to_ask(stores, {}), left)

    def test_the_site_the_person_gave(self):
        cfg = {"lojas": {"adicionar": ["estragada", {"nome": "Mercado Sol, Centro", "site": "https://sol.example"}]}}
        self.assertFalse(self.W.without_site({}, "Mercado Sol", "", cfg))
        self.assertTrue(self.W.without_site({}, "Mercado Mar", "", cfg))

    def test_where_each_price_comes_from(self):
        """Só as linhas das lojas online grandes vão para o quadro delas."""
        self.S.write_json(self.W.price_test.PROBE_FILE, {"online": {"mkt:sol": {"como": "api"}, "mkt:torto": 5, "lua": {"como": "site"}}})
        cat = {"id": "online", "redes": [], "lojas": []}
        self.W.mark_sources(["estragada", cat])
        self.assertEqual(cat["fontes_mkt"], {"sol": {"como": "api"}})


if __name__ == "__main__":
    unittest.main()
