"""Toda variável que uma tela usa sem uma de reserva, var(--x), existe no módulo dela. O navegador não avisa da que falta: joga a linha fora, e a letra fica
na cor de quem está em volta ou o contorno some. Aconteceu com um nome de outro módulo (a --accent no InventarIA, a --ink no GerencIA)."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "shared/manifest.json").read_text(encoding="utf-8"))["files"]
IN_PYTHON, IN_LIT = ("correria", "economia", "gerencia", "inventaria", "odisseia"), ("cronologia", "memoria", "resolvia")
COMMENT = re.compile(r"/\*.*?\*/", re.S)
USED = re.compile(r"var\(\s*(--[\w-]+)\s*\)")
BY_CODE = {"--op", "--c", "--ci", "--cs"}  # a da abertura (shared/opening/) e a cor de uma pessoa ou lista, que o colorVars monta com o nome em pedaços
DEFINED = re.compile(r"(?<![\w(-])(--[\w-]+)\s*:|[\"'`](--[\w-]+)[\"'`]\s*[,:]")  # no CSS, num style="…", num setProperty("--x", …) ou num { "--x": … }


def sources(app):
    """{caminho: o texto} do que faz a tela do módulo: as partes dele e as de shared/ que ele leva."""
    base = ROOT / "apps" / app / ("web" if app in IN_PYTHON else "frontend/src")
    files = [f for f in base.rglob("*") if f.suffix in (".css", ".js", ".html") and not {"shared", "vendor"} & set(f.relative_to(base).parts)]
    files += [ROOT / "shared" / folder / name for folder in ("web", "web/parts", "lit") for name, apps in MANIFEST[folder].items() if app in apps and name.endswith((".js", ".css"))]
    out = {f.relative_to(ROOT).as_posix(): f.read_text(encoding="utf-8") for f in files}
    if app in IN_LIT:
        out["page.html"] = (ROOT / "apps" / app / "frontend/page.html").read_text(encoding="utf-8")
    else:  # o common.css tem partes de cada módulo: só as deste
        parts = re.split(r"(?m)^(?=/\* apps: )", (ROOT / "shared/web/parts/common.css").read_text(encoding="utf-8"))
        out["shared/web/parts/common.css"] = "".join(p for p in parts if (m := re.match(r"/\* apps: ([\w ]+?) ?\*/", p)) and app in m[1].split())
    return {name: COMMENT.sub("", text) for name, text in out.items()}


class CssVariables(unittest.TestCase):
    def test_every_variable_of_a_screen_exists_in_its_module(self):
        for app in IN_PYTHON + IN_LIT:
            with self.subTest(app):
                parts = sources(app)
                defined = {a or b for text in parts.values() for a, b in DEFINED.findall(text)}
                self.assertGreater(len(defined), 40)
                self.assertEqual(sorted({f"{name}: {v}" for name, text in parts.items() for v in USED.findall(text) if v not in defined | BY_CODE}), [])


if __name__ == "__main__":
    unittest.main()
