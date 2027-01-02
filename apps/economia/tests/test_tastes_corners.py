"""O que a casa ama e odeia, do InventarIA, nos cantos: qual registro muda, quando se lê de novo e o que some das ofertas. Marcas inventadas."""
import importlib
import io
import json
import unittest
import urllib.error
from unittest import mock

from support import clean, server


class Tastes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.T = importlib.import_module("services.tastes")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def known(self, loved=(), hated=(), at=0.0):
        self.swap(self.T, "TASTES", {"dados": {"amados": list(loved), "odiados": list(hated)}, "em": at, "lendo": False})

    def test_only_that_record_changes(self):
        """A marca Rex e o produto Rex são coisas diferentes; o registro de antes, sem o tipo, é um produto."""
        brand, other = {"nome": "Rex", "tipo": "marca"}, {"nome": "Lua", "tipo": "produto"}
        self.known([other], [brand, {"nome": "Rex"}])
        self.assertEqual(self.T._apply_taste("rex", "produto", "amei"), {"amados": [other, {"nome": "rex", "tipo": "produto"}], "odiados": [brand]})

    def mark(self, taste, answer, code=200):
        self.known()
        self.swap(self.T.restock, "restock_enabled", lambda cfg, src: True)
        self.swap(self.T.inventory, "_integration_of", lambda app: {"url": "http://inventaria.example", "chave": "x"})
        body = json.dumps(answer).encode()

        def opened(req, timeout):
            if code != 200:
                raise urllib.error.HTTPError("http://inventaria.example", code, "x", {}, io.BytesIO(body))
            return io.BytesIO(body)
        self.swap(self.T.inventory, "_NO_PROXY", mock.Mock(open=opened))
        return self.T.mark_taste({"nome": "Rex", "tipo": "marca", "gosto": taste}, {})

    def test_marking_from_here(self):
        code, got = self.mark("amei", {"ok": True})
        self.assertEqual((code, got["antes"], self.log[-1]), (200, {"gosto": ""}, "gosto no InventarIA: marca Rex → amei"))
        code, got = self.mark("", {"ok": True, "antes": {"gosto": "odiei"}})
        self.assertEqual((code, got["antes"], self.log[-1]), (200, {"gosto": "odiei"}, "gosto no InventarIA: marca Rex → tirado"))
        for answer, said in (({"erro": "Sem esse item."}, "Sem esse item."), ({"error": "Nome comprido."}, "Nome comprido."), ({}, "O InventarIA recusou.")):
            self.assertEqual(self.mark("amei", answer, 400), (400, {"erro": said}))

    def test_when_it_reads_again(self):
        """O recente vale; o velho vale também, e a leitura nova fica por trás; a página que espera lê na hora, uma vez."""
        self.swap(self.T.restock, "restock_enabled", lambda cfg, src: True)
        self.swap(self.T.inventory, "_integration_of", lambda app: {"url": "x"})
        self.swap(self.T.time, "time", lambda: 10_000.0)
        read = []
        self.swap(self.T, "_read_tastes", lambda: read.append("agora") or "novo")
        self.swap(self.T.threading, "Thread", lambda target, daemon: mock.Mock(start=lambda: read.append("por trás")))
        fresh, old = 10_000 - self.T.TASTES_SEC + 1, 10_000 - self.T.TASTES_SEC - 1
        for at, wait, how in ((fresh, False, []), (fresh, True, []), (old, False, ["por trás"]), (old, True, ["agora"])):
            read.clear()
            self.known(at=at)
            got = self.T.home_tastes({}, wait=wait)
            self.assertEqual((read, got == "novo"), (how, how == ["agora"]))

    def test_the_offer_they_love(self):
        loved = {"nome": "Sabonete Rex"}
        self.assertTrue(self.T.loved_offer(loved, "Rex", "Sabonete"))
        self.assertTrue(self.T.loved_offer(loved, "Sabonete Rex Aveia", "Sabonete"))
        self.assertFalse(self.T.loved_offer(loved, "Sabonete Lua", "Sabonete"))
        self.assertFalse(self.T.loved_offer(loved, "Sabonete Rex", "Sabonete Rex"), "o item já diz tudo")

    def test_what_disappears(self):
        hated = {"amados": [], "odiados": [{"nome": "Rex", "tipo": "marca"}]}
        good = {"produto": "Café Lua"}
        of = {"lista": [], "categorias": ["estragada", {"id": "mercados", "ofertas": [{"produto": "Café Rex"}, good]}, {"id": "online"}]}
        self.assertEqual(self.T.without_disliked(of, {}, hated)["categorias"], ["estragada", {"id": "mercados", "ofertas": [good]}, {"id": "online"}])
        self.assertEqual(len(of["categorias"][1]["ofertas"]), 2, "o guardado não muda")


if __name__ == "__main__":
    unittest.main()
