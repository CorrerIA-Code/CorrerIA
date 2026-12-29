"""O imposto de renda dos investimentos: a alíquota pelo tipo, pela data da aplicação e pelos dias. A tabela é a de app/tables, ou a mais nova que o
data/tables.py baixou. A tela faz a mesma conta (web/helpers/investment-tax.js)."""
import json
import os
import re
from datetime import date

REGRESSIVE = "regressiva"
# A linha da tabela de cada tipo (ou do produto de uma oferta); os outros seguem a regressiva
RULES = {"lci": "lci", "lca": "lci", "acoes": "acoes", "fii": "fii", "ouro": "ouro", "poupanca": "poupanca"}
UNTAXED = ("dinheiro", "bens")
UNKNOWN = "previdencia"  # O imposto depende do plano de cada um: sem a alíquota da pessoa, não entra na conta
MAX_RATE = 50
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _number(value, top):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= top


def _check_day(value):
    if not isinstance(value, str) or not DAY.fullmatch(value):
        raise ValueError(f"imposto: a data {value!r}")
    date.fromisoformat(value)


def _check_rate(value):
    if not _number(value, MAX_RATE):
        raise ValueError(f"imposto: a alíquota {value!r}")


def _check_bands(value):
    if not isinstance(value, list) or not value or not all(isinstance(band, list) and len(band) == 2 for band in value):
        raise ValueError("imposto: as faixas")
    ends = [band[0] for band in value]
    if ends[-1] is not None or not all(isinstance(end, int) and not isinstance(end, bool) and end > 0 for end in ends[:-1]) or ends[:-1] != sorted(set(ends[:-1])):
        raise ValueError("imposto: a ordem das faixas")
    for band in value:
        _check_rate(band[1])


def _check_rules(rules, field, check):
    if not isinstance(rules, list) or not rules or not all(isinstance(rule, dict) for rule in rules):
        raise ValueError("imposto: uma lista de regras")
    for rule in rules:
        _check_day(rule.get("desde"))
        check(rule.get(field))
    starts = [rule["desde"] for rule in rules]
    if starts != sorted(set(starts)):
        raise ValueError("imposto: a ordem das datas")


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    fixed = data.get("fixa") if isinstance(data, dict) else None
    if not isinstance(fixed, dict) or not set(RULES.values()) <= set(fixed):
        raise ValueError("imposto: falta um tipo de investimento")
    _check_rules(data.get(REGRESSIVE), "faixas", _check_bands)
    for rules in fixed.values():
        _check_rules(rules, "aliquota", _check_rate)


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "investment-tax.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    """A tabela que vale daqui para a frente, já conferida."""
    global _table
    _table = data


def _day(value):
    found = DAY.match(str(value or ""))
    return found.group() if found else ""


def applied_on(inv, today=None):
    """O dia da aplicação: o que a pessoa disse ou, sem ele, o mais antigo que se sabe (o do cadastro ou o do valor). Uma oferta é de hoje."""
    known = [day for day in (_day(inv.get("criado_em")), _day(inv.get("data_valor"))) if day]
    return _day(inv.get("aplicado_em")) or min(known, default=(today or date.today()).isoformat()[:10])


def own_rate(inv):
    """A alíquota que a pessoa pôs no investimento; None: vale a da tabela."""
    value = inv.get("aliquota")
    return value if _number(value, MAX_RATE) else None


def _rules(kind):
    """As regras de um tipo, da mais antiga para a mais nova: [(desde, faixas)]."""
    if RULES.get(kind):
        return [(rule["desde"], [[None, rule["aliquota"]]]) for rule in _table["fixa"][RULES[kind]]]
    return [(rule["desde"], rule["faixas"]) for rule in _table[REGRESSIVE]]


def tax_bands(inv, today=None):
    """As faixas de um investimento (tipo) ou de uma oferta (produto): [[até quantos dias, a alíquota em %]], a última com None. None: não se sabe."""
    own, kind = own_rate(inv), inv.get("tipo") or inv.get("produto")
    if own is not None:
        return [[None, own]]
    if kind in UNTAXED or kind == UNKNOWN:
        return None if kind == UNKNOWN else [[None, 0]]
    rules, day = _rules(kind), applied_on(inv, today)
    return next((bands for start, bands in reversed(rules) if start <= day), rules[0][1])


def tax_rate(bands, days):
    """A alíquota (0.15 = 15%) do que rendeu em tantos dias."""
    return next(rate for end, rate in bands if end is None or days <= end) / 100 if bands else 0.0


def is_special(inv):
    """O imposto não é o de um CDB (LCI e LCA): a oferta mostra também a taxa de um CDB que renderia o mesmo."""
    return RULES.get(inv.get("tipo") or inv.get("produto")) is not None


def _percent(rate):
    return "isento" if not rate else f"{rate:g}%".replace(".", ",")


def describe(bands):
    """Em palavras, para a IA: "isento", "20%" ou "22,5% até 180 dias, 20% até 360 dias e 15% depois"."""
    if not bands:
        return "não entra na conta"
    texts = [f"{_percent(rate)} até {end} dias" for end, rate in bands[:-1]]
    return f"{', '.join(texts)} e {_percent(bands[-1][1])} depois" if texts else _percent(bands[0][1])


def brief(bands):
    """O mesmo, curto: "22,5% a 15%"."""
    return f"{_percent(bands[0][1])} a {_percent(bands[-1][1])}" if bands and len(bands) > 1 else describe(bands)


def describe_table():
    """A tabela inteira numa frase, para a IA."""
    def line(kind):
        first, *others = _rules(kind)
        return describe(first[1]) + "".join(f"; aplicado a partir de {date.fromisoformat(start):%d/%m/%Y}, {describe(bands)}" for start, bands in others)
    names = (("cdb", "CDB, Tesouro, caixinha e fundo"), ("lci", "LCI, LCA, CRI e CRA"), ("acoes", "ações, ETF e BDR"), ("fii", "fundo imobiliário"),
             ("ouro", "ouro"), ("poupanca", "poupança"))
    return ("Imposto de renda sobre o que o investimento rende ou sobre o ganho na venda: " + ". ".join(f"{name}: {line(kind)}" for kind, name in names)
            + ". A data que vale é a da aplicação ou da emissão.")
