"""De graça na Farmácia Popular: o item da casa está na lista oficial do programa? A lista é a do Ministério da Saúde (a
popular-pharmacy do official_tables.py): cada remédio com o princípio ativo, a dose, para que serve e os códigos
de barras. Nada sai da casa: a conta é aqui.

Com o código de barras do item, ele decide. Sem o código, decide o nome, e só com certeza: todos os princípios ativos e a mesma dose.
«Losartana» sozinha não casa (há a de 100 mg, fora do programa), nem «Losartana 50 mg + hidroclorotiazida 12,5 mg» (é outro remédio)."""
import copy
import functools
import re
import unicodedata

from services import official_tables

TABLE = "popular-pharmacy"
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

_NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_UNI = {"mcg": 1, "ug": 1, "μg": 1, "mg": 1000, "g": 1_000_000, "ui": 0}
# «25 mg», «250/25 mg» (os dois em mg) e a concentração de um líquido, «20 mg/2 ml»
_DOSE = re.compile(rf"((?:{_NUM}\s*[/+]\s*)*)({_NUM})\s*(mcg|ug|μg|mg|g|ui)(?![a-z0-9])(?:\s*/\s*({_NUM})?\s*(?:ml|l|g)(?![a-z]))?")
_PERCENT = re.compile(r"\d\s*%")
# o sal do princípio ativo (maleato, succinato…): não precisa estar no nome, mas, se estiver, tem de ser o da lista
_SALT = re.compile(r"\w{3,}ato|brometo|iodeto|cloreto")
# o fim do nome de outros princípios ativos: com um deles, é uma combinação, que não está na lista
_OTHER = re.compile(r"\w*(?:sartana|pril|gliptina|gliflozina|statina|tiazida|dipino|olol|formina|glitazona|terol|sona|solona|mida|talidona|lorida|pirida"
                    r"|mibe|fibrato|dopa|serazida|lactona|tropio|amol|onida|diol|gestrel|sterona|lukaste|parina)|hctz?|composto|plus|duo")
# a insulina que não é a humana, o remédio de bicho e o manipulado ficam fora do programa
_OUT = {"glargina", "lispro", "asparte", "detemir", "degludeca", "glulisina", "vet", "veterinario", "veterinaria", "pet", "cao", "caes", "cachorro",
         "cachorros", "gato", "gatos", "canino", "felino", "manipulado", "manipulada", "manipulados"}


def _cleaned(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower().replace("microgramas", "mcg").replace("miligramas", "mg"))
    return "".join(c for c in t if not unicodedata.combining(c))


def _number(n):
    if "," in n or (re.fullmatch(r"\d{1,3}(\.\d{3})+", n) and not n.startswith("0")):
        n = n.replace(".", "").replace(",", ".")
    return float(n)


def _doses(t):
    """As doses de um nome já limpo, em ordem: [("mcg", 50000.0)]. None quando há uma que não dá para comparar (20 mg/2 ml, 0,5%)."""
    if _PERCENT.search(t):
        return None
    out = []
    for before, num, uni, by in _DOSE.findall(t):
        if by and _number(by) != 1:
            return None
        for n in [*re.findall(_NUM, before), num]:
            out.append(("ui", _number(n)) if uni == "ui" else ("mcg", round(_number(n) * _UNI[uni], 3)))
    return sorted(out)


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
        t = _cleaned(r["nome"].split(", ")[0])  # sem o «3 cartelas com 21 comprimidos»
        r["doses"], r["ativos"], r["sais"] = _doses(t), set(), set()
        for part in t.split(" + "):
            ps = _words(_DOSE.sub(" ", part)) - {"de", "potassica", "sodio"}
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
    t = _cleaned(name)
    doses, ps = _doses(t), _words(_DOSE.sub(" ", t))
    if not doses or ps & _OUT:
        return []
    did_find = []
    for r in _item_list()["remedios"]:
        if r["doses"] != doses or not r["ativos"] <= ps or ("+" in t and len(r["doses"]) == 1):
            continue
        rest = ps - r["ativos"] - r["sais"]
        if not any(_SALT.fullmatch(p) or _OTHER.fullmatch(p) for p in rest):
            did_find.append(r)
    larger = max((len(r["ativos"]) for r in did_find), default=0)  # a insulina humana regular, antes da insulina humana
    return [r for r in did_find if len(r["ativos"]) == larger]


def checks(name, code=""):
    return _check(official_tables.TABLES.updated(TABLE), name, code)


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
