"""O nome em outro alfabeto e os sinais ✓, ✗ e ★ no PDF: saem nas letras comuns e com a letra de desenhos, nos dois lados (o Python e o Node)."""
import json
import os
import subprocess
import unittest

from shared import pdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAMES = {
    "ポケモン": "Pokemon", "きゃりー・ぱみゅぱみゅ": "Kyari Pamyupamyu", "しんちゃん": "Shinchan", "ニッポン": "Nippon", "Привет, Мир": "Privet, Mir", "Щука": "Shchuka", "Αθήνα": "Athina",
    "한글": "hangeul", "進撃の巨人": "(em japonês)", "三国": "(em chinês)", "שלום עולם": "(em outro alfabeto)", "Feijão ș 1 kg": "Feijão s 1 kg", "Chá 茶 verde": "Chá (em chinês) verde",
    "Aluguel ✓": "Aluguel ✓", "★★☆ bom": "★★☆ bom", "✗ não veio": "✗ não veio", "Festa 🎉 hoje": "Festa hoje",
}


class OtherLettersTest(unittest.TestCase):
    def test_python(self):
        for name, said in NAMES.items():
            self.assertEqual(pdf.readable(name), said)

    def test_node_says_the_same(self):
        code = f"import('{ROOT}/shared/node/pdf.js').then((m) => console.log(JSON.stringify(JSON.parse(process.argv[1]).map(m.plain))))"
        out = subprocess.run(["node", "-e", code, json.dumps(list(NAMES))], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), list(NAMES.values()))

    def test_the_signs_use_the_font_that_has_them(self):
        doc = pdf.Document("Casa da Ana")
        doc.text(40, 40, "Aluguel ✓ →", 12)
        raw = doc.bytes()
        self.assertIn(b"/ZapfDingbats", raw)
        self.assertGreater(pdf.width("✓", 10), 7)


if __name__ == "__main__":
    unittest.main()
