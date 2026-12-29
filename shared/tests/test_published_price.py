"""O preço que a página publica para os buscadores (python/published_price.py): o JSON-LD, o schema.org nas marcas e as meta tags. Lojas, produtos e preços inventados."""
import json
import time
import unittest

from shared import published_price as P


def ld(*data):
    return "".join(f'<script type="application/ld+json">{json.dumps(d)}</script>' for d in data)


def product(name="Cafeteira Aurora", offers=None, **more):
    return {"@context": "https://schema.org", "@type": "Product", "name": name, "offers": {"@type": "Offer", "price": "199.90"} if offers is None else offers, **more}


def prices(html):
    return [(p.name, p.price) for p in P.read(html).products]


class JsonTest(unittest.TestCase):
    def one(self, offers):
        return P.product(product(offers=offers))

    def test_the_price_that_counts(self):
        for offers, price in (({"price": "1.299,90"}, 1299.9), ({"price": 17}, 17.0), ({"price": "R$ 12,90"}, 12.9), ([{"price": "5.29"}, {"price": "4.99"}], 4.99), ({"lowPrice": "89,90", "highPrice": "120"}, 89.9),
                              ({"@type": "AggregateOffer", "lowPrice": 50, "offers": [{"price": 99, "availability": "OutOfStock"}, {"price": 109}]}, 109.0),
                              ({"priceSpecification": [{"priceType": "https://schema.org/StrikethroughPrice", "price": 299}, {"price": 199}]}, 199.0),
                              ({"priceSpecification": [{"@type": "UnitPriceSpecification", "price": 19.9, "billingDuration": 10}, {"price": 199}]}, 199.0),
                              ({"priceSpecification": {"price": 150, "validForMemberTier": {"name": "Clube"}}, "lowPrice": 180}, 180.0)):
            with self.subTest(offers):
                self.assertEqual(self.one(offers).price, price)
        for offers in ({"price": "10x de R$ 19,90"}, {"price": "consulte"}, {"price": 0}, {"price": True}, {}, [], "x", {"priceType": "ListPrice", "price": 299}):
            with self.subTest(offers):
                self.assertIsNone(self.one(offers))

    def test_stock_coin_brand_and_link(self):
        for place, stock in (("https://schema.org/InStock", True), ("OutOfStock", False), ("http://schema.org/SoldOut/", False), ("", None), ("outra coisa", None)):
            self.assertIs(self.one({"price": 1, "availability": place}).stock, stock, place)
        p = P.product(product(offers={"price": 5, "priceCurrency": "usd", "url": "/p/1"}, brand={"name": "Lume &amp; Cia"}))
        self.assertEqual((p.coin, p.brand, p.url), ("USD", "Lume & Cia", "/p/1"))

    def test_where_the_products_are(self):
        self.assertEqual(prices(ld({"@graph": [{"@type": "BreadcrumbList"}, product()]}, {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "item": product("Panela 20 cm", {"price": 50})}]})),
                         [("Cafeteira Aurora", 199.9), ("Panela 20 cm", 50.0)])
        self.assertEqual(prices(ld(product(isRelatedTo=[product("Filtro", {"price": 9})], isSimilarTo=product("Outra", {"price": 8}), review={"itemReviewed": product("Mais uma", {"price": 7})}))), [("Cafeteira Aurora", 199.9)], "o relacionado não entra")
        self.assertEqual(prices('<script type="application/ld+json">{quebrado</script>' + ld(product()).replace('"', "&quot;").replace("type=&quot;application/ld+json&quot;", 'type="application/ld+json"')), [("Cafeteira Aurora", 199.9)])
        self.assertEqual(prices("<!-- " + ld(product()) + " -->"), [])


class MarksTest(unittest.TestCase):
    PAGE = """<div itemscope itemtype="https://schema.org/Product"><h1 itemprop="name">Cafeteira <b>Aurora</b></h1><p itemprop="brand" itemscope itemtype="https://schema.org/Brand"><meta itemprop="name" content="Lume"></p>
<div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><del><span itemprop="price">299,90</span></del><meta itemprop="priceCurrency" content="BRL"><span itemprop="price"><i>R$</i> 199,90</span>
<span itemprop="price">10x de R$ 19,99</span><link itemprop="availability" href="https://schema.org/InStock"></div>
<ul><li itemprop="isRelatedTo" itemscope itemtype="https://schema.org/Product"><b itemprop="name">Filtro</b><i itemprop="offers" itemscope itemtype="https://schema.org/Offer"><u itemprop="price" content="9.90"></u></i></li></ul></div>"""

    def test_a_product_in_the_marks(self):
        self.assertEqual(P.read(self.PAGE).products, [P.Product("Cafeteira Aurora", "Lume", 199.9, "BRL", True, "")])

    def test_a_list_of_products(self):
        card = '<li itemscope itemtype="http://schema.org/Product"><a itemprop="url" href="/p/{0}"><span itemprop="name">Produto {0}</span></a><div itemprop="offers" itemscope itemtype="http://schema.org/Offer"><b itemprop="price" content="{0}.50"></b></div></li>'
        self.assertEqual([(p.name, p.price, p.url) for p in P.read("<ul>" + "".join(card.format(i) for i in (1, 2, 3)) + "</ul>").products], [("Produto 1", 1.5, "/p/1"), ("Produto 2", 2.5, "/p/2"), ("Produto 3", 3.5, "/p/3")])

    def test_a_loose_price(self):
        self.assertEqual(P.read('<b itemprop="price" content="7">sete</b>').meta["price"], 7.0)
        self.assertIsNone(P.read('<b itemprop="price" content="7"></b><b itemprop="price">9,90</b>').meta["price"], "dois preços soltos: não se sabe qual")


class MetaTest(unittest.TestCase):
    def test_the_tags_of_the_product(self):
        meta = P.read("""<META content='12,90' property="product:price:amount"><meta name=og:title content="Leite &amp; Cia"><meta property="product:sale_price:amount" content="11,90"><meta property="og:availability" content="Esgotado">
<meta property="product:brand" content="Lume">""").meta
        self.assertEqual(meta, {"price": 11.9, "coin": "BRL", "stock": False, "brand": "Lume", "title": "Leite & Cia"})
        self.assertEqual(P.read('<meta property="product:price:amount" content="49.90"><meta property="product:price:currency" content="usd">').meta["coin"], "USD")
        self.assertIsNone(P.read('<meta name="price" content="combinar">').meta["price"])


class PageTest(unittest.TestCase):
    def choose(self, title, *names_and_prices):
        found = P.of_page([P.Product(n, "", p, "BRL", None, "") for n, p in names_and_prices], title)
        return found and found.name

    def test_which_product_the_page_is_about(self):
        a, b, c = ("Café Aurora 500 g", 17.9), ("Café Aurora 500 g Extra Forte", 19.9), ("Filtro de papel", 5.0)
        self.assertEqual(self.choose("", a), a[0], "só um")
        self.assertEqual(self.choose("Café Aurora 500g | Mercado Lume".replace("500g", "500 g"), c, b, a), a[0])
        self.assertEqual(self.choose("CAFE AURORA 500 G EXTRA FORTE", a, b, c), b[0])
        self.assertIsNone(self.choose("Ofertas da semana", a, c))
        self.assertIsNone(self.choose("", a, c))
        self.assertEqual(self.choose("Camiseta", ("Camiseta azul P", 30.0), ("Camiseta azul M", 30.0)), "Camiseta azul P", "todos com o mesmo preço")
        self.assertIsNone(P.of_page([], "x"))


class HostileTest(unittest.TestCase):
    def test_a_page_made_to_hang_does_not(self):
        begin = time.monotonic()
        for html in ("<div itemscope itemprop=x>" * 60000, "<b itemprop=price>" * 60000, "<" * 500000, "<script>" * 100000, "<!--" * 200000, '<b itemprop="price">' + "9" * 900000, "<a " + "x=" * 400000,
                     '<script type="application/ld+json">' + "[" * 200000 + "</script>", ld([product(f"Produto {i}") for i in range(3000)])):
            P.read(html)
        self.assertLess(time.monotonic() - begin, 25)


if __name__ == "__main__":
    unittest.main()
