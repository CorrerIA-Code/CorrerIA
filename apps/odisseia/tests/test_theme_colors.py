"""O verde, o amarelo e o vermelho dos avisos se leem nos dois temas: 4,5 de contraste no cartão e em cima da faixa da própria cor (o limite de uma
integração), pela conta das cores do styles.css. A régua mede as telas; aqui, também os estados que ela não abre (o limite quase no fim, o limite
estourado)."""
import os, re, unittest
from pathlib import Path

from tests.theme_colors import contrast, mix, theme_colors

CSS = Path(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "www", "styles.css")).read_text(encoding="utf-8")


class ThemeColors(unittest.TestCase):
    def test_o_verde_o_amarelo_e_o_vermelho_se_leem(self):
        dark = CSS[CSS.index(":root"):CSS.index(':root[data-theme="light"]')]
        light = re.search(r':root\[data-theme="light"\] \{(.*?)\n\}', CSS, re.S).group(1)
        for theme, c in (("claro", theme_colors(CSS, dark, light)), ("escuro", theme_colors(CSS, dark))):
            behind = mix(c["card"], c["text"], 0.95)
            for name, letter in (("good", "good"), ("third", "third"), ("danger", "danger-ink")):
                with self.subTest(theme=theme, color=name):
                    self.assertGreaterEqual(contrast(c[name], c["card"]), 4.5)
                    self.assertGreaterEqual(contrast(c[letter], mix(c[name], behind, 0.12)), 4.5)


if __name__ == "__main__":
    unittest.main()
