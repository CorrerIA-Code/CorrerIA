"""O CHANGELOG do app começa pela versão que está rodando, e o Novidades o lê."""
import os
import sys
import unittest

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import release_notes  # noqa: E402


class TestVersion(unittest.TestCase):
    def test_o_deste_app_comeca_pela_versao_que_esta_rodando(self):
        with open(os.path.join(os.path.dirname(APP), "config.yaml"), encoding="utf-8") as f:
            version = next(x.split(":", 1)[1].strip().strip('"') for x in f if x.startswith("version:"))
        self.assertEqual(release_notes.read()[0]["versao"], version)


if __name__ == "__main__":
    unittest.main()
