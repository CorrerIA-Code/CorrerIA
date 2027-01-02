"""Uma página e uma foto da internet, no limite de cada regra: o tamanho, o que a página declara, o cabeçalho da foto e a foto repetida. Nada sai para a internet: a conexão é de mentira."""
import gzip
import json
import os
import unittest
import unittest.mock as mock

from _boot import UnitBase

from integrations import web_pages as W
import settings


class Answer:
    """A resposta de um site de mentira."""
    length = 0

    def __init__(self, body, **headers):
        self.status, self.body, self.headers = 200, body, {k.replace("_", "-"): v for k, v in headers.items()}

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, n):
        return self.body[:n]


def get(body, limit, **headers):
    """O que o web_get devolve, ou a frase do erro."""
    conn = mock.Mock(getresponse=lambda: Answer(body, **headers))
    with mock.patch.object(W, "_public_ip", lambda host, port: "203.0.113.1"), mock.patch.object(W, "_PinnedHTTPS", lambda *a: conn):
        try:
            return W.web_get("https://loja.exemplo/a", limit, "*/*")[2]
        except W.WebError as e:
            return str(e)


class Sizes(UnitBase):
    def test_the_limits(self):
        """Uma página até 3 MB, uma foto até 8 MB, o trabalho esquecido em meia hora; e a rede de casa fechada."""
        self.assertEqual((W.WEB_PAGE_MAX, W.WEB_IMG_MAX, W.WEB_JOB_TTL), (3_145_728, 8_388_608, 1800))
        self.assertIs(W.WEB_ALLOW_LOCAL, False)

    def test_a_page_of_the_exact_size(self):
        """No tamanho justo entra; com um byte a mais, não. O mesmo para a compactada, que se mede aberta."""
        big = "arquivo grande demais"
        for n, ok in ((1000, True), (1001, False), (5000, False)):
            body = b"a" * n
            self.assertEqual(get(body, 1000), body if ok else big, n)
            self.assertEqual(get(gzip.compress(body), 1000, Content_Encoding="gzip"), body if ok else big, n)
        self.assertEqual(get(b"", 1000, Content_Length="1000"), b"")
        self.assertEqual(get(b"", 1000, Content_Length="1001"), big)

    def test_the_smallest_photo(self):
        """A foto de 3.000 bytes e 200 pontos entra; menor que isso, não."""
        for size, dimension, ok in ((3000, (200, 300), True), (2999, (200, 300), False), (3000, (199, 300), False), (3000, None, True)):
            with mock.patch.object(W, "web_get", lambda *a, size=size: ("u", "", b"\xff\xd8\xff" + b"0" * (size - 3))), mock.patch.object(W, "image_size", lambda b, kind, dimension=dimension: dimension):
                if ok:
                    self.assertEqual(W.fetch_image("u")[1], "jpeg")
                else:
                    with self.assertRaises(W.WebError):
                        W.fetch_image("u")

    def test_when_a_job_is_forgotten(self):
        """O trabalho e as fotos dele somem depois de meia hora, e não na meia hora justa."""
        for age, stays in ((1800, True), (1801, False)):
            W.WEB_JOBS["j"] = {"at": 1000, "stage": "done"}
            file = os.path.join(settings.TMP_DIR, "web-j-0")
            os.makedirs(settings.TMP_DIR, exist_ok=True)
            with open(file, "wb"):
                os.utime(file, (1000, 1000))
            with mock.patch.object(W.time, "time", lambda age=age: 1000 + age):
                W.web_jobs_cleanup()
            self.assertEqual(("j" in W.WEB_JOBS, os.path.exists(file)), (stays, stays), age)


class Page(unittest.TestCase):
    PRODUCT = {"@type": "Product", "image": "https://a.exemplo/a.jpg"}

    def nested(self, depth, key=None):
        o = self.PRODUCT
        for _ in range(depth):
            o = {key: o} if key else [o]
        return len(W._ld_images(json.dumps(o)))

    def test_how_deep_it_looks(self):
        """O produto é achado até o oitavo nível, numa lista ou dentro de outro objeto, e são oito fotos no máximo."""
        for key in (None, "@graph"):
            self.assertEqual([self.nested(n, key) for n in (0, 8, 9)], [1, 1, 0])
        self.assertEqual([len(W._ld_images(json.dumps([self.PRODUCT] * n))) for n in (7, 8, 9)], [7, 8, 8])

    def read(self, html):
        p = W._PageImages()
        p.feed(html)
        p.close()
        return p

    def test_the_photos_in_sight(self):
        """Só uma foto, com o endereço e o texto dela; outro quadro da página não conta."""
        p = self.read('<img src="a.jpg" alt="TV"><img data-src="b.jpg" alt="Rack"><img src="c.jpg"><img alt="Sem foto"><iframe src="d.html" alt="Propaganda"></iframe>')
        self.assertEqual(p.shown, [("a.jpg", "TV"), ("b.jpg", "Rack")])

    def test_the_title_of_the_page(self):
        """O título é o da página, e não o de um desenho que vem depois."""
        p = self.read('<title>TV Orion</title><script type="application/ld+json">{"a": 1}</script><svg><title>Carrinho</title></svg>')
        self.assertEqual((p.title, p.ld), ("TV Orion", ['{"a": 1}']))


class Header(unittest.TestCase):
    SOF = b"\xff\xc0\x00\x0b\x08" + (480).to_bytes(2, "big") + (640).to_bytes(2, "big") + b"\x01\x01\x11\x00"

    def test_the_size_of_a_jpeg(self):
        """O tamanho está depois dos pedaços do começo, também com um enchimento antes da marca ou com uma marca sem tamanho."""
        app = b"\xff\xe0\x00\x04ab"
        for middle in (b"", app, b"\xff", app + b"\xff\xff", b"\xff\xd0", b"\xff\xd7", b"\xff\xc4\x00\x0bpreenchem"):
            self.assertEqual(W.image_size(b"\xff\xd8" + middle + self.SOF + b"0" * 20, "jpeg"), (640, 480), middle)

    def test_the_size_of_an_avif(self):
        body = b"\0\0\0\x1cftypavif" + b"0" * 20 + b"ispe" + b"\0" * 4 + (640).to_bytes(4, "big") + (480).to_bytes(4, "big") + b"resto do arquivo"
        self.assertEqual(W.image_size(body, "avif"), (640, 480))
        self.assertIsNone(W.image_size(body.replace(b"ispe", b"nada"), "avif"))


class Repeated(unittest.TestCase):
    def kept(self, a, b, same=True):
        """Quais ficam de duas fotos (o nome e o tamanho de cada uma)."""
        return [x["n"] for x in W.web_dedupe([{"n": n, "sha": n, "key": "k" if same else n, "size": size} for n, size in (("um", a), ("dois", b))])]

    def test_the_same_photo_in_two_sizes(self):
        """A mesma chave e a mesma forma, com 3% de folga: fica a maior; iguais, a primeira; sem saber o tamanho, são a mesma."""
        self.assertEqual(self.kept((500, 500), (1000, 1000)), ["dois"])
        self.assertEqual(self.kept((1000, 1000), (500, 500)), ["um"])
        self.assertEqual(self.kept((500, 500), (500, 500)), ["um"])
        self.assertEqual(self.kept((100, 97), (100, 100)), ["dois"], "3% justos")
        self.assertEqual(self.kept((1000, 1000), (1000, 1031)), ["um", "dois"])
        self.assertEqual(self.kept(None, (500, 500)), ["dois"])
        self.assertEqual(self.kept((500, 500), None), ["um"])
        self.assertEqual(self.kept((500, 500), (500, 500), same=False), ["um", "dois"])


if __name__ == "__main__":
    unittest.main()
