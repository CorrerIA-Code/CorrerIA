"""As conferências (tools/check.py) e os testes de um app (tools/coverage.py): o programa que cai calado reprova."""
import subprocess
import sys
import unittest
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import check  # noqa: E402
import coverage  # noqa: E402


class SilentFailure(unittest.TestCase):
    def test_a_conferencia_que_cai_sem_dizer_nada_reprova(self):
        self.assertEqual(check.run(sys.executable, "-c", "print('certo')"), [])
        self.assertEqual(check.run(sys.executable, "-c", "import sys; print('errado'); sys.exit(1)"), ["errado"])
        self.assertEqual(len(check.run(sys.executable, "-c", "import sys; sys.exit(3)")), 1)

    def test_a_conferencia_que_nao_existe_mais_reprova(self):
        self.assertTrue(check.tool("nao_existe.py"))

    def test_uma_pasta_de_testes_que_o_sistema_matou_reprova(self):
        for codes, wanted in (([0, 0, 0], 0), ([0, -9, 0], 1), ([1, 0, 0], 1)):
            with mock.patch.object(coverage.subprocess, "run", side_effect=[subprocess.CompletedProcess([], c) for c in codes]), mock.patch.object(sys, "argv", ["coverage.py", "inventaria"]):
                self.assertEqual(coverage.main(), wanted, codes)


if __name__ == "__main__":
    unittest.main()
