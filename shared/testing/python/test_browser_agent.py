"""Como os módulos se apresentam a um site (browser_agent.py): a versão do Chrome vem da tabela, e uma torta não entra."""
import re
import sys
import unittest
from pathlib import Path

APP = str(Path(__file__).resolve().parents[1] / "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import browser_agent as B  # noqa: E402


class BrowserAgent(unittest.TestCase):
    def test_the_table_decides_the_version(self):
        self.addCleanup(B.use_table, dict(B.bundled(B.TABLE)))
        B.use_table({"chrome": "171"})
        self.assertIn(" Chrome/171.0.0.0 Safari/", B.computer())
        self.assertIn(" Chrome/171.0.0.0 Mobile Safari/", B.phone())
        self.assertFalse(re.search(r"Home|Assistant|CorrerIA", B.phone()))

    def test_a_wrong_table_does_not_enter(self):
        B.check_table({"chrome": "159"})
        for wrong in (None, {}, {"chrome": 159}, {"chrome": "99"}, {"chrome": "1590"}, {"chrome": "159\r\nX: y"}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                B.check_table(wrong)


if __name__ == "__main__":
    unittest.main()
