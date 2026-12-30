"""O verde, o amarelo e o vermelho dos avisos se leem nos dois temas: 4,5 de contraste no cartão, em cima da faixa da própria cor (o limite de uma
integração) e do fundo suave de cada um, pela conta das cores do painel.html. O verde do limite era um só nos dois temas (3,4 no escuro e 4,2 no
claro)."""
import re
import unittest

from support import read_screen
from theme_colors import contrast, mix, theme_colors

CSS = read_screen()


def block(selector):
    """O que está entre as chaves deste seletor."""
    i = CSS.index("\n" + selector + "{") + len(selector) + 2
    return CSS[i:CSS.index("}", i)]


class ThemeColors(unittest.TestCase):
    def test_o_verde_o_amarelo_e_o_vermelho_se_leem(self):
        light = block(":root")
        for theme_name, c in (("claro", theme_colors(CSS, light)), ("escuro", theme_colors(CSS, light, block(':root[data-theme="dark"]'))), ("escuro do aparelho", theme_colors(CSS, light, block('  :root:not([data-theme="light"])')))):
            for name, letter in (("ok", "ok"), ("warn", "warn"), ("deal", "deal-ink")):
                with self.subTest(tema=theme_name, cor=name):
                    self.assertGreaterEqual(contrast(c[name], c["surface"]), 4.5, "no cartão")
                    self.assertGreaterEqual(contrast(c[letter], mix(c[letter], c["bg"], 0.11)), 4.5, "em cima da faixa da própria cor")
                    if name + "-soft" in c:
                        self.assertGreaterEqual(contrast(c[letter], c[name + "-soft"]), 4.5, "no fundo suave")

    def test_a_faixa_do_limite_usa_as_cores_do_tema(self):
        for sel, color in ((".api-quota", "ok"), (".api-quota.notice", "warn"), (".api-quota.error", "deal-ink")):
            self.assertIn(f"--c:var(--{color})", block(sel), sel)

    def test_o_que_o_css_usa_existe(self):
        """O verde e a letra do limite tinham nomes que só existem noutro app da família: a cor era a de reserva, e o número perdia o
        tamanho e o negrito. De fora vêm só as cores do Home Assistant; a do botão principal e a do Nova têm a de reserva de propósito."""
        has = set(re.findall(r"(--[a-z0-9-]+)\s*:", CSS)) | set(re.findall(r"setProperty\('(--[a-z0-9-]+)'", CSS))
        self.assertEqual(sorted(x for x in set(re.findall(r"var\((--[a-z0-9-]+)", CSS)) - has if not x.startswith("--ha-")), ["--action", "--new"])


if __name__ == "__main__":
    unittest.main()
