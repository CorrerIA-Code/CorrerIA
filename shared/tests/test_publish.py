"""O tools/publish.py: o que ele recusa antes de mandar, o que diz quando uma parte falha e a linha do fim. O GitHub e o git são de mentira."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import publish as P  # noqa: E402

COMMIT, OLD = "a" * 40, "b" * 40


class Git:
    """O git: o que cada comando responde e o que foi mandado."""

    def __init__(self, **said):
        self.said = {"status": "", "rev-parse HEAD": COMMIT, "rev-parse origin/main": OLD, "rev-parse --abbrev-ref HEAD": "meu-ramo", "diff": "", "ls-remote": "", **{k.replace("_", "-"): v for k, v in said.items()}}
        self.refuses, self.pushed = (), []

    def __call__(self, *args):
        line = " ".join(args)
        if args[0] == "push":
            self.pushed.append(args[-1])
        if args[0] == "show":
            out = f'version: "{"1.2.4" if COMMIT in args[1] and "/inventaria/" in args[1] else "1.2.3"}"\n'
        else:
            out = next((v for k, v in self.said.items() if line.startswith(k)), "")
        return mock.Mock(stdout=out, returncode=int(any(line.startswith(x) for x in self.refuses)))


class Publishing(unittest.TestCase):
    def setUp(self):
        self.git, self.asked, self.missing = Git(), [], []
        self.parts = [[("Tests / InventarIA", None)], [("Tests / InventarIA", "success"), ("One image", "success")]]  # a cada pergunta, a seguinte; a última fica
        self.silent, self.attempt, self.notes = 0, 1, []
        for name, value in (("git", lambda *a: self.git(*a)), ("api", self.api)):
            p = mock.patch.object(P, name, value)
            p.start()
            self.addCleanup(p.stop)
        for p in (mock.patch.object(P.time, "sleep", lambda s: None), mock.patch.object(P.together, "main", lambda a: 0), mock.patch.object(P.ci_plan, "images", lambda: self.missing)):
            p.start()
            self.addCleanup(p.stop)

    def api(self, path, body=None, method=""):
        self.asked.append((method, path.split("?")[0]))
        if path == "pulls":
            self.pull = body
            return {"html_url": "https://exemplo.org/pull/7"}
        if path.startswith("actions/workflows/release.yml/runs"):
            return {"workflow_runs": [{"head_sha": COMMIT}, {"head_sha": OLD}]}
        if path.startswith("actions/runs?"):
            return {"workflow_runs": [{"id": 5, "head_branch": "release", "event": "push", "path": ".github/workflows/release.yml"},
                                      {"id": 6, "head_branch": "meu-ramo", "event": "pull_request", "path": ".github/workflows/tests.yml"}]}
        if self.silent and "runs/5" in path:
            self.silent -= 1
            return None
        if path.endswith("/annotations"):
            return [{"message": m} for m in self.notes]
        if path.endswith("/rerun-failed-jobs"):
            self.attempt, self.parts = 2, self.second
            return {}
        now = self.parts[0]
        if "/jobs" in path:
            self.parts = self.parts[1:] or self.parts
            return {"total_count": len(now), "jobs": [{"id": i, "name": n, "conclusion": c} for i, (n, c) in enumerate(now)]}
        done = all(c for _, c in now)
        return {"status": "completed" if done else "in_progress", "conclusion": "success" if done else None, "run_attempt": self.attempt}

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = P.main(list(args))
        return code, out.getvalue().strip()

    def test_it_sends_waits_and_says_it_in_one_line(self):
        code, line = self.run_it()
        self.assertEqual((code, self.git.pushed), (0, ["HEAD:refs/heads/release"]))
        self.assertRegex(line, r"^PUBLICADO em \d+ min, 2 partes: InventarIA 1\.2\.4\. O main está em aaaaaaaaa\.$")
        self.assertNotIn(("POST", "actions/runs/6/cancel"), self.asked, "sem abrir PR, não mexe nos testes dele")

    def test_with_a_pull_request_the_repeated_tests_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            file = os.path.join(folder, "pr.md")
            with open(file, "w", encoding="utf-8") as f:
                f.write("# O título\n\nO texto do PR.\n")
            code, line = self.run_it("--pr", file)
        self.assertEqual((code, self.git.pushed), (0, ["HEAD:refs/heads/meu-ramo", "HEAD:refs/heads/release"]))
        self.assertEqual(self.pull, {"title": "O título", "head": "meu-ramo", "base": "main", "body": "O texto do PR."})
        self.assertIn(("POST", "actions/runs/6/cancel"), self.asked)
        self.assertNotIn(("POST", "actions/runs/5/cancel"), self.asked, "a publicação segue")
        self.assertTrue(line.endswith("https://exemplo.org/pull/7"))

    def test_what_would_stop_halfway_is_refused_before_sending(self):
        for said, refuses, why in (({"status": " M x.py"}, (), "sem commit"), ({"rev-parse origin/main": COMMIT}, (), "já está no main"), ({}, ("merge-base",), "o main andou"),
                                   ({"diff": ".github/workflows/release.yml"}, (), "muda uma ação"), ({"ls-remote": "x refs/heads/release"}, (), "outra publicação"), ({}, ("fetch",), "não respondeu")):
            self.git = Git()
            self.git.said.update(said)
            self.git.refuses = refuses
            code, line = self.run_it()
            self.assertEqual((code, self.git.pushed), (1, []), why)
            self.assertTrue(line.startswith("NÃO PUBLICADO: ") and why in line, line)
        self.git = Git()
        with mock.patch.object(P.together, "main", lambda a: 1):
            self.assertEqual((self.run_it()[0], self.git.pushed), (1, []), "falta a versão, o teste ou o manual")

    def test_the_first_part_that_fails_ends_the_wait_and_gives_its_name(self):
        self.parts = [[("Tests / GerencIA, part 2", "failure"), ("Tests / ResolvIA", "cancelled"), ("Tests / MemorIA", None)]]
        code, line = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("falhou: Tests / GerencIA, part 2. O motivo: python3 tools/ci_failures.py 5", line)
        self.assertNotIn("rerun", str(self.asked), "ele nunca repete sozinho")

    def test_a_machine_that_froze_gets_one_more_try(self):
        stuck = [("Tests / InventarIA, part 3, screens", "cancelled"), ("Tests / MemorIA", "success")]
        self.notes = ["The job has exceeded the maximum execution time of 42m0s"]
        self.parts = [[stuck[0], ("Tests / MemorIA", None)], stuck]
        self.second = [[("Tests / InventarIA, part 3, screens", None)], [("Tests / InventarIA, part 3, screens", "success")]]
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(str(self.asked).count("rerun-failed-jobs"), 1, "só depois que a rodada acabou, e uma vez")
        self.attempt, self.asked, self.parts, self.second = 1, [], [stuck], [stuck]
        code, line = self.run_it()
        self.assertEqual((code, str(self.asked).count("rerun-failed-jobs")), (1, 1), "travou duas vezes: não é a máquina")
        self.assertIn("falhou: Tests / InventarIA, part 3, screens", line)

    def test_what_a_person_stopped_or_a_test_broke_is_not_tried_again(self):
        self.parts = [[("Tests / InventarIA", "cancelled")]]
        self.assertEqual(self.run_it()[0], 1, "alguém cancelou")
        self.notes, self.parts = ["The job has exceeded the maximum execution time of 42m0s"], [[("Tests / InventarIA", "cancelled"), ("Tests / GerencIA", "failure")]]
        self.assertEqual(self.run_it()[0], 1)
        self.assertNotIn("rerun", str(self.asked))

    def test_a_silence_is_waited_out_but_not_forever(self):
        self.silent = 8
        self.assertEqual(self.run_it()[0], 0)
        self.parts, self.silent = [[("Tests / InventarIA", None)]], 999
        code, line = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("parou de responder", line)

    def test_passing_is_not_enough(self):
        self.missing = [{"name": "InventarIA"}]
        self.assertIn("ainda não baixa: InventarIA", self.run_it()[1])
        self.git.refuses = ("merge-base --is-ancestor " + COMMIT,)
        self.assertIn("o main não andou", self.run_it()[1])

    def test_watch_only_waits(self):
        code, line = self.run_it("--watch")
        self.assertEqual((code, self.git.pushed), (0, []))
        self.assertRegex(line, r"^PUBLICADO .+ InventarIA 1\.2\.4\.", "o main já andou: compara com a publicação de antes")


if __name__ == "__main__":
    unittest.main()
