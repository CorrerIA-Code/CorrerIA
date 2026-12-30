"""As fontes que um módulo lê direto (tools/tables/robot/open_sources.py): o que conta como mudança, o que é só o site fora do ar, e os nomes do Home Assistant."""
import json
import os
import re
import sys
import unittest
from pathlib import Path
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import open_sources as O  # noqa: E402

FIPE = ("Tabela FIPE", "o InventarIA", "fipe", "/001004-9", O.fields("0.valor", "0.anoModelo"))
KEY = ("Loja", "o OdisseIA", "https://loja.exemplo.com", "/perfil", None)


def answering(what):
    def get(_url, _limit, _start):
        if isinstance(what, Exception):
            raise what
        return what
    return get


class OpenSources(unittest.TestCase):
    def ask(self, what, source=FIPE):
        return O.review({"fipe": "https://fipe.exemplo.com"}, {"livros": "v2"}, answering(what), (source,))

    def test_the_answer_the_module_knows(self):
        self.assertEqual(self.ask(b'[{"valor": "R$ 1", "anoModelo": 2020}]'), ({}, {}, 1))

    def test_another_shape_opens_an_issue(self):
        for body in (b'[{"preco": 1}]', b"[]", b"<html>", b'{"erro": "x"}'):
            changed, unread, right = self.ask(body)
            self.assertEqual((list(changed), unread, right), (["Tabela FIPE"], {}, 0), body)
            self.assertEqual(changed["Tabela FIPE"][1], "https://fipe.exemplo.com/001004-9")

    def test_a_site_out_of_the_air_is_not_a_change(self):
        self.assertEqual(self.ask(fetch.FetchError("o site respondeu 500")), ({}, {"Tabela FIPE": "o site respondeu 500"}, 0))
        self.assertEqual(list(self.ask(fetch.FetchError("o site respondeu 404"))[0]), ["Tabela FIPE"])

    def test_the_one_that_asks_for_a_key(self):
        self.assertEqual(self.ask(fetch.FetchError("o site respondeu 403"), KEY), ({}, {}, 1))
        self.assertEqual(list(self.ask(fetch.FetchError("o site respondeu 404"), KEY)[0]), ["Loja"])

    def test_the_documentation_still_has_the_fields(self):
        """A API que não aceita robô é conferida pela documentação dela."""
        def page(*names):
            answer = {"get": {"responses": {"200": {"content": {"application/json": {"schema": {"type": "array", "items": {"$ref": "#/components/schemas/Bank"}}}}}}}}
            spec = {"paths": {"/banks/v1": answer, "/banks/v2": {}}, "components": {"schemas": {"Bank": {"properties": {n: {} for n in names}}}}}
            return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps({"props": {"pageProps": {"spec": spec}}})}</script>'.encode()
        source = ("Bancos", "o GerencIA", "https://exemplo.com/docs", "", O.documented({"/banks/": ("name", "code")}))
        self.assertEqual(self.ask(page("name", "code", "ispb"), source), ({}, {}, 1))
        for gone, said in ((page("name"), "nenhuma resposta de /banks/"), (b"<html>", "TypeError")):
            self.assertIn(said, self.ask(gone, source)[0]["Bancos"][2])

    def test_the_version_comes_from_the_table(self):
        changed, _, _ = self.ask(b"{}", ("Livros", "o OdisseIA", "fipe", "/isbn/{livros}/978", O.fields("title")))
        self.assertEqual(changed["Livros"][1], "https://fipe.exemplo.com/isbn/v2/978")

    def test_the_addresses_are_allowed_and_exist(self):
        table, versions = (json.loads(Path(ROOT, "shared", "tables", f"{name}.json").read_text(encoding="utf-8"))["data"] for name in ("service-addresses", "api-versions"))
        for name, _, place, rest, _ in O.OPEN:
            address = O.full_address(place, rest, table, versions)
            self.assertTrue(fetch.allowed(address) and "{" not in address, name)

    def test_every_address_of_mcp_brasil_is_watched(self):
        with open(os.path.join(ROOT, "extras", "mcp-brasil", "outbound.py"), encoding="utf-8") as f:
            hosts = set(re.findall(r'"([a-z0-9.-]+\.[a-z]{2,})"', f.read().split("MAX_BYTES")[0]))
        with open(os.path.join(ROOT, "shared", "tables", "service-addresses.json"), encoding="utf-8") as f:
            table = json.load(f)["data"]
        watched = {urllib.parse.urlsplit(table.get(place, place)).hostname for _, _, place, _, _ in O.OPEN}
        self.assertEqual(hosts - watched, {"pesquisa.in.gov.br"})  # o Diário Oficial pede para provar que não é um robô

    def test_the_screen_of_home_assistant_comes_from_the_frontend(self):
        asked = []
        O.review_home_assistant(lambda url, *_: asked.append(url) or b"")
        self.assertTrue(all(url.startswith((O.CORE, O.FRONTEND)) for url in asked))
        self.assertTrue(any(url.startswith(O.FRONTEND) for url in asked))

    def test_the_names_of_home_assistant(self):
        files = (("ai_task/services.yaml", ("generate_data", "outra")), ("sumiu.py", ("x",)))

        def get(url, _limit, _start):
            if url.endswith("sumiu.py"):
                raise fetch.FetchError("o site respondeu 404")
            return b"generate_data:"
        gone, unread, there = O.review_home_assistant(get, files)
        self.assertEqual((len(gone), unread, there), (2, {}, 1))
        self.assertIn("outra", gone[0])
        self.assertIn("sumiu.py", gone[1])


if __name__ == "__main__":
    unittest.main()
