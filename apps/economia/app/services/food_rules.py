"""O que cada pessoa da casa não pode comer e o que ela evita, num lugar só. As alergias moram no CronologIA, com a saúde da pessoa, e aqui só aparecem; o
resto, e a casa sem ele, fica na configuração (`comida`). As Restrições de antes, da casa toda, são lidas como «a casa toda não pode»."""
from helpers import text_economia as text
from integrations import inventory
from services import allergy_rules
from shared.text_sizes import NAME

OLD_RESTRICTIONS = ("lactose", "gluten", "vegetariano", "acucar")
MAX_PEOPLE = 20


def known_ids():
    return (*allergy_rules.FOODS, *allergy_rules.DIETS)


def spoken(key):
    return allergy_rules.DIETS.get(key) or allergy_rules.FOODS[key][0]


def clean(rows):
    """As pessoas da configuração, limpas: [{nome, nao_pode, evita, outras}]. O nome vazio é a casa toda."""
    out, ids = [], known_ids()
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        cannot = [k for k in ids if k in (row.get("nao_pode") if isinstance(row.get("nao_pode"), list) else [])]
        avoids = [k for k in ids if k not in cannot and k in (row.get("evita") if isinstance(row.get("evita"), list) else [])]
        others = [" ".join(o.split())[:NAME] for o in (row.get("outras") if isinstance(row.get("outras"), list) else []) if isinstance(o, str) and len(o.strip()) > 2]
        if cannot or avoids or others:
            out.append({"nome": " ".join(str(row.get("nome") or "").split())[:40], "nao_pode": cannot, "evita": avoids, "outras": others})
    return out[:MAX_PEOPLE]


def own_people(cfg):
    """As pessoas daqui. Sem o `comida`, as Restrições de antes."""
    if isinstance((cfg or {}).get("comida"), list):
        return clean(cfg["comida"])
    old = ((cfg or {}).get("perfil") or {}).get("restricoes")
    return clean([{"nome": "", "nao_pode": [k for k in OLD_RESTRICTIONS if k in old]}] if isinstance(old, list) else [])


def from_cronologia():
    """As alergias de cada pessoa no CronologIA, no formato daqui; [] sem ele ou com um antigo."""
    shared = inventory._integration_of("cronologia") or {}
    return [{"nome": p["nome"], "nao_pode": p["evita"], "evita": [], "outras": p["outras"]} for p in allergy_rules.people_list(shared.get("alergias"))]


def people(cfg):
    """Todas: as do CronologIA e as daqui, uma vez cada pessoa."""
    together = {}
    for row in [*from_cronologia(), *own_people(cfg)]:
        before = together.setdefault(text.norm(row["nome"]), {"nome": row["nome"], "nao_pode": [], "evita": [], "outras": []})
        for field in ("nao_pode", "evita", "outras"):
            before[field] += [x for x in row[field] if x not in before[field]]
    for row in together.values():
        row["evita"] = [k for k in row["evita"] if k not in row["nao_pode"]]
    return list(together.values())


def whole_house(cfg):
    """O que a casa toda não pode: some das Ofertas e vai no pedido da busca."""
    return next((row["nao_pode"] for row in own_people(cfg) if not row["nome"]), [])


def switched(cfg):
    """Os avisos ligam sozinhos quando há alguém; o desligado à mão fica desligado."""
    repor = (cfg or {}).get("repor") or {}
    return repor.get("sem_alergia") is not True and (repor.get("alergia") is True or bool(people(cfg)))
