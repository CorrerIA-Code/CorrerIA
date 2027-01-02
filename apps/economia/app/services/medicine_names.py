"""O nome de um remédio, lido de um jeito só para a Farmácia Popular e para a tabela da Anvisa: a dose, e a palavra que diz que é de outro remédio."""
import re

from shared.text import fold_symbols

NUMBER = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
MICROGRAMS = {"mcg": 1, "ug": 1, "mg": 1000, "g": 1_000_000}
# «50 mg», «(50 + 1000) mg», «250/25 mg», «500 mg/ml», «250 mg/5 ml», «100 mcg/dose»
def has_dose(name):
    """O nome traz uma dose de remédio: «Losartana 50 mg», «Vitamina D 1000 UI»."""
    return re.search(r"\d\s*(?:mg|mcg|ug|ui)(?![a-z0-9])", str(name or "").lower()) is not None


_DOSE = re.compile(rf"\(?((?:{NUMBER}\s*(?:mcg|ug|mg|g|ui)?\s*[+/]\s*)*)({NUMBER})\s*\)?\s*(mcg|ug|mg|g|ui)(?![a-z0-9])(?:\s*/\s*({NUMBER})?\s*(ml|l|g|dose|h)(?![a-z]))?")
# o fim do nome de outros princípios ativos: com um deles sobrando, o item é uma combinação
OTHER_MEDICINE = re.compile(r"\w*(?:sartana|pril|gliptina|gliflozina|statina|tiazida|dipino|olol|formina|glitazona|terol|sona|solona|mida|talidona|lorida|pirida|mibe|fibrato|dopa"
                            r"|serazida|lactona|tropio|amol|onida|diol|gestrel|sterona|lukaste|parina|cilina|floxacino|micina|azol|feno|triptana|pirona)|hctz?|composto|plus|duo|cafeina")


def cleaned(name):
    return fold_symbols(str(name or "").lower().replace("microgramas", "mcg").replace("miligramas", "mg").replace("µ", "u").replace("μ", "u"))


def number(n):
    if "," in n or (re.fullmatch(r"\d{1,3}(\.\d{3})+", n) and not n.startswith("0")):
        n = n.replace(".", "").replace(",", ".")
    return float(n)


def read_doses(t):
    """([(quanto, unidade, em quanto, de quê)], o texto sem elas) de um nome já limpo. quanto: em microgramas, ou em «ui»; em quanto e de quê: a concentração
    («250 mg/5 ml» é 250000, mcg, 5, ml), None e "" sem ela."""
    found = []

    def strip(m):
        before, n, uni, by, what = m.groups()
        for a, u in [*re.findall(rf"({NUMBER})\s*(mcg|ug|mg|g|ui)?", before), (n, uni)]:
            u = u or uni
            found.append((number(a) * MICROGRAMS.get(u, 1), "ui" if u == "ui" else "mcg", number(by) if by else None, what or ""))
        return " "
    rest = _DOSE.sub(strip, t)
    return found, rest
