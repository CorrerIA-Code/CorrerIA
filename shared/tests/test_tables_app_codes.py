"""O robô dos códigos dos aplicativos (tools/tables/robot/app_codes.py), com projetos de mentira: a versão nova entra sozinha, nunca para trás; o código novo, só com
dois projetos de acordo; o que não tem o formato certo não entra."""
import contextlib
import copy
import io
import json
import os
import re
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import app_codes as codes  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

DAY = "2026-12-30"
ONE, TWO = "casa/um/main/a.py", "casa/dois/main/b.py"
CODES = {"exemplo": {"versao": codes.Code(codes.VERSION, ((ONE, codes.constant("VERSION")),), True), "loja.cliente": codes.Code(r"[0-9a-f]{8}", ((ONE, codes.constant("CLIENT")), (TWO, r'"client": "([^"]+)"'))),
                     "loja.app": codes.Code(r"APP-\d+", ((ONE, codes.constant("APP")),))}}
TABLE = {"name": "exemplo", "updated": "2026-10-01", "source": "https://exemplo.test/", "about": "Exemplo",
         "data": {"versao": "2.9.1", "loja": {"cliente": "aaaaaaaa", "app": "APP-1", "desde": "2026-10-01"}}}


class AppCodesTest(unittest.TestCase):
    def setUp(self):
        self.one, self.two = {"VERSION": "2.9.1", "CLIENT": "aaaaaaaa", "APP": "APP-1"}, "aaaaaaaa"
        self.down, self.reason = set(), "sem resposta (TimeoutError)"
        for name, value in (("CODES", CODES), ("NAMES", {"exemplo": "Exemplo"}), ("PAIRS", (("loja.cliente", "loja.app"),))):
            patch = mock.patch.object(codes, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def get(self, url, limit=0):
        path = url.removeprefix(codes.RAW)
        if path in self.down:
            raise fetch.FetchError(self.reason)
        return ("".join(f'{k} = "{v}"  # nota\n' for k, v in self.one.items()) if path == ONE else f'{{"client": "{self.two}"}}').encode()

    def update(self):
        before = copy.deepcopy(TABLE)
        done = codes.update("exemplo", TABLE, DAY, self.get)
        self.assertEqual(TABLE, before)
        return done

    def test_nothing_new(self):
        self.assertEqual(self.update(), (None, [], [], {}))

    def test_a_new_version_enters_and_an_old_one_does_not(self):
        self.one["VERSION"] = "2.10.0"
        table, changed, doubts, _ = self.update()
        self.assertEqual((table["updated"], table["data"]["versao"], table["data"]["loja"]["desde"], changed, doubts), (DAY, "2.10.0", "2026-10-01", ["versao 2.10.0"], []))
        self.one["VERSION"] = "2.8.9"
        table, _, doubts, _ = self.update()
        self.assertEqual((table, [d["mark"] for d in doubts]), (None, ["exemplo versao 2.8.9"]))

    def test_a_new_code_needs_two_projects(self):
        self.one["CLIENT"] = "bbbbbbbb"
        table, _, doubts, _ = self.update()
        self.assertEqual((table, len(doubts)), (None, 1), "um diz o novo, e o outro, o de antes")
        self.assertIn("https://github.com/casa/um", doubts[0]["body"])
        self.two = "cccccccc"
        self.assertEqual([d["mark"] for d in self.update()[2]], ["exemplo loja.cliente bbbbbbbb cccccccc"])
        self.two = "bbbbbbbb"
        table, changed, doubts, _ = self.update()
        self.assertEqual((table["data"]["loja"], changed, doubts), ({"cliente": "bbbbbbbb", "app": "APP-1", "desde": DAY}, ["loja.cliente bbbbbbbb"], []))

    def test_a_code_of_only_one_project_is_a_doubt(self):
        self.one["APP"] = "APP-2"
        table, _, doubts, _ = self.update()
        self.assertEqual((table, [d["mark"] for d in doubts]), (None, ["exemplo loja.app APP-2"]))

    def test_a_pair_does_not_change_by_half(self):
        self.one["CLIENT"] = self.two = "bbbbbbbb"
        self.assertEqual(self.update()[0]["data"]["loja"]["cliente"], "bbbbbbbb", "o outro do par continua certo")
        for app in ("APP-2", "outra coisa", None):
            with self.subTest(app=app):
                self.one = {k: v for k, v in {**self.one, "APP": app}.items() if v}
                self.one["VERSION"] = "2.10.0"
                table, changed, doubts, _ = self.update()
                self.assertEqual((table["data"], changed), ({**TABLE["data"], "versao": "2.10.0"}, ["versao 2.10.0"]))
                self.assertIn("exemplo loja.cliente pair", [d["mark"] for d in doubts])

    def test_another_form(self):
        self.one["VERSION"] = "2.10.0; rm -rf"
        self.one.pop("APP")
        table, _, doubts, failed = self.update()
        self.assertEqual((table, failed, [d["mark"] for d in doubts]), (None, {}, ["exemplo versao lost casa/um", "exemplo loja.app lost casa/um"]))
        self.assertNotIn("rm -rf", json.dumps(doubts), "o que não tem o formato não vai para a issue")

    def test_a_project_that_did_not_answer(self):
        self.down, self.one["VERSION"] = {TWO}, "2.10.0"
        table, _, doubts, failed = self.update()
        self.assertEqual((table["data"]["versao"], doubts, failed), ("2.10.0", [], {"casa/dois": "sem resposta (TimeoutError)"}))
        self.reason = "o site respondeu 404"
        _, _, doubts, failed = self.update()
        self.assertEqual(([d["mark"] for d in doubts], failed), (["exemplo loja.cliente lost casa/dois"], {}), "o arquivo que mudou de lugar vira issue na hora")

    def test_a_round(self):
        self.one |= {"VERSION": "2.10.0", "APP": "APP-2"}
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "exemplo.json")
            update.write(path, codes.dump(TABLE))
            run = lambda save, due=lambda name: True: update.run_app_codes(folder, DAY, save, due, lambda name, table, today: codes.update(name, table, today, self.get))  # noqa: E731
            issues, failed, message = run(False)
            self.assertEqual(([x["title"] for x in issues], failed, message), (["Exemplo: conferir loja.app"], [], "Exemplo: versao 2.10.0"))
            self.assertIn("tables/exemplo.json", issues[0]["body"])
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), TABLE)
            run(True)
            self.assertEqual(run(True)[2], "")
            self.down = {TWO}
            self.assertEqual(run(True, lambda name: name == "Projeto casa/dois")[1], ["Projeto casa/dois: sem resposta (TimeoutError)"])
            self.assertEqual(run(True, lambda name: False), ([], [], ""))


class TablesOfTodayTest(unittest.TestCase):
    def test_each_code_of_the_robot_is_in_the_table(self):
        for name, fields in codes.CODES.items():
            with open(os.path.join(ROOT, "shared", "tables", f"{name}.json"), encoding="utf-8") as f:
                text = f.read()
            self.assertEqual(codes.dump(json.loads(text)), text)
            for field, code in fields.items():
                with self.subTest(name=name, field=field):
                    place, key = codes._place(json.loads(text)["data"], field)
                    self.assertTrue(re.fullmatch(code.shape, place[key]))
                    self.assertTrue(all(re.fullmatch(r"[\w.-]+/[\w.-]+/(?:main|master)/[\w./-]+", path) and re.compile(pattern).groups == 1 for path, pattern in code.sources))


if __name__ == "__main__":
    unittest.main()
