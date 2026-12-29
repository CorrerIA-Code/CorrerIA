"""O DESIGN.md diz as mesmas cores e medidas do código: quem muda uma, muda a outra."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = ["Overview", "Colors", "Typography", "Layout", "Elevation & Depth", "Shapes", "Motion & Micro-interaction", "Voice & Content Strategy", "Components", "Do's and Don'ts"]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class DesignMd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.tokens, cls.prose = read("DESIGN.md").split("---\n", 2)

    def value(self, name, group=""):
        block = re.search(rf"^  {group}:\n((?:    .+\n)+)", self.tokens, re.M)[1] if group else self.tokens
        return re.search(rf'^ +{name}: "?([^"\n]+?)"?$', block, re.M)[1].lower()

    def test_the_sections_in_the_order_of_the_format(self):
        self.assertEqual(re.findall(r"^## (.+)$", self.prose, re.M), SECTIONS)

    def test_the_twelve_colors_of_the_palette(self):
        palette = {name: fill.lower() for name, fill in re.findall(r"\['(\w+)', '[^']+', '(#\w{6})'", read("shared/web/parts/palette.js"))}
        self.assertEqual(len(palette), 12)
        self.assertEqual({name: self.value(name, "accent") for name in palette}, palette)

    def test_light_and_dark(self):
        css = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "apps/correria/web/styles").glob("*.css"))).lower()
        for theme in ("light", "dark"):
            for token, name in (("background", rf"--bg: var\(--ha-bg-{theme}, "), ("surface", rf"--card: var\(--ha-card-{theme}, "), ("text", "--text: "), ("text-secondary", "--text-2: "),
                                ("muted", "--muted: "), ("danger", "--danger: "), ("good", "--good: ")):
                with self.subTest(theme=theme, token=token):
                    self.assertRegex(css, name + self.value(token, theme))

    def test_the_two_action_colors_and_the_corners(self):
        css = read("shared/web/parts/common.css") + "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "apps/correria/web/styles").glob("*.css")))
        for color in ("primary", "new"):
            self.assertIn(self.value(color), css.lower())
        self.assertIn(f"--r-card: {self.value('card')}", css)
        self.assertIn(f"--r-ctl: {self.value('control')}", css)

    def test_the_type_scale_is_the_one_of_the_skill(self):
        skill = read(".claude/skills/ui-standards/SKILL.md")
        scale = {int(n) for n in re.findall(r"(?:^|· |\n)(\d\d) (?=[^\n·]*)", skill[skill.index("**A escala das letras**"):skill.index("## Proibido")])}
        used = {int(n) for n in re.findall(r"fontSize: (\d+)px", self.tokens)}
        self.assertTrue(used)
        self.assertEqual(used - scale - {34}, set())

    def test_every_file_it_points_to_exists(self):
        for path in re.findall(r"`@([^`#]+)", self.prose):
            self.assertTrue((ROOT / path).is_file(), path)


if __name__ == "__main__":
    unittest.main()
