"""De graça na Farmácia Popular: o item da casa está na lista oficial do programa? A lista é a do Ministério da Saúde (a
popular-pharmacy do official_tables.py): cada remédio com o princípio ativo, a dose, para que serve e os códigos
de barras. Nada sai da casa: a conta é aqui.

Com o código de barras do item, ele decide. Sem o código, decide o nome, e só com certeza: todos os princípios ativos e a mesma dose.
«Losartana» sozinha não casa (há a de 100 mg, fora do programa), nem «Losartana 50 mg + hidroclorotiazida 12,5 mg» (é outro remédio)."""
import copy
import functools
import re

from helpers import text_economia as text
from services import official_tables
from services.medicine_names import OTHER_MEDICINE, cleaned, read_doses

TABLE = "popular-pharmacy"
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

_PERCENT = re.compile(r"\d\s*%")
# o sal do princípio ativo (maleato, succinato…): não precisa estar no nome, mas, se estiver, tem de ser o da lista
_SALT = re.compile(r"\w{3,}ato|brometo|iodeto|cloreto")
# a insulina que não é a humana, o remédio de bicho e o manipulado ficam fora do programa
_OUT = {"glargina", "lispro", "asparte", "detemir", "degludeca", "glulisina", "vet", "veterinario", "veterinaria", "pet", "cao", "caes", "cachorro",
         "cachorros", "gato", "gatos", "canino", "felino", "manipulado", "manipulada", "manipulados"}


def _doses(t):
    """As doses de um nome já limpo, em ordem, e o texto sem elas. None no lugar das doses quando há uma que não dá para comparar (20 mg/2 ml, 0,5%)."""
    found, rest = read_doses(t)
    if _PERCENT.search(t) or any(by not in (None, 1) for _, _, by, _ in found):
        return None, rest
    return sorted((unit, round(amount, 3)) for amount, unit, _, _ in found), rest


def _words(t):
    return set(re.findall(r"[a-z]+", t))


def _item_list():
    return _prepare(official_tables.TABLES.updated(TABLE))


@functools.lru_cache(maxsize=1)
def _prepare(updated):
    """A lista com o que a conferência usa de cada remédio, uma vez por tabela (updated: o dia dela)."""
    d = copy.deepcopy(official_tables.TABLES.data(TABLE))
    by_code = {}
    for r in d["remedios"]:
        t = cleaned(r["nome"].split(", ")[0])  # sem o «3 cartelas com 21 comprimidos»
        r["doses"], r["ativos"], r["sais"] = _doses(t)[0], set(), set()
        for part in t.split(" + "):
            ps = _words(read_doses(part)[1]) - {"de", "potassica", "sodio"}
            salts = {p for p in ps if _SALT.fullmatch(p)}
            r["ativos"] |= (ps - salts) or ps  # o alendronato é o próprio princípio ativo
            r["sais"] |= salts
        for c in r["codigos"]:
            by_code[c] = r
    d["por_codigo"] = by_code
    return d


def list_month():
    """«outubro de 2026»."""
    year, month = _item_list()["mes"].split("-")
    return f"{MONTHS[int(month) - 1]} de {year}"


def _by_name(name):
    t = cleaned(name)
    doses, rest = _doses(t)
    ps = _words(rest)
    if not doses or ps & _OUT:
        return []
    did_find = []
    for r in _item_list()["remedios"]:
        if r["doses"] != doses or not r["ativos"] <= ps or ("+" in t and len(r["doses"]) == 1):
            continue
        rest = ps - r["ativos"] - r["sais"]
        if not any(_SALT.fullmatch(p) or OTHER_MEDICINE.fullmatch(p) for p in rest):
            did_find.append(r)
    larger = max((len(r["ativos"]) for r in did_find), default=0)  # a insulina humana regular, antes da insulina humana
    return [r for r in did_find if len(r["ativos"]) == larger]


# a fralda e o absorvente dependem de quem usa, e não só do produto: a etiqueta diz que pode ser de graça
_OTHERS = {"fralda": re.compile(r"\bfraldas?\b.*\bgeriatricas?\b|\bgeriatricas?\b.*\bfraldas?\b"), "absorvente": re.compile(r"\babsorventes?\b")}
_NOT_THESE = re.compile(r"\b(?:internos?|seios?|mamas?|mamilos?|amamentacao|pets?|caes|cao|cachorros?|gatos?|umidade|odor(?:es)?|acustic[oa]s?)\b")


def perhaps(name):
    """{"nome", "quem", "levar", "pagina", "talvez": True} da fralda geriátrica e do absorvente; None nos outros."""
    t = text.norm(name)
    kind = next((k for k, said in _OTHERS.items() if said.search(t)), None) if not _NOT_THESE.search(t) else None
    row = next((r for r in official_tables.TABLES.data(TABLE).get("outros") or [] if r["id"] == kind), None)
    return {"nome": row["nome"], "quem": row["quem"], "levar": row["levar"], "pagina": row["pagina"], "talvez": True} if row else None


def checks(name, code=""):
    return _check(official_tables.TABLES.updated(TABLE), name, code) or perhaps(name)


@functools.lru_cache(maxsize=4096)
def _check(updated, name, code):
    """{"nome": o remédio na lista, "para": para que serve, "codigo": achou pelo código de barras}; None fora da lista ou na dúvida."""
    code = re.sub(r"\D", "", str(code or ""))
    if code:
        r = _item_list()["por_codigo"].get(code.lstrip("0").zfill(13))
        return {"nome": r["nome"], "para": r["para"], "codigo": True} if r else None
    rs = _by_name(name)
    if not rs:
        return None
    return {"nome": rs[0]["nome"].split(", ")[0], "para": " e ".join(dict.fromkeys(r["para"] for r in rs)), "codigo": False}
