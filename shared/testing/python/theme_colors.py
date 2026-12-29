"""As cores de um tema, lidas do CSS com as contas dele (var e color-mix), para medir o contraste sem abrir a tela."""
import re

VARIABLE = re.compile(r"--([a-z0-9-]+):\s*([^;}]+)")
HEXADECIMAL = re.compile(r"(?:var\(--ha-[^,()]+,\s*)?(#[0-9a-fA-F]{6})")
OTHER = re.compile(r"var\(--([a-z0-9-]+)\)")
MIX = re.compile(r"color-mix\(in srgb,\s*(var\(--[a-z0-9-]+\)) (\d+)%,\s*(var\(--[a-z0-9-]+\))\)")


def mix(color, behind, share):
    return [a * share + b * (1 - share) for a, b in zip(color, behind, strict=True)]


def contrast(a, b):
    def luminance(color):
        r, g, b = (c / 255 / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in color)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def resolve(value, theme):
    """O [r, g, b] de um valor: o hexadecimal, o de reserva de um var(--ha-…), o de outra variável ou a mistura de duas; None se não é uma cor."""
    if found := HEXADECIMAL.match(value):
        return [int(found[1][i:i + 2], 16) for i in (1, 3, 5)]
    if found := OTHER.fullmatch(value):
        return resolve(theme.get(found[1], ""), theme)
    if found := MIX.fullmatch(value):
        first, second = resolve(found[1], theme), resolve(found[3], theme)
        return first and second and mix(first, second, int(found[2]) / 100)
    return None


def theme_colors(css, *blocks):
    """{nome: [r, g, b]} dos blocos que fazem um tema (o de depois vale), com os tons do DESIGN.md, que moram no shared/web/parts/common.css."""
    theme = {name: value.strip() for name, value in VARIABLE.findall(css) if name.startswith(("light-", "dark-"))}
    for block in blocks:
        theme.update({name: value.strip() for name, value in VARIABLE.findall(block)})
    return {name: color for name, value in theme.items() if (color := resolve(value, theme))}
