"""A conferência da ficha dos módulos (tools/check.py): o texto que o Home Assistant não consegue ler."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check  # noqa: E402


class StoreCards(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            card = Path(folder) / "apps" / "teste" / "config.yaml"
            card.parent.mkdir(parents=True)
            card.write_text(text, encoding="utf-8")
            with mock.patch.object(check, "ROOT", folder):
                return [x.split(os.sep)[-1] for x in check.store_cards()]

    def test_a_colon_needs_quotes(self):
        self.assertEqual(self.read("name: Teste\ndescription: A central: tudo junto\n"), ["config.yaml:2: ponha o texto entre aspas"])
        self.assertEqual(self.read('description: "A central: tudo junto"\nports:\n  8443/tcp: 8443 # a porta: a de fora\nwatchdog: "tcp://[HOST]:[PORT:8099]"\n'), [])

    def test_the_cards_of_today(self):
        self.assertEqual(check.store_cards(), [])
