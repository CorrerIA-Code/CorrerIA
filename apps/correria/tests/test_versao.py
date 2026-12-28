"""A versão fica num lugar só, o config.yaml: o servidor lê de lá (no contêiner, o Dockerfile copia o arquivo
para /app) e a tela recebe pelo /api/estado. O CHANGELOG tem a seção dela."""
import os
import re
import tempfile
import unittest
from unittest import mock

from tests.base import importar_servidor
S = importar_servidor()

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(*p):
    with open(os.path.join(RAIZ, *p), encoding="utf-8") as f:
        return f.read()


class Versao(unittest.TestCase):
    def test_um_lugar_so(self):
        v = re.search(r'^version:\s*"?([\d.]+)', ler("config.yaml"), re.M).group(1)
        self.assertEqual(S.VERSAO, v)
        self.assertIn(f"## {v}\n", ler("CHANGELOG.md"))
        self.assertIsNone(re.search(r"VERSAO = ['\"]\d", ler("app", "www", "app.js")), "a tela não tem a versão escrita")
        self.assertIn("COPY config.yaml /app/config.yaml", ler("Dockerfile"))


class PaginaDoGitHub(unittest.TestCase):
    def test_o_link_do_app(self):
        self.assertIn('\nurl: "https://github.com/CorrerIA-Code/CorrerIA/tree/main/apps/correria"\n', ler("config.yaml"))
        self.assertIn("[LICENSE]", ler("..", "..", "README.md"))


if __name__ == "__main__":
    unittest.main()
