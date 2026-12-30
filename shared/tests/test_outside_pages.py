"""As páginas de fora que a tela só abre (outside_pages.py e a service-addresses.json) e a lista dos links das telas e do manual (tools/tables/collect_links.py)."""
import importlib.util
import json
import os
import sys
import unittest

from shared import outside_pages

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
_spec = importlib.util.spec_from_file_location("list_of_links", os.path.join(ROOT, "tools", "tables", "collect_links.py"))
listing = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(listing)
import page_links as robot  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", "service-addresses.json"), encoding="utf-8") as _file:
    ADDRESSES = json.load(_file)["data"]
PAGES = {"guide": "gov.br", "tool": "github.com"}


class CheckPagesTest(unittest.TestCase):
    def test_in_its_domain_or_empty(self):
        for data in ({"guide": "https://www.gov.br/esocial/pt-br", "tool": "https://github.com/ana/leitor"}, {"guide": "", "tool": ""}, {"guide": "https://www.gov.br/", "tool": "", "outra": 3}):
            outside_pages.check_pages(data, PAGES)
        for bad in ("http://www.gov.br/x", "https://www.gov.br.exemplo.org/x", "https://maugov.br/x", "https://ana@www.gov.br/x", "https://www.gov.br:8443/x", "javascript:alert(1)", " ", None, 3):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "guide"):
                outside_pages.check_pages({"guide": bad, "tool": ""}, PAGES)
        for bad in ({}, {"guide": ""}, None, []):
            with self.subTest(bad), self.assertRaises(ValueError):
                outside_pages.check_pages(bad, PAGES)


class ListTest(unittest.TestCase):
    def setUp(self):
        self.links = listing.collect()

    def test_the_screens_and_the_manual(self):
        self.assertIn("apps/correria/web/screens/settings-services.js", self.links["https://app.tavily.com/"])
        self.assertTrue(any(place.startswith("docs/topics/") for place in self.links["https://app.tavily.com/"]))
        self.assertGreater(len(self.links), 100)

    def test_only_a_whole_page_that_a_person_opens(self):
        for url in self.links:
            with self.subTest(url):
                self.assertRegex(url, r"^https://[a-z0-9.-]+(/[^\s${}<>…]*)?$")
                self.assertNotRegex(url, r"exemplo|example\.com|fonts\.|raw\.githubusercontent|#")
        screen = """
          // https://comentario.exemplo-nao.org/x
          const a = 'https://um.org/pagina', b = `https://dois.org/${id}`, c = 'https://tres.org/busca?q=' + nome;
          html`<a href="https://quatro.org/a?x=1&amp;y=2">x</a> Abra https://cinco.org/ajuda. /* https://seis.org */`"""
        self.assertEqual(list(listing._in_screen(screen)), ["https://um.org/pagina", "https://quatro.org/a?x=1&y=2", "https://cinco.org/ajuda"])

    def test_every_page_of_the_table_is_opened_too(self):
        self.assertLessEqual(set(robot.PAGES), set(ADDRESSES))


if __name__ == "__main__":
    unittest.main()
