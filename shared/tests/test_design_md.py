"""O DESIGN.md diz as mesmas cores e medidas do código dos oito módulos: quem muda uma, muda a outra."""
import functools
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = ["Overview", "Colors", "Typography", "Layout", "Elevation & Depth", "Shapes", "Motion & Micro-interaction", "Voice & Content Strategy", "Components", "Do's and Don'ts"]
TONES = {"text": "text", "text-secondary": "text-2", "muted": "muted", "danger": "danger", "good": "good"}  # o nome no DESIGN.md e o de shared/web/parts/common.css
SAME = {tone: tone for tone in TONES.values()}
# o nome que cada módulo dá a cada tom; o EconomIA não tem a cor secundária
WEB = {"correria": SAME, "gerencia": SAME, "odisseia": SAME, "inventaria": {**SAME, "text": "ink", "text-2": "ink-2", "good": "ok"},
       "economia": {"text": "ink", "muted": "muted", "danger": "deal", "good": "ok"}}
LIT = {"text": "rv-text", "text-2": "rv-text-2", "muted": "rv-muted", "danger": "rv-late", "good": "rv-ok"}
LIT_APPS = ("resolvia", "cronologia", "memoria")
# o que tem outro tom de propósito: (o módulo, a variável, o valor) e o porquê
ON_PURPOSE = {("inventaria", "ink", "#000"): "a folha impressa", ("inventaria", "ink-2", "#222"): "a folha impressa", ("inventaria", "muted", "#555"): "a folha impressa",
              ("gerencia", "muted", "var(--text-2)"): "a linha marcada do Caixa, no fundo da cor do app: o cinza não se lia",
              ("cronologia", "rv-muted", "var(--rv-text-2)"): "a linha do que acontece agora, no fundo da cor do calendário: o cinza não se lia"}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


@functools.cache
def sheets(app):
    """As linhas de CSS só do módulo que têm uma variável: o das telas em Lit mora nos .js, e as cópias de shared/ ficam de fora."""
    folder = ROOT / "apps" / app / ("web" if app in WEB else "frontend/src")
    files = [p for p in sorted(folder.rglob("*.*")) if p.suffix in (".css", ".js") and not {"shared", "vendor"} & set(p.relative_to(folder).parts)]
    css = re.sub(r"/\*.*?\*/", "", "\n".join(p.read_text(encoding="utf-8") for p in files), flags=re.S)
    return "\n".join(line for line in css.splitlines() if "--" in line)


def declared(css, name):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return {value.strip().lower() for value in re.findall(rf"(?<![\w-])--{name}: ?([^;}}]+)", css)}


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
        for path in ("shared/lit/basics.js", "apps/inventaria/web/styles/base.css", "apps/economia/web/styles/base.css"):
            with self.subTest(path=path):
                self.assertEqual({fill for fill in palette.values() if fill not in read(path).lower()}, set())

    def test_the_tones_live_in_one_place_for_each_kind_of_screen(self):
        web, lit = read("shared/web/parts/common.css"), read("shared/lit/styles/tones.js").split(":host([dark])")
        for theme, block in zip(("light", "dark"), lit, strict=True):
            for token, tone in TONES.items():
                with self.subTest(theme=theme, token=token):
                    self.assertEqual(declared(web, f"{theme}-{tone}"), {self.value(token, theme)})
                    self.assertEqual(declared(block, LIT[tone]), {self.value(token, theme)})

    def test_every_module_uses_those_tones(self):
        used = set()
        for app, names in WEB.items():
            css = sheets(app)
            for tone, name in names.items():
                with self.subTest(app=app, tone=tone):
                    special = {value for value in declared(css, name) if (app, name, value) in ON_PURPOSE}
                    used |= {(app, name, value) for value in special}
                    self.assertEqual(declared(css, name) - special, {f"var(--light-{tone})", f"var(--dark-{tone})"})
        for app in LIT_APPS:
            with self.subTest(app=app):
                self.assertIn("tonesStyles,", read(f"apps/{app}/frontend/src/styles/index.js"))
                own = {(app, name, value) for name in LIT.values() for value in declared(sheets(app), name)}
                used |= own
                self.assertEqual(own - set(ON_PURPOSE), set())
        self.assertEqual(used, set(ON_PURPOSE), "o que não existe mais sai da lista")

    def test_the_ground_the_lines_and_the_corners_of_every_module(self):
        for app in (*WEB, *LIT_APPS):
            css = sheets(app) if app in WEB else sheets(app) + read("shared/lit/styles/tones.js")
            for theme in ("light", "dark"):
                for token, name in (("background", "bg"), ("surface", "card")):
                    with self.subTest(app=app, theme=theme, token=token):
                        self.assertEqual(set(re.findall(rf"var\(--ha-{name}-{theme}, ?(#\w+)\)", css.lower())), {self.value(token, theme)})
            with self.subTest(app=app):
                lines = {name: {share for value in declared(css, name) for share in re.findall(r"(\d+)%", value)} for name in ("line", "line-2", "rv-line", "rv-line-strong")}
                self.assertLessEqual(lines["line"] | lines["rv-line"], {"91"})
                self.assertLessEqual(lines["line-2"] | lines["rv-line-strong"], {"81"})
                self.assertEqual(declared(css, "(?:rv-)?r-card"), {self.value("card")})
                self.assertEqual(declared(css, "(?:(?:rv-)?r-ctl|r)"), {self.value("control")})

    def test_the_two_action_colors(self):
        for color, name in (("primary", "action"), ("new", "new")):
            for app in (*WEB, *LIT_APPS):
                css = sheets(app) + read("shared/lit/unsaved-changes.js") + read("shared/web/parts/common.css")
                with self.subTest(app=app, color=color):
                    found = {value.lower() for value in re.findall(rf"var\(--{name}, ?(#\w+)\)", css)} | {v for v in declared(css, name) if v.startswith("#")}
                    self.assertEqual(found, {self.value(color)})

    def test_the_type_scale_is_the_one_of_the_skill(self):
        skill = read(".agents/skills/ui-standards/SKILL.md")
        scale = {int(n) for n in re.findall(r"(?:^|· |\n)(\d\d) (?=[^\n·]*)", skill[skill.index("**A escala das letras**"):skill.index("## Proibido")])}
        used = {int(n) for n in re.findall(r"fontSize: (\d+)px", self.tokens)}
        self.assertTrue(used)
        self.assertEqual(used - scale - {34}, set())

    def test_every_file_it_points_to_exists(self):
        for path in re.findall(r"`@([^`#]+)", self.prose):
            self.assertTrue((ROOT / path).is_file(), path)


if __name__ == "__main__":
    unittest.main()
