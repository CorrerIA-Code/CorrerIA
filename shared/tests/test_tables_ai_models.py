"""O fim dos modelos de IA: o robô que lê as páginas de descontinuação (tools/tables/robot/ai_models.py, com trechos guardados delas), a rodada dele no update.py e a peça
que os módulos usam (python/model_lifecycle.py): o aviso, o substituto que serve e a troca sozinha."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

from shared import model_lifecycle as life

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import ai_models as robot  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

TODAY = "2026-12-29"
FILES = {robot.CLAUDE: "claude-deprecations.md", robot.GEMINI: "gemini-deprecations.md", robot.CHATGPT: "openai-deprecations.md"}


def table():
    with open(os.path.join(ROOT, "shared", "tables", "ai-models.json"), encoding="utf-8") as f:
        return json.load(f)


def page(company):
    with open(os.path.join(HERE, "pages", FILES[company]), encoding="utf-8") as f:
        return f.read()


class Site:
    """As três páginas e as duas de apoio do Google; pages[empresa] troca uma, e None é a que não abre."""

    def __init__(self, models="", changelog="", **pages):
        self.pages = {robot.PAGES[c]: pages.get(c, page(c)) for c in FILES} | dict(zip(robot.GEMINI_OTHERS, (models, changelog)))

    def __call__(self, url):
        if self.pages[url] is None:
            raise fetch.FetchError("o site respondeu 503")
        return self.pages[url]


class Small(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(robot, "MIN_ROWS", {c: 3 for c in FILES})
        patch.start()
        self.addCleanup(patch.stop)

    def update(self, today=TODAY, before=None, **pages):
        return robot.update(before or table(), today, Site(**pages))


class ReadTest(Small):
    def test_what_each_page_says(self):
        found = {c: robot.READERS[c](page(c)) for c in FILES}
        self.assertEqual([x[1] for x in found.values()], [{}, {}, {}])
        self.assertEqual(found[robot.CLAUDE][0], {"claude-opus-4-5-20251101": {"dia": "2027-01-22", "trocas": ["claude-opus-5-6", "claude-opus-5-5"]}, "claude-opus-4-1-20250805": {"dia": "2026-08-05", "trocas": ["claude-opus-4-8"]},
                                                  "claude-sonnet-4-5-20250929": {"dia": "2026-11-30", "trocas": ["claude-sonnet-5-6"]}}, "«não antes de» não é um dia marcado")
        self.assertEqual(found[robot.GEMINI][0], {"gemini-3.1-flash-lite": {"dia": "2027-05-07", "trocas": ["gemini-3.5-flash-lite"]}, "gemini-2.5-pro": {"dia": "2026-12-01", "trocas": ["gemini-3.8-flash"]},
                                                  "gemini-embedding-001": {"dia": "2028-05-14", "trocas": ["gemini-embedding-2"]}, "text-embedding-004": {"dia": "2026-01-14", "trocas": ["gemini-embedding-2"]}})
        self.assertEqual(found[robot.CHATGPT][0]["whisper-1"], {"dia": "2027-02-26", "trocas": ["gpt-live-transcribe", "gpt-transcribe"]})
        self.assertEqual(sorted(found[robot.CHATGPT][0]), ["gpt-4-vision-preview", "gpt-4o-mini-transcribe", "gpt-4o-mini-transcribe-2025-12-15", "gpt-5-chat-latest", "gpt-5.1", "gpt-5.1-2025-11-13", "o4-mini",
                                                           "o4-mini-2025-04-16", "tts-1", "whisper-1"], "o preço antigo e a página de ajuda não são modelos")

    def test_the_page_that_is_not_understood_changes_nothing(self):
        for company, old, new, why in ((robot.CLAUDE, "January 22, 2027 |", "soon |", "não entendi a linha"), (robot.GEMINI, "May 14, 2028", "Spring 2028", "não entendi o dia"), (robot.GEMINI, "2028", "2099", "longe demais"),
                                       (robot.CLAUDE, "2027 |", "2034 |", "longe demais"), (robot.CHATGPT, "Affected model", "Model", "só 0 linhas"), (robot.CLAUDE, "API model name", "Name", "só 0 linhas")):
            with self.subTest(old=old, new=new):
                text = page(company).replace(old, new)
                self.assertNotEqual(text, page(company))
                new_table, wrong, failed, _ = self.update(**{company: text})
                self.assertIn(why, wrong[company])
                self.assertEqual((failed, {m: r for m, r in new_table["data"]["saem"].items() if r["empresa"] == company}), ({}, {m: r for m, r in table()["data"]["saem"].items() if r["empresa"] == company}))
        self.assertEqual(self.update(chatgpt=None)[2], {robot.CHATGPT: "o site respondeu 503"})

    def test_two_official_days_the_earliest_wins(self):
        note = "*   Deprecation announcement: The `gemini-embedding-001` model will be shut down\n    July 14, 2027.\n\n*   Released `gemini-3.8-flash`."
        new, wrong, _, conflicts = self.update(changelog=note)
        self.assertEqual((wrong, new["data"]["saem"]["gemini-embedding-001"], conflicts), ({}, {"empresa": "gemini", "dia": "2027-07-14", "trocas": ["gemini-embedding-2"]}, {"gemini-embedding-001": ["2027-07-14", "2028-05-14"]}))
        self.assertEqual(self.update(models="<tr><td>`gemini-embedding-001`</td><td>(scheduled shutdown May 14, 2028)</td></tr>")[3], {}, "o mesmo dia não é conflito")
        self.assertEqual(self.update(models=None, changelog=None)[1:], ({}, {}, {}), "as de apoio não fazem falta")
        two = page(robot.CLAUDE).replace("| January 22, 2027 | `claude", "| January 15, 2027 | `claude")
        self.assertEqual(self.update(claude=two)[3], {"claude-opus-4-5-20251101": ["2027-01-15", "2027-01-22"]}, "duas tabelas da mesma página")

    def test_what_left_long_ago_is_dropped(self):
        new = self.update()[0]["data"]["saem"]
        self.assertNotIn("gpt-4-vision-preview", new)
        self.assertIn("text-embedding-004", new)
        self.assertNotIn("text-embedding-004", self.update(today="2027-01-15")[0]["data"]["saem"])
        life.check_table(self.update()[0]["data"])

    def test_what_the_modules_use_keeps_the_way_to_the_next_one(self):
        old = table()
        old["data"]["usos"]["gemini"]["sentido"] = "text-embedding-004"
        for text in (page(robot.GEMINI), page(robot.GEMINI).replace("`text-embedding-004`", "`text-embedding-antigo`")):
            new = robot.update(old, "2027-06-01", Site(gemini=text))[0]["data"]
            self.assertEqual(robot.successor(new["saem"], "text-embedding-004", "sentido", "2027-06-01"), "gemini-embedding-2", "um ano depois, ou fora da página, não volta ao que já saiu")

    def test_the_table_of_today(self):
        now = table()
        life.check_table(now["data"])
        self.assertEqual(robot.dump(now), Path(os.path.join(ROOT, "shared", "tables", "ai-models.json")).read_text(encoding="utf-8"))


class RunTest(Small):
    def run_it(self, today=TODAY, change=None, save=True, **pages):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            before = table()
            if change:
                change(before["data"])
            update.write(os.path.join(folder, "ai-models.json"), robot.dump(before))
            result = update.run_ai_models(folder, today, save, Site(**pages))
            return result, update.load(folder, "ai-models")

    def test_the_issues(self):
        (issues, failed, message), saved = self.run_it(claude="<html>", chatgpt=None, changelog="*   The `gemini-embedding-001` model will be shut down July 14, 2027.")
        self.assertEqual([x["title"] for x in issues], ["Fim dos modelos de IA: não entendi a página do Claude", "gemini-embedding-001: as páginas oficiais dizem dias diferentes"])
        self.assertIn("14/07/2027, 14/05/2028", issues[1]["body"])
        self.assertEqual(failed, ["Fim dos modelos do ChatGPT: o site respondeu 503"])
        self.assertIn("gemini-embedding-001: de 2028-05-14 para 2027-07-14", message)
        self.assertEqual(saved["data"]["usos"], table()["data"]["usos"], "o que uma pessoa escolheu fica")

    def test_the_model_the_modules_use_warns_six_months_before(self):
        def titles(today, **more):
            return [x["title"] for x in self.run_it(today, **more)[0][0]]
        self.assertEqual(titles("2027-11-15"), [])
        (issues, *_), _ = self.run_it("2027-11-20")
        self.assertEqual(issues[0]["title"], "gemini-embedding-001 sai do ar em 14/05/2028")
        for part in ("comparar palavras pelo sentido", "entra o `gemini-embedding-2`", "medidas"):
            self.assertIn(part, issues[0]["body"])
        self.assertEqual(titles("2028-05-14"), [], "já trocou")
        alone = lambda d: d["usos"]["chatgpt"].update(fala="whisper-1")  # noqa: E731
        self.assertIn("entra o `gpt-transcribe`", self.run_it(change=alone)[0][0][0]["body"], "o ao vivo não serve")
        nothing = page(robot.CHATGPT).replace(" or `gpt-transcribe`", "")
        self.assertIn("o uso vai parar", self.run_it(change=alone, chatgpt=nothing)[0][0][0]["body"])

    def test_the_prices_that_are_needed(self):
        data = table()["data"]
        self.assertEqual(robot.in_use(data, TODAY), {"gemini": {"fala": ["gemini-transcribe-1"], "sentido": ["gemini-embedding-001", "gemini-embedding-2"]}, "chatgpt": {"fala": ["gpt-transcribe"]}})
        self.assertEqual(robot.in_use(data, "2028-05-14")["gemini"]["sentido"], ["gemini-embedding-2"])


class ModulesTest(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(table()["data"])
        self.addCleanup(life._gone.clear)
        self.addCleanup(life.use_table, table()["data"])
        life.use_table(self.data)

    def test_the_change_of_the_day(self):
        self.assertEqual([life.model_for("gemini", "sentido", day) for day in (TODAY, "2028-05-13", "2028-05-14", "2030-01-01")], ["gemini-embedding-001"] * 2 + ["gemini-embedding-2"] * 2)
        self.data["saem"]["gemini-embedding-2"] = {"empresa": "gemini", "dia": "2029-01-01", "trocas": ["gemini-embedding-live-3", "gemini-4-neon", "gemini-embedding-3"]}
        self.assertEqual(life.model_for("gemini", "sentido", "2029-01-01"), "gemini-embedding-3", "segue até o que serve")
        self.data["saem"]["gemini-embedding-3"] = {"empresa": "gemini", "dia": "2029-06-01", "trocas": ["gemini-embedding-2"]}
        self.assertEqual(life.model_for("gemini", "sentido", "2029-06-01"), "gemini-embedding-3", "uma volta não prende")

    def test_the_model_that_is_gone_before_the_day(self):
        self.assertFalse(life.is_gone("chatgpt", "fala", "gpt-transcribe"), "sem substituto, o erro aparece")
        self.assertEqual(life.model_for("chatgpt", "fala"), "gpt-transcribe")
        self.assertTrue(life.is_gone("gemini", "sentido", "gemini-embedding-001"))
        self.assertEqual(life.model_for("gemini", "sentido"), "gemini-embedding-2")

    def test_the_day_of_a_model(self):
        self.assertEqual((life.leaves("claude-opus-4-5")["dia"], life.leaves("claude-opus-4-5-20251101")["dia"], life.leaves("claude-opus-5-6")), ("2027-01-22", "2027-01-22", None))
        self.data["saem"]["gpt-transcribe-2026-08-01"] = {"empresa": "chatgpt", "dia": "2026-12-01", "trocas": ["gpt-transcribe-2"]}
        self.assertEqual((life.leaves("gpt-transcribe"), life.model_for("chatgpt", "fala")), (None, "gpt-transcribe"), "saiu só uma versão com data: o nome sem data segue")
        self.assertEqual((life.measures("gemini-embedding-001")["aceita"], life.measures("gemini-embedding-2")), (0.86, None))
        self.assertEqual(life.row_for_screen(table())["nome"], "Fim dos modelos de IA")

    def test_the_table_that_is_not_right_does_not_enter(self):
        for change in (lambda d: d.pop("usos"), lambda d: d.update(saem=[]), lambda d: d["usos"]["gemini"].update(fala="gemini-helium"), lambda d: d["usos"]["chatgpt"].update(fala=["x"]), lambda d: d["usos"].update(gemini=None),
                       lambda d: d["empresas"].pop("claude"), lambda d: d["empresas"]["claude"].update(lido="ontem"), lambda d: d["empresas"]["claude"].update(fonte="http://x"), lambda d: d["saem"].update({"Modelo Ruim": {"dia": TODAY, "trocas": []}}),
                       lambda d: d["saem"].update(x1={"dia": "2027-13-01", "trocas": []}), lambda d: d["saem"].update(x1={"dia": TODAY, "trocas": "y"}), lambda d: d["saem"].update(x1={"dia": TODAY, "trocas": [1]}),
                       lambda d: d["medidas"].update({"gemini-embedding-2": {"aceita": 0.5, "recusa": 0.7, "margem": 0.1}}), lambda d: d["medidas"].update({"gemini-embedding-2": {"aceita": True, "recusa": 0.7, "margem": 0.1}})):
            data = copy.deepcopy(table()["data"])
            change(data)
            with self.assertRaises(ValueError):
                life.check_table(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                life.check_table(data)


if __name__ == "__main__":
    unittest.main()
