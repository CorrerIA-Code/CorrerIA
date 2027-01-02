"""Os folhetos dos sites de encartes, nos cantos: o tamanho da imagem, o período escrito, a página que vale e a pasta das páginas grandes. Lojas
inventadas, hoje 01/11/2026."""
import importlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import clean, server

SITE = "https://www.catalogosofertas.com.br/lojas/sol/ofertas-catalogos"
IMG = "https://offers-cdn.net/assets/uploads/flyers/11111/260x270/mercado-sol-{n}-2-abc.{ext}"


def jpeg(w, h, extra=0x0110):
    """Um JPEG com um bloco de 272 bytes (os dados da câmera, com uma miniatura de 160 por 120 dentro) antes do tamanho."""
    small = b"\xff\xc0\x00\x11\x08" + (120).to_bytes(2, "big") + (160).to_bytes(2, "big")
    return b"\xff\xd8\xff\xe1" + extra.to_bytes(2, "big") + b"\x01" * 100 + small + b"\x01" * (extra - 102 - len(small)) + b"\xff\xc0\x00\x11\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03" * 12


class Aggregators(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.A = importlib.import_module("flyers.aggregators")
        sites = importlib.import_module("shared.live_tables").bundled("flyer-sites")["sites"]
        cls.site = {s["id"]: s for s in sites}

    def setUp(self):
        self.swap(self.A.dates, "today_br", lambda: "2026-11-01")
        self.swap(self.A, "aggreg_allows", lambda url: True)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_the_size_of_an_image(self):
        webp = b"RIFF\x00\x00\x00\x00WEBPVP8X" + b"\x00" * 8 + (799).to_bytes(3, "little") + (1199).to_bytes(3, "little")
        for data, size in ((webp, (800, 1200)), (b"RIFF\x00\x00\x00\x00WAVE" + webp[12:], None), (jpeg(800, 1200), (800, 1200)), (b"<html>", None)):
            self.assertEqual(self.A.image_size(data), size)

    def test_from_when_to_when(self):
        for said, dates in (("28/12 a 03/01/2027", ("2026-12-28", "2027-01-03")), ("01/12/2026 a 05/12/2026", ("2026-12-01", "2026-12-05")), ("28/12/2026 a 03/01/2027", ("2026-12-28", "2027-01-03")), ("03/01 a 03/01/2027", ("2027-01-03", "2027-01-03"))):
            self.assertEqual(self.A.date_range_of(self.A.DATE_RANGE.search(said)), dates)

    def test_each_flyer_with_its_own_dates(self):
        """O primeiro não diz a validade: a do segundo não é dele. O de outra loja fica de fora."""
        link = '<a href="/vista/ofertas/{}">'.format
        html = link("mercado-sol-11111") + "Encarte</a>" + link("mercado-sol-11111") + "ver</a>" + link("mercado-sol-22222") + "ver</a>" + link("mercado-sol-22222") + "30 out. até 10 nov.</a>" + link("mercado-lua-33333") + "11 nov. até 20 nov.</a>" + link("mercado-sol-55555") + "Encarte</a>" + link("mercado-sol-44444") + "12 nov. até 18 nov.</a>"
        got = self.A.page_flyers(self.site["catalogosofertas"], SITE, html)
        self.assertEqual([(f["id"].split(":")[1], f["de"], f["ate"]) for f in got], [("11111", None, None), ("22222", "2026-10-30", "2026-11-10"), ("55555", None, None), ("44444", "2026-11-12", "2026-11-18")])

    def pages(self, site, html, large=None, **flyer):
        self.swap(self.A.web, "page_txt", lambda url: html)
        self.swap(self.A, "large_pages", lambda a, small: self.small.extend(small) or (small if large else []))
        self.small, f = [], {"url": SITE, "id": site + ":11111", **flyer}
        return self.A.flyer_pages(self.site[site], f), f

    def test_which_dates_count(self):
        """A validade da lista vale mais que a da página; o período com traço só existe num dos sites."""
        html = "De 01-12-2026 a 07-12-2026"
        self.assertEqual(self.pages("catalogosofertas", html)[1]["ate"], "2026-12-07")
        self.assertEqual(self.pages("catalogosofertas", html, de="2026-11-01", ate="2026-11-08")[1]["ate"], "2026-11-08")
        self.assertIsNone(self.pages("kimbino", html)[1].get("ate"))

    def test_the_same_page_in_two_formats(self):
        """Fica a WebP, na ordem que for."""
        jpg, webp = IMG.format(n=1, ext="jpg"), IMG.format(n=1, ext="webp")
        for order in ((jpg, webp), (webp, jpg), (webp, IMG.format(n=1, ext="webp").replace("abc", "def"))):
            self.pages("catalogosofertas", "".join(f'<img src="{u}">' for u in order), large=True)
            self.assertEqual(self.small, [webp])
        for html, large, small in ((f'<img src="{jpg}">', True, False), (f'<img src="{jpg}">', False, True), ("", False, False)):
            self.assertEqual(self.pages("catalogosofertas", html, large=large)[1]["pequeno"], small)

    def test_the_whole_size_of_the_page(self):
        base = "https://na.leafletscdn.com/{}/data/1/22/{}.jpg".format
        html = " ".join(f'"{u}"' for u in (base("200x300", 0), base("0x0", 0), base("400x500", 0), base("200x300", 1), base("400x500", 1)))
        self.assertEqual(self.pages("kimbino", html)[0], [base("0x0", 0), base("200x300", 1)])

    def test_the_tall_ones_are_the_pages(self):
        """A medida que mais se repete, a partir de 2.000 de altura."""
        img = "https://seusfolhetos.com.br/public/gimg/7/8/{}-{}-{}.jpg".format
        html = " ".join([img(1, 800, 2000), img(2, 800, 2000), img(3, 900, 2100), img(4, 1200, 1999), img(5, 1200, 1999), img(6, 1200, 1999)])
        self.assertEqual(self.pages("seusfolhetos", html)[0], [img(1, 800, 2000), img(2, 800, 2000)])

    def large(self, sizes, **kept):
        """`sizes`: a largura de cada pasta (None: a imagem não abre). Devolve as páginas e as pastas pedidas."""
        asked, a = [], dict(self.site["catalogosofertas"], tamanhos=list(sizes))
        self.S.write_json(self.A.CO_FILE_SIZE, kept)

        def download(u, most, timeout):
            asked.append(u.split("/")[-2])
            return (b"torto" if sizes[asked[-1]] is None else jpeg(sizes[asked[-1]], 1200)), ""
        self.swap(self.A.web, "download", download)
        got = self.A.large_pages(a, [IMG.format(n=1, ext="webp")])
        return [u.split("/")[-2] for u in got], asked

    def test_the_folder_of_the_big_ones(self):
        """Serve a partir de 700, e com 1.000 já não procura outra."""
        self.assertEqual(self.large({"a": None, "b": 699, "c": 700}), (["c"], ["a", "b", "c"]))
        self.assertEqual(self.large({"a": 800, "b": 1000, "c": 1500}), (["b"], ["a", "b"]))
        self.assertEqual(self.large({"a": 699}), ([], ["a"]))

    def test_when_to_look_again(self):
        ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()  # noqa: E731
        self.assertEqual(self.large({"a": 1000}, nenhum=True, em=ago(6)), ([], []))
        self.assertEqual(self.large({"a": 1000}, nenhum=True, em=ago(8)), (["a"], ["a"]))
        self.assertEqual(self.large({"a": 1000}, pasta="b", em=ago(29)), (["b"], []))
        self.assertEqual(self.large({"a": 1000}, pasta="b", em=ago(31)), (["a"], ["a"]))


if __name__ == "__main__":
    unittest.main()
