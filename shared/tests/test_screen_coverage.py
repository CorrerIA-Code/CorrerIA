"""A cobertura da tela (o screen_coverage.py dos testes dos apps): o Lit que o esbuild junta no app.js não conta."""
import importlib.util
import os
import unittest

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


if __name__ == "__main__":
    unittest.main()
