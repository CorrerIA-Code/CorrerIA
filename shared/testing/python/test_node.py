"""Os testes dos arquivos comuns da tela que rodam no Node (os *.test.mjs desta pasta): a aba nova, o código das embalagens…"""
import glob
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipUnless(shutil.which("node"), "sem o Node")
class ViaNode(unittest.TestCase):
    def test_os_mjs_desta_pasta(self):
        files = sorted(glob.glob(os.path.join(HERE, "*.test.mjs")))
        self.assertTrue(files)
        r = subprocess.run(["node", "--test", *files], capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
