"""A fila das buscas nos cantos: quanto cada uma pode demorar, quem entra primeiro, e o que a tela lê quando as lojas ou a IA não respondem. Itens e
respostas inventados; nenhuma busca sai daqui."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.Q = importlib.import_module("search.queue")

    def setUp(self):
        for box in (self.Q.QUEUE, self.Q.SEARCH_ITEMS):
            box.clear()
        before = dict(self.Q.state.SEARCH)
        self.addCleanup(lambda: (self.Q.state.SEARCH.clear(), self.Q.state.SEARCH.update(before), self.Q.QUEUE.clear(), self.Q.SEARCH_ITEMS.clear()))
        self.now = 10_000.0
        self.swap(self.Q.time, "time", lambda: self.now)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def search(self, **more):
        self.Q.state.SEARCH.clear()
        self.Q.state.SEARCH.update({"rodando": False, "erro": None, "vez": 4, **more})
        return self.Q.state.SEARCH


class Turns(Base):
    def test_how_long_each_may_take(self):
        """A de tudo, meia hora; as outras, seis minutos. Cada uma é uma vez nova."""
        for kind, minutes in (("tudo", 30), ("comparar", 6), ("itens", 6), ("marcas", 6)):
            s = self.search()
            self.Q._occupy(kind)
            self.assertEqual((s["expira"] - s["desde"], s["vez"]), (minutes * 60, 5), kind)

    def test_the_one_that_never_ended(self):
        """Solta a vez, e o fim dela, se ainda chegar, já não é o da busca de agora."""
        s = self.search(rodando=True, tipo="tudo", expira=9_999)
        self.assertFalse(self.Q.busy_search())
        self.assertEqual(s["vez"], 5)

    def test_two_different_requests_both_wait(self):
        self.search(rodando=True)
        self.assertEqual([self.Q.request_search("comparar", a) for a in ("o1", "o2", "o1")], ["fila"] * 3)
        self.assertEqual([j["arg"] for j in self.Q.QUEUE], ["o1", "o2"])
        self.swap(self.Q, "_advance_queue", self.Q.QUEUE.pop)
        self.assertEqual(self.Q.request_search("comparar", "o3"), "agora", "a que começou não está mais na fila, mesmo com outras iguais esperando")

    def test_asked_at_the_same_time(self):
        """No empate, a busca de tudo ou o Comparar vai antes dos itens."""
        self.search()
        began = []
        self.swap(self.Q.threading, "Thread", lambda target, args, daemon: mock.Mock(start=lambda: began.append(args)))
        self.Q.QUEUE.append({"tipo": "comparar", "arg": "o1", "em": 5.0})
        self.Q.SEARCH_ITEMS["cafe"] = {"nome": "Café", "estado": "fila", "msg": "", "em": 5.0}
        self.assertTrue(self.Q._advance_queue())
        self.assertEqual(began, [("o1",)])

    def test_what_the_screen_reads(self):
        """O item pronto fica um quarto de hora para a tela ler; e o Comparar na fila não é a busca de tudo."""
        self.search(rodando=True, tipo="itens", oferta=None)
        self.Q.QUEUE.append({"tipo": "comparar", "arg": "o1", "em": 5.0})
        for n, ago in (("Café", 900), ("Sal", 901)):
            self.Q.SEARCH_ITEMS[n.lower()] = {"nome": n, "estado": "pronto", "msg": "", "em": self.now - ago}
        seen = self.Q.search_state()
        self.assertEqual((list(seen["itens"]), seen["tudo"], seen["comparando"]), (["Café"], "", ["o1"]))


class Items(Base):
    """A busca de alguns itens, com os sites e a IA de mentira."""

    def run_it(self, items, result, replies=(0, 0), ai=None, stays=None, similar=None):
        s, self.steps, self.asked = self.search(), [], []
        self.S.write_json(self.Q.loose.SIMILAR, similar or {})

        def sites(*_, **__):
            self.steps.append(s["etapa"])
            self.Q.RESPONSES.update(ok=replies[0], falhou=replies[1])
            return list(result), {}, None

        def focused(cfg, names, cats):
            self.asked.append((names, cats))
            if ai:
                raise self.S.SearchError(ai)
            return []
        for thing, name, new in ((self.Q.config, "raw_config", lambda: {"cep": "99999-000", "categorias": ["mercados"]}), (self.Q.without_ai, "search_scripts", sites),
                                 (self.Q.focused, "focused_search", focused), (self.Q.options, "is_ai_enabled", lambda cfg: True), (self.Q.merge, "blend_result", lambda *a: dict(stays or {})),
                                 (self.Q.vocabulary, "write_vocab", lambda: None), (self.Q.search_run, "_search_sites", lambda items: None), (self.Q, "_release", lambda turn: None)):
            self.swap(thing, name, new)
        self.Q.search_items(items)
        return s

    def prices(self, n, count=2):
        return [({}, {n: {"precos": {f"merc-{i}": 5 for i in range(count)}}})]

    def test_what_it_says_while_it_runs(self):
        self.run_it(["Café"], self.prices("Café"), (1, 0), stays={"Café": {}})
        self.assertEqual(self.steps, ["café"])
        self.run_it(["Café", "Sal"], self.prices("Café"), (1, 0), stays={"Café": {}})
        self.assertEqual(self.steps, ["2 itens"])

    def test_the_likes_do_not_count_as_found(self):
        """Dos dois preços, um é de um parecido: a IA ainda procura."""
        self.run_it(["Café"], self.prices("Café"), (1, 0), stays={"Café": {}})
        self.assertEqual(self.asked, [])
        self.run_it(["Café"], self.prices("Café"), (1, 0), stays={"Café": {}}, similar={"cafe": ["merc-0"]})
        self.assertEqual(self.asked, [(["Café"], ["mercados"])])

    def test_what_the_error_says(self):
        for result, replies, words in (
                ([], (1, 0), "A cota acabou."),  # as lojas responderam: o erro é só o da IA
                ([], (0, 2), "As lojas não responderam, e a cota acabou."),
                ([({}, {})], (0, 2), "As lojas não responderam, e a cota acabou.")):
            self.assertEqual(self.run_it(["Café"], result, replies, ai="A cota acabou.")["erro"], words)

    def test_an_old_price_is_not_a_find(self):
        """O item continua com o preço de outro dia, mas hoje ninguém achou: o aviso diz isso."""
        s = self.run_it(["Café"], [({}, {})], (1, 0), stays={"Café": {"precos": {"merc-sol": 9}}})
        self.assertEqual((s["erro"], s["avisos"][0][:28]), (None, "Não achei preço para Café. T"))


if __name__ == "__main__":
    unittest.main()
