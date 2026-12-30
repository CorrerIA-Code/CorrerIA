"""A versão da API de cada serviço de fora (api_versions.py e a tabela api-versions.json): o que a tabela pode dizer, o endereço montado e nenhum número de versão no código."""
import copy
import json
import os
import re
import unittest

from shared import api_versions as V

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(os.path.join(ROOT, "shared", "tables", f"{V.TABLE}.json"), encoding="utf-8") as _file:
    DATA = json.load(_file)["data"]


class ApiVersionsTest(unittest.TestCase):
    def setUp(self):
        V.use_table(DATA)
        self.addCleanup(V.use_table, DATA)

    def test_the_bundled_one(self):
        V.check_table(DATA)
        self.assertEqual(set(DATA), set(V.SERVICES), "nem a mais nem a menos")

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
        V.check_table({**DATA, "servico_novo": "qualquer coisa", "gmail": "v2", "microsoft_graph": "v2.0"})

    def test_the_address(self):
        url = "https://gmail.googleapis.com/gmail/{v}/users/me/messages"
        self.assertEqual(V.address("gmail", url), "https://gmail.googleapis.com/gmail/v1/users/me/messages")
        V.use_table({**DATA, "gmail": "v2", "outro": "v9"})
        self.assertEqual(V.address("gmail", url), "https://gmail.googleapis.com/gmail/v2/users/me/messages", "sem reiniciar")
        self.assertEqual(V.address("gmail", "http://127.0.0.1:9/gmail"), "http://127.0.0.1:9/gmail", "o endereço sem {v} fica como está")
        with self.assertRaises(KeyError):
            V.address("outro", url)

    def test_no_version_left_in_the_code(self):
        """Um endereço destes serviços com o número escrito no código deixaria de seguir a tabela."""
        fixed = re.compile(r"""["'`]https://(?:gmail|sheets|tasks|notebook|safebrowsing|generativelanguage|places|routes|vision)\.googleapis\.com/[^"'`\s]*?\bv\d|https://www\.googleapis\.com/(?:upload/)?(?:calendar|drive|youtube|books)/v\d"""
                           r"""|https://(?:graph\.microsoft|graph\.facebook|api\.spotify)\.com/v\d""")
        found = []
        for folder in ("apps/correria/app", "apps/economia/app", "apps/inventaria/app", "apps/odisseia/app", "site/app"):
            for base, _, files in os.walk(os.path.join(ROOT, folder)):
                for file in files:
                    if file.endswith((".py", ".js")) and "www" not in base.split(os.sep):
                        with open(os.path.join(base, file), encoding="utf-8") as f:
                            found += [f"{file}: {m[0]}" for m in fixed.finditer(f.read())]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
