"""A versão do app: a do config.yaml ao lado do server.py (no contêiner) ou na pasta de cima (no computador)."""
import os
import shutil
import tempfile
import unittest

from shared import app_version


class TestVersion(unittest.TestCase):
    def test_ao_lado_na_pasta_de_cima_e_sem_o_arquivo(self):
        root = tempfile.mkdtemp(prefix="versao-teste-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        app = os.path.join(root, "app")
        os.mkdir(app)
        self.assertEqual(app_version.do_app(app), "0.0.0", "sem o arquivo, não quebra")
        for folder, text, leaves in ((root, 'name: App\n', "0.0.0"), (root, 'name: App\nversion: "9.8.7"\n', "9.8.7"), (app, "version: 1.2.3-beta1\n", "1.2.3-beta1")):
            with open(os.path.join(folder, "config.yaml"), "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(app_version.do_app(app), leaves)
