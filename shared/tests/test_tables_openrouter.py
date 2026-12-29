"""Os limites grátis do OpenRouter no robô das tabelas (tools/tables/robot/openrouter_limits.py), com um trecho guardado da página, e a rodada dele."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import openrouter_limits as robot  # noqa: E402
import update  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", "openrouter-limits.json"), encoding="utf-8") as _f:
    TABLE = json.load(_f)
with open(os.path.join(HERE, "pages", "openrouter-limits.md"), encoding="utf-8") as _f:
    PAGE = _f.read()
MODELS = json.dumps({"data": [{"id": f"empresa/modelo-{i}"} for i in range(60)] + [{"id": "openrouter/free"}]})


def site(page=PAGE, models=MODELS):
    return {robot.PAGE: page, robot.MODELS: models}.__getitem__


class ReadTest(unittest.TestCase):
    def test_the_page_of_today(self):
        self.assertEqual(robot.read_page(PAGE), {"por_minuto": 20, "por_dia": 50, "por_dia_com_credito": 1000, "creditos": 10})
        self.assertEqual(robot.update(TABLE, "2027-01-06", site()), (None, [], True))

    def test_a_new_number(self):
        new, changed, _ = robot.update(TABLE, "2027-01-06", site(PAGE.replace("| 50 |", "| 40 |")))
        self.assertEqual((new["data"]["por_dia"], new["data"]["automatico"], new["updated"], changed), (40, "openrouter/free", "2027-01-06", ["por dia: 40"]))

    def test_the_page_that_is_not_understood(self):
        for old, new in (("Requests per minute", "RPM"), ("At least 10", "10 or more"), ("At least 10", "At least 25"), ("| 10 | 20 | 50 |", ""), ("Less than 10 | 20", "Less than 10 | 30"), ("| 50 |", "| fifty |"), ("| 50 |", "| 0 |"), ("| 1000 |", "| 900000 |")):
            text = PAGE.replace(old, new) if old in PAGE else PAGE.replace("| Less than 10 | 20 | 50 |\n", "")
            with self.subTest(old=old, new=new), self.assertRaises(fetch.WrongPage):
                robot.update(TABLE, "2027-01-06", site(text))
        for models in ("{}", "x", json.dumps({"data": [{"id": "openrouter/free"}]})):
            with self.assertRaises(fetch.WrongPage):
                robot.update(TABLE, "2027-01-06", site(models=models))


class RunTest(unittest.TestCase):
    def test_the_round(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "openrouter-limits.json"), json.dumps(TABLE))

            def run(result):
                def answer(*_):
                    if isinstance(result, Exception):
                        raise result
                    return result
                return update.run_openrouter(folder, "2027-01-06", True, answer)
            self.assertEqual(run((None, [], True)), ([], [], ""))
            self.assertEqual(run(fetch.FetchError("sem resposta")), ([], ["Limites do OpenRouter: sem resposta"], ""))
            self.assertIn("não entendi a página", run(fetch.WrongPage("não achei a tabela"))[0][0]["title"])
            self.assertEqual(run((None, [], False))[0][0]["title"], "O OpenRouter não tem mais o openrouter/free")
            self.assertEqual(run(({**TABLE, "updated": "2027-01-06"}, ["por dia: 40"], True))[2], "Limites do OpenRouter: por dia: 40")
            self.assertEqual(update.load(folder, "openrouter-limits")["updated"], "2027-01-06")


if __name__ == "__main__":
    unittest.main()
