"""Os programas da linha de comando: toda opção lida existe. O nome da opção e o do código se separam numa troca de nomes, e só quem roda o programa descobria."""
import ast
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def missing_options(source):
    """As opções que o programa lê do parse_args e nenhum add_argument cria."""
    tree, given, holders = ast.parse(source), set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument":
            flags = [x.value for x in n.args if isinstance(x, ast.Constant)]
            named = next((k.value.value for k in n.keywords if k.arg == "dest"), None)
            given.add(named or next((f for f in flags if f.startswith("--")), flags[0]).lstrip("-").replace("-", "_"))
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "parse_args":
            holders |= {x.id for x in n.targets if isinstance(x, ast.Name)}
    return sorted({n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in holders} - given)


class Options(unittest.TestCase):
    def test_every_option_that_is_read_exists(self):
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.py"], capture_output=True, text=True, encoding="utf-8", check=True).stdout.split()
        programs = {f: (ROOT / f).read_text(encoding="utf-8") for f in files}
        programs = {f: s for f, s in programs.items() if "parse_args" in s}
        self.assertGreater(len(programs), 5)
        self.assertEqual({f: bad for f, s in programs.items() if (bad := missing_options(s))}, {})

    def test_what_it_finds(self):
        self.assertEqual(missing_options("a = p.parse_args()\np.add_argument('--juntar')\np.add_argument('--min', dest='least')\nprint(a.join, a.juntar, a.least)"), ["join"])


class Runners(unittest.TestCase):
    def test_the_class_a_run_sh_asks_for_exists(self):
        """O `run.sh <teste>` monta o nome inteiro do teste: a classe que mudou de nome só aparecia para quem pedia um teste só."""
        named = [(f, *m) for f in ROOT.glob("apps/*/tests/**/run.sh") for m in re.findall(r"\btests\.(\w+)\.([A-Z]\w*)\.", f.read_text(encoding="utf-8"))]
        self.assertTrue(named)
        for file, module, name in named:
            app = ROOT / Path(*file.relative_to(ROOT).parts[:2])
            classes = re.findall(r"(?m)^class (\w+)\(", (app / "tests" / f"{module}.py").read_text(encoding="utf-8"))
            self.assertIn(name, classes, file.relative_to(ROOT))


if __name__ == "__main__":
    unittest.main()
