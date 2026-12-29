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
FARMACIAS = "https://infoms.saude.gov.br/extensions/SEIDIGI_DEMAS_PFPB_ENDERECOS/index.html"  # a busca oficial das farmácias do programa
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

_NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_UNI = {"mcg": 1, "ug": 1, "μg": 1, "mg": 1000, "g": 1_000_000, "ui": 0}
# «25 mg», «250/25 mg» (os dois em mg) e a concentração de um líquido, «20 mg/2 ml»
_DOSE = re.compile(rf"((?:{_NUM}\s*[/+]\s*)*)({_NUM})\s*(mcg|ug|μg|mg|g|ui)(?![a-z0-9])(?:\s*/\s*({_NUM})?\s*(?:ml|l|g)(?![a-z]))?")
_PORCENTO = re.compile(r"\d\s*%")
# o sal do princípio ativo (maleato, succinato…): não precisa estar no nome, mas, se estiver, tem de ser o da lista
_SAL = re.compile(r"\w{3,}ato|brometo|iodeto|cloreto")
# o fim do nome de outros princípios ativos: com um deles, é uma combinação, que não está na lista
_OUTRO = re.compile(r"\w*(?:sartana|pril|gliptina|gliflozina|statina|tiazida|dipino|olol|formina|glitazona|terol|sona|solona|mida|talidona|lorida|pirida"
                    r"|mibe|fibrato|dopa|serazida|lactona|tropio|amol|onida|diol|gestrel|sterona|lukaste|parina)|hctz?|composto|plus|duo")
# a insulina que não é a humana, o remédio de bicho e o manipulado ficam fora do programa
_FORA = {"glargina", "lispro", "asparte", "detemir", "degludeca", "glulisina", "vet", "veterinario", "veterinaria", "pet", "cao", "caes", "cachorro",
         "cachorros", "gato", "gatos", "canino", "felino", "manipulado", "manipulada", "manipulados"}


def _limpo(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower().replace("microgramas", "mcg").replace("miligramas", "mg"))
    return "".join(c for c in t if not unicodedata.combining(c))


def _numero(n):
    if "," in n or (re.fullmatch(r"\d{1,3}(\.\d{3})+", n) and not n.startswith("0")):
        n = n.replace(".", "").replace(",", ".")
    return float(n)


def _doses(t):
    """As doses de um nome já limpo, em ordem: [("mcg", 50000.0)]. None quando há uma que não dá para comparar (20 mg/2 ml, 0,5%)."""
    if _PORCENTO.search(t):
        return None
    out = []
    for antes, num, uni, por in _DOSE.findall(t):
        if por and _numero(por) != 1:
            return None
        for n in [*re.findall(_NUM, antes), num]:
            out.append(("ui", _numero(n)) if uni == "ui" else ("mcg", round(_numero(n) * _UNI[uni], 3)))
    return sorted(out)


def _palavras(t):
    return set(re.findall(r"[a-z]+", t))


def _lista():
    return _prepare(official_tables.TABLES.updated(TABLE))


@functools.lru_cache(maxsize=1)
def _prepare(updated):
    """A lista com o que a conferência usa de cada remédio, uma vez por tabela (updated: o dia dela)."""
    d = copy.deepcopy(official_tables.TABLES.data(TABLE))
    por_codigo = {}
    for r in d["remedios"]:
        t = _limpo(r["nome"].split(", ")[0])  # sem o «3 cartelas com 21 comprimidos»
        r["doses"], r["ativos"], r["sais"] = _doses(t), set(), set()
        for parte in t.split(" + "):
            ps = _palavras(_DOSE.sub(" ", parte)) - {"de", "potassica", "sodio"}
            sais = {p for p in ps if _SAL.fullmatch(p)}
            r["ativos"] |= (ps - sais) or ps  # o alendronato é o próprio princípio ativo
            r["sais"] |= sais
        for c in r["codigos"]:
            por_codigo[c] = r
    d["por_codigo"] = por_codigo
    return d


def mes_da_lista():
    """«outubro de 2026»."""
    ano, mes = _lista()["mes"].split("-")
    return f"{MESES[int(mes) - 1]} de {ano}"


def _pelo_nome(nome):
    t = _limpo(nome)
    doses, ps = _doses(t), _palavras(_DOSE.sub(" ", t))
    if not doses or ps & _FORA:
        return []
    achou = []
    for r in _lista()["remedios"]:
        if r["doses"] != doses or not r["ativos"] <= ps or ("+" in t and len(r["doses"]) == 1):
            continue
        resto = ps - r["ativos"] - r["sais"]
        if not any(_SAL.fullmatch(p) or _OUTRO.fullmatch(p) for p in resto):
            achou.append(r)
    maior = max((len(r["ativos"]) for r in achou), default=0)  # a insulina humana regular, antes da insulina humana
    return [r for r in achou if len(r["ativos"]) == maior]


def confere(nome, codigo=""):
    return _check(official_tables.TABLES.updated(TABLE), nome, codigo)


@functools.lru_cache(maxsize=4096)
def _check(updated, nome, codigo):
    """{"nome": o remédio na lista, "para": para que serve, "codigo": achou pelo código de barras}; None fora da lista ou na dúvida."""
    codigo = re.sub(r"\D", "", str(codigo or ""))
    if codigo:
        r = _lista()["por_codigo"].get(codigo.lstrip("0").zfill(13))
        return {"nome": r["nome"], "para": r["para"], "codigo": True} if r else None
    rs = _pelo_nome(nome)
    if not rs:
        return None
    return {"nome": rs[0]["nome"].split(", ")[0], "para": " e ".join(dict.fromkeys(r["para"] for r in rs)), "codigo": False}
