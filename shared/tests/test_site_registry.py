"""Desde quando um site existe (python/site_registry.py): a lista dos registros da IANA, guardada e renovada, e o que cada registro diz. Os registros e os sites são de mentira."""
import http.server
import json
import os
import tempfile
import threading
import unittest
import unittest.mock

from shared import internet, site_registry

DAY = 86400


def created(day):
    return {"events": [{"eventAction": "last changed", "eventDate": "2026-01-01T00:00:00Z"}, {"eventAction": "registration", "eventDate": day}]}


class Fake:
    def __init__(self):
        self.answers, self.asked = {}, []
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                fake.asked.append((self.path, self.headers.get("User-Agent")))
                status, body, *headers = fake.answers.get(self.path, (404, ""))
                self.send_response(status)
                for name, value in (headers[0] if headers else {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write((body if isinstance(body, str) else json.dumps(body)).encode())
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class ListTest(unittest.TestCase):
    def test_the_list(self):
        good = {"services": [[["br"], ["https://rdap.registro.exemplo/"]], [["com", "NET"], ["http://velho.exemplo/", "https://rdap.outro.exemplo/v1/"]], [["io"], ["http://sem-https.exemplo/"]], ["torto"], None, [["a b"], ["https://x.exemplo"]],
                             [["zip"], ["https://ana:1@x.exemplo", "https://x.exemplo?a=1", 5]]]}
        self.assertEqual(site_registry.read_list(good), {"br": "https://rdap.registro.exemplo", "com": "https://rdap.outro.exemplo/v1", "net": "https://rdap.outro.exemplo/v1"})
        for wrong in (None, [], {}, {"services": "x"}, {"services": good["services"][:1]}):
            with self.subTest(wrong), self.assertRaises(ValueError):
                site_registry.read_list(wrong)


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        self.addCleanup(self.fake.close)
        local = unittest.mock.patch.object(internet, "LOCAL_TEST_NETWORK", True)
        local.start()
        self.addCleanup(local.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.saved, self.now = os.path.join(folder.name, "rdap_servers.json"), 1000 * DAY
        self.fake.answers["/dns.json"] = (200, {"services": [[["br"], [self.fake.url + "/br/"]], [["com", "shop"], [self.fake.url + "/outro"]]]})
        self.registry = self.new()

    def new(self):
        return site_registry.Registry(self.saved, lambda: self.fake.url + "/dns.json", "CorrerIA", 3600)

    def created(self, site):
        return self.registry.created(site, lambda: self.now)

    def lists(self):
        return sum(path == "/dns.json" for path, _ in self.fake.asked)

    def test_what_each_registry_says(self):
        self.fake.answers.update({"/br/domain/novinho.com.br": (200, created("2026-12-17T10:00:00Z")), "/outro/domain/exemplo.shop": (200, created("1995-08-14T04:00:00Z")), "/br/domain/semdata.com.br": (200, {}),
                                  "/br/domain/lista.com.br": (200, [1]), "/br/domain/torto.com.br": (200, created("ontem")), "/br/domain/nulo.com.br": (200, {"events": [None, 3]}), "/br/domain/ruim.com.br": (400, "")})
        self.assertEqual([self.created(s) for s in ("novinho.com.br", "exemplo.shop", "semdata.com.br", "lista.com.br", "torto.com.br", "nulo.com.br", "ruim.com.br", "naoexiste.com.br")],
                         ["2026-12-17", "1995-08-14", "", "", "", "", "", None])
        asked = len(self.fake.asked)
        self.assertEqual([self.created(s) for s in ("exemplo.io", "lixo/../x.com", "", "semponto")], [""] * 4, "sem registro, não dá para saber: nunca «site novo»")
        self.assertEqual((len(self.fake.asked), self.lists(), {agent for _, agent in self.fake.asked}), (asked, 1, {"CorrerIA"}))

    def test_the_one_that_does_not_answer(self):
        self.fake.answers.update({"/br/domain/a.com.br": (500, ""), "/br/domain/c.com.br": (200, "não é json"), "/br/domain/b.com.br": (429, "", {"Retry-After": "60"}), "/outro/domain/x.com": (200, created("2001-02-03"))})
        for site in ("a.com.br", "c.com.br", "b.com.br"):
            with self.subTest(site), self.assertRaises(site_registry.Silent):
                self.created(site)
        asked = len(self.fake.asked)
        with self.assertRaisesRegex(site_registry.Silent, "pausa"):
            self.created("e.com.br")
        self.assertEqual((len(self.fake.asked), self.created("x.com")), (asked, "2001-02-03"), "só o registro que recusou espera")
        self.now += 3601
        self.assertIsNone(self.created("e.com.br"))

    def test_the_list_is_kept_and_renewed(self):
        self.created("a.com.br")
        self.registry = self.new()
        self.created("b.com.br")
        self.assertEqual(self.lists(), 1, "a guardada vale depois de reiniciar")
        self.now += 31 * DAY
        self.fake.answers["/dns.json"] = (200, "<html>")
        self.created("c.com.br")
        self.created("d.com.br")
        self.assertEqual(self.lists(), 2, "não veio outra: continua a de antes, e só tenta de novo daqui a uma hora")
        self.now += 3601
        self.fake.answers["/dns.json"] = (200, {"services": [[["br", "com"], [self.fake.url + "/novo"]]]})
        self.fake.answers["/novo/domain/d.com.br"] = (200, created("2020-01-02"))
        self.assertEqual((self.created("d.com.br"), self.lists()), ("2020-01-02", 3))

    def test_without_any_list(self):
        self.fake.answers["/dns.json"] = (503, "")
        with self.assertRaisesRegex(site_registry.Silent, "lista"):
            self.created("a.com.br")
        with open(self.saved, "w", encoding="utf-8") as f:
            f.write("estragado")
        with self.assertRaises(site_registry.Silent):
            self.new().created("a.com.br", lambda: self.now)

    def test_a_server_inside_the_house_is_not_asked(self):
        self.registry.servers, self.registry.read_at = {"br": "https://127.0.0.1"}, self.now
        with unittest.mock.patch.object(internet, "LOCAL_TEST_NETWORK", False), self.assertRaises(site_registry.Silent):
            self.created("a.com.br")


if __name__ == "__main__":
    unittest.main()
