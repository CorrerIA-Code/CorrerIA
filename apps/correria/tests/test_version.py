"""A versão fica num lugar só, o config.yaml: o servidor lê de lá (no contêiner, o Dockerfile copia o arquivo
para /app) e a tela recebe pelo /api/estado. O CHANGELOG tem a seção dela."""
import os
import re
import unittest

from tests.base import import_server
S = import_server()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class Version(unittest.TestCase):
    def test_um_lugar_so(self):
        v = re.search(r'^version:\s*"?([\d.]+)', read("config.yaml"), re.M).group(1)
        self.assertEqual(S.VERSION, v)
        self.assertIn(f"## {v}\n", read("CHANGELOG.md"))
        self.assertIsNone(re.search(r"VERSION = ['\"]\d", read("app", "www", "app.js")), "a tela não tem a versão escrita")
        self.assertIn("COPY config.yaml /app/config.yaml", read("Dockerfile"))


class GitHubPage(unittest.TestCase):
    def test_o_link_do_app(self):
        self.assertIn('\nurl: "https://github.com/CorrerIA-Code/CorrerIA/tree/main/apps/correria"\n', read("config.yaml"))
        self.assertIn("[LICENSE]", read("..", "..", "README.md"))


if __name__ == "__main__":
    unittest.main()
