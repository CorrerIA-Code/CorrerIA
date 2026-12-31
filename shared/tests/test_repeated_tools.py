"""Os programas das skills fixed-values, ci-failures e live-tables: o que cada um acha e o que deixa passar."""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
for folder in ("tools", os.path.join("tools", "tables")):
    sys.path.insert(0, os.path.join(ROOT, folder))
import ci_failures as C  # noqa: E402
import deliver as D  # noqa: E402
import fixed_values as F  # noqa: E402


class FixedValues(unittest.TestCase):
    def test_python(self):
        code = '"""Lê 2026."""\nPRICE = 3.5\nWAIT = 40\nRE = re.compile("compra aprovada")\ndef f():\n    x = 7\n    return "https://api.exemplo-real.com/v1", "sem nada"\n'
        found = {line: F.suspect(text, values) for line, text, values in F.python_values(code)}
        self.assertEqual(found, {2: True, 3: True, 4: False, 7: True})

    def test_javascript(self):
        code = "// const A = 'https://a.com'\nimport x from './b.js';\nconst LIMIT = 200;\nconst go = () => { return 1; };\nfunction f() {\n  open('https://b.com/x');\n}\n"
        self.assertEqual([(line, F.suspect(text, values)) for line, text, values in F.script_values(code, F.JS_TOP)], [(3, True), (6, True)])

    def test_the_manual(self):
        self.assertEqual([line for line, *_ in F.text_values("Abra **Mais**.\nGrátis até 100 por dia.\nCusta R$ 20.\n")], [2, 3])

    def test_what_stays_out(self):
        for path in ("apps/correria/tests/test_x.py", "apps/correria/app/www/app.js", "shared/web/vendor/x.js", "README.md"):
            self.assertIsNone(F.module_of(path)[0], path)
        self.assertEqual(F.module_of("apps/correria/app/x.py")[0], "correria")


class CiFailures(unittest.TestCase):
    def test_the_failures_of_a_log(self):
        log = "\n".join("2026-12-29T19:00:00.0Z " + x for x in ("=" * 70, "FAIL: test_a (tests.test_x.Tela.test_a)", "-" * 70, "Traceback (most recent call last):",
              '  File "/home/runner/work/CorrerIA/CorrerIA/apps/correria/tests/test_x.py", line 12, in test_a', "AssertionError: 1 != 2", "XX rv_charts: 1 FAILED, 90 passed", "87 ok, 0 com falha"))
        self.assertEqual(C.failures(log), [("tests.test_x.Tela.test_a", "AssertionError: 1 != 2", "apps/correria/tests/test_x.py:12"), ("XX rv_charts: 1 FAILED, 90 passed", "", "")])

    def test_a_part_stopped_in_the_middle_is_not_a_pass(self):
        self.assertIn("cancelled", C.STOPPED)
        self.assertTrue(C.unfinished("2026-12-29T19:00:00.0Z   ✔ a lista (3ms)\n2026-12-29T19:00:01.0Z ▶ o Aparelho\n").endswith("O último que acabou: ✔ a lista (3ms)"))
        self.assertTrue(C.unfinished("").endswith("ninguém conferiu"))

    def test_a_run_the_github_does_not_answer_is_not_a_pass(self):
        with mock.patch.object(C, "gh", return_value=""), mock.patch("builtins.print"):
            self.assertEqual(C.main(["123"]), 1)


class Deliver(unittest.TestCase):
    def test_the_newer_one_there_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as target:
            for folder in ("tables", "robot", ".github/workflows"):
                os.makedirs(os.path.join(target, folder))
            with open(os.path.join(target, "tables", "README.md"), "w", encoding="utf-8") as f:
                f.write("| `airports.json` | x | y |\n")
            newer = os.path.join(target, "tables", "airports.json")
            with open(newer, "w", encoding="utf-8") as f:
                json.dump({"updated": "2099-01-01"}, f)
            self.assertEqual(D.main([target, "--copy"]), 1, "falta trazer a de lá")
            self.assertEqual(D.day(newer), "2099-01-01")
            self.assertTrue(os.path.exists(os.path.join(target, "robot", "update.py")))


if __name__ == "__main__":
    unittest.main()
