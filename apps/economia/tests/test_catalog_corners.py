"""As lojas que só deixam abrir as páginas de produto, nos cantos: quantas listas se baixam, a que não responde, a página aberta hoje e o que se lê dela.
Lojas inventadas."""
import gzip
import importlib
import unittest
from unittest import mock

from support import clean, server

FRESH = "2099-01-01T00:00:00+00:00"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.C, cls.Q = importlib.import_module("stores.catalog"), importlib.import_module("search.silent_stores")

    def setUp(self):
        self.Q.reset_query()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Page(Base):
    def test_four_words_look_like_a_product(self):
        self.assertEqual([self.C.looks_like_product("https://sol.example/" + p) for p in ("cafe-torrado-sol-forte", "cafe-torrado-sol", "cafe-torrado-sol-forte/p", "cafe-500-g", "marca/cafe")], [1, 0, 4, 2, -5])

    def test_the_brand_the_page_says(self):
        page = '<title>Café Forte 500 g</title><meta property="product:price:amount" content="10.50"><meta property="product:brand" content="Sol">'
        self.assertEqual(self.C.page_price(page), {"nome": "Café Forte 500 g", "marca": "Sol", "preco": 10.5, "disponivel": True})

    def test_no_more_than_forty_lists(self):
        asked = []
        index = "<sitemapindex>" + "".join(f"<loc>https://sol.example/produtos-{i}.xml</loc>" for i in range(50))

        def download(u, most, timeout):
            asked.append(u)
            return (index if u.endswith("/sitemap.xml") else f"<loc>{u}/p</loc>").encode(), ""
        self.swap(self.C.web, "download", download)
        self.assertEqual(len(self.C.download_catalog("https://sol.example", {})["urls"]), 39)
        self.assertEqual(len(asked), 40)

    def test_a_small_file_that_opens_too_big(self):
        """O .gz que vira mais de 80 MB fica de fora inteiro; os outros continuam."""
        big = gzip.compress(b"<loc>https://lua.example/bomba/p</loc>" + b" " * (80 * 1024 * 1024), 1)
        good = gzip.compress(b"<loc>https://lua.example/cafe/p</loc>")
        self.swap(self.C.web, "download", lambda u, most, timeout: (big if "big" in u else good, ""))
        self.assertEqual(self.C.download_catalog("https://lua.example", {"sitemaps": ["https://lua.example/big.gz", "https://lua.example/ok.gz"]})["urls"], ["https://lua.example/cafe/p"])


class WhatLeftTheLine(Base):
    """O site tem duas listas de produtos; numa leitura, uma delas não responde."""
    SHOP = "https://sol.example"

    def reads(self, **lists):
        """`lists`: {a lista: os produtos dela, ou None quando ela não responde}; None no índice: ele não responde."""
        def download(u, most, timeout):
            name = u.rsplit("/", 1)[-1].split(".")[0]
            if name == "sitemap" and lists.get("sitemap", True):
                return ("<sitemapindex>" + "".join(f"<loc>{self.SHOP}/{n}-produto.xml</loc>" for n in ("a", "b"))).encode(), ""
            rows = lists.get(name.split("-")[0])
            if rows is None:
                raise OSError("fora do ar")
            return "".join(f"<loc>{self.SHOP}/{r}/p</loc>" for r in rows).encode(), ""
        self.swap(self.C.web, "download", download)
        file = self.C.catalog_file(self.SHOP)
        kept = self.S.read_json(file, {}) or {}
        if kept:
            self.S.write_json(file, dict(kept, em="2020-01-01T00:00:00+00:00"))
        return [u.split("/")[-2] for u in self.C.download_catalog(self.SHOP, {})["urls"]]

    def test_only_the_silent_list_keeps_what_it_had(self):
        self.assertEqual(self.reads(a=["cafe-velho", "leite"], b=["arroz"]), ["cafe-velho", "leite", "arroz"])
        self.assertEqual(self.reads(a=["cafe-novo", "leite"], b=None), ["cafe-novo", "leite", "arroz"], "o café velho saiu, e a lista que não respondeu fica")
        self.assertEqual(self.reads(a=None, b=["feijao"]), ["feijao", "cafe-novo", "leite"])
        self.assertEqual(self.reads(sitemap=None), ["feijao", "cafe-novo", "leite"], "nada respondeu: fica tudo")
        self.assertEqual(self.reads(a=["leite"], b=["feijao"]), ["leite", "feijao"])

    def test_what_was_kept_before_knows_no_list(self):
        """Do guardado de antes não se sabe de qual lista cada um veio: fica tudo até as duas responderem."""
        self.S.write_json(self.C.catalog_file(self.SHOP), {"em": "2020-01-01T00:00:00+00:00", "urls": [f"{self.SHOP}/cafe-velho/p"]})
        self.assertEqual(self.reads(a=["cafe-novo"], b=None), ["cafe-novo", "cafe-velho"])
        self.assertEqual(self.reads(a=["cafe-novo"], b=None), ["cafe-novo", "cafe-velho"])
        self.assertEqual(self.reads(a=["cafe-novo"], b=["arroz"]), ["cafe-novo", "arroz"])

    def test_a_page_that_is_gone_gives_its_place(self):
        """Duas páginas que não existem mais não tomam o lugar da do produto novo."""
        gone = self.C.urllib.error.HTTPError("u", 404, "", None, None)

        def page(u):
            if "velho" in u:
                raise gone
            return '<script type="application/ld+json">{"@type": "Product", "name": "Café Lume Novo Torrado 500 g", "offers": {"price": "12.90", "availability": "InStock"}}</script>'
        self.swap(self.C.web, "page_txt", page)
        self.swap(self.C.time, "sleep", lambda s: None)
        cat = {"urls": [f"{self.SHOP}/cafe-lume-{n}/p" for n in ("velho-a", "velho-b", "novo-torrado-500-g")]}
        for _ in range(2):  # agora, e depois com as que não existem já anotadas
            cands, _, error = self.C._products_of(self.SHOP, {}, cat, "Café Lume")
            self.assertEqual(([c["preco"] for c in cands], error), ([12.9], None))


class Searching(Base):
    def search(self, stores, items, prices=None, catalogs=None, most=6, per_store=40, kind="mercados", **more):
        """`stores`: {nome: o que se sabe do site}; `prices(u, cat)`: o que a página diz. Devolve os nomes perguntados e o resultado."""
        memo = {f"https://{n.lower()}.example": {"nome": n, "paginas": True, **m} if m is not None else {"paginas": True} for n, m in stores.items()}
        self.S.write_json(self.S.SITE_STORES, memo)
        asked, self.opened = [], []
        self.swap(self.C, "MAX_CATALOGS", most)
        self.swap(self.C, "CATALOG_ITEMS", per_store)
        self.swap(self.C.turns, "TURNS", self.S.DATA + f"/vez-{self.id()}.json")
        self.swap(self.C.search_prompts, "store_category", lambda name, near: kind)
        self.swap(self.C, "download_catalog", lambda origin, m: asked.append(m["nome"]) or (catalogs or {}).get(m["nome"], {"em": FRESH, "urls": ["x"], "precos": {}}))
        self.swap(self.C, "search_catalog", lambda urls, name, n=2: [f"https://sol.example/{name.lower()}"])
        self.swap(self.C, "product_price", lambda origin, cat, u, notifies: self.opened.append(u) or (prices(u, cat) if prices else None))
        return asked, self.C.search_catalogs({"lista": [{"produto": n} for n in items]}, items)

    def test_which_stores(self):
        """A que também tem a busca aberta é perguntada por ela; a sem nome e a sem páginas ficam de fora."""
        stores = {"Sol": {"vtex": True, "permite": False}, "Lua": {"vtex": True, "permite": True}, "Mar": {"paginas": False}, "Rio": None}
        self.assertEqual(self.search(stores, ["Café"])[0], ["Sol"])

    def test_the_lists_of_one_search(self):
        """A lista de hoje não conta; das outras baixam duas, e a terceira fica para a próxima busca."""
        self.C.os.makedirs(self.C.CATALOGS, exist_ok=True)
        self.S.write_json(self.C.catalog_file("https://aaa.example"), {"em": FRESH, "urls": ["x"]})
        self.assertEqual(self.search({"Aaa": {}, "Bbb": {}, "Ccc": {}, "Ddd": {}}, ["Café"], most=2)[0], ["Aaa", "Bbb", "Ccc"])
        self.assertEqual(self.Q.LATER, {("", "ddd")})

    def test_the_items_of_one_search(self):
        for n in ("xxx", "yyy", "zzz"):
            self.C.os.makedirs(self.C.CATALOGS, exist_ok=True)
            self.S.write_json(self.C.catalog_file(f"https://{n}.example"), {"em": FRESH, "urls": ["x"]})
        self.assertEqual(self.search({"Xxx": {}, "Yyy": {}, "Zzz": {}}, ["Café"], most=2, per_store=1)[0], ["Xxx", "Yyy"])
        self.assertIn(("", "zzz"), self.Q.LATER)

    def test_a_store_with_no_list(self):
        """Sem a lista porque não respondeu, a loja é muda; com a lista vazia de hoje, ela só não tem produto."""
        self.search({"Sol": {}, "Lua": {}}, ["Café"], catalogs={"Sol": {}, "Lua": {"em": FRESH, "urls": []}})
        self.assertEqual(self.Q.SILENT_STORES, ["Sol"])

    def test_when_to_give_up(self):
        """Três erros seguidos; a página aberta agora recomeça a conta, e a guardada, não."""
        items, caiu = ["Arroz", "Café", "Feijão", "Leite", "Pão"], OSError("caiu")

        def says(script):
            left = iter(script)

            def prices(u, cat):
                what = next(left)
                if isinstance(what, Exception):
                    raise what
                if what == "agora":
                    cat["precos"][u] = {"r": None}
            return prices
        for script, opened, mute in (([caiu] * 5, 3, True), ([TimeoutError()] * 5, 2, True), ([caiu, caiu, "guardada", caiu, caiu], 4, True), ([caiu, caiu, "agora", caiu, caiu], 5, False)):
            self.Q.reset_query()
            kept = {"https://sol.example/feijão": {"r": None}}
            self.search({"Sol": {}}, items, says(script), {"Sol": {"em": FRESH, "urls": ["x"], "precos": kept}} if "guardada" in script else {"Sol": {"em": FRESH, "urls": ["x"], "precos": {}}})
            self.assertEqual((len(self.opened), bool(self.Q.SILENT_STORES)), (opened, mute), script)

    def test_what_comes_from_the_page(self):
        pages = {"café": {"nome": "Café Sol 500 g", "preco": 10, "disponivel": True}, "chá": {"nome": "Chá", "preco": 5, "disponivel": False}, "pão": {"preco": 3, "disponivel": True}, "leite": None}
        built = []
        real = self.C.search_direct.build_item
        self.swap(self.C.search_direct, "build_item", lambda name, cands, **k: built.append((name, next(iter(cands.values())))) or real(name, cands, **k))
        _, out = self.search({"Sol": {}}, ["Café", "Chá", "Leite", "Pão"], lambda u, cat: pages[u.rsplit("/", 1)[1]])
        self.assertEqual([(n, c[0]["nome"], c[0]["tam"]) for n, c in built], [("Café", "Café Sol 500 g", (.5, "kg")), ("Pão", self.C.text.url_text("https://sol.example/pão"), None)])
        store, = out[0][0]["lojas"]
        self.assertEqual(store["site"], "https://sol.example")


if __name__ == "__main__":
    unittest.main()
