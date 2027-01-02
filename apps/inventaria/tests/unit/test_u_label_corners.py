"""A etiqueta de um cômodo, medida à mão: a folha de 210 x 297 mm, a etiqueta média de 99,1 x 67,7 em duas colunas e quatro linhas, o QR Code de 55 mm e a
letra do nome. Para contar nos dedos, toda letra tem metade do tamanho dela de largura, e o QR Code é de 32 quadradinhos."""
import unittest
from unittest import mock

import _boot  # noqa: F401

from reports import room_label

MM = 25.4 / 72  # um ponto, em milímetros


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(room_label.pdf, "width", lambda t, size, bold=False: len(t) * size / 2)
        p.start()
        self.addCleanup(p.stop)


class Name(Base):
    def fits(self, text, wid, alt):
        return room_label.fits(text, wid, alt, 20, 10)

    def test_the_biggest_letter(self):
        """O nome que cabe justo na largura e na altura fica na letra maior; passando um pouco, meio ponto a menos."""
        self.assertEqual(self.fits("a" * 10, 100, 20 * 1.14), (20, ["a" * 10]))
        self.assertEqual(self.fits("a" * 10, 99, 1000), (19.5, ["a" * 10]))
        self.assertEqual(self.fits("a" * 10, 100, 22.7), (19.5, ["a" * 10]))

    def test_how_many_lines(self):
        """Até três linhas enquanto a letra é grande; quatro, só de 60% da maior para baixo."""
        self.assertEqual(self.fits("aaaa bbbb cccc", 45, 1000), (20, ["aaaa", "bbbb", "cccc"]))
        self.assertEqual(self.fits("aaaa bbbb cccc dddd", 45, 1000), (12, ["aaaa", "bbbb", "cccc", "dddd"]))

    def test_what_does_not_fit(self):
        """Na menor letra, o que sobra sai com «…» na última linha que cabe."""
        size, rows = self.fits("aaaa bbbb cccc", 20, 23)
        self.assertEqual((size, rows[0], rows[1][:3], "…" in rows[1], len(rows)), (10, "aaaa", "bbb", True, 2))


class Sheet(Base):
    def draw(self, *tags, how_many_of=1, dimension="media"):
        """[(a página, o quê, x e y em mm, a largura e a altura)] do que se desenhou."""
        seen = []

        class Seen(room_label.pdf.Document):
            def text(self, x, y, s, size=10, *a, **k):
                seen.append((self.current + 1, s, round(x * MM, 2), round(y * MM, 2), size))
                return super().text(x, y, s, size, *a, **k)

            def rectangle(self, x, y, w, h, border=None, background=None, esp=0.6, radius=0):
                seen.append((self.current + 1, "[quadro]" if border else "[qr]", *(round(v * MM, 2) for v in (x, y, w, h, radius))))
        with mock.patch.object(room_label.pdf, "Document", Seen), mock.patch.object(room_label.qr, "matrix", lambda url: [0] * 32), \
                mock.patch.object(room_label.qr, "bands", lambda m: [(0, 0, 7), (10, 3, 2)]):
            room_label.generate_pdf([{"codigo": "SAL", "url": "http://casa.exemplo", **t} for t in tags], dimension, how_many_of)
        return seen

    def near(self, seen, want):
        """O mesmo desenho, com até 0,02 mm de diferença (o arredondar)."""
        self.assertEqual([x[:2] for x in seen], [x[:2] for x in want])
        for a, b in zip(seen, want, strict=True):
            for m, n in zip(a[2:], b[2:], strict=True):
                self.assertAlmostEqual(m, n, delta=0.02, msg=f"{a} e {b}")

    def test_the_first_label(self):
        """A etiqueta a 4,65 e 13,1 da folha; o QR Code à direita, com 4 quadradinhos de margem; à esquerda, o código e o nome, no meio da altura."""
        self.near(self.draw({"nome": "Sala"}), [
            (1, "[quadro]", 4.65, 13.1, 99.1, 67.7, 2),
            (1, "[qr]", 53.25, 24.95, 9.62, 1.4, 0), (1, "[qr]", 67.0, 29.07, 2.75, 1.4, 0),
            (1, "[quadro]", 9.65, 37.07, 10.09, 6.79, 1.55), (1, "SAL", 11.79, 41.85, 11), (1, "Sala", 9.65, 54.36, 25)])

    def test_the_label_of_a_zone(self):
        """Numa zona, o cômodo vai embaixo do nome, e o conjunto continua no meio."""
        seen = self.draw({"nome": "Rack", "comodo": "Sala"})
        self.near(seen[3:], [(1, "[quadro]", 9.65, 34.29, 10.09, 6.79, 1.55), (1, "SAL", 11.79, 39.07, 11), (1, "Rack", 9.65, 51.58, 25), (1, "Sala", 9.65, 58.31, 10.5)])

    def test_where_each_one_goes(self):
        """Duas por linha, com 2,5 entre elas; a nona abre outra folha, no lugar da primeira."""
        seen = self.draw({"nome": "Sala"}, how_many_of=9)
        places = [x[:4] for x in seen if x[1] == "[quadro]" and x[4] == 99.1]
        self.assertEqual(places, [*((1, "[quadro]", x, y) for y in (13.1, 80.8, 148.5, 216.2) for x in (4.65, 106.25)), (2, "[quadro]", 4.65, 13.1)])

    def test_two_lines(self):
        """Um nome de duas linhas: a segunda 1,14 da letra abaixo da primeira, e as duas no meio. A largura é a que o QR Code deixa: 38,1 mm."""
        rows = [x for x in self.draw({"nome": "Closet Grande"}) if x[1] in ("Closet", "Grande")]
        self.near(rows, [(1, "Closet", 9.65, 49.33, 25), (1, "Grande", 9.65, 59.38, 25)])
        self.assertEqual([x[4] for x in self.draw({"nome": "n" * 10}) if x[1] == "n" * 10], [21.5])
        self.assertEqual([x[1] for x in self.draw({"nome": "Rack", "comodo": "c" * 20}) if x[1][0] == "c"], ["c" * 20])
        self.assertNotIn("c" * 21, [x[1] for x in self.draw({"nome": "Rack", "comodo": "c" * 21})])

    def test_a_long_name(self):
        """Um nome comprido desce a letra até caber na altura que sobra: sem as bordas, o código e o cômodo, 42,4 mm (sete linhas de letra 15)."""
        for words, letter in ((7, 15), (8, 13)):
            rows = [x for x in self.draw({"nome": " ".join(["n" * 8] * words), "comodo": "Sala"}) if x[1] == "n" * 8]
            self.assertEqual([x[4] for x in rows], [letter] * words)


if __name__ == "__main__":
    unittest.main()
