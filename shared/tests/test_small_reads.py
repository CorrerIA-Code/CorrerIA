"""Ler pouco: o tools/peek.py nunca devolve demais e diz o que ficou de fora, e a trava do Claude Code e do Antigravity (.agents/hooks/read-in-parts.mjs) barra a leitura e a
procura grandes e deixa passar as pequenas."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import peek as P  # noqa: E402

LONG = "function long() {\n" + "".join(f"  step({n});\n" for n in range(300)) + "  freight();\n}\n"


class Peek(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        for name, text in {"apps/x/a.js": "// O alto.\nconst FREIGHT = 1;\n\n// O preço.\nfunction price() {\n  return 2;\n}\n\n// A entrega.\nfunction delivery() {\n  return FREIGHT;\n}\n",
                           "apps/x/long.js": LONG, "apps/x/tests/a.test.mjs": "freight();\n", **{f"apps/y/f{n}.js": "freight();\n" * 9 for n in range(20)}}.items():
            path = os.path.join(self.root, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        every = sorted(os.path.relpath(os.path.join(d, f), self.root).replace(os.sep, "/") for d, _, fs in os.walk(self.root) for f in fs)
        for p in (mock.patch.object(P, "ROOT", self.root), mock.patch.object(P.code_map, "ROOT", self.root), mock.patch.object(P.code_map, "files", lambda area: [f for f in every if f.startswith(area)])):
            p.start()
            self.addCleanup(p.stop)

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = P.main(list(args))
        return code, out.getvalue()

    def test_a_folder_says_where_and_never_everything(self):
        code, out = self.run_it("apps/x", "freight")
        self.assertEqual((code, "a.test.mjs" in out), (0, False))
        self.assertIn("apps/x/a.js (2)\n  2: const FREIGHT = 1;\n", out)
        self.assertIn("a.test.mjs (1)", self.run_it("--tests", "apps/x", "freight")[1])
        out = self.run_it("apps/y", "freight")[1]
        self.assertEqual(out.count(".js (9)"), P.FILES)
        self.assertIn(f"Mais {20 - P.FILES} arquivos", out, "diz quantos ficaram de fora")

    def test_a_wide_folder_is_refused(self):
        for place in ("apps", ".", "shared"):
            os.makedirs(os.path.join(self.root, place), exist_ok=True)
            code, out = self.run_it(place, "freight")
            self.assertEqual((code, "Largo demais" in out), (1, True), place)

    def test_a_file_shows_only_the_functions_of_the_subject(self):
        code, out = self.run_it("apps/x/a.js", "return freight")
        self.assertEqual((code, out), (0, "== delivery (9-12)\n9: // A entrega.\n10: function delivery() {\n11:   return FREIGHT;\n12: }\n"))
        self.assertEqual(self.run_it("apps/x/a.js")[1].split("\n")[2:4], ["4-8 price", "9-12 delivery"])
        self.assertEqual(self.run_it("apps/x/a.js", "nada")[0], 1)

    def test_a_long_function_comes_around_what_was_asked(self):
        out = self.run_it("apps/x/long.js", "freight")[1]
        self.assertIn("302:   freight();", out)
        self.assertLess(out.count("\n"), 40)
        out = self.run_it("apps/x/long.js", "1-300")[1]
        self.assertEqual(out.count("step("), P.LINES - 1)
        self.assertIn(f"python3 tools/peek.py apps/x/long.js {P.LINES + 1}-300", out, "o resto sai com o comando que mostra")


class ReadInParts(unittest.TestCase):
    def refused(self, tool, **given):
        r = subprocess.run(["node", os.path.join(ROOT, ".agents", "hooks", "read-in-parts.mjs")], input=json.dumps({"tool_name": tool, "cwd": ROOT, "tool_input": given}), capture_output=True, text=True,
                           encoding="utf-8", check=False)
        self.assertIn(r.returncode, (0, 2), r.stderr)
        return r.returncode == 2

    def test_big_reads_are_refused_and_small_ones_pass(self):
        big = os.path.join(ROOT, "apps", "economia", "web", "screens", "route.js")
        self.assertGreater(os.path.getsize(big), 16 * 1024)
        self.assertTrue(self.refused("Read", file_path=big))
        self.assertTrue(self.refused("Read", file_path=big, limit=2000))
        self.assertFalse(self.refused("Read", file_path=big, limit=300))
        self.assertFalse(self.refused("Read", file_path=os.path.join(ROOT, "tools", "modules.py")))
        self.assertTrue(self.refused("Bash", command="cat apps/economia/web/screens/route.js"))

    def test_a_loose_search_is_refused_and_a_closed_one_passes(self):
        for command in ("grep -rn frete apps/economia", "cd apps && grep -nr 'a b' .", "git grep frete", "rg frete", "grep -R x . | cut -c1-90"):
            self.assertTrue(self.refused("Bash", command=command), command)
        for command in ("grep -rn frete apps/economia | head -n 30", "grep -rl frete apps", "git grep -c frete", "grep -rn x apps > saida.txt", "grep -n frete apps/economia/web/screens/route.js",
                        "git log --grep=x -n 3", "ls | grep -v x", "python3 tools/peek.py apps/economia frete", "git commit -m 'grep' && git push -r origin"):
            self.assertFalse(self.refused("Bash", command=command), command)

    def antigravity(self, name, **args):
        """Como o Antigravity chama: o comando do .agents/hooks.json, rodado de dentro da .agents, com o pedido que a página dele mostra (antigravity.google/docs/hooks)."""
        folder = os.path.join(ROOT, ".agents")
        with open(os.path.join(folder, "hooks.json"), encoding="utf-8") as f:
            (group,) = json.load(f)["small-reads"]["PreToolUse"]
        self.assertTrue(re.fullmatch(group["matcher"], name), name)
        r = subprocess.run(group["hooks"][0]["command"].split(), cwd=folder, capture_output=True, text=True, encoding="utf-8", check=False,
                           input=json.dumps({"toolCall": {"id": "toolu_01", "name": name, "args": args}, "stepIdx": 19, "hookEventName": "PreToolUse", "cwd": ROOT, "workspacePaths": [ROOT]}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), "outra saída, e o Antigravity deixa passar")
        return json.loads(r.stdout)

    def test_the_same_in_antigravity(self):
        big = "apps/economia/web/screens/route.js"
        for name, args in (("read_file", {"Path": os.path.join(ROOT, big)}), ("read_file", {"Path": big}), ("read_file", {"Path": big, "StartLine": 1, "EndLine": 2000}), ("read_file", {"Path": big, "StartLine": 50}),
                           ("run_command", {"CommandLine": f"cat {big}"}), ("run_command", {"CommandLine": "grep -rn frete apps/economia"})):
            with self.subTest(args):
                answer = self.antigravity(name, **args)
                self.assertEqual(answer["decision"], "deny")
                self.assertIn("tools/peek.py", answer["reason"])
                self.assertNotRegex(answer["reason"], r"\blimit\b|\boffset\b", "o nome que ele conhece")
        for name, args in (("read_file", {"Path": big, "StartLine": 900, "EndLine": 1100}), ("read_file", {"Path": "tools/modules.py"}), ("read_file", {}), ("run_command", {"CommandLine": "npm test", "WaitMsBeforeAsync": 5000}),
                           ("run_command", {"CommandLine": "grep -rl frete apps"})):
            with self.subTest(args):
                self.assertEqual(self.antigravity(name, **args), {}, "não aprova no lugar da pessoa")


if __name__ == "__main__":
    unittest.main()
