"""O robô dos programas do Programar (tools/tables/robot/coding_programs.py): o que o ajudante usa de cada um e as ferramentas novas do Claude Code. As fontes são de mentira."""
import contextlib
import io
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import coding_programs as programs  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

TABLE = "# Tools\n\n| Tool | Description |\n| :-- | :-- |\n{}\n\n## Outra parte\n\n| `url` | Yes |\n"


class CodingProgramsTest(unittest.TestCase):
    def setUp(self):
        self.pages = {programs.NPM.format("@anthropic-ai/claude-code"): '{"version": "3.0.0"}', programs.NPM.format("@openai/codex"): '{"version": "1.2.0"}',
                      programs.AGY_RELEASES: json.dumps({"latest": {"cli": {"version": "2.0.0"}}}), programs.TOOLS: TABLE.format("\n".join(f"| `{t}` | Faz algo |" for t in ("Bash", "Edit", "Read")))}
        for _, source, names in programs.SOURCES:
            self.pages[source] = "\n".join(n[1] if isinstance(n, tuple) else n for n in names)

    def run_it(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return update.WEEKLY[update.CODING]("", "2026-12-30", True, review=lambda _folder, _today: programs.review(self.pages.__getitem__))

    def test_nothing_new(self):
        self.assertEqual(self.run_it(), ([], [], ""))
        self.assertTrue(all(fetch.allowed(url) for url in self.pages))

    def test_a_name_that_is_gone(self):
        source = programs.SOURCES[1][1]
        self.pages[source] = self.pages[source].replace("get_usage", "read_usage").replace("skip_behaviors", "")
        found = self.run_it()[0]
        self.assertEqual([x["title"] for x in found], ["Programar: o Claude Code 3.0.0 mudou algo que o ajudante usa"])
        self.assertIn(f"- `get_usage`, em {source}\n- `skip_behaviors`, em", found[0]["body"])

    def test_a_new_tool(self):
        self.pages[programs.TOOLS] = TABLE.format("| `Bash` | a |\n| `Edit` | b |\n| `Read` | c |\n| `Teleport` | d |")
        self.assertEqual([(x["mark"], x["title"]) for x in self.run_it()[0]], [("coding tools Teleport", "Programar: o Claude Code ganhou a ferramenta Teleport")])

    def test_a_page_that_changed(self):
        for page, text in ((programs.TOOLS, "nada"), (programs.AGY_RELEASES, "[]"), (programs.NPM.format("@openai/codex"), "x")):
            self.setUp()
            self.pages[page] = text
            with self.subTest(page):
                self.assertEqual([x["title"] for x in self.run_it()[0]], [f"{update.CODING}: não entendi a página"])

    def test_it_watches_what_the_helper_uses(self):
        """O que está na lista continua no ajudante, e as ferramentas que ele conhece já foram olhadas."""
        helper = ""
        for file in ("coding_helper.py", "coding_permissions.py"):
            with open(os.path.join(ROOT, "apps", "correria", "app", "integrations", file), encoding="utf-8") as f:
                helper += f.read()
        for program, _, names in programs.SOURCES:
            for name in (n[0] if isinstance(n, tuple) else n for n in names):
                self.assertIn(name, helper, program)
        known = re.search(r"(?s)\nCHECKED = .*?\ndef ", helper)[0]
        self.assertLessEqual(set(re.findall(r'"([A-Z][A-Za-z]+)"', known)), programs.SEEN)


if __name__ == "__main__":
    unittest.main()
