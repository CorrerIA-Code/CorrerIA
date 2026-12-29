"""O que cada pessoa não pode comer (vem do CronologIA) contra o que o item da lista é. avisa(nome, produto, pessoas): {"txt", "curto",
"tipo"} ou None; tipo: tem, tracos, costuma ou rotulo. produto: o que o Open Food Facts diz do código de barras, ou None sem código. O
nome do item vale sozinho só para o que ele já diz («Leite», «Pão»).

Nunca se diz que um produto está liberado: a base é feita por voluntários, e sem a informação o aviso é «Leia o rótulo». Os ids são os do
allergies.js do CronologIA, que lê a mesma tabela."""
import json
import os
import re

from services.at_home_rules import simples

# {id: (como se diz, as etiquetas da base, o que o nome já diz, o que costuma ter)} e {id: o que o nome diz que não tem} (o que a base diz continua valendo). Vêm da
# tabela de app/tables ou da mais nova que o official_tables.py baixou
ALIMENTOS, SEM = {}, {}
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
    ALIMENTOS.clear()
    SEM.clear()
    for x in data["alergias"]:
        ALIMENTOS[x["id"]], SEM[x["id"]] = (x["frase"], set(x["etiquetas"]), x["tem"], x["costuma"]), x["sem"]


with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "allergens.json"), encoding="utf-8") as _f:
    use_table(json.load(_f)["data"])
BUNDLED_IDS = tuple(ALIMENTOS)

# não é de comer: a ração, a higiene, a limpeza e o papel. As palavras que também são de comida só valem no começo do nome («Prato
# fundo», mas «Queijo prato»; «Álcool 70%», mas «Cerveja sem álcool»; «Forma de bolo», mas «Pão de forma»)
FORA = re.compile(r"\b(?:rac(?:ao|oes)|gatos?|caes|cachorros?|shampoo|xampu|condicionador|sabonetes?|hidratante|locao|corporal|capilar|cabelos?(?! de anjo)|perfume|colonia|"
                  r"desodorante|esmalte|creme dental|pasta de dente|escova|fio dental|absorventes?|fraldas?|lencos?|algodao(?! doce)|detergente|sabao|amaciante|alvejante|desinfetante|"
                  r"limpador|multiuso|lustra|esponjas?|guardanapos?|inseticida|repelente|agua sanitaria|comprimidos?|pomada|massinha|massa de modelar)\b"
                  r"|^(?:areia|panos?|papel|papeis|sacos?|sacolas?|filme|velas?|fosforos?|pilhas?|baterias?|lampadas?|alcool|copos?|pratos?|talheres|potes?|panelas?|formas?|vasos?|adubo)\b")
ORDEM = ("tem", "tracos", "costuma", "rotulo")


def _tem(rx, texto):
    return re.search(r"\b(?:" + rx + r")\b", texto) is not None


def do_nome(nome):
    """O que o nome já diz: ({ids que tem}, {ids que costuma ter}). O que não é de comer: (vazio, vazio)."""
    t = simples(nome)
    if not t or FORA.search(t):
        return set(), set()
    livre = {k for k, rx in SEM.items() if _tem(rx, t)}
    tem = {k for k, (_, _, rx, _) in ALIMENTOS.items() if k not in livre and _tem(rx, t)}
    return tem, {k for k, (_, _, _, rx) in ALIMENTOS.items() if k not in livre and k not in tem and _tem(rx, t)}


def ficha(p):
    """O que guardar do produto da base: {"tem", "tracos", "txt", "sem", "comida"}; tem e tracos: as etiquetas; txt: os ingredientes."""
    p = p if isinstance(p, dict) else {}
    etiquetas = lambda k: sorted({str(x)[:40] for x in p.get(k) or [] if isinstance(x, str)})[:20] if isinstance(p.get(k), list) else []  # noqa: E731
    rotulos = etiquetas("labels_tags")
    return {"tem": etiquetas("allergens_tags"), "tracos": etiquetas("traces_tags"),
            "txt": simples(p.get("ingredients_text_pt") or p.get("ingredients_text"))[:1500],
            "sem": [k for k, rot in (("gluten", "en:no-gluten"), ("lactose", "en:no-lactose")) if rot in rotulos],
            "comida": str(p.get("product_type") or "food") == "food"}


def _e(partes, junta="e"):
    partes = list(partes)
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + f" {junta} " + partes[-1]


def _quem(nomes):
    return _e(nomes) + (" não pode" if len(nomes) == 1 else " não podem")


def da_pessoa(nome, produto, evita, outras=()):
    """O que o item tem do que uma pessoa não pode: {tipo: [como se diz]}. produto: a ficha, {} (o código sem ficha) ou None (sem código)."""
    if FORA.search(simples(nome)) or (produto and not produto.get("comida", True)):
        return {}
    certo, costuma = do_nome(nome)
    p = produto or {}
    sabe = bool(p.get("tem") or p.get("tracos") or p.get("txt"))
    out = {}
    for k in evita:
        if k not in ALIMENTOS or (k == "lactose" and "leite" in evita):  # quem não pode leite já não pode a lactose
            continue
        dito, etiquetas, rx, _ = ALIMENTOS[k]
        livre = k in (p.get("sem") or []) or _tem(SEM[k], simples(nome))
        if k in certo or etiquetas & set(p.get("tem") or []) and not (k == "lactose" and livre) or p.get("txt") and not livre and _tem(rx, p["txt"]):
            tipo = "tem"
        elif etiquetas & set(p.get("tracos") or []) and not (k == "lactose" and livre):
            tipo = "tracos"
        elif k in costuma and not sabe:
            tipo = "costuma"
        elif produto is not None and not sabe:
            tipo = "rotulo"
        else:
            continue
        out.setdefault(tipo, []).append(dito)
    for o in outras:
        s = simples(o)
        if s and (_tem(re.escape(s) + "s?", simples(nome)) or _tem(re.escape(s) + "s?", p.get("txt") or "")):
            out.setdefault("tem", []).append(o)
        elif s and produto is not None and not p.get("txt"):
            out.setdefault("rotulo", []).append(o)
    return out


def avisa(nome, produto, pessoas):
    """O aviso do item: {"txt": «Tem leite: Davi não pode.», "curto": «Tem leite», "tipo"} ou None. O que só o rótulo diz fica numa frase
    só, com quem não entrou nas outras: «Costuma ter glúten. Leia o rótulo por causa de Davi.»"""
    grupos, rotulo, costuma = {}, [], []
    for x in pessoas:
        d = da_pessoa(nome, produto, x["evita"], x["outras"])
        for tipo in ("tem", "tracos"):
            if d.get(tipo):
                grupos.setdefault((tipo, tuple(d[tipo])), []).append(x["nome"])
        if d.get("costuma") or d.get("rotulo") and not (d.get("tem") or d.get("tracos")):
            rotulo.append(x["nome"])
            costuma += [q for q in d.get("costuma") or [] if q not in costuma]
    if not grupos and not rotulo:
        return None
    frases, curto = [], ""
    for (tipo, que), quem in sorted(grupos.items(), key=lambda g: ORDEM.index(g[0][0])):
        frases.append(f"{'Tem' if tipo == 'tem' else 'Pode ter traços de'} {_e(que)}: {_quem(quem)}.")
        curto = curto or f"{'Tem' if tipo == 'tem' else 'Traços de'} {que[0]}"
    if costuma:
        frases.append(f"Costuma ter {_e(q for q in costuma if q != 'lactose' or 'leite' not in costuma)}.")
    if rotulo:
        frases.append(f"Leia o rótulo por causa de {_e(rotulo)}.")
    tipos = {g[0] for g in grupos} | ({"costuma"} if costuma else set()) | ({"rotulo"} if rotulo else set())
    return {"txt": " ".join(frases), "curto": curto or "Leia o rótulo", "tipo": min(tipos, key=ORDEM.index)}


def pessoas(lista):
    """As pessoas do integracao.json do CronologIA, limpas: [{nome, evita, outras}]."""
    out = []
    for x in lista if isinstance(lista, list) else []:
        nome = " ".join(str(x.get("nome") or "").split())[:40] if isinstance(x, dict) else ""
        evita = [k for k in ALIMENTOS if k in x["evita"]] if nome and isinstance(x.get("evita"), list) else []
        outras = [" ".join(o.split())[:30] for o in x["outras"][:5] if isinstance(o, str) and len(o.strip()) > 2] if nome and isinstance(x.get("outras"), list) else []
        if evita or outras:
            out.append({"nome": nome, "evita": evita, "outras": outras})
    return out[:20]
