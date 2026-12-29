"""O texto de uma página em linhas, com o miolo separado do que é volta (menu, rodapé, anúncio), e o preço e o estoque que o site escreve para os buscadores.

A página é de fora e pode ser má: cada pedaço dela é lido uma vez só, sem expressão que volte atrás, para uma página de 2 MB não prender o programa."""
import contextlib
import html as html_mod
import re
from typing import NamedTuple

from shared import published_price
from shared.published_price import TAG, number

SKIPPED = {"script", "style", "noscript", "template", "svg", "title", "textarea", "select", "iframe", "object", "canvas", "audio", "video"}
WHOLE = {"script", "style"}  # sem o fim, o navegador também não mostra nada do que vem depois
STRUCK = published_price.STRUCK  # o preço riscado
VOID = published_price.VOID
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


class Line(NamedTuple):
    text: str
    side: bool  # do menu, do rodapé, de um anúncio


class Page(NamedTuple):
    title: str
    lines: list
    price: str  # «R$ 199,90», o do produto da página, como o site diz aos buscadores; "" sem ele
    stock: bool | None  # None: o site não diz


def money(value, coin="BRL"):
    """«R$ 1.299,90»; "" sem um número acima de zero."""
    amount = number(value)
    if not amount:
        return ""
    return f"{NAMES.get(coin, coin)} {amount:,.2f}".translate(str.maketrans(",.", ".,"))


def money_in(text):
    """Os valores em dinheiro de um texto, todos escritos do mesmo jeito."""
    return [x for x in (money(value, SYMBOLS[symbol]) for symbol, value in MONEY.findall(text)) if x]


def _is_side(name, attributes, core):
    names = f"{attributes.get('class', '')} {attributes.get('id', '')}".split()
    return name in SIDE or (name == "header" and not core) or attributes.get("role", "").lower() in SIDE_ROLES or any(SIDE_NAME.match(x) for x in names[:20])


class _Reader:
    """Uma passada pelo HTML."""

    def __init__(self, html):
        self.html, self.lines, self.now, self.title = html, [], [], ""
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
        attributes = published_price.attributes(tag[3])
        if name in SKIPPED and name not in self.endless and not tag[3].endswith("/"):
            end = re.compile(rf"(?i)</{name}\s*>").search(self.html, tag.end())
            if end:
                if name == "title" and not self.title:
                    self.title = " ".join(html_mod.unescape(self.html[tag.end():end.start()]).split())[:300]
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


def parse(html):
    """A Page de um HTML."""
    seen, said = _Reader(html).read(), published_price.read(html)
    product = published_price.of_page(said.products, said.meta["title"] or seen.title)  # com mais de um e sem o título dizer qual, vale o texto
    price = money(product.price, product.coin) if product else money(said.meta["price"], said.meta["coin"])
    stock = product.stock if product else said.meta["stock"]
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
