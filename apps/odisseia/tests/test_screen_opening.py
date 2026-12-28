"""Na tela: a logo do OdisseIA, animada, até ele abrir (o roteiro é o tests/opening.py, igual nos 8 apps)."""
import os
import unittest

from tests.opening import check_opening

WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "www")


class OpeningScreen(unittest.TestCase):
    def test_logo_until_it_opens_and_back_on_retry(self):
        self.assertEqual(check_opening(WWW, error=".boot p", retry='.boot [data-a="abrir-de-novo"]'), [])


if __name__ == "__main__":
    unittest.main()
