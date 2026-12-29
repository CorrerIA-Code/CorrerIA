"""O que o GitHub testa (tools/ci_plan.py): cada app com os visuais dele também no Firefox e no WebKit, e só arquivos que existem."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ci_plan  # noqa: E402


class Browsers(unittest.TestCase):
    def test_todo_app_roda_nos_outros_navegadores(self):
        self.assertEqual(set(ci_plan.BROWSERS), set(ci_plan.NAMES))
        jobs = ci_plan.tests(list(ci_plan.NAMES))["browsers"]
        self.assertEqual(len(jobs), 2 * len(ci_plan.NAMES))
        self.assertEqual({j["browser"] for j in jobs}, {"firefox", "webkit"})

    def test_os_arquivos_existem(self):
        for app, (kind, files) in ci_plan.BROWSERS.items():
            for name in files.split():
                places = [f"tests/{name}"] if kind == "unit" else [f"tests/e2e/{name}.py", f"tests/{name}.py"]
                self.assertTrue(any(os.path.isfile(os.path.join(ROOT, "apps", app, p)) for p in places), f"{app}: {name}")

    def test_sem_nada_mudado_sem_trabalho(self):
        self.assertEqual(ci_plan.tests([])["browsers"], [])


if __name__ == "__main__":
    unittest.main()
