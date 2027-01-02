"""O que o GitHub testa (tools/ci_plan.py): cada app com os visuais dele também no Firefox e no WebKit, e só arquivos que existem."""
import datetime
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock as mock
import urllib.error
import zoneinfo

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ci_plan  # noqa: E402
import coverage  # noqa: E402
import sync_shared  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class Browsers(unittest.TestCase):
    def test_todo_app_roda_nos_outros_navegadores(self):
        self.assertEqual(set(ci_plan.BROWSERS), set(ci_plan.NAMES))
        with mock.patch.dict(os.environ, {"TIME": ""}):
            jobs = ci_plan.tests(list(ci_plan.NAMES))["browsers"]
        self.assertEqual(len(jobs), 2 * len(ci_plan.NAMES))
        self.assertEqual({j["browser"] for j in jobs}, {"firefox", "webkit"})

    def test_os_arquivos_existem(self):
        for app, (kind, files) in ci_plan.BROWSERS.items():
            for name in files.split():
                places = [f"tests/{name}"] if kind == "unit" else [f"tests/e2e/{name}.py", f"tests/{name}.py"]
                self.assertTrue(any(os.path.isfile(os.path.join(ROOT, "apps", app, p)) for p in places), f"{app}: {name}")

    def test_com_o_relogio_adiantado_as_partes_dobram(self):
        def parts(days, app, kind):
            with mock.patch.dict(os.environ, {"DAYS": days}):
                return [(j["part"], j["parts"]) for j in ci_plan.tests([app])[kind]]
        for app, kind, n, far in (("inventaria", "visual", ci_plan.VISUAL["inventaria"], 2), ("gerencia", "unit", ci_plan.UNIT["gerencia"]["parts"], 2),
                                  ("inventaria", "unit", ci_plan.UNIT["inventaria"]["parts"], 1), ("resolvia", "unit", 1, 1)):
            with self.subTest(app=app, kind=kind):
                self.assertEqual(parts("", app, kind), [(p, n) for p in range(1, n + 1)])
                self.assertEqual(parts("3", app, kind), parts("", app, kind))
                self.assertEqual(parts("180", app, kind), [(p, far * n) for p in range(1, far * n + 1)])

    def test_every_screen_of_a_module_in_another_browser(self):
        with mock.patch.dict(os.environ, {"EVERY_SCREEN": "firefox webkit"}):
            plan = ci_plan.tests(list(ci_plan.NAMES))
        self.assertEqual([k for k, v in plan.items() if v], ["browsers"], "só os navegadores pedidos")
        self.assertEqual({(j["app"], j["browser"]) for j in plan["browsers"]}, {(a, b) for a in ci_plan.NAMES for b in ("firefox", "webkit")})
        for app, names in ci_plan.SCREENS.items():  # o teste que abre o navegador fora do tests/e2e entra também
            folder = os.path.join(ROOT, "apps", app, "tests")
            uses = {n for n in os.listdir(folder) if n.startswith("test_") and n.endswith(".py") and "sync_playwright" in read(os.path.join(folder, n))}
            self.assertEqual({n for n in uses if not re.search(names, n)} - {"test_page_reader_chrome.py"}, set(), f"{app}: o leitor de páginas é do Chrome, os outros rodam nos três")

    def test_todo_teste_em_python_roda(self):
        files = [*ci_plan.git("ls-files", "apps").splitlines(), *(d for _, d, _ in sync_shared.targets(sync_shared.load()))]
        for app, suites in coverage.SUITES.items():
            with self.subTest(app=app):
                there = {os.path.dirname(f) for f in files if f.startswith(f"apps/{app}/tests/") and os.path.basename(f).startswith("test_") and f.endswith(".py")}
                packages = {d for d in there if f"{d}/__init__.py" in files}  # a busca entra sozinha nelas
                self.assertEqual({f"apps/{app}/{folder}" for folder, _ in suites} | packages, there | packages)
                if len(suites) > 1:
                    self.assertEqual(ci_plan.UNIT[app]["parts"], len(suites), "uma máquina para cada pasta")

    def test_quem_testa_no_navegador_tem_um(self):
        """Sem ele, o teste é pulado, e o coverage.py reprova a parte inteira."""
        needs = {app for app, suites in coverage.SUITES.items() for folder, _ in suites
                 for name in os.listdir(os.path.join(ROOT, "apps", app, folder)) if name.startswith("test_") and name.endswith(".py")
                 and "playwright" in read(os.path.join(ROOT, "apps", app, folder, name))}
        self.assertEqual({app for app in needs if not ci_plan.UNIT[app].get("browser")}, set())

    def test_mudou_o_que_monta_ou_testa_os_apps_todos_rodam(self):
        with open(os.path.join(ROOT, "tools", "build.py"), encoding="utf-8") as f:
            text = f.read()
        used = {f"tools/{n}.py" for n in re.findall(r"^import (\w+)$", text, re.M)} | {f"tools/{n}" for n in re.findall(r"[\w-]+\.mjs", text)} | {"tools/build.py", "tools/test.py", "tools/browser/sitecustomize.py"}
        for name in sorted(f for f in used if os.path.isfile(os.path.join(ROOT, f))):
            with self.subTest(name=name):
                self.assertEqual(ci_plan.changed_apps([name]), list(ci_plan.NAMES))

    def test_o_arquivo_que_mudou_de_app_conta_nos_dois(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ci_plan, "ROOT", folder):
            def git(*args):
                subprocess.run(["git", "-C", folder, "-c", "user.name=Ana", "-c", "user.email=ana@exemplo.com", "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
            for app in ("gerencia", "odisseia"):
                os.makedirs(os.path.join(folder, "apps", app, "app"))
            with open(os.path.join(folder, "apps", "gerencia", "app", "x.py"), "w", encoding="utf-8") as f:
                f.write("A = 1\n" * 30)
            git("init", "-q", "-b", "main")
            git("add", ".")
            git("commit", "-q", "-m", "antes")
            git("mv", "apps/gerencia/app/x.py", "apps/odisseia/app/x.py")
            self.assertEqual(ci_plan.changed_files("main"), ["apps/gerencia/app/x.py", "apps/odisseia/app/x.py"])

    def test_sem_nada_mudado_sem_trabalho(self):
        self.assertEqual({k: v for k, v in ci_plan.tests([]).items() if v}, {})


@unittest.skipUnless(os.path.exists("/proc/uptime"), "o relógio é o da máquina do GitHub, que é Linux")
class Clock(unittest.TestCase):
    """O clock.sh, com um sudo de mentira que só anota a hora pedida."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        with open(os.path.join(folder.name, "sudo"), "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\n[ "$1" = date ] && echo "$3" || true\n')
        os.chmod(f.name, 0o755)

    def clock(self, *args):
        env = {**os.environ, "PATH": self.folder + os.pathsep + os.environ["PATH"], "CLOCK_KEPT": self.folder, "GITHUB_ENV": os.path.join(self.folder, "env")}
        done = subprocess.run(["bash", os.path.join(ROOT, ".github", "scripts", "clock.sh"), *args], env=env, capture_output=True, text=True, check=True)
        return int(done.stdout.strip().removeprefix("@"))

    def test_days_ahead_and_back(self):
        now = time.time()
        self.assertAlmostEqual(self.clock("31"), now + 31 * 86400, delta=5)
        self.assertAlmostEqual(self.clock("back"), now, delta=5)

    def test_an_hour_in_the_zone_of_the_house(self):
        now = time.time()
        for zone, clock in (("America/Sao_Paulo", "23:50"), ("Asia/Tokyo", "00:05"), ("Pacific/Auckland", "23:59:54")):
            with self.subTest(zone=zone):
                got = self.clock("", clock, zone)
                there = datetime.datetime.fromtimestamp(got, zoneinfo.ZoneInfo(zone))
                self.assertEqual(there.strftime("%H:%M:%S"), (clock + ":00")[:8])
                self.assertTrue(now - 5 < got <= now + 90000, "a próxima vez, e não a de ontem")
                self.assertEqual(read(os.path.join(self.folder, "env")).splitlines()[-1], f"TZ={zone}")
                self.assertEqual(self.clock("again", "4"), got + 4)


class AfterMain(unittest.TestCase):
    """Publicada pela ação, a mudança do site ou da demonstração só aparecia quando alguém rodasse a ação dela à mão."""

    def test_which_ones_to_call(self):
        self.assertEqual(ci_plan.follows(["site/demo/correria.js"]), ["site.yml", "demo.yml"])
        self.assertEqual(ci_plan.follows(["site/app/server.mjs"]), ["site.yml"])
        self.assertEqual(ci_plan.follows(["android/phone/src/x.kt", "apps/gerencia/app/x.py"]), ["android.yml"])
        self.assertEqual(ci_plan.follows(["apps/gerencia/app/x.py", "docs/topics/gerencia/x.md", "website/x"]), [])
        every = ["site.yml", "demo.yml -f android=true"]  # o aplicativo leva a demonstração nova dentro: a ação dela o chama no fim
        self.assertEqual(ci_plan.follows(["apps/gerencia/app/x.py", "apps/gerencia/config.yaml"]), every, "versão nova de um módulo: os três")
        self.assertEqual(ci_plan.follows(["android/x.kt", "site/x", "apps/gerencia/config.yaml"]), every, "cada um, uma vez só")
        self.assertEqual(ci_plan.follows(["site/demo/x.js", "android/x.kt"]), ["site.yml", "demo.yml -f android=true"])
        self.assertEqual(ci_plan.follows(["site/x"], {"site.yml": 'on:\n  push:\n    branches: [main]\n    paths: ["outra/**"]\n  pull_request:\n    paths: ["site/**"]\n'}), [], "vale o do push")

    def test_the_command(self):
        with mock.patch.object(ci_plan, "git", return_value="site/demo/x.js\nREADME.md\n") as git, mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            ci_plan.main(["--follows", "abc"])
        self.assertEqual((git.call_args.args, out.getvalue()), (("diff", "--name-only", "--no-renames", "abc", "HEAD"), "site.yml\ndemo.yml\n"))

    def test_the_action_calls_them(self):
        """O passo do release.yml rodado de verdade, com um gh de mentira: cada ação com o que ela pede, nada quando não há o que chamar, e a que não liga só avisa."""
        step = re.search(r"(?ms)^( +)(while read -r -a flow; do\n.*?^\1done < follows\.txt)$", read(os.path.join(ROOT, ".github", "workflows", "release.yml"))).group(2)
        with tempfile.TemporaryDirectory() as folder:
            for listed, called, warned in (("site.yml\ndemo.yml -f android=true\n", ["workflow run site.yml --ref main", "workflow run demo.yml -f android=true --ref main"], ""),
                                           ("\n", [], ""), ("quebra.yml\nsite.yml\n", ["workflow run quebra.yml --ref main", "workflow run site.yml --ref main"], "quebra.yml")):
                with self.subTest(listed):
                    with open(os.path.join(folder, "follows.txt"), "w", encoding="utf-8") as f:
                        f.write(listed)
                    done = subprocess.run(["bash", "-e", "-c", 'gh() { cat > /dev/null; echo "$*" >> called.txt; [ "$3" != quebra.yml ]; }; : > called.txt\n' + step], cwd=folder, capture_output=True, text=True)
                    self.assertEqual((done.returncode, read(os.path.join(folder, "called.txt")).splitlines()), (0, called), done.stderr)
                    self.assertEqual(done.stdout.strip(), f"::warning title=Falta rodar à mão::{warned}" if warned else "")

    def test_the_demo_takes_the_app_along(self):
        """O release.yml pede «android=true» à demonstração: ela tem de ter esse campo, e de chamar a ação do Android depois de guardar a demonstração nova."""
        text = read(os.path.join(ROOT, ".github", "workflows", "demo.yml"))
        self.assertRegex(text, r"(?m)^  workflow_dispatch:\n    inputs:\n      android:\n(?:        .*\n)*        type: boolean\n")
        self.assertRegex(text, r"(?m)^  android:\n(?:    .*\n)*    needs: keep\n    if: inputs\.android\n(?:    .*\n)*        run: gh workflow run android\.yml --ref main\n")


class Registry(unittest.TestCase):
    """O registro que não responde não é uma imagem fechada."""

    def ask(self, *answers):
        turn, waited = iter(answers), []

        def urlopen(request, timeout):
            if isinstance(request, str):
                return io.BytesIO(b'{"token": "de-mentira"}')
            answer = next(turn)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(b"{}")
        with mock.patch.object(ci_plan.urllib.request, "urlopen", urlopen), mock.patch.object(ci_plan.time, "sleep", waited.append):
            return ci_plan.in_registry("ghcr.io/correria-code/correria", "1.0.0"), waited

    def refusal(self, code):
        return urllib.error.HTTPError("https://ghcr.io", code, "", {}, None)

    def test_it_asks_again(self):
        self.assertEqual(self.ask(b""), (True, []))
        self.assertEqual(self.ask(urllib.error.URLError("timed out"), self.refusal(503), TimeoutError(), b""), (True, [5, 15, 30]))
        self.assertEqual(self.ask(urllib.error.URLError("timed out"), self.refusal(404)), (False, [5]), "a imagem que não existe")

    def test_it_gives_up(self):
        for error, times in ((urllib.error.URLError("timed out"), 4), (self.refusal(500), 4), (self.refusal(400), 1)):
            with self.subTest(str(error)), self.assertRaises(urllib.error.URLError):
                self.ask(*[error] * times)


class Extras(unittest.TestCase):
    """Um extra tem imagem e testes, e não entra em nenhuma conta de módulos."""

    def plan(self, there, *args):
        said = {}
        with mock.patch.object(ci_plan, "in_registry", side_effect=lambda image, tag: (image.rsplit("/", 1)[-1], tag) in there or image.rsplit("/", 1)[-1] in there), \
             mock.patch.object(ci_plan, "emit", said.update):
            ci_plan.main(list(args))
        return said

    def test_not_a_module(self):
        self.assertEqual(set(ci_plan.EXTRAS) & set(ci_plan.NAMES), set())
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, "extras"))), sorted(ci_plan.EXTRAS), "toda pasta de extras/ está no plano")
        self.assertEqual(ci_plan.changed_apps(["extras/mcp-brasil/server.py"]), [])
        self.assertEqual(ci_plan.changed_extras(["extras/mcp-brasil/server.py", "apps/correria/app/server.py"]), ["mcp-brasil"])
        self.assertEqual(ci_plan.changed_extras(["apps/correria/app/server.py"]), [])

    def test_its_image(self):
        modules = set(ci_plan.NAMES)
        plan = self.plan(modules, "--images")
        self.assertEqual([(b["app"], b["folder"], b["arch"]) for b in plan["builds"]], [("mcp-brasil", "extras/mcp-brasil", "amd64"), ("mcp-brasil", "extras/mcp-brasil", "aarch64")])
        self.assertEqual(plan["apps"][0]["image"], "ghcr.io/correria-code/mcp-brasil")
        self.assertEqual(self.plan({*modules, "mcp-brasil"}, "--images"), {"apps": [], "builds": []})

    def test_the_first_time(self):
        """O pacote nasce fechado: a montagem para na conferência, sem o :latest que o site baixa. Aberto o pacote, a segunda vez põe a marca."""
        there = {*ci_plan.NAMES, ("mcp-brasil", ci_plan.version("mcp-brasil")[0])}
        self.assertEqual([a["app"] for a in self.plan(there, "--images")["apps"]], ["mcp-brasil"])
        self.assertEqual(self.plan(there, "--missing"), {"apps": []})

    def test_its_tests(self):
        self.assertEqual(self.plan(set(), "--tests", "mcp-brasil"), {"extras": [{"name": "MCP Brasil", "folder": "extras/mcp-brasil"}], "unit": [], "visual": [], "browsers": [], "coverage": []})
        everything = self.plan(set(), "--tests", "all")
        self.assertEqual((len(everything["extras"]), {j["app"] for j in everything["unit"]}), (1, set(ci_plan.NAMES)))
        self.assertEqual(self.plan(set(), "--tests", "correria")["extras"], [])

    def test_every_folder_of_the_release_has_what_the_action_builds(self):
        for app in [*ci_plan.NAMES, *ci_plan.EXTRAS]:
            for name in ("config.yaml", "Dockerfile", "apparmor.txt", "CHANGELOG.md", "DOCS.md", "icon.png", "logo.png"):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, ci_plan.folder(app), name)), f"{app}: {name}")


if __name__ == "__main__":
    unittest.main()
