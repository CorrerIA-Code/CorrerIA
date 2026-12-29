"""O texto de uma página em linhas, com o miolo separado do que é volta (menu, rodapé, anúncio), e o preço e o estoque que o site escreve para os buscadores.

A página é de fora e pode ser má: cada pedaço dela é lido uma vez só, sem expressão que volte atrás, para uma página de 2 MB não prender o programa."""
import contextlib
import html as html_mod
import json
import re
from typing import NamedTuple

TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9:-]*)([^<>]*)>")
ATTRIBUTE = re.compile(r"""([a-zA-Z:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")
SKIPPED = {"script", "style", "noscript", "template", "svg", "title", "textarea", "select", "iframe", "object", "canvas", "audio", "video"}
WHOLE = {"script", "style"}  # sem o fim, o navegador também não mostra nada do que vem depois
STRUCK = {"del", "s", "strike"}  # o preço riscado
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BREAKS = {"address", "article", "aside", "blockquote", "body", "br", "button", "caption", "dd", "details", "dialog", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
          "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "label", "legend", "li", "main", "menu", "nav", "ol", "option", "p", "pre", "section", "summary", "table", "tr", "ul"}
CELLS = {"td", "th"}
CORE = {"main", "article", "section"}
SIDE = {"nav", "footer", "aside", "menu", "dialog"}
SIDE_ROLES = {"navigation", "contentinfo", "complementary", "banner", "search", "dialog", "alertdialog", "menu", "menubar", "status", "timer"}
SIDE_NAME = re.compile(r"(?i)^(?:ads?|advert\w*|adsbygoogle|publicidade|propaganda|an[uú]ncios?|patrocinad\w*|sponsor\w*|cookies?|consent\w*|lgpd|gdpr|newsletter|menu|navbar|nav|breadcrumbs?|"
                       r"sidebar|footer|rodape|relat(?:ed|ion)\w*|relacionad\w*|recomenda\w*|recommend\w*|social|share|compartilh\w*|coment[aá]rios?|comments?)(?:[-_].*)?$")
MAX_DEPTH = 400
MAX_LINE = 2000  # letras de uma linha; uma frase passa longe disso
LITTLE = 20  # letras: com menos que isso de miolo, a página não separa o miolo, e vale tudo
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú0-9«\"])")
SYMBOLS = {"R$": "BRL", "US$": "USD", "$": "USD", "€": "EUR", "£": "GBP"}
NAMES = {"BRL": "R$", "USD": "US$", "EUR": "€", "GBP": "£"}
MONEY = re.compile(r"(R\$|US\$|€|£|\$)\s{0,3}(\d[\d.,]{0,14})")
IN_STOCK = {"instock", "limitedavailability", "onlineonly", "instoreonly", "preorder", "presale", "backorder"}
NO_STOCK = {"outofstock", "soldout", "discontinued"}
PRICE_FIELDS = {"product:price:amount", "og:price:amount", "price"}
COIN_FIELDS = {"product:price:currency", "og:price:currency", "pricecurrency"}


class Line(NamedTuple):
    text: str
    side: bool  # do menu, do rodapé, de um anúncio


class Page(NamedTuple):
    title: str
    lines: list
    price: str  # «R$ 199,90», o do produto da página, como o site diz aos buscadores; "" sem ele
    stock: bool | None  # None: o site não diz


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


def money(value, coin="BRL"):
    """«R$ 1.299,90»; "" sem um número acima de zero."""
    amount = number(value)
    if not amount:
        return ""
    return f"{NAMES.get(coin, coin)} {amount:,.2f}".translate(str.maketrans(",.", ".,"))


def money_in(text):
    """Os valores em dinheiro de um texto, todos escritos do mesmo jeito."""
    return [x for x in (money(value, SYMBOLS[symbol]) for symbol, value in MONEY.findall(text)) if x]


def _attributes(raw):
    return {m[1].lower(): m[2] or m[3] or m[4] or "" for m in ATTRIBUTE.finditer(raw[:4000])}


def _is_side(name, attributes, core):
    names = f"{attributes.get('class', '')} {attributes.get('id', '')}".split()
    return name in SIDE or (name == "header" and not core) or attributes.get("role", "").lower() in SIDE_ROLES or any(SIDE_NAME.match(x) for x in names[:20])


class _Reader:
    """Uma passada pelo HTML."""

    def __init__(self, html):
        self.html, self.lines, self.now, self.data, self.meta, self.title = html, [], [], [], {}, ""
        self.open, self.counted, self.endless = [], {}, set()  # [(a marca, é volta, some, é miolo)]; quantas abertas de cada; as que não têm fim
        self.heading = False

    def read(self):
        at, html = 0, self.html
        while (start := html.find("<", at)) >= 0:
            self._text(html[at:start])
            if html.startswith("<!--", start):
                end = html.find("-->", start + 4)
                if end < 0:
                    return self._done()
                at = end + 3
                continue
            tag = TAG.match(html, start)
            if not tag:  # um «<» solto no texto
                self._text("<")
                at = start + 1
                continue
            at = self._tag(tag)
            if at < 0:
                return self._done()
        self._text(html[at:])
        return self._done()

    def _tag(self, tag):
        """Onde a leitura continua; -1: o resto não aparece."""
        closes, name = tag[1], tag[2].lower()
        if closes:
            self._close(name)
            return tag.end()
        attributes = _attributes(tag[3])
        self._note(name, attributes)
        if name in SKIPPED and name not in self.endless and not tag[3].endswith("/"):
            end = re.compile(rf"(?i)</{name}\s*>").search(self.html, tag.end())
            if end:
                if name == "title" and not self.title:
                    self.title = " ".join(html_mod.unescape(self.html[tag.end():end.start()]).split())[:300]
                elif name == "script" and "ld+json" in attributes.get("type", "").lower() and len(self.data) < 12:
                    self.data.append(self.html[tag.end():end.start()][:300_000])
                return end.end()
            if name in WHOLE:
                return -1
            self.endless.add(name)
        if name in BREAKS:
            self._break()
        elif name in CELLS:
            self.now.append(" ")
        if name not in VOID and len(self.open) < MAX_DEPTH:
            _, side, gone, core = self.open[-1] if self.open else ("", False, False, False)
            hidden = "hidden" in attributes or bool(re.search(r"(?i)display\s*:\s*none", attributes.get("style", "")))
            self.open.append((name, side or (name not in ("html", "body", *CORE) and _is_side(name, attributes, core)), gone or name in STRUCK or hidden, core or name in CORE))
            self.counted[name] = self.counted.get(name, 0) + 1
            self.heading = self.heading or name == "h1"
        return tag.end()

    def _close(self, name):
        if name in BREAKS:
            self._break()
        if name == "h1":
            self.heading = False
        if self.counted.get(name):
            while self.open:
                last = self.open.pop()[0]
                self.counted[last] -= 1
                if last == name:
                    break

    def _note(self, name, attributes):
        """O preço que o site escreve fora do texto: <meta property="product:price:amount"> e itemprop="price"."""
        field = (attributes.get("property") or attributes.get("itemprop") or attributes.get("name") or "").lower()
        if attributes.get("content") and field in PRICE_FIELDS | COIN_FIELDS and (name == "meta" or "itemprop" in attributes):
            self.meta.setdefault("price" if field in PRICE_FIELDS else "coin", attributes["content"])

    def _text(self, raw):
        if raw:
            self.now.append(" " if self.open and self.open[-1][2] else html_mod.unescape(raw) if "&" in raw else raw)

    def _break(self):
        """Fim de uma linha. Entre dois pedaços colados (<span>R$</span><span>199</span>), o espaço só entra se juntaria duas palavras."""
        text = ""
        for piece in self.now:
            text += " " + piece if text and piece and text[-1].isalnum() and piece[0].isalnum() else piece
        self.now = []
        side = bool(self.open and self.open[-1][1]) and not self.heading
        text = re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", text)
        for sentence in SENTENCE.split(" ".join(text.split())):
            if sentence:
                self.lines.append(Line(sentence[:MAX_LINE], side))

    def _done(self):
        self._break()
        return self


def _dicts(value, left=4000):
    """Todos os objetos de um JSON-LD, de fora para dentro."""
    waiting = [value]
    while waiting and left:
        left -= 1
        found = waiting.pop(0)
        if isinstance(found, dict):
            yield found
            waiting += [x for x in found.values() if isinstance(x, (dict, list))]
        elif isinstance(found, list):
            waiting += [x for x in found if isinstance(x, (dict, list))]


def _first(value):
    value = value[0] if isinstance(value, list) and value else value
    return value if isinstance(value, dict) else {}


def _product(data):
    """(o preço, tem em estoque) do produto da página. Com mais de um produto, não se sabe de qual a pessoa fala: vale o texto."""
    products = {}
    for raw in data:
        with contextlib.suppress(ValueError, RecursionError):
            for item in _dicts(json.loads(raw.strip())):
                kinds = item.get("@type") if isinstance(item.get("@type"), list) else [item.get("@type")]
                if item.get("offers") and any(str(k).lower() in ("product", "productgroup", "individualproduct") for k in kinds):
                    products.setdefault(str(item.get("name") or item.get("sku") or ""), item)
    if len(products) != 1:
        return "", None
    offer = _first(next(iter(products.values()))["offers"])
    inner, spec = _first(offer.get("offers")), _first(offer.get("priceSpecification"))
    pick = lambda key: next((x[key] for x in (offer, inner, spec) if x.get(key) not in (None, "")), None)  # noqa: E731
    value = next((v for v in (pick("price"), pick("lowPrice")) if number(v)), None)
    place = re.sub(r"[^a-z]", "", str(pick("availability") or "").lower().rsplit("/", 1)[-1])
    return money(value, str(pick("priceCurrency") or "BRL").upper()[:3]), True if place in IN_STOCK else False if place in NO_STOCK else None


def parse(html):
    """A Page de um HTML."""
    seen = _Reader(html).read()
    price, stock = _product(seen.data)
    price = price or money(seen.meta.get("price"), (seen.meta.get("coin") or "BRL").upper()[:3])
    core = sum(len(x.text) for x in seen.lines if not x.side)
    lines = seen.lines if core >= LITTLE else [Line(x.text, False) for x in seen.lines]
    return Page(seen.title, lines, price, stock)


def decode(raw, charset=""):
    """O texto dos bytes de uma página: o que o servidor diz, o que ela diz e, sem os dois, UTF-8. Muito site de prefeitura ainda manda em Latin-1."""
    written = re.search(rb"""(?i)<meta[^<>]{0,200}charset\s*=\s*["']?\s*([a-z0-9_-]{2,30})""", raw[:4096])
    for name in (charset, written[1].decode("ascii") if written else "", "utf-8"):
        with contextlib.suppress(LookupError, ValueError):
            if name:
                return raw.decode("cp1252" if name.lower() in ("iso-8859-1", "latin-1", "latin1") else name)
    text = raw.decode("utf-8", "replace")
    accents, broken = sum(c > "\x7f" for c in text), text.count("\ufffd")
    return text if accents > 2 * broken else raw.decode("cp1252", "replace")
