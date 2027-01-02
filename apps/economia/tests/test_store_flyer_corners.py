"""O encarte do site de uma loja, nos cantos: a página só de texto, o que se baixa, as partes e a validade. Páginas, loja e respostas inventadas; nada sai
daqui."""
import importlib
import unittest
from unittest import mock

from support import clean, server

SITE = "https://sol.example/ofertas"
STORE = {"nome": "Mercado Sol", "site": SITE, "categoria": "mercados"}


class StoreFlyer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.F = importlib.import_module("flyers.store_site")

    def setUp(self):
        self.web, self.most, self.asked, self.opened = {}, {}, [], []
        self.answers = []
        self.swap(self.F.aggregators, "aggreg_allows", lambda url: True)
        self.swap(self.F.web, "download", self.download)
        self.swap(self.F.page_browser, "read", lambda url, page: self.opened.append(url) or (None, None))
        self.swap(self.F.requests, "call_ai_task", self.ai)
        self.swap(self.F.options, "at_most", lambda what, cfg: 20)
        self.swap(self.F.dates, "today_br", lambda: "2026-06-20")
        self.swap(self.F, "FILES_A_REQUEST", 2)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def download(self, url, most):
        self.most[url.rsplit("/", 1)[-1]] = most
        return self.web[url.rsplit("/", 1)[-1]]

    def ai(self, task, text, files=(), **_):
        self.asked.append((text, [len(d) for d, _ in files], [k for _, k in files]))
        said = self.answers.pop(0) if self.answers else {"ofertas": []}
        if isinstance(said, Exception):
            raise said
        return said

    def page(self, body, **files):
        self.web = {"ofertas": (body.encode(), "text/html"), **{n.replace("_", "."): f for n, f in files.items()}}

    def read(self, **cfg):
        return self.F.read_flyer(STORE, {"lista": [{"produto": "Café"}], **cfg})

    def test_a_page_of_text(self):
        """Com duzentas letras já dá para ler; com uma a menos, a página pode só se montar num navegador."""
        self.page("<p>" + "a" * 200 + "</p>")
        self.read()
        self.assertEqual((len(self.asked), self.opened), (1, []))
        self.assertIn("a" * 200, self.asked[0][0])
        self.assertIn("Lista de compras do morador: 1) Café", self.asked[0][0])
        self.page("<p>" + "a" * 199 + "</p>")
        with self.assertRaisesRegex(self.S.SearchError, "não achei encarte nem ofertas"):
            self.read()
        self.assertEqual(self.opened, [SITE])

    def test_what_comes_down(self):
        """O PDF pode ter 9 MB, e é PDF pelo tipo ou pelo começo; a imagem de menos de 45.000 bytes é logo."""
        names = ("a.pdf", "b.pdf", "c.jpg", "d.jpg")
        self.page("".join(f'<img src="{n}">' for n in names), a_pdf=(b"....", "application/pdf"), b_pdf=(b"%PDF-1", "application/octet-stream"),
                  c_jpg=(b"x" * 45_000, "image/jpeg"), d_jpg=(b"x" * 44_999, "image/jpeg"))
        self.read()
        self.assertEqual([a[1:] for a in self.asked], [([4, 6], ["application/pdf"] * 2), ([45_000], ["image/jpeg"])])
        self.assertEqual([self.most[n] for n in names], [9_437_184, 9_437_184, 4_500_000, 4_500_000])

    def test_when_a_part_fails(self):
        """A primeira parte não lida é erro; da segunda em diante, vale o que já foi lido."""
        self.page('<img src="a.pdf"><img src="b.pdf"><img src="c.pdf">', **{f"{n}_pdf": (b"%PDF", "application/pdf") for n in "abc"})
        self.answers = [{"ofertas": [{"produto": "Café Sol 500 g", "preco": 12}]}, self.S.SearchError("A cota acabou.")]
        cat, _ = self.read()
        self.assertEqual(([o["produto"] for o in cat["ofertas"]], [s.get("encarte_mais") for s in cat["lojas"]]), (["Café Sol 500 g"], [True]))
        self.assertIn("encarte de Mercado Sol: li 2 de 3 arquivo(s): A cota acabou.", self.log)
        self.answers = [self.S.SearchError("A cota acabou.")]
        with self.assertRaisesRegex(self.S.SearchError, "A cota acabou"):
            self.read()

    def test_the_last_day(self):
        self.page("<p>" + "a" * 200 + "</p>")
        self.answers = [{"validade": "2026-06-20"}, {"validade": "2026-06-19"}]
        self.read()
        with self.assertRaisesRegex(self.S.SearchError, "venceu em 19/06/2026"):
            self.read()


if __name__ == "__main__":
    unittest.main()
