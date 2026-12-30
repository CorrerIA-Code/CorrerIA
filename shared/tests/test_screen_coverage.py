"""A cobertura da tela (o screen_coverage.py dos testes dos apps): o Lit que o esbuild junta no app.js não conta."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testing", "python", "screen_coverage.py")
spec = importlib.util.spec_from_file_location("screen_coverage", FILE_PATH)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


class TestCoberturaTela(unittest.TestCase):
    def test_a_biblioteca_fica_de_fora(self):
        lit = "  // apps/x/web/vendor/lit-all.min.js\n  var a = 1;\n"
        source = "(() => {\n" + lit + "  // apps/x/web/core/é.js\n  var b = 2;\n})();\n"
        ini = len("(() => {\n")
        self.assertEqual(C._da_biblioteca(source), [(ini, ini + len(lit))])
        self.assertEqual(C._da_biblioteca("var b = 2;\n"), [], "sem biblioteca")
        self.assertEqual(len(C._da_biblioteca("// a/vendor/x.js\nvar a;")), 1, "a biblioteca no fim")


class TheCommand(unittest.TestCase):
    """O tools/screen_coverage.py de cada app: o GitHub o chama com --juntar e --resumo."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.seen = folder.name, []

    def measures(self, folder, asked=None):
        """Uma página que rodou a função usada e não a outra."""
        self.seen.append((folder, asked))
        source = "function used() {\n  return 1;\n}\nfunction other() {\n  return 2;\n}\nused();\n"
        a, b = source.index("function other"), source.index("used();")
        os.makedirs(os.path.join(folder, "fontes"))
        with open(os.path.join(folder, "fontes", "h.js"), "w", encoding="utf-8", newline="") as f:
            f.write(source)
        with open(os.path.join(folder, "1-1.json"), "w", encoding="utf-8") as f:
            json.dump([{"url": "http://casa/app.js?v=1", "fonte": "h", "linha0": 0, "coluna0": 0, "cobertos": [[0, a], [b, len(source)]], "blocos": [[0, a - 1], [a, b - 1]],
                        "funcoes": [[0, a - 1, "used", 1], [a, b - 1, "other", 0]]}], f)
        return False

    def command(self, *args, run=None):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["screen_coverage.py", *args]), contextlib.redirect_stdout(out):
            C.report([("app.js", r"/app\.js$", None)], run or self.measures)
        return out.getvalue()

    def test_only_joins_what_was_measured(self):
        measured, summary = os.path.join(self.folder, "m"), os.path.join(self.folder, "resumo.md")
        self.measures(measured)
        table = self.command("--juntar", measured, "--resumo", summary, "--funcoes")
        self.assertIn("50.0%", table)
        self.assertIn("funções sem teste: other:4", table)
        self.assertTrue(os.path.exists(measured), "o que veio de fora fica")
        with open(summary, encoding="utf-8") as f:
            self.assertIn("app.js", f.read())

    def test_runs_the_tests_and_cleans_up(self):
        self.command("--padrao", "test_screen_x.py", "--minimo", "40")
        folder, asked = self.seen[0]
        self.assertEqual((asked.pattern, os.path.exists(folder)), ("test_screen_x.py", False))
        with self.assertRaisesRegex(SystemExit, "50.0% abaixo do mínimo de 95%"):
            self.command("--minimo", "95")
        with self.assertRaisesRegex(SystemExit, "falhou"):
            self.command(run=lambda folder, asked: self.measures(folder) or True)


if __name__ == "__main__":
    unittest.main()
