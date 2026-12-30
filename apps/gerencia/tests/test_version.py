"""A versão: igual no config.yaml, no settings.py, no constants.js e no topo do CHANGELOG.md; e o tools/bump_version.py, que grava
as três de uma vez."""
import os
import re
import shutil
import sys
import unittest

from tests.base import import_server, temp_folder

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import bump_version  # noqa: E402


class TestEquals(unittest.TestCase):
    def test_os_tres_lugares_e_o_changelog(self):
        vs = bump_version.read()
        self.assertEqual(len(set(vs.values())), 1, vs)
        v = vs[bump_version.ALL_PLACES[0][0]]
        self.assertRegex(v, bump_version.VERSION_RE)
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as f:
            top = f.read()
        self.assertTrue(top.startswith("# Mudanças\n"), "o CHANGELOG começa com # Mudanças, como nos outros apps")
        self.assertEqual(re.search(r"^## (\S+)", top, re.M).group(1), v, "a primeira seção do CHANGELOG é a da versão")

    def test_o_servidor_responde_com_ela(self):
        self.assertEqual(import_server().VERSION, bump_version.read()[bump_version.ALL_PLACES[1][0]])


class TestTool(unittest.TestCase):
    def backup(self):
        root = temp_folder()
        for rel, _ in bump_version.ALL_PLACES:
            os.makedirs(os.path.join(root, os.path.dirname(rel)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, rel), os.path.join(root, rel))
        return root

    def test_grava_nos_tres(self):
        root = self.backup()
        bump_version.write("9.8.7", root)
        self.assertEqual(set(bump_version.read(root).values()), {"9.8.7"})
        with open(os.path.join(root, "web", "core", "constants.js"), encoding="utf-8") as f:
            self.assertIn("const VERSION = '9.8.7';", f.read())

    def test_versao_invalida_nao_grava(self):
        root = self.backup()
        before = bump_version.read(root)
        for bad in ("1.2", "v1.2.3", "1.2.3-beta", ""):
            with self.subTest(ruim=bad):
                with self.assertRaises(ValueError):
                    bump_version.write(bad, root)
        self.assertEqual(bump_version.read(root), before)

    def test_patch_e_minor(self):
        self.assertEqual(bump_version.following("1.49.0", "patch"), "1.49.1")
        self.assertEqual(bump_version.following("1.49.3", "minor"), "1.50.0")
        self.assertEqual(bump_version.following("1.9.9", "minor"), "1.10.0")


if __name__ == "__main__":
    unittest.main()
