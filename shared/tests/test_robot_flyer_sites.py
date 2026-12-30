"""A conferência semanal dos sites de folhetos, com sites de mentira."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import flyer_sites  # noqa: E402
import links  # noqa: E402
import update  # noqa: E402

SITE = "https://www.folhetos.exemplo"
ROW = {"id": "exemplo", "nome": "Folhetos Exemplo", "site": SITE, "loja": "/{}/", "leitor": "kimbino", "imagens": ["imagens.exemplo"], "pasta": "/data/", "exemplo": "solaris"}
LONG = "x" * 3000


class FlyerSitesTest(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(ROW)]
        self.pages = {f"{SITE}/robots.txt": "User-agent: *\nDisallow: /admin/\n", f"{SITE}/solaris/": f'<a href="/solaris/ofertas-1234567/">{LONG}</a>',
                      f"{SITE}/solaris/ofertas-1234567/": f'<img src="https://br.imagens.exemplo/0x0/data/12/34/1.jpg">{LONG}'}
        self.asked = []

    def get(self, url, limit=0, cookies=None):
        self.asked.append(url)
        page = self.pages.get(url, 404)
        if isinstance(page, Exception):
            raise page
        if isinstance(page, int):
            return page, "", b""
        return (302, page[1], b"") if isinstance(page, tuple) else (200, "", page.encode())

    def run_it(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "flyer-sites.json"), json.dumps({"source": "https://exemplo.org", "data": {"sites": self.rows}}))
            visitor = links.Visitor(self.get, lambda seconds: None, lambda: 0)
            return update.WEEKLY[update.FLYERS](folder, "2026-12-30", True, review=lambda f, day: flyer_sites.review(update.load(f, "flyer-sites"), day, visitor))

    def test_everything_in_place(self):
        self.assertEqual(self.run_it(), ([], [], ""))
        self.assertEqual([u for u in self.asked if "robots" not in u], [f"{SITE}/solaris/", f"{SITE}/solaris/ofertas-1234567/"], "duas páginas por site")

    def test_a_site_that_only_refuses_this_computer_is_not_a_change(self):
        for page in (f"{SITE}/robots.txt", f"{SITE}/solaris/"):
            for code in (202, 429, 503):
                self.setUp()
                self.pages[page] = code
                with self.subTest(page, code=code):
                    issues, failed, _ = self.run_it()
                    self.assertEqual((issues, len(failed)), ([], 1))

    def test_what_changed_becomes_one_issue(self):
        flyer = f"{SITE}/solaris/ofertas-1234567/"
        for page, text, said in ((f"{SITE}/robots.txt", "User-agent: *\nDisallow: /solaris/\n", "não deixa um programa abrir"), (f"{SITE}/robots.txt", "Content-Signal: search=yes, ai-input=no\n", "ai-input=no"),
                                 (f"{SITE}/solaris/", 404, "respondeu 404"), (f"{SITE}/solaris/", 403, "respondeu 403"), (f"{SITE}/solaris/", "pouco", "verificação de robô"), (f"{SITE}/solaris/", LONG, "não acha folheto"),
                                 (f"{SITE}/solaris/", ("vai", f"{SITE}/"), "manda para"), (flyer, LONG, "nenhuma imagem está em /data/"),
                                 (flyer, f'<img src="https://img.outro.exemplo/data/12/34/1.jpg">{LONG}', "agora vêm de img.outro.exemplo")):
            self.setUp()
            self.pages[f"{SITE}/"] = LONG
            self.pages[page] = text
            with self.subTest(said):
                issues, failed, _ = self.run_it()
                self.assertEqual(([x["title"] for x in issues], failed), (["Folhetos: o Folhetos Exemplo mudou"], []))
                self.assertIn(said, issues[0]["body"])

    def test_a_site_that_did_not_answer(self):
        self.pages[f"{SITE}/solaris/"] = 503
        self.assertEqual(self.run_it()[:2], ([], ["Sites de folhetos: nenhum respondeu: Folhetos Exemplo (respondeu 503)"]))
        self.pages[f"{SITE}/solaris/"] = OSError("sem rede")
        self.assertEqual(self.run_it()[0], [])

    def test_a_reader_from_the_future(self):
        self.rows[0]["leitor"] = "novo"
        self.assertEqual((self.run_it(), self.asked), (([], [], ""), []))


if __name__ == "__main__":
    unittest.main()
