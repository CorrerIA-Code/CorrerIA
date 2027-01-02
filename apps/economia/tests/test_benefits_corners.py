"""Os benefícios do clube nos cantos: o que fica do que a IA disse, a cidade da pergunta e as lojas que faltam. Lojas e clubes inventados."""
import importlib
import unittest
from unittest import mock

from support import category, clean, server


class Benefits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.B = importlib.import_module("stores.benefits")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_what_is_kept_of_the_answer(self):
        """O benefício vale mesmo sem o nome do clube."""
        got = self.B.clean_club({"custo": "Grátis", "beneficios": [{"titulo": "Frete", "detalhe": "acima de R$ 50"}, {"titulo": "Pontos"}]})
        self.assertEqual((got["clube"], got["custo"], got["beneficios"]), (None, "Grátis", [{"titulo": "Frete", "detalhe": "acima de R$ 50"}, {"titulo": "Pontos", "detalhe": ""}]))
        self.assertNotIn("custo", self.B.clean_club({"custo": "Grátis", "beneficios": []}))

    def test_the_city_in_the_question(self):
        """A cidade guardada na última leitura dos encartes vai na pergunta, com o estado."""
        self.S.write_json(self.S.FLYERS, {"_cep": {"cidade": "Exemplópolis"}})
        asked = []
        self.swap(self.B.postal_code, "cep_city", lambda cep, cache: (cache["_cep"]["cidade"], "EX"))
        self.swap(self.B.requests, "call_ai_task", lambda task, text, **k: asked.append(text) or {"clube": "Clube Sol"})
        self.assertEqual(self.B.club_benefits({"nome": "Mercado Sol"})["clube"], "Clube Sol")
        self.assertIn("Exemplópolis (EX)", asked[0])

    def test_the_stores_still_to_ask(self):
        """Sem escolher categorias, valem todas as que a busca achou; uma estragada não atrapalha."""
        of = {"categorias": ["torta", category("mercados", [("merc-sol", "Sol", 1)])]}
        self.assertEqual(self.B.stores_from_benefits({}, of, 30)[:1], ["Sol"])

    def test_the_known_club_goes_with_the_question(self):
        self.S.write_json(self.B.CLUBS_FILE, {self.B.names.store_key("Sol"): {"clube": "Clube Sol"}})
        asked = []
        self.swap(self.B, "club_benefits", lambda datum: asked.append(datum) or {"clube": "Clube Sol"})
        self.B.ben_run(["Sol"])
        self.assertEqual(asked, [{"nome": "Sol", "clube": "Clube Sol"}])


if __name__ == "__main__":
    unittest.main()
