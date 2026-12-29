"""A borda de um campo se vê: 3 de contraste com o cartão e com o fundo, no claro e no escuro, nos oito módulos. E o verde das letras do CorrerIA, 4,5."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
THEMES = {"light": ("#ffffff", "#fafafa"), "dark": ("#1c1c1c", "#111111")}  # o cartão e o fundo, sem o tema do Home Assistant
SHEETS = {**{app: (f"apps/{app}/web/styles/base.css", ink) for app, ink in (("correria", "text"), ("gerencia", "text"), ("odisseia", "text"), ("inventaria", "ink"), ("economia", "ink"))},
          **{app: (f"apps/{app}/frontend/src/styles/theme.js", "rv-text") for app in ("resolvia", "cronologia", "memoria")}}


def channels(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(rgb):
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def blocks(css):
    """Cada bloco que diz a borda do campo: {tema: [(quanto do cartão, a cor do texto do tema)]}."""
    out = {"light": [], "dark": []}
    for body in re.findall(r"\{([^{}]*)\}", re.sub(r"/\*.*?\*/|\$\{[^}]*\}", "", css, flags=re.S)):
        share = re.search(r"--(?:rv-)?field-line: ?color-mix\(in srgb, ?var\(--[\w-]+\) (\d+)%", body)
        if share:
            out["dark" if "-dark" in body else "light"].append((int(share[1]) / 100, body))
    return out


class FieldLine(unittest.TestCase):
    def test_every_module_in_both_themes(self):
        for app, (path, ink) in SHEETS.items():
            found = blocks((ROOT / path).read_text(encoding="utf-8"))
            for theme, (card, page) in THEMES.items():
                self.assertTrue(found[theme], (app, theme))
                for share, body in found[theme]:
                    text = re.search(rf"--{ink}: ?(#\w{{6}})", body)
                    self.assertTrue(text, (app, theme, "a cor do texto fica no mesmo bloco"))
                    line = [round(c * share + t * (1 - share)) for c, t in zip(channels(card), channels(text[1]), strict=True)]
                    for behind in (card, page):
                        with self.subTest(app=app, theme=theme, behind=behind):
                            self.assertGreaterEqual(contrast(line, channels(behind)), 3)

    def test_the_green_letters_of_correria(self):
        css = (ROOT / SHEETS["correria"][0]).read_text(encoding="utf-8")
        light = css[css.index('data-theme="light"'):]
        self.assertGreaterEqual(contrast(channels(re.search(r"--good: (#\w{6})", light)[1]), channels(THEMES["light"][1])), 4.5)


if __name__ == "__main__":
    unittest.main()
