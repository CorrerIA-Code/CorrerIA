"""O desenho do Relatório para o seguro: onde fica cada coisa de um item, quando muda de página, o total, a nota em imagem e os 60 MB. As medidas, à
mão: margem de 40, foto de 84, 14 entre a foto e o texto, e a folha de 515,28 pontos entre as margens. Itens inventados."""
import contextlib
import io
import os
import re
import tempfile
import unittest
from datetime import datetime
from unittest import mock

import _boot  # noqa: F401

from services import insurance

RIGHT = 555.28  # a margem da direita: 595,28 - 40
NOW = datetime(2026, 11, 4, 10, 0)


def jpg(wid, high, brand=0):
    """Um JPG de mentira, só com as medidas no cabeçalho."""
    return b"\xff\xd8\xff\xc0\x00\x11\x08" + high.to_bytes(2, "big") + wid.to_bytes(2, "big") + b"\x03" + b"\x00" * 12 + bytes([brand])


def item(**more):
    return {"id": "a", "name": "TV", "value": 1000, "qty": "1", "room": "sala", "photos": [], **more}


def one(**more):
    """Um item pronto para desenhar."""
    return {"nome": "TV", "onde": "SAL-001 · Sala", "valor": 1000, "era": "", "foto": None, "pares": [], "notas": [], "ilustra": "", **more}


class Text(unittest.TestCase):
    """Com toda letra da mesma largura (1), para contar nos dedos."""

    def setUp(self):
        p = mock.patch.object(insurance.pdf, "width", lambda t, *a: len(t))
        p.start()
        self.addCleanup(p.stop)

    def test_a_word_longer_than_the_line(self):
        """A palavra que cabe justa fica inteira; a maior é partida onde cabe."""
        self.assertEqual([insurance.rows(t, 5, 9) for t in ("abcde", "abcdef", "abcdefghijk")], [["abcde"], ["abcde", "f"], ["abcde", "fghij", "k"]])

    def test_the_most_lines(self):
        """No máximo três linhas; a última diz que havia mais."""
        out = insurance.rows("aaaa bbbb cccc dddd", 4, 9, until=3)
        self.assertEqual((out[:2], len(out), out[2][:3], "…" in out[2]), (["aaaa", "bbbb"], 3, "ccc", True))
        self.assertEqual(insurance.rows("aaaa bbbb cccc", 4, 9, until=3), ["aaaa", "bbbb", "cccc"])

    def test_the_name_leaves_room_for_the_value(self):
        """O nome para 14 antes do valor: em 400, com «R$ 1.000» (8 letras), sobram 378."""
        names = lambda n: [op[2] for op in insurance.block(one(nome="x" * n), 400)[0] if op[3] == 12]  # noqa: E731
        self.assertEqual([len(x) for x in names(378)], [378])
        self.assertEqual([len(x) for x in names(379)], [378, 1])

    def test_where_each_thing_goes(self):
        """Duas colunas de 192 com 16 entre elas; o texto 66 depois do nome do campo; 12 por linha e 3 entre os campos."""
        long = f"{'a' * 100} {'b' * 100}"
        ops, high = insurance.block(one(pares=[("Marca", "Lua"), ("Modelo", long), ("Loja", "Sol")], notas=["nota.pdf"]), 400)
        places = {t: (x, y) for x, y, t, *_ in ops}
        self.assertEqual(places, {"R$ 1.000": (400, 12), "TV": (0, 12), "SAL-001 · Sala": (0, 26.5), "Marca": (0, 43.5), "Lua": (66, 43.5), "Modelo": (208, 43.5),
                                  "a" * 100: (274, 43.5), "b" * 100: (274, 55.5), "Loja": (0, 70.5), "Sol": (66, 70.5), "Nota": (0, 85.5), "nota.pdf": (66, 85.5)})
        self.assertEqual(high, 90.5)
        self.assertEqual(insurance.block(one(), 400)[1], 84, "nunca menor que a foto")

    def test_one_note_or_more(self):
        """Uma é «Nota»; duas, «Notas»."""
        names = [[op[2] for op in insurance.block(one(notas=n), 400)[0]][3] for n in (["a.pdf"], ["a.pdf", "b.pdf"])]
        self.assertEqual(names, ["Nota", "Notas"])


class Page(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def file(self, name, datum):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as f:
            f.write(datum)
        return path

    def draw(self, items=(), images=(), end=778, **k):
        """O que foi desenhado: [(a página, o quê, x, y, …)]. O cabeçalho acaba no 100 e os números, no 160."""
        seen, tags = [], []

        class Seen(insurance.FileDocument):
            def text(self, x, y, t, letter=10, strong=False, color=(0, 0, 0), align="esquerda", **k):
                seen.append((len(self.pages), t, round(x, 2), round(y, 2), k.get("tag") or (tags[-1] if tags else ""), align))
                return super().text(x, y, t, letter, strong, color, align, **k)

            def rectangle(self, x, y, w, h, **k):
                seen.append((len(self.pages), "[quadro]", *(round(v, 2) for v in (x, y, w, h))))

            def photo(self, x, y, w, h, path, radius=0):
                seen.append((len(self.pages), "[foto]", *(round(v, 2) for v in (x, y, w, h))))
                return super().photo(x, y, w, h, path, radius)

            def icon_name(self, x, y, size, *_):
                seen.append((len(self.pages), "[ícone]", x, y, size))

            def row(self, *a, **k):
                seen.append((len(self.pages), "[linha]", *(round(v, 2) for v in a[:4])))

            def __init__(self, *a):
                super().__init__(*a)
                marks = self.tag

                @contextlib.contextmanager
                def tag(name, *a, **k):
                    tags.append(name)
                    with marks(name, *a, **k):
                        yield
                    tags.pop()
                self.tag = tag
        d = {"dia": "2026-11-04", "linha": "", "numeros": [], "vazio": "Nenhum item.", "total": 1000 * len(items), "itens": list(items), "imagens": list(images)}
        out = io.BytesIO()
        with mock.patch.object(insurance, "FileDocument", Seen), mock.patch.object(insurance.report, "header", lambda *a: 100), mock.patch.object(insurance.report, "boards", lambda *a: 160), \
                mock.patch.object(insurance.report, "page_end", lambda doc: end), mock.patch.object(insurance.pdf_parts, "foot") as foot:
            insurance.write(out, d, **k)
        self.raw, self.foot = out.getvalue(), [round(v, 2) for v in foot.call_args.args[1:3]]
        return seen

    def test_an_item_without_a_photo(self):
        """O quadro com o ícone no meio, o nome como título, o valor na margem da direita, a linha e o total."""
        seen = self.draw([one()])
        for want in ((1, "[quadro]", 40, 160, 84, 84), (1, "[ícone]", 69, 189, 26), (1, "TV", 138, 172, "H2", "esquerda"), (1, "R$ 1.000", RIGHT, 172, "P", "direita"),
                     (1, "SAL-001 · Sala", 138, 186.5, "P", "esquerda"), (1, "[linha]", 40, 255, RIGHT, 255), (1, "Total", 40, 280, "P", "esquerda"),
                     (1, "R$ 1.000", RIGHT, 280, "P", "direita")):
            self.assertIn(want, seen)

    def test_an_item_with_a_photo(self):
        """Com a foto, nem o quadro cinza nem o ícone."""
        seen = self.draw([one(foto="a.jpg")], photo=lambda name: self.file(name, jpg(200, 200)))
        self.assertEqual([x[1:] for x in seen if x[1][0] == "["], [("[foto]", 40, 160, 84, 84), ("[linha]", 40, 255, RIGHT, 255)])

    def test_when_the_page_turns(self):
        """O item com 84 de altura e 22 de folga fica se couber justo; o último leva junto os 40 do total."""
        first = lambda n, end: next(x for x in self.draw([one()] * n, end=end) if x[1] == "TV")[:4]  # noqa: E731
        here, there = (1, "TV", 138, 172), (2, "TV", 138, 78)
        self.assertEqual([first(1, 306), first(1, 305)], [here, there])
        self.assertEqual([first(2, 266), first(2, 265)], [here, there])
        self.assertEqual([x[:4] for x in self.draw([one()] * 2, end=412) if x[1] == "TV"], [here, (1, "TV", 138, 278)])

    def test_nothing_to_show(self):
        """Sem nenhum item, a frase no lugar da lista; o pé vai de margem a margem."""
        self.assertEqual(self.draw(), [(1, "Nenhum item.", 40, 112, "", "esquerda")])
        self.assertEqual(self.foot, [40, RIGHT])

    def test_a_receipt_on_its_own_page(self):
        """A nota pequena fica no tamanho dela, no meio; a larga encolhe até as margens."""
        sizes = {"p.jpg": (100, 50), "g.jpg": (2000, 100)}
        seen = self.draw(images=[{"titulo": "TV", "sub": "SAL-001 · nota", "file": n} for n in sizes], note=lambda n: self.file(n, jpg(*sizes[n])))
        self.assertEqual([x for x in seen if x[0] == 3][-4:], [(3, "TV", 40, 78, "H2", "esquerda"), (3, "SAL-001 · nota", 40, 93, "", "esquerda"),
                                                             (3, "[foto]", 40, 104, 515.28, 25.76), (3, "[quadro]", 40, 104, 515.28, 25.76)])
        self.assertEqual([x for x in seen if x[0] == 2][-2:], [(2, "[foto]", 247.64, 104, 100, 50), (2, "[quadro]", 247.64, 104, 100, 50)])

    def test_sixty_megabytes(self):
        """As notas vão até 60 MB ao todo; a que passa é contada no fim."""
        path = self.file("a.jpg", jpg(100, 50))
        for size, outside in ((62_914_560, False), (62_914_561, True)):
            with mock.patch.object(insurance.os.path, "getsize", lambda p, s=size: s):
                seen = self.draw(images=[{"titulo": "TV", "sub": "", "file": "a"}], note=lambda n: path)
            said = (2, "1 nota não coube neste arquivo. O nome de cada uma está no item.", 40, 78, "", "esquerda")
            self.assertEqual((said in seen, any(x[1] == "[foto]" for x in seen)), (outside, not outside))

    def test_two_images_in_the_file(self):
        """Cada imagem tem o número do objeto dela: trocados, o leitor de PDF mostra a foto errada ou nenhuma."""
        files = [self.file(f"{k}.jpg", jpg(10 + k, 10, k)) for k in range(2)]
        self.draw([one(foto="0"), one(foto="1")], photo=lambda k: files[int(k)])
        self.assertIn(b"/XObject << /Im1 6 0 R /Im2 7 0 R >>", self.raw)
        self.assertEqual([re.search(rb"\n%d 0 obj\n<< /Type /XObject /Subtype /Image /Width (\d+)" % n, self.raw)[1] for n in (6, 7)], [b"10", b"11"])


class Value(unittest.TestCase):
    def test_what_it_was_worth(self):
        """Com a depreciação, o relatório diz quanto valia quando mudou, mesmo por centavos; sem diferença, nada."""
        row = lambda was: insurance.data([item(valueAt="2025-11-04")], lambda it: ("SAL-001", "Sala"), now=NOW, full={"a": was})["itens"][0]["era"]  # noqa: E731
        self.assertEqual([row(1000.5), row(1000)], ["R$ 1.000,50 em 04/11/2025", ""])


if __name__ == "__main__":
    unittest.main()
