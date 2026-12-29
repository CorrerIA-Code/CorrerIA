"""O preço que a própria página publica para os buscadores: o schema.org (em JSON-LD ou escrito nas marcas, com itemprop) e as meta tags de produto. Muda menos que o desenho do
site e diz de que produto é. Um leitor só, para as buscas do EconomIA e as Páginas vigiadas do CorrerIA.

O produto relacionado, o preço riscado e a parcela não entram. A página é de fora e pode ser má: ela é lida uma vez só, sem expressão que volte atrás."""
import contextlib
import html as html_mod
import json
import re
import unicodedata
from typing import NamedTuple

TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9:-]*)([^<>]*)>")
ATTRIBUTE = re.compile(r"""([a-zA-Z:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
STRUCK = {"del", "s", "strike"}
IN_STOCK = {"instock", "limitedavailability", "onlineonly", "instoreonly", "preorder", "presale", "backorder"}
NO_STOCK = {"outofstock", "soldout", "discontinued"}
PRODUCTS = {"product", "productgroup", "productmodel", "individualproduct", "someproducts"}
OFFERS = {"offer", "aggregateoffer", "offerfordemand", "offerforpurchase"}
RELATED = {"isrelatedto", "issimilarto", "isaccessoryorsparepartfor", "isconsumablefor", "isvariantof", "review", "itemreviewed"}  # outro produto, ou o mesmo de volta
OLD_PRICE = {"listprice", "strikethroughprice", "srp", "msrp", "regularprice", "invoiceprice"}  # o riscado, como o priceType diz
PART = re.compile(r"(?i)\b\d{1,2}\s{0,3}x\b|parcela|sem juros|/\s{0,3}m[eê]s|por m[eê]s")
WRITTEN = re.compile(r"(?i)(?:r\$|us\$|\$|€|£|[a-z]{3}\s)?\s{0,3}(\d[\d.,]{0,20})(?:\s{0,3}[a-z]{3})?")
PRICE_META = ("product:sale_price:amount", "product:price:amount", "og:price:amount", "og:price")
MAX_BLOCKS, MAX_BLOCK, MAX_NODES, MAX_PRODUCTS, MAX_DEPTH, MAX_VALUE = 40, 600_000, 6000, 400, 400, 300
SAME = 0.7  # quanto do nome do produto tem de estar no título da página


class Product(NamedTuple):
    name: str
    brand: str
    price: float
    coin: str
    stock: bool | None  # None: a página não diz
    url: str


class Published(NamedTuple):
    products: list
    meta: dict  # o que as meta tags dizem do produto da página: {price, coin, stock, brand, title}


def attributes(raw):
    return {m[1].lower(): m[2] or m[3] or m[4] or "" for m in ATTRIBUTE.finditer(raw[:4000])}


def number(value):
    """O número de «1.299,90», «1299.90» ou 1299.9; None quando não é um."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    if isinstance(value, str):
        text = value.strip().rstrip(".,")
        cut = max(text.rfind(","), text.rfind("."))
        cents = len(text) - cut - 1 if cut >= 0 and (1 <= len(text) - cut - 1 <= 2 or ("," in text and "." in text)) else 0
        digits = re.sub(r"[.,]", "", text)
        if not digits.isdigit() or len(digits) > 15:
            return None
        value = int(digits) / 10 ** cents
    return float(value) if 0 <= value < 1e12 else None


def _price(value):
    """O preço de um campo, também escrito com a moeda («R$ 12,90»); None na parcela e no que não é um preço."""
    if isinstance(value, str):
        text = " ".join(value.split())
        found = None if PART.search(text) else WRITTEN.fullmatch(text)
        value = found[1] if found else None
    return number(value) or None


def _word(value):
    """A última palavra de um endereço do schema.org: https://schema.org/InStock → instock."""
    return re.sub(r"[^a-z]", "", str(value or "").strip().lower().rstrip("/").rsplit("/", 1)[-1])


def _kinds(item):
    kinds = item.get("@type")
    return {_word(k) for k in (kinds if isinstance(kinds, list) else [kinds])}


def _list(value):
    return [x for x in (value if isinstance(value, list) else [value]) if isinstance(x, dict)]


def _text(value):
    value = value.get("name") if isinstance(value, dict) else value[0] if isinstance(value, list) and value else value
    return " ".join(html_mod.unescape(value).split())[:MAX_VALUE] if isinstance(value, str) else ""


def _offers(value):
    """As ofertas uma por uma: as de dentro de uma AggregateOffer, se ela as traz, ou ela mesma."""
    return [y for x in _list(value) for y in (_list(x.get("offers")) or [x])]


def _of_offer(offer):
    """(preço, moeda, estoque, endereço) de uma oferta; o preço é None quando ela só tem o riscado ou o da parcela."""
    specs = [s for s in _list(offer.get("priceSpecification")) if _word(s.get("priceType")) not in OLD_PRICE and not any(s.get(k) for k in ("billingDuration", "billingIncrement", "validForMemberTier"))]
    price = None if _word(offer.get("priceType")) in OLD_PRICE else _price(offer.get("price"))
    price = price or next((p for s in specs if (p := _price(s.get("price")))), None) or _price(offer.get("lowPrice"))
    coin = next((str(c).upper()[:3] for c in (offer.get("priceCurrency"), *(s.get("priceCurrency") for s in specs)) if c), "BRL")
    place = _word(offer.get("availability"))
    return price, coin, True if place in IN_STOCK else False if place in NO_STOCK else None, offer.get("url")


def product(item):
    """O Product de um objeto do schema.org; None quando não é um ou não tem preço. De várias ofertas, a menor das que têm estoque."""
    if not isinstance(item, dict) or not _kinds(item) & PRODUCTS:
        return None
    offers = [x for x in map(_of_offer, _offers(item.get("offers"))) if x[0]]
    if not offers:
        return None
    price, coin, stock, url = min([x for x in offers if x[2] is not False] or offers, key=lambda x: x[0])
    url = next((u for u in (item.get("url"), url) if isinstance(u, str) and u), "")
    return Product(_text(item.get("name")), _text(item.get("brand")), round(price, 2), coin, stock, url)


def _walk(value):
    """Os objetos de um JSON-LD, de fora para dentro, sem entrar nos produtos relacionados."""
    waiting, left = [value], MAX_NODES
    while waiting and left:
        left -= 1
        found = waiting.pop(0)
        if isinstance(found, dict):
            yield found
            waiting += [x for k, x in found.items() if isinstance(x, (dict, list)) and k.lower() not in RELATED]
        elif isinstance(found, list):
            waiting += [x for x in found if isinstance(x, (dict, list))]


def from_json(blocks):
    """Os produtos dos blocos de JSON-LD (o texto de cada um), na ordem da página."""
    out = []
    for raw in blocks:
        data = None
        for text in (raw, html_mod.unescape(raw)):
            with contextlib.suppress(ValueError, RecursionError):
                data = json.loads(text.strip())
                break
        out += [p for item in _walk(data) if (p := product(item))]
    return out[:MAX_PRODUCTS]


class _Marks:
    """O schema.org escrito nas marcas (itemscope, itemtype, itemprop): vira o mesmo objeto do JSON-LD."""

    def __init__(self):
        self.open, self.found, self.taking = [], [], []  # open: [(a marca, o objeto, riscado, o que ela colhe)]
        self.loose, self.coin = [], ""  # os preços soltos, fora de um objeto, e a moeda deles

    def start(self, name, attrs):
        """Uma marca que abre."""
        scope, struck = next((x[1] for x in reversed(self.open) if x[1] is not None), None), bool(self.open and self.open[-1][2]) or name in STRUCK
        prop, mine, taking = attrs.get("itemprop", "").split(" ")[0], None, None
        if "itemscope" in attrs:
            mine = {"@type": attrs.get("itemtype", "").split(" ")[0]}
            kind = _word(mine["@type"])
            if scope is None or not prop and kind not in OFFERS:
                if len(self.found) < MAX_PRODUCTS:
                    self.found.append(mine)
            elif prop.lower() not in RELATED:
                self._put(scope, prop or "offers", mine)
        elif prop:
            value = next((attrs[k] for k in ("content", "href", "src", "value") if attrs.get(k)), "")
            if not value and name not in VOID and len(self.taking) < 8:
                taking = [scope, prop, [], struck]
                self.taking.append(taking)
            elif value and not struck:
                self._put(scope, prop, html_mod.unescape(value)[:MAX_VALUE])
        if name not in VOID and len(self.open) < MAX_DEPTH:
            self.open.append((name, mine, struck, taking))
        elif taking:
            self.taking.remove(taking)

    def end(self, name):
        if not any(x[0] == name for x in self.open[-40:]):
            return
        while self.open:
            last, _, _, taking = self.open.pop()
            if taking:
                self.taking.remove(taking)
                if not taking[3]:
                    self._put(taking[0], taking[1], " ".join(html_mod.unescape("".join(taking[2])).split())[:MAX_VALUE])
            if last == name:
                break

    def text(self, raw):
        for taking in self.taking:
            if sum(map(len, taking[2])) < MAX_VALUE:
                taking[2].append(raw[:MAX_VALUE])

    def _put(self, scope, prop, value):
        if scope is None:
            if prop.lower() == "price" and len(self.loose) < 20:
                self.loose.append(value)
            elif prop.lower() == "pricecurrency" and isinstance(value, str):
                self.coin = self.coin or value
            return
        if isinstance(value, dict) and prop in scope:
            scope[prop] = [*_list(scope[prop]), value][:50]
        elif value:
            scope.setdefault(prop, value)


def read(html):
    """O Published de um HTML."""
    blocks, meta, marks, at = [], {}, _Marks(), 0
    uses_marks = "itemprop" in html or "itemProp" in html
    while (start := html.find("<", at)) >= 0:
        if uses_marks and marks.taking and start > at:
            marks.text(html[at:start])
        if html.startswith("<!--", start):
            end = html.find("-->", start + 4)
            if end < 0:
                break
            at = end + 3
            continue
        tag = TAG.match(html, start)
        if not tag:
            at = start + 1
            continue
        at, name = tag.end(), tag[2].lower()
        if tag[1]:
            if uses_marks:
                marks.end(name)
            continue
        attrs = attributes(tag[3]) if name in ("script", "meta") or uses_marks else {}
        if name in ("script", "style"):
            end = re.compile(rf"(?i)</{name}\s*>").search(html, at)
            if not end:
                break
            if "ld+json" in attrs.get("type", "").lower() and len(blocks) < MAX_BLOCKS:
                blocks.append(html[at:end.start()][:MAX_BLOCK])
            at = end.end()
            continue
        if name == "meta" and attrs.get("content"):
            for key in {(attrs.get(k) or "").lower() for k in ("property", "name")} - {""}:
                meta.setdefault(key, html_mod.unescape(attrs["content"])[:MAX_VALUE])
        if uses_marks:
            marks.start(name, attrs)
    products = from_json(blocks)
    products += [p for item in marks.found if (p := product(item))]
    prices = {p for x in marks.loose if (p := _price(x))}  # solto, sem dizer de que produto é: só vale quando é um só
    price = min((p for key in PRICE_META if (p := _price(meta.get(key)))), default=None) or _price(meta.get("price")) or (prices.pop() if len(prices) == 1 else None)
    place = _word(meta.get("product:availability") or meta.get("og:availability"))
    return Published(products[:MAX_PRODUCTS], {"price": price, "coin": (meta.get("product:price:currency") or meta.get("og:price:currency") or meta.get("pricecurrency") or marks.coin or "BRL").upper()[:3],
                                               "stock": True if place in IN_STOCK else False if place in NO_STOCK or place in ("oos", "esgotado", "indisponivel", "indisponvel") else None,
                                               "brand": meta.get("product:brand", ""), "title": meta.get("og:title", "")})


def _words(text):
    text = "".join(c for c in unicodedata.normalize("NFD", str(text or "").lower()) if not unicodedata.combining(c))
    return set(re.findall(r"[a-z]+|\d+", text))


def of_page(products, title):
    """O produto de que a página fala: o único dela, ou o que o título diz. None quando não dá para saber qual é."""
    rows = {}
    for p in products:
        rows.setdefault(" ".join(sorted(_words(p.name))), p)
    if len(rows) <= 1:
        return next(iter(rows.values()), None)
    said = _words(title)
    scores = sorted(((len(_words(p.name) & said) / max(1, len(_words(p.name))), len(_words(p.name)), i) for i, p in enumerate(rows.values())), reverse=True)
    best, second = scores[0], scores[1]
    if best[0] >= SAME and best[:2] > second[:2]:
        return list(rows.values())[best[2]]
    return next(iter(rows.values())) if len({(p.price, p.coin, p.stock) for p in rows.values()}) == 1 else None
