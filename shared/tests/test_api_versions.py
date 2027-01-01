"""A versão da API de cada serviço de fora (api_versions.py e a tabela api-versions.json): o que a tabela pode dizer, o endereço montado e nenhum número de versão no código."""
import copy
import json
import os
import re
import tempfile
import unittest

from shared import api_versions as V, live_tables

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(os.path.join(ROOT, "shared", "tables", f"{V.TABLE}.json"), encoding="utf-8") as _file:
    DATA = json.load(_file)["data"]


class ApiVersionsTest(unittest.TestCase):
    def setUp(self):
        V.use_table(DATA)
        self.addCleanup(V.use_table, DATA)

    def test_the_bundled_one(self):
        V.check_table(DATA)
        self.assertEqual(set(DATA), set(V.SHAPES), "nem a mais nem a menos")

    def test_only_v_and_the_number(self):
        for bad in ("", "26.0", "V5", "v", "v5beta", "v1beta", "v5/", "v5/../v4", "v1.0.0", "v5?key=1", "v5\n", " v5", "v1234", "https://exemplo.org/v5", 5, None, ["v5"]):
            data = {**copy.deepcopy(DATA), "safe_browsing": bad}
            with self.subTest(bad), self.assertRaises(ValueError):
                V.check_table(data)
        for bad in (None, [], {}, {k: v for k, v in DATA.items() if k != "gmail"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                V.check_table(bad)
        for good in ("v1beta", "v2beta", "v1beta2", "v2"):  # só a do Gemini pode ser a de teste
            V.check_table({**DATA, "gemini": good})
        for bad in ("beta", "v1alpha", "v1beta/x", "v1beta?key=1", "v1betaa"):
            with self.subTest(bad), self.assertRaises(ValueError):
                V.check_table({**DATA, "gemini": bad})
        for good in ("2", "2.5", "10"):  # os que escrevem só o número
            V.check_table({**DATA, "openweather": good})
        for bad in ("v2.5", "2.5/x", "2.", "", "٢", 2, 2.5):
            with self.subTest(bad), self.assertRaises(ValueError):
                V.check_table({**DATA, "openweather": bad})
        V.check_table({**DATA, "servico_novo": "qualquer coisa", "gmail": "v2", "microsoft_graph": "v2.0"})

    def test_the_address(self):
        url = "https://gmail.googleapis.com/gmail/{v}/users/me/messages"
        self.assertEqual(V.address("gmail", url), "https://gmail.googleapis.com/gmail/v1/users/me/messages")
        V.use_table({**DATA, "gmail": "v2", "outro": "v9"})
        self.assertEqual(V.address("gmail", url), "https://gmail.googleapis.com/gmail/v2/users/me/messages", "sem reiniciar")
        self.assertEqual(V.address("gmail", "http://127.0.0.1:9/gmail"), "http://127.0.0.1:9/gmail", "o endereço sem {v} fica como está")
        with self.assertRaises(KeyError):
            V.address("outro", url)

    def test_a_strange_value_falls_back_to_the_bundled_one(self):
        """A tabela baixada é mais nova, mas uma versão dela não é uma versão: vale a que veio com o módulo, e quem usa não muda."""
        bundled = os.path.join(ROOT, "shared", "tables")
        with open(os.path.join(bundled, f"{V.TABLE}.json"), encoding="utf-8") as f:
            table = json.load(f)
        for value, now in (("v2", "v2"), ("v2@exemplo.org/v1", "v1"), ("../v2", "v1"), ("", "v1")):
            with self.subTest(value), tempfile.TemporaryDirectory() as saved:
                with open(os.path.join(saved, f"{V.TABLE}.json"), "w", encoding="utf-8") as f:
                    json.dump({**table, "updated": "2099-01-15", "data": {**DATA, "anthropic": value}}, f)
                tables = live_tables.LiveTables({V.TABLE: V.check_table}, bundled, saved, clock=lambda: 4_072_161_600)
                V.use_table(tables.data(V.TABLE))
                self.assertEqual(V.address("anthropic", "https://api.anthropic.com/{v}/messages"), f"https://api.anthropic.com/{now}/messages")

    def test_no_version_left_in_the_code(self):
        """Um endereço de fora com o número escrito no código deixaria de seguir a tabela. Vale para todos os módulos e para o site: quem chega aqui põe o serviço na api-versions."""
        fixed = re.compile(r"""/v\d{1,2}(?:\.\d{1,2})?(?:beta\d?)?(?=[/"'`?:])|/(?:api|data|search|routing)/\d{1,2}(?:\.\d)?(?=/)|https://[\w.-]+/\d{1,2}(?=[/"'`])""")
        text = re.compile(r'(?m)^ *"""(?s:.*?)"""|(?:^|(?<=\s))(?:#|//|\*|/\*).*')  # o que explica, e não chama nada
        found = []
        folders = [os.path.join("apps", app, *place) for app in os.listdir(os.path.join(ROOT, "apps")) for place in (("app",), ("rootfs", "app"))]
        for folder in (*folders, os.path.join("shared", "python"), os.path.join("shared", "node"), os.path.join("site", "app")):
            for base, _, files in os.walk(os.path.join(ROOT, folder)):
                if {"www", "tables"} & set(os.path.relpath(base, ROOT).split(os.sep)):
                    continue
                for file in (x for x in files if x.endswith((".py", ".js"))):
                    with open(os.path.join(base, file), encoding="utf-8") as f:
                        code = text.sub("", f.read())
                    found += [f"{file}: {code[max(0, m.start() - 60):m.end()]!r}" for m in fixed.finditer(code)]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
