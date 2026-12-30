"""O lembrete da versão nova do MCP: as páginas oficiais e o código do CorrerIA, de mentira e de verdade."""
import contextlib
import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import mcp_versions as mcp  # noqa: E402
import update  # noqa: E402

MINE = {"ai/mcp.py": 'X = 1\nVERSOES = ("2025-11-25", "2025-06-18")\n', "integrations/mcp_client.py": 'VERSAO_MCP = "2025-11-25"\n', "ai/chat_app.html": "protocolVersion: '2026-01-26' })"}
SPEC = "* **Draft**: in-progress.\n\nThe **current** protocol version is [**{}**](https://exemplo.org/{}.md).\n"


class McpVersionsTest(unittest.TestCase):
    def setUp(self):
        self.pages = {mcp.SPEC: SPEC.format("2025-11-25", "2025-11-25"), mcp.SCREENS: json.dumps([{"name": "2026-01-26"}, {"name": "draft"}, {"name": "2026-05-01-RC"}]),
                      **{mcp.CODE.format(file): text for file, text in MINE.items()}}

    def run_it(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return update.WEEKLY[update.MCP]("", "2026-12-30", True, review=lambda _folder, _today: mcp.review(self.pages.__getitem__))

    def test_nothing_new(self):
        self.assertEqual(self.run_it(), ([], [], ""), "rascunho e candidata não contam")

    def test_one_issue_for_each_new_version(self):
        self.pages[mcp.SPEC] = SPEC.format("2026-07-28", "2026-07-28")
        found = self.run_it()[0]
        self.assertEqual([(x["mark"], x["title"]) for x in found], [("mcp spec 2026-07-28", "MCP: saiu a especificação de 2026-07-28")])
        self.assertIn("https://modelcontextprotocol.io/specification/2026-07-28/changelog", found[0]["body"])
        self.assertIn("2025-11-25 em `apps/correria/app/integrations/mcp_client.py`", found[0]["body"])
        self.pages[mcp.SCREENS] = json.dumps([{"name": "2026-01-26"}, {"name": "2026-09-01"}])
        self.assertEqual([x["mark"] for x in self.run_it()[0]], ["mcp spec 2026-07-28", "mcp screens 2026-09-01"])
        self.pages[mcp.CODE.format("ai/mcp.py")] = 'VERSOES = ("2026-07-28", "2025-11-25")\n'
        self.pages[mcp.CODE.format("integrations/mcp_client.py")] = 'VERSAO_MCP = "2026-07-28"\n'
        self.assertEqual([x["mark"] for x in self.run_it()[0]], ["mcp screens 2026-09-01"], "o código já fala a nova")

    def test_a_page_that_changed(self):
        for page, text in ((mcp.SPEC, "Nada aqui"), (mcp.SPEC, SPEC.format("2026-07-28-RC", "x")), (mcp.SCREENS, "{}"), (mcp.SCREENS, "[]"), (mcp.SCREENS, "x"), (mcp.CODE.format("ai/mcp.py"), "x")):
            self.setUp()
            self.pages[page] = text
            with self.subTest(page=page, text=text):
                found = self.run_it()[0]
                self.assertEqual((len(found), found[0]["title"]), (1, "Versões do MCP: não entendi a página"))

    def test_it_reads_the_code_of_today(self):
        """O robô lê o repositório público: se um destes nomes mudar no código, ele deixa de achar a versão."""
        def here(url):
            with open(os.path.join(ROOT, "apps", "correria", "app", *url.removeprefix(mcp.CODE.format("")).split("/")), encoding="utf-8") as f:
                return f.read()
        self.assertEqual(set(mcp.ours(here)), {"spec", "client", "screens"})
        self.assertTrue(all(fetch.allowed(url) for url in self.pages))


if __name__ == "__main__":
    unittest.main()
