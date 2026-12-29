"""A logo da abertura de cada módulo (shared/opening, o opening.html de cada um e o {{opening}} da página), sem navegador. O que se vê na tela está no
shared/testing/python/opening.py, que cada app roda."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import join_web  # noqa: E402
import sync_shared  # noqa: E402

APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventario", "economia", "odisseia")


def setUpModule():
    sync_shared.sync()


class Opening(unittest.TestCase):
    def each(self):
        for app in APPS:
            with self.subTest(app=app):
                yield app, join_web.opening(app)

    def test_only_svg_and_css(self):
        for _, t in self.each():
            self.assertRegex(t, r'(?s)^<style data-opening>\n.*</style>\n<div id="opening" role="status"><svg .*</svg><span>Abrindo…</span></div>\n$')
            for forbidden in ("<script", "<image", "<!--", "{{", "font-family", "<text", "http:", "https:"):
                self.assertNotIn(forbidden, t.lower(), "nada a baixar, nem letra que ainda não chegou")
            self.assertIsNone(re.search(r"\bon\w+=|url\((?!#)", t))
            self.assertLess(len(t.encode()), 11000)

    def test_same_rhythm_and_still_with_reduced_motion(self):
        for _, t in self.each():
            css = t[:t.index("</style>")]
            moves = re.findall(r"animation: (op-[\w-]+) ([^;]+);", css)
            self.assertEqual({r for n, r in moves if n != "op-in"}, {"var(--op)"})
            self.assertLessEqual({n for n, _ in moves}, set(re.findall(r"@keyframes ([\w-]+)", css)))
            self.assertTrue(css.rstrip().endswith("#opening svg * { animation: none !important; }\n}"), "o reduced-motion por último")
            used = set(re.findall(r'class="([^"]+)"', t))
            self.assertLessEqual({c for x in used for c in x.split()}, set(re.findall(r"\.(op-[\w-]+)", css)))

    def test_it_comes_before_everything_the_page_downloads(self):
        for app in APPS:
            with self.subTest(app=app):
                parts = next(v for v in join_web.order(app).values() if isinstance(v, dict))
                page = join_web.read(app, parts["template"])
                self.assertEqual(page.count("\n{{opening}}\n"), 1)
                first = re.search(r'<link rel="stylesheet"|<script [^>]*src=|\{\{(?!opening)', page).start()
                self.assertLess(page.index("{{opening}}"), first)


if __name__ == "__main__":
    unittest.main()
