"""A borda de um campo se vê: 3 de contraste com o cartão e com o fundo, no claro e no escuro, nos oito módulos. E o verde das letras, 4,5."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
THEMES = {"light": ("#ffffff", "#fafafa"), "dark": ("#1c1c1c", "#111111")}  # o cartão e o fundo, sem o tema do Home Assistant
TONES = (ROOT / "shared/web/parts/common.css").read_text(encoding="utf-8")  # o texto dos dois temas; os três em Lit têm o mesmo, no tones.js
SHEETS = {**{app: f"apps/{app}/web/styles/base.css" for app in ("correria", "gerencia", "odisseia", "inventaria", "economia")}, "os três em Lit": "shared/lit/styles/tones.js"}


def channels(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(rgb):
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def blocks(css):
    """Quanto do cartão entra na borda do campo, em cada bloco que diz a dela: {tema: [parte]}."""
    out = {"light": [], "dark": []}
    for body in re.findall(r"\{([^{}]*)\}", re.sub(r"/\*.*?\*/|\$\{[^}]*\}", "", css, flags=re.S)):
        share = re.search(r"--(?:rv-)?field-line: ?color-mix\(in srgb, ?var\(--[\w-]+\) (\d+)%", body)
        if share:
            out["dark" if re.search(r"var\(--[\w-]*dark", body) else "light"].append(int(share[1]) / 100)
    return out


class FieldLine(unittest.TestCase):
    def test_every_module_in_both_themes(self):
        for app, path in SHEETS.items():
            found = blocks((ROOT / path).read_text(encoding="utf-8"))
            for theme, (card, page) in THEMES.items():
                self.assertTrue(found[theme], (app, theme))
                text = channels(re.search(rf"--{theme}-text: (#\w{{6}})", TONES)[1])
                for share in found[theme]:
                    line = [round(c * share + t * (1 - share)) for c, t in zip(channels(card), text, strict=True)]
                    for behind in (card, page):
                        with self.subTest(app=app, theme=theme, behind=behind):
                            self.assertGreaterEqual(contrast(line, channels(behind)), 3)

    def test_the_green_letters(self):
        self.assertGreaterEqual(contrast(channels(re.search(r"--light-good: (#\w{6})", TONES)[1]), channels(THEMES["light"][1])), 4.5)


if __name__ == "__main__":
    unittest.main()
