"""Os códigos dos aplicativos das lojas de jogos vêm da tabela store-codes: a errada não entra, e a nova vai em cada pedido. Os códigos daqui são inventados."""
import base64
import copy
import importlib
import json
import unittest
import unittest.mock as mock
from urllib.parse import parse_qs, urlparse

importlib.import_module("tests.support")  # põe as pastas de teste no lugar
from data import tables
from integrations import game_stores as G, store_codes

ID = "11111111-2222-3333-4444-555555555555"
NEW = {"epic": {"cliente": "a" * 32, "segredo": "b" * 32}, "gog": {"cliente": "1234567890123", "segredo": "c" * 64}, "xbox": {"cliente": ID},
       "amazon": {"aparelho": "A1EXEMPLO1234", "versao": "2.0.0", "programa": "4.1.2.3", "sistema": "11.0.1.2", "chave": ID}, "ea": {"cliente": "NEW_SDK", "consulta": "NEW-CLIENT"}, "ubisoft": {"aplicativo": ID},
       "psn": {"acesso": base64.b64encode(f"{ID}:segredoinventado".encode()).decode(), "compras": "d" * 64}}


class TestStoreCodes(unittest.TestCase):
    def setUp(self):
        self.asked, self.answer = [], {}

        def ask(method, url, headers, body, wait):
            self.asked.append((url, headers, (body or b"").decode() if isinstance(body, (bytes, type(None))) else str(body)))
            return 200, json.dumps(self.answer).encode()
        for target, name, value in ((tables, "store", lambda name: NEW[name]), (G, "ASK_FOR", ask)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_tables(self):
        store_codes.check_table(NEW)
        store_codes.check_table(tables.TABLES.data(tables.STORES))
        for store, field, value in (("epic", "cliente", "A" * 32), ("gog", "segredo", "c" * 63), ("xbox", "cliente", ID + "&x=1"), ("amazon", "programa", "4.1\r\nX: 1"), ("amazon", "aparelho", None), ("ea", "cliente", "x y"),
                                    ("ubisoft", "aplicativo", ""), ("psn", "acesso", "e" * 44), ("psn", "acesso", "=" * 44), ("psn", "compras", 1)):
            wrong = copy.deepcopy(NEW)
            wrong[store][field] = value
            with self.subTest(store=store, field=field, value=value), self.assertRaises(ValueError):
                store_codes.check_table(wrong)
        for wrong in (None, [], {}, {**NEW, "gog": None}):
            with self.assertRaises(ValueError):
                store_codes.check_table(wrong)

    def test_the_page_to_enter(self):
        query = lambda url: {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}  # noqa: E731
        self.assertIn("a" * 32, query(G.epic_sign_in()[0])["redirectUrl"])
        self.assertEqual(query(G.gog_sign_in()[0])["client_id"], "1234567890123")
        self.assertEqual(query(G.xbox_sign_in()[0])["client_id"], ID)
        self.assertEqual(query(G.ea_sign_in()[0])["client_id"], "NEW_SDK")
        url, pending = G.amazon_enter()
        self.assertEqual(bytes.fromhex(query(url)["openid.oa2.client_id"].removeprefix("device:")).decode(), pending["serial"] + "#A1EXEMPLO1234")

    def last(self, call):
        with self.assertRaises(G.StoreError):  # a resposta de mentira é vazia: aqui interessa o que foi pedido
            call()
        return self.asked[-1]

    def test_what_goes_to_each_store(self):
        self.assertEqual(self.last(lambda: G.epic_token({}))[1]["Authorization"], "basic " + base64.b64encode(f"{'a' * 32}:{'b' * 32}".encode()).decode())
        url = self.last(lambda: G.gog_token({}))[0]
        self.assertTrue("client_id=1234567890123" in url and "client_secret=" + "c" * 64 in url)
        self.assertIn("client_id=" + ID, self.last(lambda: G.xbox_ms({}))[2])
        self.assertEqual(self.last(lambda: G._ea("x", "query"))[1]["x-client-id"], "NEW-CLIENT")
        self.assertEqual(self.last(lambda: G.ubisoft_connect({"email": "ana@exemplo.test", "senha": "inventada"}))[1]["Ubi-AppId"], ID)
        self.assertEqual(self.last(lambda: G.psn_token({}))[1]["Authorization"], "Basic " + NEW["psn"]["acesso"])
        self.assertIn("d" * 64, self.last(lambda: G._psn_bought("x"))[0])
        pending = {"serial": "S", "verificador": "v", "cid": "c"}
        self.assertIn('"os_version": "11.0.1.2"', self.last(lambda: G.amazon_connect({"codigo": "https://www.amazon.com/?openid.oa2.authorization_code=ABC", "_pendente": pending}))[2])
        self.answer = {"access_token": "x"}
        _, headers, body = self.last(lambda: G.amazon_sync({"renovar": "r", "serial": "S"}, {}))
        self.assertTrue(headers["User-Agent"].endswith("/4.1.2.3") and ID in body)
        self.assertIn('"app_version": "2.0.0"', self.asked[-2][2])

    def test_the_client_of_playstation(self):
        self.assertEqual(store_codes.psn_client(NEW["psn"]["acesso"]), ID)
        for wrong in ("não", base64.b64encode(b"\xff\xfe").decode(), base64.b64encode(b"sem dois pontos").decode()):
            self.assertEqual(store_codes.psn_client(wrong), "")
        with mock.patch.object(G, "REDIRECT", lambda url, *a: (self.asked.append(url), (302, "x"))[1]), self.assertRaises(G.StoreError):
            G._psn_code("n" * 64)
        self.assertIn("client_id=" + ID, self.asked[-1])


if __name__ == "__main__":
    unittest.main()
