"""A lista única dos domínios que recebem uma chave (shared/keys/key-domains.json), lida pelo Python e pelo Node do mesmo jeito."""
import http.server
import json
import os
import re
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from shared import key_domains as K

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GOOD = ["https://www.googleapis.com/calendar/v3", "https://accounts.google.com/o/oauth2", "https://notebook.googleapis.com/v1?key=x"]
BAD = ["http://www.googleapis.com/", "https://googleapis.com.exemplo.com/", "https://xgoogleapis.com/", "https://www.googleapis.com@exemplo.com/", "https://ana:1@www.googleapis.com/", "https://www.googleapis.com:8443/",
       "https://exemplo.com\\.googleapis.com/", "https://photos.google.com/", "ftp://www.googleapis.com/", "", "https://", "https://192.168.0.10/", "https://exemplo.com/?a=.googleapis.com"]


class TheList(unittest.TestCase):
    def test_every_domain_is_a_name_and_nobody_is_there_twice(self):
        for service, row in K.LIST["keys"].items():
            self.assertRegex(service, r"^[a-z0-9_]+$")
            self.assertTrue(row["name"] and row["domains"], service)
            self.assertTrue(all(K.HOST.fullmatch(d) for d in row["domains"]), service)
        owners = [d for row in K.LIST["keys"].values() for d in row["domains"]]
        self.assertEqual(len(owners), len(set(owners)))
        self.assertTrue(all(K.HOST.fullmatch(d) for d in K.LIST["addresses"].values()))

    def test_every_address_of_the_table_is_inside_its_domain(self):
        with open(os.path.join(ROOT, "shared", "tables", "service-addresses.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        for name, domain in K.LIST["addresses"].items():
            self.assertRegex(data[name], rf"^https://(?:[a-z0-9-]+\.)*{re.escape(domain)}(?:/|$)", name)
        self.assertEqual(K.addresses("viacep", "ibge"), {"viacep": "viacep.com.br", "ibge": "ibge.gov.br"})
        for service in set(K.LIST["keys"]) & set(data):  # o endereço que leva uma chave: se a tabela muda para outro lugar, a lista muda junto
            self.assertTrue(K.is_allowed(service, data[service]), service)

    def test_every_site_of_amazon_is_there(self):
        with open(os.path.join(ROOT, "shared", "tables", "amazon-app.json"), encoding="utf-8") as f:
            countries = json.load(f)["data"]["paises"]
        ends = {d.rsplit(".", 1)[-1] for d in K.LIST["keys"]["amazon"]["domains"]}
        self.assertLessEqual(set(countries) - {"us"}, ends)


class Python(unittest.TestCase):
    def test_where_the_key_may_go(self):
        for url in GOOD:
            self.assertEqual(K.to("google", url), url)
        for url in BAD:
            with self.assertRaises(K.Refused, msg=url):
                K.to("google", url)
        with self.assertRaisesRegex(K.Refused, r"exemplo\.com não é de Google"):
            K.to("google", "https://exemplo.com/v1")

    def test_a_refusal_is_a_network_failure_and_does_not_say_the_key(self):
        with self.assertRaises(urllib.error.URLError) as e:
            K.open_with_key("google", "https://exemplo.com/v1?key=segredo", 5)
        self.assertEqual(str(e.exception), "A chave não saiu: exemplo.com não é de Google.")
        self.assertIsInstance(e.exception, ValueError)

    def test_a_redirect_never_takes_the_key_away(self):
        asked = []

        class Service(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(self.path)
                goes = {"/perto": "/chegou", "/fora": "https://exemplo.com/pega"}.get(self.path)
                self.send_response(302 if goes else 200)
                if goes:
                    self.send_header("Location", goes)
                self.end_headers()
                if not goes:
                    self.wfile.write(self.headers["Authorization"].encode())

            def log_message(self, *a):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        ask = lambda path: K.open_with_key("google", urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}{path}", headers={"Authorization": "chave"}), 5)
        with ask("/perto") as r:
            self.assertEqual(r.read(), b"chave")
        with self.assertRaises(K.Refused):
            ask("/fora")
        self.assertEqual(asked, ["/perto", "/chegou", "/fora"])
        inside = urllib.request.Request("https://www.googleapis.com/v1")
        with self.assertRaisesRegex(K.Refused, "dentro da casa"):
            K.SameOwner("google").redirect_request(inside, None, 302, "", {}, "http://127.0.0.1:8123/api")
        with mock.patch.object(K, "_opener") as opener, self.assertRaises(K.Refused):
            K.open_with_key("google", "https://exemplo.com/", 5)
        opener.assert_not_called()


class Node(unittest.TestCase):
    def test_the_same_answers(self):
        code = """
import * as K from "./shared/node/key-domains.js";
import http from "node:http";
const [good, bad] = JSON.parse(process.argv[1]);
const says = (url) => { try { return K.to("google", url) === url; } catch (e) { return e.code; } };
const server = http.createServer((req, res) => {
  const goes = { "/perto": "/chegou", "/fora": "https://exemplo.com/pega" }[req.url];
  res.writeHead(goes ? 302 : 200, goes ? { location: goes } : {}).end(goes ? "" : req.headers.authorization);
}).listen(0, "127.0.0.1", async () => {
  const at = `http://127.0.0.1:${server.address().port}`, headers = { Authorization: "chave" };
  const near = await (await K.fetchWithKey("google", `${at}/perto`, { headers })).text();
  const far = await K.fetchWithKey("google", `${at}/fora`, { headers }).catch((e) => e.code);
  let none; try { K.addresses("nenhum"); } catch (e) { none = e.message; }
  console.log(JSON.stringify([good.map(says), bad.map(says), near, far, K.addresses("viacep"), none]));
  server.close();
});
"""
        out = subprocess.run(["node", "--input-type=module", "-e", code, json.dumps([GOOD, BAD])], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
        self.assertEqual(out.returncode, 0, out.stderr[-600:])
        self.assertEqual(json.loads(out.stdout), [[True] * len(GOOD), ["key_refused"] * len(BAD), "chave", "key_refused", {"viacep": "viacep.com.br"}, "key-domains.json: falta nenhum"])


if __name__ == "__main__":
    unittest.main()
