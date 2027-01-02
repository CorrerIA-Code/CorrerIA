"""A foto limpa (helpers/photo_files.py) em JPEG, PNG e WebP feitos byte a byte: o tamanho até o ponto, o lado em que ela aparece e a parte que não fecha. Nenhuma foto de verdade."""
import unittest

from helpers import photo_files as P

SIDE = 8000  # 8000 × 8000 é o máximo, em pontos


def part(mark, body=b""):
    return bytes((0xFF, mark)) + (len(body) + 2).to_bytes(2, "big") + body


def jpeg(width=10, height=10, *more):
    size = part(0xC0, b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x01\x01\x11\x00")
    return b"\xff\xd8" + b"".join(more) + size + part(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"pontos" + b"\xff\xd9"


def chunk(kind, body=b""):
    return len(body).to_bytes(4, "big") + kind + body + bytes(4)


def header(width, height):
    return chunk(b"IHDR", width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00")


def png(width=10, height=10, before=b"", more=b""):
    return P.PNG_START + before + header(width, height) + more + chunk(b"IDAT", b"pontos") + chunk(b"IEND")


def webp(*chunks):
    inside = b"WEBP" + b"".join(k + len(b).to_bytes(4, "little") + b + bytes(len(b) % 2) for k, b in chunks)
    return b"RIFF" + len(inside).to_bytes(4, "little") + inside


def lossless(width, height):
    return webp((b"VP8L", b"\x2f" + ((width - 1) | (height - 1) << 14).to_bytes(4, "little") + b"pontos"))


def extended(width, height):
    return webp((b"VP8X", bytes(4) + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")), (b"VP8L", b"\x2f" + bytes(4)))


def lossy(width, height, scale=0):
    return webp((b"VP8 ", bytes(6) + (width | scale << 14).to_bytes(2, "little") + (height | scale << 14).to_bytes(2, "little") + b"pontos"))


class ThePhoto(unittest.TestCase):
    def refused(self, data):
        with self.assertRaises(P.NotAPhoto):
            P.clean(data)

    def test_the_biggest_in_each_kind(self):
        """O máximo certo passa; um ponto a mais na largura ou na altura, não. Uma foto de um ponto só também é uma foto."""
        for name, make in (("jpeg", jpeg), ("png", png), ("lossless", lossless), ("extended", extended), ("lossy", lossy), ("escala", lambda w, h: lossy(w, h, 1))):
            with self.subTest(name):
                for size in ((SIDE, SIDE), (1, 1), (2000, 1500)):
                    P.clean(make(*size))
                for size in ((SIDE + 1, SIDE), (SIDE, SIDE + 1)):
                    self.refused(make(*size))

    def test_a_huge_png(self):
        """A largura e a altura têm quatro bytes cada: a mentira no primeiro deles também conta."""
        for size in ((0x05000001, 1), (1, 0x05000001), (0, 10)):
            self.refused(png(*size))

    def test_the_side(self):
        """O lado em que a foto aparece fica, de 2 a 8; o resto do Exif sai."""
        for turn in range(1, 10):
            clean, _ = P.clean(jpeg(10, 10, P._orientation_part(turn)[:-4] + bytes(4), part(0xFE, b"segredo")))
            self.assertEqual(clean, jpeg(10, 10, *([P._orientation_part(turn)] if 2 <= turn <= 8 else [])), turn)

    def test_what_stays_in_a_jpeg(self):
        """Ficam o começo de sempre e as cores, também numa parte comprida; sai o que é de uso livre, mesmo com a marca do começo."""
        jfif, colors = part(0xE0, b"JFIF\0" + bytes(9)), part(0xE2, b"ICC_PROFILE\0" + b"c" * 700)
        self.assertEqual(P.clean(jpeg(10, 10, jfif, colors))[0], jpeg(10, 10, jfif, colors))
        self.assertEqual(P.clean(jpeg(10, 10, part(0xE0, b"OUTRO" + bytes(9)), part(0xE1, b"http://ns.adobe.com"), part(0xFE)))[0], jpeg())

    def test_a_jpeg_that_does_not_close(self):
        """Lixo entre duas partes, ou uma parte que diz ser maior que o arquivo."""
        good = jpeg()
        self.refused(good[:2] + b"lixo com um tamanho" + good[2:])
        self.refused(good[:2] + b"\x00\xfe\x00\x04ab" + good[2:])
        self.refused(good[:2] + b"\xff\xfe\xff\xff" + good[2:])

    def test_a_png_that_starts_wrong(self):
        """A primeira parte tem de ser a que diz o tamanho; um texto escondido na frente dela não passa."""
        self.assertEqual(P.clean(png(10, 10, more=chunk(b"tEXt", b"segredo")))[0], png())
        self.refused(png(before=chunk(b"tEXt", bytes((0, 0, 0, 1, 0, 0, 0, 1)) + b"segredo")))
        self.refused(png()[:-5])


if __name__ == "__main__":
    unittest.main()
