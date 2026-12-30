"""A conferência semanal dos alertas da Defesa Civil: o tipo que a tabela não conhece e a lista que mudou de forma."""
import contextlib
import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import civil_defense as C  # noqa: E402
import fetch  # noqa: E402
import open_sources  # noqa: E402
import update  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", f"{C.TABLE}.json"), encoding="utf-8") as f:
    NAMES = json.load(f)["data"]


def feed(*alert_list):
    entry = ('<entry><alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><identifier>1</identifier><info><event>{}</event><severity>{}</severity><onset>a</onset><expires>b</expires>'
             "<senderName>c</senderName></info></alert></entry>")
    return f"<feed>{''.join(entry.format(*a) for a in alert_list)}</feed>".encode()


class CivilDefenseTest(unittest.TestCase):
    def run_it(self, answer):
        def get(_url):
            if isinstance(answer, Exception):
                raise answer
            return answer
        with contextlib.redirect_stdout(io.StringIO()):
            return update.WEEKLY[C.NAME]("", "2026-12-30", True, review=lambda _folder, _today: C.review("https://exemplo.mdr.gov.br/cap", NAMES, get))[:2]

    def test_the_names_of_today(self):
        real = ("CHUVAS INTENSAS", "TEMPESTADE LOCAL/CONVECTIVA - VENDAVAL", "ONDA DE CALOR", "TEMPESTADE LOCAL/CONVECTIVA - GRANIZO", "DESLIZAMENTOS", "BAIXA UMIDADE DO AR", "CORRIDAS DE MASSA - SOLO/LAMA", "INUNDAÇÕES")
        self.assertEqual(self.run_it(feed(*((name, "Severe") for name in real))), ([], []))
        self.assertEqual(self.run_it(b"<feed></feed>"), ([], []), "sem alerta nenhum")

    def test_a_new_kind_and_a_new_severity(self):
        (issue,), failed = self.run_it(feed(("QUEDA DE `METEORO`", "Severe"), ("VENDAVAL", "Terrible")))
        self.assertEqual(failed, [])
        self.assertIn("o desastre `QUEDA DE  METEORO `", issue["body"])
        self.assertIn("a gravidade `Terrible`", issue["body"])

    def test_what_is_not_the_list(self):
        self.assertIn("não é mais um feed", self.run_it(b"<html></html>")[0][0]["body"])
        self.assertEqual(self.run_it(fetch.FetchError("sem resposta")), ([], [f"{C.NAME}: sem resposta"]))

    def test_the_shape_is_in_the_open_sources(self):
        open_sources.civil_defense_feed(feed(("VENDAVAL", "Severe")))
        open_sources.civil_defense_feed(b"<feed></feed>")
        for wrong in (b"<rss></rss>", feed(("VENDAVAL", "Severe")).replace(b"severity", b"grau")):
            with self.assertRaises(LookupError):
                open_sources.civil_defense_feed(wrong)


if __name__ == "__main__":
    unittest.main()
