"""A conferência semanal das regiões do INMET: a que a tabela não conhece, porque a casa dela deixou de receber o aviso."""
import contextlib
import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import update  # noqa: E402
import weather_regions as W  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", f"{W.TABLE}.json"), encoding="utf-8") as f:
    NAMES = json.load(f)["data"]


def feed(*area_list):
    row = "<item><description>&lt;table&gt;&lt;tr&gt;&lt;th align='left'&gt;Área&lt;/th&gt;&lt;td&gt;Aviso para as Áreas: {}&lt;/td&gt;&lt;/tr&gt;&lt;/table&gt;</description></item>"
    return f"<rss><channel>{''.join(row.format(a) for a in area_list)}</channel></rss>".encode()


class WeatherRegionsTest(unittest.TestCase):
    def run_it(self, answer):
        def get(_url):
            if isinstance(answer, Exception):
                raise answer
            return answer
        with contextlib.redirect_stdout(io.StringIO()):
            return update.WEEKLY[W.NAME]("", "2026-12-30", True, review=lambda _folder, _today: W.review("https://exemplo.inmet.gov.br/avisos/rss", NAMES, get))[:2]

    def test_the_names_of_today(self):
        self.assertEqual(self.run_it(feed("Sul Goiano, Leste Goiano", "Vale do Itajaí,Grande Florianópolis")), ([], []))
        self.assertEqual(self.run_it(feed()), ([], []), "um dia sem avisos")

    def test_a_new_region(self):
        (issue,), failed = self.run_it(feed("Sul Goiano, Região de `Goiânia`"))
        self.assertEqual(failed, [])
        self.assertIn("- `Região de  Goiânia `", issue["body"])
        self.assertNotIn("Sul Goiano", issue["body"])

    def test_what_is_not_the_list(self):
        self.assertIn("não é mais um RSS", self.run_it(b"<html></html>")[0][0]["body"])
        self.assertEqual(self.run_it(fetch.FetchError("sem resposta")), ([], [f"{W.NAME}: sem resposta"]))


if __name__ == "__main__":
    unittest.main()
