"""As categorias do Mercado Livre nos cantos: até quando vale o acesso, quanto esperar, o que se guarda e o produto que fica de fora. Nomes inventados."""
import importlib
import io
import json
import unittest
import urllib.error
from unittest import mock

from support import clean, server

MEAT, BURGER = {"domain_id": "MLB-BEEF", "category_id": "MLB3", "category_name": "Carnes"}, {"domain_id": "MLB-HAMBURGERS", "category_id": "MLB1", "category_name": "Hambúrgueres"}


class MercadoLivre(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.M = importlib.import_module("integrations.mercado_livre")

    def setUp(self):
        self.keys = {"ml": {"app_id": "1", "secret": "s", "refresh_token": "r", "access_token": "a", "expira": 2000}}
        self.swap(self.M.keys, "secret_keys", lambda: self.keys)
        self.swap(self.M.keys, "write_secrets", lambda sec: self.keys.update(sec))
        self.swap(self.M, "_ml", {"cache": {}, "mudou": False, "horas": [], "pausa": 0.0, "recusas": 0, "erro": None})
        self.swap(self.M.time, "time", lambda: 1000.0)
        self.asked = []
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def shop(self, rule):
        """O previsor de mentira: o que `rule` diz para cada nome."""
        def asks(path, data=None, token=None):
            self.asked.append(path)
            return rule(self.M.urllib.parse.parse_qs(path.split("?", 1)[1])["q"][0].lower())
        self.swap(self.M, "ml_request", asks)

    def test_how_long_to_wait(self):
        for seconds, said in ((30, "1 minuto"), (600, "10 minutos"), (3540, "59 minutos"), (3600, "1 hora"), (5460, "2 horas"), (21600, "6 horas")):
            self.assertEqual(self.M._wait_text(seconds), said)

    def test_until_when_the_access_is_good(self):
        """Cinco minutos antes de vencer já se pede outro; sem o prazo na resposta, três horas."""
        for said, until in ((21600, 1000 + 21300), (None, 1000 + 10500), (60, 1000 + 300)):
            self.M.ml_store_token({"access_token": "novo", **({"expires_in": said} if said else {})}, "1")
            self.assertEqual((self.keys["ml"]["expira"], self.keys["ml"]["refresh_token"]), (until, "r"))

    def test_without_a_key_nobody_asks(self):
        self.shop(lambda q: self.fail("não era para perguntar"))
        for missing in ("secret", "app_id", "refresh_token"):
            self.keys = {"ml": {"app_id": "1", "secret": "s", "refresh_token": "r"}}
            del self.keys["ml"][missing]
            self.assertIsNone(self.M.ml_token())
            self.assertEqual(self.M.check_ml("Carne moída", ["Patinho"]), [None])
            self.assertFalse(self.M.testar_ml()["ok"])
        self.assertEqual(self.M.testar_ml()["msg"], "Falta autorizar: toque em Autorizar no Mercado Livre e cole aqui o endereço que abrir.")
        self.keys = {"ml": {"app_id": "1"}}
        self.assertEqual(self.M.testar_ml()["msg"], "Falta o App ID ou a chave secreta.")

    def test_why_it_refused(self):
        for body, tail in (({"error": "x", "error_description": "App desligado"}, "erro 400: App desligado"), ({"error": "x", "message": "Fora"}, "erro 400: Fora"), ({"error": "x"}, "erro 400: x")):
            refusal = urllib.error.HTTPError("https://ml.example", 400, "x", {}, io.BytesIO(json.dumps(body).encode()))
            with mock.patch.object(self.M.key_domains, "open_with_key", mock.Mock(side_effect=refusal)), self.assertRaises(self.S.SearchError):
                self.M.ml_request("/x")
            self.assertIn(tail, self.log[-1])

    def test_what_was_already_asked(self):
        """O que se aprendeu fica guardado, e só se grava quando mudou."""
        self.swap(self.M, "_ml_lock", self.M.threading.Lock())
        self.S.write_json(self.M.ML_CATEGORIES, {"cafe": {"p": [{"d": "D", "c": "C"}], "em": "2099-01-01T00:00:00+00:00"}})
        self.M._ml["cache"] = None
        self.shop(lambda q: [5, {"category_name": "Sem id"}, {"category_id": "MLB9"}])
        self.assertEqual(self.M.ml_predict("Café"), [{"d": "D", "c": "C"}])
        self.assertEqual(self.asked, [])
        written = []
        with mock.patch.object(self.M.data_files, "write_json", lambda file, d: written.append(sorted(d))):
            self.M.write_ml()
            self.assertEqual(written, [])
            self.assertEqual(self.M.ml_predict("Chá"), [{"d": "", "c": "MLB9", "n": ""}])
            self.M.write_ml()
            self.M.write_ml()
        self.assertEqual(written, [["cafe", "cha"]])

    def test_another_category_is_out(self):
        """Sai o que é de outra categoria, menos o produto já reconhecido pelo código de barras."""
        self.shop(lambda q: [BURGER] if "hamb" in q else [MEAT] if "carne" in q or "patinho" in q else [])
        self.swap(self.M.barcodes, "matched", lambda: {"carne moida": {"eans": ["789"]}})
        good, other, known = {"nome": "Patinho moído", "ean": "1"}, {"nome": "Hambúrguer", "ean": "2"}, {"nome": "Hamburger Sol", "ean": "789"}
        self.assertEqual(self.M.filter_ml("Carne moída", [good, other, known]), [good, known])
        self.assertIn("1 produto(s) de outra categoria fora de 'Carne moída' (Hambúrguer)", self.log[-1])
        self.log.clear()
        self.assertEqual(self.M.filter_ml("Carne moída", [good]), [good])
        self.assertEqual(self.log, [])
        self.assertEqual(self.M.check_ml("Vassoura", ["Patinho", "Carne"]), [None, None])
        self.assertIsNone(self.M._ml["erro"])
        self.assertEqual(self.M.check_ml("Carne moída", ["Patinho"]), [True])
        del self.keys["ml"]["secret"]
        self.assertEqual(self.M.check_ml("Carne moída", ["Patinho"]), [None], "sem a chave, nem o que ele já tinha dito")


if __name__ == "__main__":
    unittest.main()
