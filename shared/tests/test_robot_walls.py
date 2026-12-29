"""Reconhecer uma página de verificação de robô, com os sinais da tabela que vai para os módulos."""
import json
import os
import time
import unittest

from shared import robot_walls as walls

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "robot-walls.json"), encoding="utf-8") as f:
    TABLE = json.load(f)["data"]
TEXT = "<p>" + "Notícia sobre sites. " * 60 + "</p>"


class RobotWallsTest(unittest.TestCase):
    def test_the_signs(self):
        for html, headers, short, wall in (
                ("<html>ok</html>", {"CF-Mitigated": "challenge"}, False, True), ("<html>ok</html>", {"cf-mitigated": "outra"}, False, False), ("<html>ok</html>", {"x-amzn-waf-action": "captcha"}, False, True),
                ("<html>ok</html>", {"x-amzn-waf-action": ""}, False, False), ("<title>\n Just a Moment...</title>" + TEXT, None, False, True), ("<title>Um momento&hellip;</title>", None, False, True),
                ("<title>A moment to remember</title>", None, False, False), ("<script>window._cf_chl_opt={}</script>" + TEXT, None, False, True), ("<p>Verifique se você é HUMANO</p>", None, False, True),
                (TEXT + "<p>Verify you are human</p>", None, False, False), ("<script src='/_Incapsula_Resource?x'></script>", None, False, True),
                ('<script src="/cdn-cgi/challenge-platform/h/b"></script>', None, False, False), ('<script src="/cdn-cgi/challenge-platform/h/b"></script>', None, True, True),
                ('<script src="/cdn-cgi/challenge-platform/h/b"></script>' + "<p>produto</p>" * 3000, None, True, False), (walls.ORDINARY, None, True, False)):
            with self.subTest(html[:60], headers=headers, short=short):
                self.assertIs(walls.is_wall(TABLE, html, headers, short), wall)

    def test_a_bad_table_does_not_enter(self):
        walls.check_table(TABLE)
        for bad in ({}, [], {**TABLE, "cabecalhos": {"server": "nginx"}}, {**TABLE, "cabecalhos": {"cf mitigated": ""}}, {**TABLE, "certeza": []}, {**TABLE, "certeza": ["<html"]},
                    {**TABLE, "certeza": ["</script>"]}, {**TABLE, "titulos": ["loja de exemplo"]}, {**TABLE, "pouco_texto": ["Verify You"]}, {**TABLE, "pagina_curta": ["ção de robô"]}, {**TABLE, "titulos": ["x" * 90]}):
            with self.assertRaises(ValueError):
                walls.check_table(bad)

    def test_a_word_is_never_a_pattern(self):
        table = {**TABLE, "certeza": ["(a+)+$(a+)+$"]}
        walls.check_table(table)
        start = time.monotonic()
        self.assertFalse(walls.is_wall(table, "a" * 1_000_000))
        self.assertLess(time.monotonic() - start, 2)


if __name__ == "__main__":
    unittest.main()
