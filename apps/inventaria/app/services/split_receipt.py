"""Cada produto da nota numa categoria do GerencIA, e o total de cada uma. Só contas, sem rede e sem IA. A categoria sai, nesta ordem: do
que a pessoa escolheu antes para o produto, do NCM (o código fiscal que vem na nota, o product_codes.py) e, no resto, da categoria padrão. A soma das partes
é sempre o total pago."""

import math
import re

from services import product_codes
from shared import nfce
from shared.text import fold_symbols

REMEMBER_MAX = 2000  # produtos com a categoria escolhida; passou disso, sai o mais antigo

# os nomes de categoria que servem para cada tipo, do melhor ao que ainda serve; nenhum: a categoria de sempre
_HOME = r"\bcasa\b|\blar\b|utilidade|utensilio|moveis|decoracao"
_SHOPPING = r"^compras?$"
IS_NOT = re.compile(r"(contas?|faxina|diarista|aluguel|financiamento|prestacao)\b")  # «Contas da casa» é a luz e a água
NAMES = {
    "pets": (r"\bpets?\b|\banima(l|is)\b|\bbichos?\b|cachorro|\bcao\b|\bcaes\b|\bgat[oa]s?\b|veterinari",),
    "limpeza": (r"limpeza", r"higiene", _HOME),
    "higiene": (r"higiene|beleza|perfumaria|cosmetico|cuidados? pessoa",),
    "saude": (r"farmacia|remedio|medicamento", r"\bsaude\b"),
    "casa": (_HOME, _SHOPPING),
    "eletro": (r"\beletro|informatica|tecnologia", _HOME, _SHOPPING),
    "obra": (r"reforma|\bobras?\b|manutencao|construcao", _HOME, _SHOPPING),
    "roupa": (r"roupa|vestuario|calcado", _SHOPPING),
    "escola": (r"papelaria|escola|escritorio", r"educacao", _SHOPPING),
    "livro": (r"livro|leitura", r"cultura|educacao|escola", r"\blazer\b", _SHOPPING),
    "brinquedo": (r"brinquedo", r"crianca|filh[oa]", r"\blazer\b", _SHOPPING),
    "carro": (r"\bcarro|veiculo|automovel", r"transporte"),
    "bebida": (r"bebida|\balcool",),
    "jardim": (r"\bjardi(m|nagem)\b|\bplantas?\b", _HOME),
}


def kind_category(t: str, categories) -> str:
    """O id da categoria do GerencIA que serve para o tipo, pelo nome; vazio se nenhuma serve."""
    for rx in NAMES.get(t, ()):
        for c in categories:
            n = fold_symbols(c.get("nome"))
            if re.search(rx, n) and not IS_NOT.match(n):
                return c["id"]
    return ""


def keys(it) -> list:
    """Por onde um produto é lembrado: o código de barras e o nome como está na nota."""
    ean = nfce.valid_ean(it.get("ean")).lstrip("0")
    name = fold_symbols(it.get("nome_original") or it.get("nome"))[:80]
    return ([f"e:{ean}"] if ean else []) + ([f"n:{name}"] if name else [])


def suggest(items, categories, base: str, remembers) -> list:
    """O id da categoria de cada produto da nota, na ordem dela."""
    categories = [c for c in categories if isinstance(c, dict) and isinstance(c.get("id"), str) and c["id"]]
    ids, of_kind, out = {c["id"] for c in categories}, {}, []
    for it in items:
        before = next((remembers[k] for k in keys(it) if remembers.get(k) in ids), "")
        t = "" if before else product_codes.kind_of(it.get("ncm"))
        if t and t not in of_kind:
            of_kind[t] = kind_category(t, categories)
        out.append(before or of_kind.get(t) or base)
    return out


def remember(remembers, choices) -> dict:
    """Junta o que a pessoa escolheu agora ([(produto, categoria)]); o mais novo fica no fim."""
    out = dict(remembers)
    for it, cat in choices:
        for k in keys(it) if cat else ():
            out.pop(k, None)
            out[k] = cat
    return dict(list(out.items())[-REMEMBER_MAX:])


def _cents(v) -> int:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0
    return max(0, math.floor(v * 100 + 0.5)) if math.isfinite(v) else 0


def sum_(rows, total) -> list:
    """[(categoria, valor do produto)] e o total pago: [{categoria, valor}], da maior à menor. O desconto, o acréscimo e os centavos
    vão para a maior; um desconto maior do que ela é dividido entre todas. A mesma conta do sep_groups da tela."""
    grand_total = {}
    for cat, value in rows:
        grand_total[cat] = grand_total.get(cat, 0) + _cents(value)
    paid = _cents(total)
    if not grand_total or not paid:
        return []
    larger, together = max(grand_total, key=grand_total.get), sum(grand_total.values())
    if grand_total[larger] + paid - together <= 0:
        grand_total = {c: v * paid // together for c, v in grand_total.items()}
        together = sum(grand_total.values())
    grand_total[larger] += paid - together
    return [{"categoria": c, "valor": v / 100} for c, v in sorted(grand_total.items(), key=lambda x: -x[1]) if v > 0]
