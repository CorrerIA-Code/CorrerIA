"""O que se lê e o que se manda ao InventarIA, nos cantos: ele fora do ar, a compra que espera, a resposta em partes e a foto guardada. Consumíveis
inventados, hoje 20/06/2026."""
import importlib
import io
import json
import os
import time
import unittest
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.I = importlib.import_module("integrations.inventory")

    def setUp(self):
        self.way = {"url": "http://inventaria.example", "chave": "x"}
        self.swap(self.I.dates, "today_br", lambda: TODAY)
        self.swap(self.I, "_integration_of", lambda app: self.way)
        self.I._INV_MUTE["t"] = None
        for file in (self.I.INV_READ, self.I.INV_QUEUE, self.I.INV_DONE):
            self.S.write_json(file, None)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def answers(self, *bodies):
        """O InventarIA de mentira: uma resposta por pedido (um erro é lançado)."""
        self.asked, left = [], list(bodies)

        def opened(req, timeout):
            self.asked.append(req.full_url.split("/api/integracao/")[1])
            body = left.pop(0)
            if isinstance(body, Exception):
                raise body
            return io.BytesIO(body if isinstance(body, bytes) else json.dumps(body).encode())
        self.swap(self.I, "_NO_PROXY", mock.Mock(open=opened))

    def queue(self, *rows):
        self.S.write_json(self.I.INV_QUEUE, list(rows))

    def waiting(self, name="Sabão", **more):
        return {"acao": "comprado", "corpo": {"nome": name, "em": TODAY}, "antes": "", **more}

    def test_what_waited_goes_first(self):
        """A compra que esperava vai, e o que se lê já é o de depois dela."""
        before, after = {"consumiveis": [{"nome": "Sabão", "dura_ate": "2026-06-21"}]}, {"consumiveis": [{"nome": "Sabão", "dura_ate": "2026-07-20"}]}
        self.queue("estragado", self.waiting())
        self.answers(before, {"ok": True}, after)
        got = self.I.consumiveis_inventaria()
        self.assertEqual((got["itens"][0]["dura_ate"], got["aviso"], self.asked), ("2026-07-20", "", ["consumiveis", "consumiveis/comprado", "consumiveis"]))
        self.assertEqual(self.S.read_json(self.I.INV_QUEUE, None), [])

    def test_silent_in_the_middle(self):
        """Ele parou de responder depois: vale o que já se tinha lido, com o aviso."""
        self.I._inv_store({"itens": [{"nome": "Sabão"}], "aviso": ""})
        self.queue(self.waiting())
        self.answers({"consumiveis": []}, {"ok": True}, OSError("caiu"))
        self.assertEqual(self.I.consumiveis_inventaria(), {"itens": [{"nome": "Sabão"}], "aviso": self.I.INV_OUTSIDE})
        self.queue(self.waiting())
        self.answers({"consumiveis": [{"nome": "Café"}]}, self.I.urllib.error.URLError("fechado"))
        self.assertEqual([c["nome"] for c in self.I.consumiveis_inventaria()["itens"]], ["Café"], "a que não foi continua esperando, sem ler de novo")
        self.assertEqual(self.S.read_json(self.I.INV_QUEUE, None), [self.waiting()], "o pedido nem saiu daqui: nada a desfazer lá")

    def test_right_after_a_silence(self):
        """Nos segundos depois de um silêncio, a compra nova espera na fila sem insistir."""
        self.swap(self.I.restock, "restock_enabled", lambda cfg, src: True)
        self.I._INV_MUTE["t"] = time.monotonic()
        self.answers()
        self.assertFalse(self.I.inventaria_comprado("Café")["ok"])
        self.assertEqual(self.asked, [])
        self.assertEqual([x["corpo"]["nome"] for x in self.S.read_json(self.I.INV_QUEUE, None)], ["Café"])

    def test_an_answer_in_parts(self):
        self.answers({"itens": [1, 2], "total": 3}, {"itens": [3], "total": 3})
        self.assertEqual(self.I.ask_module("inventario", "itens", read=self.I.read_parts).data["itens"], [1, 2, 3])
        self.assertEqual(self.asked, ["itens", "itens?de=2"])
        self.answers({"itens": [1, 2], "total": 3}, {"itens": [], "total": 3})
        self.assertEqual(self.I.ask_module("inventario", "itens", read=self.I.read_parts).data["itens"], [1, 2], "uma parte vazia acaba a leitura")

    def test_how_long_it_lasts(self):
        self.answers({"consumiveis": [{"nome": n, "duracao_dias": d} for n, d in (("a", 1), ("b", 3650), ("c", 3651), ("d", 0), ("e", True), ("f", None))]})
        self.assertEqual([c.get("dias") for c in self.I._consumables_from_there()["itens"]], [1, 3650, None, None, None, None])
        for said, kept in (("2026-07-20", "2026-07-20"), ("torta", ""), (5, "")):
            self.answers({"ok": True, "dura_ate": said})
            self.assertEqual(self.I._inventaria_pede("comprado", {"nome": "a", "em": TODAY})["dura_ate"], kept)
        self.assertEqual(self.I._inv_note_down({"nome": "Novo", "em": TODAY}, "2026-07-20"), ("", "2026-07-20"))

    def test_the_notice_of_the_page(self):
        for given, got in (({"em": TODAY, "k": "abc12345"}, (TODAY, "abc12345")), ({}, ("", "")), ({"em": "torta", "k": "A"}, ("", "")), ({"k": 5}, ("", ""))):
            self.assertEqual(self.I._page_notice(given), got)

    def test_the_photo(self):
        """Guardada um dia inteiro; sem a chave do InventarIA, ninguém pergunta nada."""
        photo, file = b"\xff\xd8" + b"x" * 8, os.path.join(self.I.RESTOCK_PHOTOS, "c1.jpg")
        self.swap(self.I, "RESTOCK_PHOTO_MAX", 10)
        self.answers(photo, b"\xff\xd8" + b"y" * 9)
        self.assertEqual(self.I.foto_inventaria("c1"), photo, "do tamanho máximo ainda serve")
        for hours, times in ((23, 1), (25, 2)):
            os.utime(file, (time.time() - hours * 3600,) * 2)
            self.assertEqual(self.I.foto_inventaria("c1"), photo, "a grande demais não troca a de antes")
            self.assertEqual(len(self.asked), times)
        self.way = {"url": "http://inventaria.example"}
        self.assertEqual(self.I.foto_inventaria("c1"), photo)
        self.assertIsNone(self.I.foto_inventaria("c2"))
        self.assertEqual(len(self.asked), 2)


if __name__ == "__main__":
    unittest.main()
