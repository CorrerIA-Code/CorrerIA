"""A cor do app (Mais › Configurações › Aparência): a escolhida, a do dia e a da letra em cima dela."""
import re
from datetime import date

# As cores do app, as mesmas da tela (APP_COLORS) e dos outros apps: o nome, a cor cheia (os fundos) e a da letra (os textos e
# os ícones, no tema claro e no PDF); o azul é o padrão do GerencIA.
APP_COLORS = [
    ("Vermelho", "#FF5A4F", "#C42A1F"), ("Coral", "#FF8A65", "#B23909"), ("Laranja", "#FFA23E", "#A34A07"), ("Ouro", "#F2C14E", "#8A6100"),
    ("Verde", "#8BD45F", "#3F7A17"), ("Menta", "#4ED3A6", "#0E7A57"), ("Turquesa", "#3CCBDA", "#0B7285"), ("Azul", "#62B5FF", "#0B67A8"),
    ("Índigo", "#8F9BFF", "#3D4BC2"), ("Lilás", "#B99BFF", "#6D3FD6"), ("Rosa", "#FF77A9", "#BE185D"), ("Grafite", "#B5B9C2", "#4E5560"),
]
DEFAULT_COLOR = "#62B5FF"
# o azul de antes da paleta única da família vira o de agora
OLD_COLORS = {"#56AEFF": "#62B5FF"}


def _neutralize(h):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return max(c) - min(c) < 40


# A Cor do dia passa por elas em ordem, uma por dia, sem as neutras (Grafite).
DAY_COLORS = [c for c in APP_COLORS if not _neutralize(c[1])]


def day_number(today):
    """Dias desde 01/01/1970 (na tela: Math.floor(Date.UTC(ano, mês, dia) / 86400000), com a data local)."""
    return (today - date(1970, 1, 1)).days


def color_of_day(today=None):
    return DAY_COLORS[day_number(today or date.today()) % len(DAY_COLORS)][1]


def app_color(settings, today=None):
    """A cor que vale: a do dia (ligada por padrão; só um False desliga) ou a escolhida, sem nada além de #rrggbb."""
    settings = settings or {}
    if settings.get("cor_dia") is not False:
        return color_of_day(today)
    c = re.sub(r"[^#0-9A-Fa-f]", "", str(settings.get("cor") or ""))[:7]
    return OLD_COLORS.get(c.upper(), c) if re.fullmatch(r"#[0-9A-Fa-f]{6}", c) else DEFAULT_COLOR


def letter_color(color):
    """A cor da letra de uma cor do app; uma fora da paleta usa a da mais próxima. Igual ao color_letter da tela."""
    def rgb(h):
        return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    c = rgb(color)
    return min(APP_COLORS, key=lambda x: sum((a - b) ** 2 for a, b in zip(rgb(x[1]), c)))[2]


def colors(settings):
    """As duas cores que valem, para os relatórios."""
    c = app_color(settings)
    return {"cor": c, "cor_letra": letter_color(c)}
