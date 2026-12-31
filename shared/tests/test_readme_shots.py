"""As capturas dos README (apps/<app>/tools/readme_shots.py): cada classe que o programa procura na tela ainda existe no código dela. Sem isto, uma troca de nomes no CSS
só aparecia no dia de refazer as imagens."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASKS = {"click", "wait_for_selector", "locator", "scroll_until", "fill"}


def classes(source):
    """As classes dos seletores: .ch-msg.ai-mark, .tab-row [data-v=…]; não o que está entre aspas nem o texto do has-text."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in ASKS:
            for arg in node.args:
                text = "".join(part.value for part in getattr(arg, "values", [arg]) if isinstance(part, ast.Constant) and isinstance(part.value, str))
                found.update(re.findall(r"\.([a-z][\w-]*)", re.sub(r"\"[^\"]*\"|'[^']*'|text=.*|\([^)]*\)", " ", text)))
    return found


class ReadmeShots(unittest.TestCase):
    def test_a_tela_ainda_tem_o_que_as_capturas_procuram(self):
        programs = sorted(ROOT.glob("apps/*/tools/readme_shots.py"))
        self.assertEqual(len(programs), 8)
        for program in programs:
            app = program.parents[1]
            files = [f for folder in (app / "web", app / "frontend" / "src", ROOT / "shared" / "web", ROOT / "shared" / "lit", ROOT / "shared" / "browser") for f in folder.rglob("*") if f.suffix in (".js", ".html")]
            code = "\n".join(f.read_text(encoding="utf-8") for f in files if "vendor" not in f.parts)
            wanted = classes(program.read_text(encoding="utf-8"))
            with self.subTest(app.name):
                self.assertTrue(wanted)
                self.assertEqual(sorted(c for c in wanted if not re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", code)), [])


if __name__ == "__main__":
    unittest.main()
