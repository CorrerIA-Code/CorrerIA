"""A simulação da busca de itens do EconomIA: o catálogo (items.json), as ofertas inventadas de cada cenário e o caminho
de verdade do servidor (direct_search, search_shopee, merge_categories, item_offers, list_data, brands_in_stores),
com lojas falsas no lugar da internet. Usado pelos cenários (test_scenarios.py) e pela rodada ao vivo (live_run.py).

As marcas das ofertas são inventadas (MARCAS); o catálogo só tem nomes genéricos. Nada aqui muda o server.py: as lojas
falsas entram pelo transporte (`http_json`, `_zip_direct`, `shopee_products`), como as do tests/support.py.
"""
import hashlib
import json
import urllib.parse
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.dirname(HERE)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

CATALOG = os.path.join(HERE, "items.json")
TEST_CEP = "01001000"  # o CEP dos exemplos
BRANDS = ("Alvorix", "Bemtal", "Corvelo", "Dunalvi", "Estrevo", "Fazendix", "Gravelu", "Horizal")
STORES = {"sim-alfa": "Mercado Alfa", "sim-beta": "Mercado Beta", "sim-gama": "Mercado Gama"}
SECTION = {"mercearia": "Mercearia", "laticinios": "Frios e Laticínios", "carnes_frios": "Açougue e Frios", "hortifruti": "Hortifruti",
         "padaria": "Padaria", "bebidas": "Bebidas", "limpeza": "Limpeza", "lavanderia": "Lavanderia", "higiene": "Higiene",
         "beleza": "Beleza", "bebe": "Bebê", "pet": "Pet Shop", "utilidades": "Utilidades"}
GROCERY = {"mercearia", "laticinios", "carnes_frios", "hortifruti", "padaria", "bebidas"}  # onde o cosmético é armadilha
SHAPES = ("c", "cx", "x", "pack", "fardo")  # como a loja escreve uma caixa de N (veja txt_size)


def norm(t):
    t = unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def slug(t, sep="-"):
    return re.sub(r"[^a-z0-9]+", sep, norm(t)).strip(sep)


def catalog():
    with open(CATALOG, encoding="utf-8") as f:
        return json.load(f)["itens"]


# ---------- tamanhos: o oráculo, escrito à parte do name_size do servidor ----------
SIZE = re.compile(r"^(?:(\d+)\s*x\s*)?(\d+(?:,\d+)?)\s*(ml|l|kg|g|un|m)$", re.I)
UNIT = {"ml": ("L", 0.001), "l": ("L", 1), "g": ("kg", 0.001), "kg": ("kg", 1), "un": ("un", 1), "m": ("m", 1)}
WRITING = {"l": "L", "ml": "ml", "kg": "kg", "g": "g", "m": "m"}


def size(txt):
    """"12x1 L" → {n: 12, cada: U: "l", total: Unidade: "L"} (o total na unidade comum do app)."""
    m = SIZE.match(str(txt).strip())
    if not m:
        raise ValueError("tamanho fora do formato: " + str(txt))
    n, each, u = int(m.group(1) or 1), float(m.group(2).replace(",", ".")), m.group(3).lower()
    unit, f = UNIT[u]
    return {"n": n, "cada": each, "u": u, "total": round(n * each * f, 4), "unidade": unit}


def _q(v):
    return f"{v:g}".replace(".", ",")


def txt_each(each, u):
    if u == "un":
        return f"{_q(each)} Unidade" + ("" if each == 1 else "s")
    return _q(each) + WRITING[u]


def txt_size(t, shape="c"):
    """O tamanho como a loja escreve: "1L"; a caixa de N em cada forma ("1L c/ 12", "12x1L", "1L Pack 12 Unidades"…)."""
    c, n = txt_each(t["cada"], t["u"]), t["n"]
    if n == 1:
        return c
    return {"c": f"{c} c/ {n}", "cx": f"{c} Caixa com {n}", "x": f"{n}x{c}", "pack": f"{c} Pack {n} Unidades",
            "fardo": f"Fardo {n} Unidades {c}"}[shape]


def take_pay(t, n=3):
    """O "leve N pague N-1" de um tamanho avulso: o título e o tamanho esperado (N vezes)."""
    return f"{txt_each(t['cada'], t['u'])} Leve {n} Pague {n - 1}", dict(t, n=t["n"] * n, total=round(t["total"] * n, 4))


def smaller(t):
    """Um tamanho menor que o de sempre (a metade), para o Comparar tamanhos."""
    if t["n"] > 1:
        return dict(t, n=max(1, t["n"] // 2), total=round(t["total"] / t["n"] * max(1, t["n"] // 2), 4)) if t["n"] >= 2 else None
    middle = t["cada"] / 2
    if t["u"] == "un" and middle != int(middle):
        return None
    if t["u"] in ("l", "kg") and middle < 1:
        return dict(t, cada=middle * 1000, u="ml" if t["u"] == "l" else "g", total=round(t["total"] / 2, 4))
    return dict(t, cada=middle, total=round(t["total"] / 2, 4))


def same_measure(a, b):
    return a and b and a[1] == b[1] and abs(a[0] - b[0]) <= max(a[0], b[0]) * 0.011


# ---------- as ofertas inventadas ----------
def base_price(it):
    h = int(hashlib.md5(it["nome"].encode("utf-8")).hexdigest()[:6], 16)
    return round(4 + (h % 2600) / 100, 2)


def price_of(it, total, factor=1.0):
    """O preço de um tamanho: o grande sai mais barato por medida (o expoente 0,9)."""
    b = size(it["base"])["total"]
    return round(base_price(it) * (total / b) ** 0.9 * factor, 2)


def right_section(it):
    return SECTION[it["setor"]] + "/" + it["tipo"][:1].upper() + it["tipo"][1:]


def bad_section(it, name):
    """A seção de um produto de outro tipo: uma palavra dele que o item não tem ("Leite de colônia" → Diversos/Colônia)."""
    ws_item = set(norm(it["nome"] + " " + it["tipo"]).split())
    for w in re.findall(r"[^\W\d_]{3,}", name):
        if norm(w) not in ws_item and norm(w) not in ("para", "com", "sem", "sabor"):
            return "Diversos/" + w[:1].upper() + w[1:]
    return "Diversos/Outros"


def offer(it, role, title, price, section, brand, awaited=None, k=0, tag=""):
    return {"id": f"{slug(it['nome'])}-{role}{'-' + slug(tag)[:24] if tag else ''}-{k}", "titulo": " ".join(title.split()),
            "preco": round(price, 2), "secao": section, "marca": brand, "papel": role, "esperado": awaited}


def title_of(it, brand, t, shape="c", name=None):
    return f"{name or it['titulo']} {brand} {txt_size(t, shape)}"


def right(it, k, factor=1.0, name=None, section=True, role="certo", t=None, shape="c"):
    """O produto do tipo do item, da marca k, no tamanho t (o de sempre, sem t), pelo preço do tamanho vezes o fator."""
    t = t or size(it["base"])
    return offer(it, role, title_of(it, BRANDS[k % len(BRANDS)], t, shape=shape, name=name), price_of(it, t["total"], factor),
                  right_section(it) if section else None, BRANDS[k % len(BRANDS)], (t["total"], t["unidade"]), k,
                  tag=f"{shape}-{_q(t['n'])}x{_q(t['cada'])}{t['u']}" if t["n"] > 1 or t["total"] != size(it["base"])["total"] else "")


def bad(it, whole_catalog=None):
    """[(papel, nome)]: as armadilhas, os cosméticos (num item de mercado) e o produto de outro tipo."""
    out = [("armadilha", a) for a in it.get("armadilhas") or []]
    if it["setor"] in GROCERY:
        out += [("cosmetico", c) for c in it.get("cosmeticos") or []]
    o = other_kind(it, whole_catalog) if whole_catalog else None
    if o:
        out.append(("outro", o))
    return out


def _head(kind):
    ws = kind.split()
    a, _, b = ws[0].partition("-")
    return a, ([b.replace("-", " ")] if b else []) + ws[1:]


def _matches(a, b):
    return a == b or (len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)))


def other_kind(it, whole_catalog):
    """Um produto de outro tipo do mesmo setor com as outras palavras do item ("Lava-louças em pó" → "Saponáceo louças em
    pó"; "Leite" → "Iogurte de leite"): a cabeça de outro item do setor, na mesma medida, que o item não usa."""
    ws_item = set(norm(it["nome"] + " " + it["tipo"]).split())
    _, rest = _head(it["tipo"])
    unit = size(it["base"])["unidade"]
    cands = []
    for o in whole_catalog:
        if o is it or o["setor"] != it["setor"] or size(o["base"])["unidade"] != unit:
            continue
        hdr, _ = _head(o["tipo"])
        if any(_matches(norm(hdr), w) for w in ws_item) or len(norm(hdr)) < 3:
            continue
        cands.append(hdr)
    if not cands:
        return None
    cands = sorted(set(cands))
    hdr = cands[int(hashlib.md5(it["nome"].encode("utf-8")).hexdigest()[:4], 16) % len(cands)]
    hdr = hdr[:1].upper() + hdr[1:]
    return f"{hdr} {' '.join(rest)}" if rest else f"{hdr} de {it['tipo']}"


def bad_value(it, role, name, k, factor):
    t = size(it["base"])
    return offer(it, role, f"{name} {BRANDS[k % len(BRANDS)]} {txt_size(t)}", price_of(it, t["total"], factor), bad_section(it, name),
                  BRANDS[k % len(BRANDS)], None, k, tag=name)


def without_size(it, k, factor):
    return offer(it, "sem_tamanho", f"{it['titulo']} {BRANDS[k % len(BRANDS)]}", price_of(it, size(it["base"])["total"], factor),
                  right_section(it), BRANDS[k % len(BRANDS)], None, k)


def typed(it):
    """O item como a pessoa digita depressa: o `digitado` do catálogo ou sem acento e sem hífen. None se não muda."""
    if it.get("digitado"):
        return it["digitado"]
    d = unicodedata.normalize("NFD", it["nome"]).encode("ascii", "ignore").decode("ascii").replace("-", " ").lower()
    d = " ".join(d.split())
    return d if d != " ".join(it["nome"].lower().split()) else None


def item_titles(it, whole_catalog):
    """Todos os nomes de produto que a simulação mostra para o item (o vocabulário das lojas falsas)."""
    out = []
    t = size(it["base"])
    for m in BRANDS:
        for name in [it["titulo"]] + [it[k] for k in ("sinonimo", "abreviado") if it.get(k)]:
            out.append(title_of(it, m, t, name=name))
        for role, name in bad(it, whole_catalog):
            out.append(f"{name} {m} {txt_size(t)}")
    return out


# ---------- as lojas falsas ligadas ao servidor ----------
def home_term(search_term, title):
    """A busca de mentira do site: o produto com alguma palavra do termo (a raiz de 4 letras: "açúcar" traz o refinado e o
    mascavo, "café" traz a cafeteira), como a busca de texto das lojas."""
    roots = {w[:4] for w in norm(search_term).split() if len(w) >= 3 and not w[0].isdigit()}
    return not roots or bool(roots & {w[:4] for w in norm(title).split()})


class Simulator:
    """Liga as lojas falsas ao módulo do servidor (o transporte) e roda o caminho de verdade de uma busca de item."""

    def __init__(self, S):
        from support import prod
        self.S, self.prod = S, prod
        self.stores, self.shopee = {}, None
        for k, name in STORES.items():
            S.VTEX_FOUND[k] = {"nome": name, "site": f"https://{k}.exemplo", "categoria": "mercados"}
        self.cats = {}
        S.http_json = self._http_json
        S._zip_direct = self._direct
        S.shopee_ready = lambda: self.shopee is not None
        S.shopee_products = lambda search_term, limit=20: [x for x in self.shopee or [] if home_term(search_term, x["productName"])][:limit]
        # o que a busca de um item aprende (códigos de barras, seções, parecidos, onde procurou) fica na memória: o mesmo
        # JSON, sem o disco (cada cenário começa do zero, e milhares de cenários não gravam milhares de arquivos)
        self.memoria = {getattr(S, k): None for k in ("MATCHED", "SIMILAR", "SEARCHED_ONES") if hasattr(S, k)}
        read, write = S.read_json, S.write_json

        def read_json(path, default_value=None):
            if path in self.memoria:
                v = self.memoria[path]
                return json.loads(v) if v is not None else default_value
            return read(path, default_value)

        def write_json(path, datum, mode=None):
            if path in self.memoria:
                self.memoria[path] = json.dumps(datum, ensure_ascii=False)
                return None
            return write(path, datum, mode)
        S.read_json, S.write_json = read_json, write_json

    def seed(self, whole_catalog):
        """O vocabulário das lojas (o que uma casa de verdade já viu nas buscas): todos os nomes da simulação."""
        names = [n for it in whole_catalog for n in item_titles(it, whole_catalog)]
        self.S.learn_names(names, BRANDS)
        self.S.stats_vocab()
        return len(names)

    def _http_json(self, url, timeout=15):
        for k in STORES:
            if url.startswith(f"https://{k}.exemplo/"):
                if "/intelligent-search/product_search/" in url:
                    # como a busca do site: o produto com alguma palavra do termo (a raiz de 4 letras: "açúcar" traz
                    # o refinado e o mascavo, "café" traz a cafeteira); o termo com marca ou variante traz o resto também
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("query", [""])[0]
                    return {"products": [p for p in self.stores.get(k) or [] if home_term(q, p["productName"])]}
                return [{"id": "sim1", "sellers": [{"id": "1", "name": STORES[k]}]}]
        raise OSError("fora da simulação: " + url[:80])

    def _direct(self, cfg, cats, every_one):
        for k in STORES:
            if k in self.stores and k in every_one:
                yield k, every_one[k], self.cats.get(k, "mercados"), "sim1", ""

    def _vtex(self, o):
        return self.prod(o["titulo"], o["preco"], section=o.get("secao"), brand=o["marca"], link=f"/sim-{o['id']}/p")

    def _no(self, o):
        return {"productName": o["titulo"], "priceMin": str(o["preco"]), "ratingStar": "4.8",
                "productLink": f"https://shopee.exemplo/sim-{o['id']}"}

    def cfg(self, item):
        return {"cep": TEST_CEP, "categorias": ["mercados", "online"], "lista": [{"produto": item}],
                "online": {"marketplaces": ["mercadolivre", "amazon", "shopee", "aliexpress"]}}

    def clear(self):
        """Cada cenário começa sem o que o anterior ensinou (códigos de barras, seções e parecidos)."""
        for k in self.memoria:
            self.memoria[k] = None

    def enable(self, stores, shopee=None):
        self.cats = {}
        self.stores = {k: [self._vtex(o) for o in ofs] for k, ofs in stores.items()}
        self.shopee = [self._no(o) for o in shopee] if shopee is not None else None

    def fetch(self, item, stores, shopee=None, relax=True, categories=None):
        """A busca de um item (o Buscar item: busca direta com a busca solta, mais a Shopee) até o que a tela recebe.
        categorias: {loja: "farmacias" ou "petshops"} para a loja que faz o papel da farmácia ou do pet shop (as outras são
        mercados): cada categoria tem o seu tamanho de sempre, como no app."""
        S = self.S
        self.clear()
        self.enable(stores, shopee)
        self.cats = dict(categories or {})
        cfg = self.cfg(item)
        res = S.direct_search(cfg, [item], tuple(dict.fromkeys(["mercados"] + list(self.cats.values()))), relax=relax)
        if shopee is not None:
            res += S.search_shopee(cfg, [item])
        return Result(S, item, cfg, res)

    def brands(self, item, stores):
        """O Escolher a marca: as linhas de brands_in_stores, ou None sem a função."""
        if not hasattr(self.S, "brands_in_stores"):
            return None
        self.clear()
        self.enable(stores)
        return self.S.brands_in_stores(self.cfg(item), item, ("mercados",))[0]


ID = re.compile(r"sim-([a-z0-9_-]+?)(?:/p)?$")


def id_of(link):
    m = ID.search(str(link or ""))
    return m.group(1) if m else None


class Result:
    """O que a busca deixou para a tela: o preço de cada loja (com o id da oferta), os outros tamanhos, a base, os parecidos
    e, pelo list_data, o mais barato e a economia."""

    def __init__(self, S, item, cfg, res):
        self.item = item
        cats = [c for c, _ in res]
        self.network = {r["id"]: r["nome"] for c in cats for r in c.get("redes") or []}
        ent = S.merge_categories([p for _, p in res]).get(item)
        io = S.item_offers(item, ent) if ent else None
        self.base = (io or {}).get("base")
        self.price_values, self.sizes = [], []
        # O preço "à parte" (sem tamanho, ou fora do comum: um kit) fica fora do mais barato e da economia da tela
        self.separate_part = {self.network.get(r, r): m for r, m in ((io or {}).get("a_parte") or {}).items()}
        if io:
            links = io.get("links") or {}
            for rid, v in io["precos"].items():
                self.price_values.append({"loja": self.network.get(rid, rid), "preco": S.total_value(v), "id": id_of(links.get(rid)),
                                    "a_parte": self.separate_part.get(self.network.get(rid, rid))})
            for t in io.get("tamanhos") or []:
                self.sizes.append({"loja": self.network.get(t["rede"], t["rede"]), "quantidade": t["quantidade"], "preco": t["preco"],
                                      "id": id_of(t.get("fonte")), "unidade": (self.base or {}).get("unidade")})
        of = {"categorias": cats, "lista": [io] if io else []}
        items, _ = S.list_data(cfg, of)
        self.dl = items[0] if items else {}
        self.economia = self.dl.get("economia")
        self.similar = list((S.read_json(S.SIMILAR, {}) or {}).get(norm(item)) or [])

    def ids(self):
        return {p["id"] for p in self.price_values} | {t["id"] for t in self.sizes}

    def stores(self):
        return {p["loja"] for p in self.price_values}

    def summary(self):
        ps = "; ".join(f"{p['loja']} R$ {p['preco']:.2f} ({p['id']}{', à parte: ' + p['a_parte'] if p['a_parte'] else ''})"
                       for p in self.price_values) or "nenhum preço"
        ts = "; ".join(f"{t['loja']} {t['quantidade']:g} {t['unidade']} ({t['id']})" for t in self.sizes)
        return f"preços: {ps}" + (f" | tamanhos: {ts}" if ts else "") + (f" | parecido em {', '.join(self.similar)}" if self.similar else "")


# ---------- o juiz do tipo (para a rodada ao vivo: independente do casamento do app) ----------
def _root(w):
    return w[:-2] if w.endswith("es") and len(w) > 5 else w[:-1] if w.endswith("s") and len(w) > 3 else w


def _has(w, pp):
    """A palavra está no nome? A raiz igual ou, de 6 letras para cima, as 5 primeiras ("recheado" e "recheio")."""
    r = _root(w)
    return any(_root(x) == r or (len(w) >= 6 and len(x) >= 6 and x[:5] == w[:5]) for x in pp)


def sentence_at(sentence, text):
    """A frase (as palavras dela, em ordem, sem as de ligação) está no texto?"""
    f = [_root(w) for w in norm(sentence).split() if w not in ("de", "da", "do", "para", "com", "em", "e", "a", "o")]
    t = [_root(w) for w in norm(text).split() if w not in ("de", "da", "do", "para", "com", "em", "e", "a", "o")]
    return bool(f) and any(t[i:i + len(f)] == f for i in range(len(t) - len(f) + 1))


def same_kind(it, name):
    """O produto é do tipo do item? As palavras do tipo (ou do sinônimo) no começo do nome, sem uma armadilha nem um
    cosmético do catálogo no nome. É um juiz à parte, só para o relatório ao vivo (não é o casamento do app)."""
    if trap_at(it, name):
        return False
    pp = norm(name).split()
    for kind in [it["tipo"]] + [it[k] for k in ("sinonimo", "abreviado") if it.get(k)]:
        ws = [w for w in norm(kind).split() if w not in ENABLE]
        if ws and any(_root(ws[0]) == _root(x) for x in pp[:2]) and all(_has(w, pp) for w in ws[1:]):
            return True
    return False


ENABLE = ("de", "da", "do", "para", "com", "em", "e", "sem", "a", "o")


def trap_at(it, name):
    """A armadilha, o cosmético ou o outro tipo do catálogo cujas palavras estão todas no nome (e que não é o próprio tipo)."""
    pp = norm(name).split()
    for role, r in bad(it):
        ws = [w for w in norm(r).split() if w not in ENABLE]
        if ws and all(_has(w, pp) for w in ws) and not sentence_at(r, it["tipo"]):
            return r
    return None
