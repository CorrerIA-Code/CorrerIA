"""O número da carteirinha desenhado na tela: o EAN-13 e o Code 128 lidos de volta barra por barra, e o QR Code igual ao do shared/qr.py."""
import json
import os
import re
import sys
import unittest

from page_functions import on_screen

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "shared", "python"))
import qr  # noqa: E402

LEFT = ("0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011")
FIRST = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def flip(bits):
    return bits.translate(str.maketrans("01", "10"))


def read_ean(bits):
    right = [flip(x) for x in LEFT]
    sides = {**{x: ("L", i) for i, x in enumerate(LEFT)}, **{r[::-1]: ("G", i) for i, r in enumerate(right)}}
    left = [sides[bits[3 + 7 * i:10 + 7 * i]] for i in range(6)]
    return str(FIRST.index("".join(s for s, _ in left))) + "".join(str(n) for _, n in left) + "".join(str(right.index(bits[50 + 7 * i:57 + 7 * i])) for i in range(6))


def read_128(bits, widths):
    """O texto de um Code 128, só com a tabela de larguras: confere também o dígito do fim."""
    runs = [len(r) for r in re.findall(r"1+|0+", bits)]
    values = [widths.index("".join(map(str, runs[i:i + 6]))) for i in range(0, len(runs) - 7, 6)]
    if "".join(map(str, runs[-7:])) != widths[106] or sum(v * (i or 1) for i, v in enumerate(values[:-1])) % 103 != values[-1]:
        raise AssertionError("o fim ou o dígito de conferência")
    out, pairs = "", values[0] == 105
    for v in values[1:-1]:
        if v == 99 and not pairs:
            pairs = True
        else:
            out += f"{v:02d}" if pairs else chr(v + 32)
    return out


class CardCode(unittest.TestCase):
    def codes(self, *cards):
        return on_screen({"cfg": {}, "run": f"{json.dumps(cards)}.map(c => cardCode(c[0], c[1]))"})[0]

    def test_o_ean_13(self):
        numbers = ["7891000315507", "0012345678905", "4006381333931", "9780201379624"]
        self.assertEqual([read_ean(c["barras"]) for c in self.codes(*[[n, False] for n in numbers])], numbers)
        self.assertEqual(len(self.codes([numbers[0], False])[0]["barras"]), 95)

    def test_o_code_128(self):
        widths = on_screen({"cfg": {}, "run": "WIDTHS"})[0]
        self.assertEqual((len(widths), len(set(widths))), (107, 107))
        self.assertTrue(all(sum(map(int, w)) == 11 and sum(map(int, w[::2])) % 2 == 0 for w in widths[:106]))
        numbers = ["123456", "1234567", "12", "AB-1234 z", "60004857123456789", "7891000315508"]  # o último tem o dígito errado: não é um EAN
        self.assertEqual([read_128(c["barras"], widths) for c in self.codes(*[[n, False] for n in numbers])], numbers)
        self.assertEqual(read_128(self.codes(["1234 5678-90", False])[0]["barras"], widths), "1234567890", "os espaços do cartão não entram no código")

    def test_o_qr_igual_ao_do_servidor(self):
        said = ["1", "1234567890123", "https://clube.exemplo/c/AURORA-0001", "Ação", "x" * 62, "y" * 80, "Z" * 120, "0" * 200]
        page = on_screen({"cfg": {}, "run": f"{json.dumps(said)}.map(t => qrMatrix(t).map(l => l.map(Number).join('')))"})[0]
        self.assertEqual(page, [["".join("1" if c else "0" for c in line) for line in qr.matrix(t)] for t in said])
        self.assertIsNone(on_screen({"cfg": {}, "run": "qrMatrix('w'.repeat(400))"})[0])

    def test_sem_numero_nao_ha_codigo(self):
        self.assertEqual(self.codes(["", False], ["  ", True]), [None, None])
        self.assertIn("qr", self.codes(["Cartão nº 1", False])[0], "o que a barra não escreve vira o quadradinho")


if __name__ == "__main__":
    unittest.main()
