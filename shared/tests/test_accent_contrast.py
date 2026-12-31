"""O que é pintado na cor de destaque, ou por cima de uma cor cheia, se lê nas 12 cores e nos dois temas: 3 de contraste num ícone, 4,5 numa letra. As cores saem do CSS de verdade: a regra do
elemento, as variáveis do tema e o color-mix."""
import functools
import re
import unittest

from test_css_variables import sources
from test_field_line import contrast

# módulo: [(o elemento, onde está o fundo dele (um elemento ou uma variável), o contraste que pede)]
CASES = {
    "correria": [(".tp-ic", "--card", 3), (".weather-icon", "--card", 3), (".weather-icon", "ul.weather-days > li:first-child", 3), ("ul.now-lines > li.hoje .now-l-ic", "--card", 3), ("#toast .toast-a", "#toast", 4.5)],
    "economia": [(".toast .toast-a", ".toast", 4.5)],
    "gerencia": [(".watched.on", ".watched.on", 3), ("#toast .toast-a", "#toast", 4.5)],
    "odisseia": [("#toast .toast-a", "#toast", 4.5)],
}


def split_args(text):
    """O que está entre as vírgulas de fora dos parênteses."""
    out, depth = [""], 0
    for c in text:
        depth += {"(": 1, ")": -1}.get(c, 0)
        if c == "," and not depth:
            out.append("")
        else:
            out[-1] += c
    return [x.strip() for x in out]


@functools.cache
def rules(app):
    """[(o seletor, {propriedade: valor})] do módulo, na ordem dos arquivos; as de dentro de um @media ficam de fora."""
    out = []
    parts = sources(app)
    for name in sorted((n for n in parts if n.endswith(".css")), key=lambda n: not n.startswith("shared/")):
        css, at, depth, start = parts[name], 0, 0, 0
        for i, c in enumerate(css):
            if c == "{":
                depth += 1
                if depth == 1:
                    selector, at = css[start:i].strip(), i + 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    if not selector.startswith("@"):
                        body = dict((k.strip(), v.strip()) for k, _, v in (d.partition(":") for d in css[at:i].split(";")) if v)
                        out += [(s, body) for s in split_args(selector)]
                    start = i + 1
    return out


def palette():
    text = next(t for n, t in sources("correria").items() if n.endswith("parts/palette.js"))
    return re.findall(r"\['(\w+)', '[^']+', '(#\w{6})', '(#\w{6})'\]", text)


def variables(app, theme, color):
    """As variáveis da página: as do :root, as do tema e as da cor (no EconomIA, do CSS; nos outros, as que o renderColor põe)."""
    name, fill, ink = color
    out = {}
    for root in (":root", f':root[data-theme="{theme}"]', f':root[data-color="{name}"]'):
        for selector, body in rules(app):
            if selector == root:
                out.update({k: v for k, v in body.items() if k.startswith("--")})
    if app != "economia":
        out.update({"--accent": fill, "--accent-ink": ink, "--accent-light": "#FF7268" if name == "vermelho" else fill})
    return out


def resolve(value, known):
    """A cor em [r, g, b, a]."""
    value = value.strip()
    if value.startswith("var("):
        name, *fallback = split_args(value[4:-1])
        return resolve(known.get(name) or ",".join(fallback), known)
    if value.startswith("color-mix("):
        _, one, two = split_args(value[10:-1])
        one, share = re.fullmatch(r"(.+) (\d+)%", one).groups()
        a, b, part = resolve(one, known), resolve(two, known), int(share) / 100
        alpha = a[3] * part + b[3] * (1 - part)
        return [(a[i] * a[3] * part + b[i] * b[3] * (1 - part)) / alpha for i in range(3)] + [alpha]
    if value == "transparent":
        return [0, 0, 0, 0]
    digits = value.lstrip("#")
    digits = "".join(c * 2 for c in digits) if len(digits) == 3 else digits
    return [int(digits[i:i + 2], 16) for i in (0, 2, 4)] + [1]


def painted(app, theme, selector, prop):
    """O valor da última regra do elemento, e a do tema por cima."""
    out = None
    for wanted in (selector, f':root[data-theme="{theme}"] {selector}'):
        for found, body in rules(app):
            if found == wanted:
                out = body.get(prop) or out
    return out


class AccentContrast(unittest.TestCase):
    def test_every_color_in_both_themes(self):
        colors = palette()
        self.assertEqual(len(colors), 12)
        for app, cases in CASES.items():
            for selector, under, least in cases:
                low = {}
                for theme in ("light", "dark"):
                    for color in colors:
                        known = variables(app, theme, color)
                        card = resolve("var(--card)" if "--card" in known else "var(--surface)", known)
                        back = resolve(f"var({under})" if under.startswith("--") else painted(app, theme, under, "background"), known)
                        back = [back[i] * back[3] + card[i] * (1 - back[3]) for i in range(3)]
                        ratio = contrast(resolve(painted(app, theme, selector, "color"), known)[:3], back)
                        if ratio < least:
                            low[f"{theme}, {color[0]}"] = round(ratio, 2)
                with self.subTest(app=app, element=selector, under=under):
                    self.assertEqual(low, {}, f"menos de {least} de contraste")


if __name__ == "__main__":
    unittest.main()
