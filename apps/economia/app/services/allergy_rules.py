"""O que cada pessoa não pode comer (vem do CronologIA) contra o que o item da lista é. avisa(nome, produto, pessoas): {"txt", "curto",
"tipo"} ou None; tipo: tem, tracos, costuma ou rotulo. produto: o que o Open Food Facts diz do código de barras, ou None sem código. O
nome do item vale sozinho só para o que ele já diz («Leite», «Pão»).

Nunca se diz que um produto está liberado: a base é feita por voluntários, e sem a informação o aviso é «Leia o rótulo». Os ids são os do
allergies.js do CronologIA, que lê a mesma tabela."""
import re

from shared.live_tables import bundled
from shared.text import fold_words
from shared.text_sizes import NAME

# {id: (como se diz, as etiquetas da base, o que o nome já diz, o que costuma ter)} e {id: o que o nome diz que não tem} (o que a base diz continua valendo). Vêm da
# tabela de app/tables ou da mais nova que o official_tables.py baixou
FOODS, WITHOUT = {}, {}
WORDS = re.compile(r"[a-z0-9 |?:!()\[\]]{2,600}")  # sem repetição (+ * {}): nenhuma palavra da tabela prende a busca


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro. Nenhum dos alimentos que vieram com o módulo pode faltar."""
    rows = data.get("alergias") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) > 40 or not all(isinstance(x, dict) for x in rows):
        raise ValueError("alergias: a lista")
    for x in rows:
        tags = x.get("etiquetas")
        if not re.fullmatch(r"[a-z]{2,20}", str(x.get("id"))) or not isinstance(x.get("frase"), str) or not 2 <= len(x["frase"]) <= 30:
            raise ValueError(f"alergias: {x.get('id')!r}")
        if not isinstance(tags, list) or not all(isinstance(t, str) and re.fullmatch(r"en:[a-z-]{2,30}", t) for t in tags):
            raise ValueError(f"alergias: as etiquetas de {x['id']}")
        for k in ("tem", "costuma", "sem"):
            try:
                if not WORDS.fullmatch(x[k]):
                    raise ValueError
                re.compile(x[k])
            except (KeyError, TypeError, ValueError, re.error):
                raise ValueError(f"alergias: as palavras de {x['id']} ({k})") from None
    ids = [x["id"] for x in rows]
    if len(set(ids)) != len(ids) or not set(BUNDLED_IDS) <= set(ids):
        raise ValueError("alergias: falta um alimento ou há um repetido")


def use_table(data):
    FOODS.clear()
    WITHOUT.clear()
    for x in data["alergias"]:
        FOODS[x["id"]], WITHOUT[x["id"]] = (x["frase"], set(x["etiquetas"]), x["tem"], x["costuma"]), x["sem"]


use_table(bundled("allergens"))
BUNDLED_IDS = tuple(FOODS)

# não é de comer: a ração, a higiene, a limpeza e o papel. As palavras que também são de comida só valem no começo do nome («Prato
# fundo», mas «Queijo prato»; «Álcool 70%», mas «Cerveja sem álcool»; «Forma de bolo», mas «Pão de forma»)
OUT_MARK = re.compile(r"\b(?:rac(?:ao|oes)|gatos?|caes|cachorros?|shampoo|xampu|condicionador|sabonetes?|hidratante|locao|corporal|capilar|cabelos?(?! de anjo)|perfume|colonia|"
                  r"desodorante|esmalte|creme dental|pasta de dente|escova|fio dental|absorventes?|fraldas?|lencos?|algodao(?! doce)|detergente|sabao|amaciante|alvejante|desinfetante|"
                  r"limpador|multiuso|lustra|esponjas?|guardanapos?|inseticida|repelente|agua sanitaria|comprimidos?|pomada|massinha|massa de modelar)\b"
                  r"|^(?:areia|panos?|papel|papeis|sacos?|sacolas?|filme|velas?|fosforos?|pilhas?|baterias?|lampadas?|alcool|copos?|pratos?|talheres|potes?|panelas?|formas?|vasos?|adubo)\b")
ORDER = ("tem", "muito", "tracos", "costuma", "rotulo", "evita")
STARTS = {"tem": "Tem", "muito": "Tem muito", "tracos": "Pode ter traços de"}
SHORT_STARTS = {"tem": "Tem", "muito": "Muito", "tracos": "Traços de"}


# O que não é alergia: {id: (como se diz, o que a base diz do rótulo)}. Sal, gordura e açúcar, só pela tabela nutricional da embalagem
DIETS = {"vegetariano": "carne", "acucar": "açúcar", "sal": "sal", "gordura": "gordura"}
HIGH_LEVELS = {"acucar": ("en:sugars-in-high-quantity",), "sal": ("en:salt-in-high-quantity",), "gordura": ("en:fat-in-high-quantity", "en:saturated-fat-in-high-quantity")}
MEAT = (r"carnes?|bifes?|picanha|alcatra|patinho|acem|maminha|fraldinha|costelas?|file mignon|hamburguer(?! de (?:soja|grao|lentilha))|almondegas?(?! de soja)|frangos?|peru|chester|coxinhas?|"
        r"sobrecoxas?|linguicas?|salsichas?|presunto|mortadela|salame|bacon|toucinho|copa|lombo|pernil|peixes?|atum|sardinhas?|salmao|tilapias?|bacalhau|merluza|camarao|camaroes|figado|"
        r"charque|carne seca|strogonoff de (?:carne|frango)")
WITHOUT_MEAT = r"vegan[oa]|vegetarian[oa]|vegetal|de soja|sabor|racao"


def _has(rx, text):
    return re.search(r"\b(?:" + rx + r")\b", text) is not None


def of_name(name):
    """O que o nome já diz: ({ids que tem}, {ids que costuma ter}). O que não é de comer: (vazio, vazio)."""
    t = fold_words(name)
    if not t or OUT_MARK.search(t):
        return set(), set()
    free = {k for k, rx in WITHOUT.items() if _has(rx, t)}
    has = {k for k, (_, _, rx, _) in FOODS.items() if k not in free and _has(rx, t)}
    return has, {k for k, (_, _, _, rx) in FOODS.items() if k not in free and k not in has and _has(rx, t)}


def info_card(p):
    """O que guardar do produto da base: {"tem", "tracos", "txt", "sem", "comida"}; tem e tracos: as etiquetas; txt: os ingredientes."""
    p = p if isinstance(p, dict) else {}
    tags = lambda k: sorted({str(x)[:40] for x in p.get(k) or [] if isinstance(x, str)})[:20] if isinstance(p.get(k), list) else []  # noqa: E731
    labels = tags("labels_tags")
    return {"tem": tags("allergens_tags"), "tracos": tags("traces_tags"),
            "txt": fold_words(p.get("ingredients_text_pt") or p.get("ingredients_text"))[:1500],
            "sem": [k for k, label_text in (("gluten", "en:no-gluten"), ("lactose", "en:no-lactose")) if label_text in labels],
            "comida": str(p.get("product_type") or "food") == "food",
            "altos": [k for k, marks in HIGH_LEVELS.items() if set(marks) & set(tags("nutrient_levels_tags"))],
            "carne": "en:non-vegetarian" in tags("ingredients_analysis_tags")}


def _e(parts, merge="e"):
    parts = list(parts)
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + f" {merge} " + parts[-1]


HOUSE = "a casa"  # a linha sem nome vale para a casa toda


def _who(names, verbs=("não pode", "não podem")):
    return f"{_e(n or HOUSE for n in names)} {verbs[0 if len(names) == 1 else 1]}"


def of_person(name, product, avoids, other_ones=()):
    """O que o item tem do que uma pessoa não pode: {tipo: [como se diz]}. produto: a ficha, {} (o código sem ficha) ou None (sem código)."""
    if OUT_MARK.search(fold_words(name)) or (product and not product.get("comida", True)):
        return {}
    correct, usually = of_name(name)
    p = product or {}
    knows = bool(p.get("tem") or p.get("tracos") or p.get("txt"))
    out = {}
    for k in avoids:
        if k not in FOODS or (k == "lactose" and "leite" in avoids):  # quem não pode leite já não pode a lactose
            continue
        spoken, tags, rx, _ = FOODS[k]
        free = k in (p.get("sem") or []) or _has(WITHOUT[k], fold_words(name))
        if k in correct or tags & set(p.get("tem") or []) and not (k == "lactose" and free) or p.get("txt") and not free and _has(rx, p["txt"]):
            kind = "tem"
        elif tags & set(p.get("tracos") or []) and not (k == "lactose" and free):
            kind = "tracos"
        elif k in usually and not knows:
            kind = "costuma"
        elif product is not None and not knows:
            kind = "rotulo"
        else:
            continue
        out.setdefault(kind, []).append(spoken)
    for o in other_ones:
        s = fold_words(o)
        if s and (_has(re.escape(s) + "s?", fold_words(name)) or _has(re.escape(s) + "s?", p.get("txt") or "")):
            out.setdefault("tem", []).append(o)
        elif s and product is not None and not p.get("txt"):
            out.setdefault("rotulo", []).append(o)
    return out


def diet_match(key, name, product):
    """O item tem o que a dieta não quer: «tem» pelo nome ou pela base, «muito» pela tabela nutricional, ou None. Sem saber, nada: não é conselho de saúde."""
    folded = fold_words(name)
    if OUT_MARK.search(folded) or product and not product.get("comida", True):
        return None
    if key == "vegetariano":
        said = _has(MEAT, folded) and not _has(WITHOUT_MEAT, folded)
        return "tem" if said or product and product.get("carne") is True else None
    return "muito" if product and key in (product.get("altos") or []) else None


def notifies(name, product, people_list):
    """O aviso do item: {"txt": «Tem leite: Davi não pode.», "curto": «Tem leite», "tipo"} ou None. people_list: [{nome, nao_pode, evita, outras}]. O que
    só o rótulo diz fica numa frase só, com quem não entrou nas outras: «Costuma ter glúten. Leia o rótulo por causa de Davi.» O que a pessoa só evita
    diz «evita», e não pede para ler o rótulo."""
    groups, label, usually, softer = {}, [], [], {}
    for x in people_list:
        d = of_person(name, product, x["nao_pode"], x["outras"])
        for kind in ("tem", "tracos"):
            if d.get(kind):
                groups.setdefault((kind, tuple(d[kind])), []).append(x["nome"])
        if d.get("costuma") or d.get("rotulo") and not (d.get("tem") or d.get("tracos")):
            label.append(x["nome"])
            usually += [q for q in d.get("costuma") or [] if q not in usually]
        for avoided, target in ((False, x["nao_pode"]), (True, x["evita"])):
            _diet_groups(name, product, target, x["nome"], softer if avoided else groups)
        for spoken in of_person(name, product, x["evita"]).get("tem") or []:
            softer.setdefault(("tem", (spoken,)), []).append(x["nome"])
    if not groups and not label and not softer:
        return None
    sentences, short = [], ""
    for (kind, que), who in sorted(groups.items(), key=lambda g: ORDER.index(g[0][0])):
        sentences.append(f"{STARTS[kind]} {_e(que)}: {_who(who)}.")
        short = short or f"{SHORT_STARTS[kind]} {que[0]}"
    if usually:
        sentences.append(f"Costuma ter {_e(q for q in usually if q != 'lactose' or 'leite' not in usually)}.")
    if label:
        sentences.append(f"Leia o rótulo por causa de {_e(n or HOUSE for n in label)}.")
    for (kind, que), who in softer.items():
        sentences.append(f"{STARTS[kind]} {_e(que)}: {_who(who, ('evita', 'evitam'))}.")
        short = short or ("" if label else f"{SHORT_STARTS[kind]} {que[0]}")
    kinds = {g[0] for g in groups} | ({"costuma"} if usually else set()) | ({"rotulo"} if label else set()) or {"evita"}
    return {"txt": " ".join(sentences), "curto": short or "Leia o rótulo", "tipo": min(kinds, key=ORDER.index)}


def _diet_groups(name, product, keys, who, groups):
    for key in keys:
        kind = diet_match(key, name, product) if key in DIETS else None
        if kind:
            groups.setdefault((kind, (DIETS[key],)), []).append(who)


def people_list(item_list):
    """As pessoas do integracao.json do CronologIA, limpas: [{nome, evita, outras}]."""
    out = []
    for x in item_list if isinstance(item_list, list) else []:
        name = " ".join(str(x.get("nome") or "").split())[:40] if isinstance(x, dict) else ""
        avoids = [k for k in FOODS if k in x["evita"]] if name and isinstance(x.get("evita"), list) else []
        other_ones = [" ".join(o.split())[:NAME] for o in x["outras"] if isinstance(o, str) and len(o.strip()) > 2] if name and isinstance(x.get("outras"), list) else []
        if avoids or other_ones:
            out.append({"nome": name, "evita": avoids, "outras": other_ones})
    return out[:20]
