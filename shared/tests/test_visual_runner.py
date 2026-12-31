"""O tests/e2e/run.sh do CronologIA e do ResolvIA: no fim de cada teste, fecha o que ele deixou ligado, e só isso. Antes, fechava por nome qualquer
servidor do GerencIA e do InventarIA da mesma pasta, e derrubava a bateria de quem rodava ao lado."""
import os
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEFT_ON = """import subprocess, sys
p = subprocess.Popen(["sleep", "60"])
open(sys.argv[0] + ".pid", "w").write(str(p.pid))
print("1 checks passed")
"""


def is_running(pid):
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


@unittest.skipUnless(shutil.which("setsid") and os.path.isdir("/proc"), "só no Linux")
class VisualRunner(unittest.TestCase):
    def test_closes_only_what_the_test_left_on(self):
        for app in ("cronologia", "resolvia"):
            with self.subTest(app), tempfile.TemporaryDirectory() as folder:
                here = os.path.join(folder, "apps", app, "tests", "e2e")
                os.makedirs(here)
                shutil.copy(os.path.join(ROOT, "apps", app, "tests", "e2e", "run.sh"), here)
                with open(os.path.join(here, "x_left_on.py"), "w", encoding="utf-8") as f:
                    f.write(LEFT_ON)
                server = os.path.join(folder, "apps", "gerencia", "app", "server.py")
                os.makedirs(os.path.dirname(server))
                with open(server, "w", encoding="utf-8") as f:
                    f.write("import time\ntime.sleep(60)\n")
                other = subprocess.Popen(["python3", server])  # a bateria de quem roda ao lado
                try:
                    r = subprocess.run(["bash", os.path.join(here, "run.sh")], capture_output=True, text=True, timeout=30, check=False, env={**os.environ, "E2E_TMP": os.path.join(folder, "tmp")})
                    self.assertEqual((r.returncode, "1 ok, 0 com falha" in r.stdout), (0, True), r.stdout + r.stderr)
                    with open(os.path.join(here, "x_left_on.py.pid"), encoding="utf-8") as f:
                        left = int(f.read())
                    for _ in range(20):
                        if not is_running(left):
                            break
                        time.sleep(0.1)
                    self.assertFalse(is_running(left), "o que o teste deixou ligado")
                    self.assertIsNone(other.poll(), "o servidor de quem roda ao lado")
                finally:
                    other.kill()
                    other.wait()


if __name__ == "__main__":
    unittest.main()
