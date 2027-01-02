"""A hora escolhida (.github/scripts/clock.sh) outra vez antes de cada teste, para a virada do dia cair no meio de todos, e não só no do que roda às 23:59.

Com esta pasta no PYTHONPATH, o Python a carrega sozinho. Volta o relógio quando o tests/e2e/run.sh abre um visual (ou o servidor dele) e, no unittest, quando
começa outra classe. No Node, quem faz isso é o each.mjs."""
import os
import subprocess
import sys

CLOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".github", "scripts", "clock.sh")
QUICK = 5  # os de servidor acabam logo: começam mais perto da hora escolhida do que um visual, que ainda abre o navegador


def again(later=0):
    subprocess.run(["bash", CLOCK, "again", str(later)], check=True, stdout=subprocess.DEVNULL)


def opened_by_visuals():
    """O run.sh abre o teste direto ou por um timeout."""
    try:
        with open(f"/proc/{os.getppid()}/cmdline", encoding="utf-8") as f:
            parent = f.read().split("\0")
    except OSError:
        return False
    return parent[0].endswith("timeout") or any(a.endswith("e2e/run.sh") for a in parent)


def every_class():
    import unittest
    handle, last = unittest.TestSuite._handleModuleFixture, [None]

    def fixture(self, test, result):
        if type(test) is not last[0]:
            last[0] = type(test)
            again(QUICK)
        return handle(self, test, result)
    unittest.TestSuite._handleModuleFixture = fixture


names = [os.path.basename(a) for a in sys.orig_argv[1:]]
if "unittest" in names or ("coverage.py" in names and "--child" not in names) or sys.orig_argv[-1].endswith("shared/tests/run.py"):
    every_class()
elif any(n.endswith(".py") for n in names) and opened_by_visuals():
    again()
