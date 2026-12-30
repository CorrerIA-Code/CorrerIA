"""Os ícones dos oito módulos vêm de um conjunto só, o shared/icons/icon-set.js: todo nome citado existe, e nenhum fica sem uso."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import join_web

LIT = ("resolvia", "cronologia", "memoria")
SOURCES = ("apps/*/web/**/*.js", "apps/*/web/**/*.html", "apps/*/frontend/src/**/*.js", "shared/lit/**/*.js", "shared/web/parts/*.js")


def screens():
    """O código das telas como foi escrito, sem as cópias de shared/."""
    paths = {p for pattern in SOURCES for p in ROOT.glob(pattern)}
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in paths if not re.search(r"apps[\\/]\w+[\\/](web|frontend[\\/]src)[\\/](shared|vendor)[\\/]", str(p))}


def cited(text):
    """Os nomes do conjunto que um arquivo cita: icons.TRASH no JavaScript, {{icon trash}} no HTML."""
    return {n.lower().replace("_", "-") for n in re.findall(r"\bicons\.([A-Z][A-Z0-9_]*)", text)} | set(re.findall(r"\{\{icon ([\w-]+)\}\}", text))


class IconSet(unittest.TestCase):
    def test_every_name_exists_and_none_is_left_over(self):
        manual = json.loads((ROOT / "docs" / "icons.json").read_text(encoding="utf-8"))["icons"]
        used = {name for text in screens().values() for name in cited(text)} | set(manual)
        self.assertEqual(sorted(used ^ set(join_web.icons())), [], "um nome que não existe, ou um desenho que ninguém usa: apague")

    def test_one_drawing_per_line_and_no_drawing_twice(self):
        source = (ROOT / "shared" / "icons" / "icon-set.js").read_text(encoding="utf-8")
        drawings = join_web.icons()
        self.assertEqual(source.count("export const "), len(drawings), "um por linha, no formato que o Python lê")
        self.assertEqual(len(set(drawings.values())), len(drawings), "o mesmo desenho com dois nomes")
        self.assertEqual([n for n, d in drawings.items() if not re.fullmatch(r"(<(path|circle|rect|line|ellipse|polyline|polygon) [^<>]+/>)+", d)], [])

    def test_the_eight_modules_receive_it(self):
        apps = json.loads((ROOT / "shared" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(apps["files"]["icons"]["icon-set.js"]), 8)
        self.assertEqual({apps["folders"]["icons"][a] for a in LIT}, {"frontend/src/shared"})


if __name__ == "__main__":
    unittest.main()
