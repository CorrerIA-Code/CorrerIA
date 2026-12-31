"""A leitura em partes: uma fatura com 300 compras chega inteira, e o que falhar é dito. Dados inventados."""
import json
import unittest

from tests.test_notices import S  # noqa: F401 (põe o app no caminho)
from ai import long_reading as L


def row(n):
    return {"data": "2026-11-02", "descricao": f"Compra {n}", "valor": n + 1}


class TestParts(unittest.TestCase):
    def test_o_texto_comprido_sem_partir_uma_linha(self):
        text = "\n".join(f"02/11 Mercado {n} 10,00" for n in range(3000))
        parts = L.text_parts(text)
        self.assertGreater(len(parts), 4)
        self.assertTrue(all(len(p) <= L.LETTERS for p in parts))
        self.assertEqual("\n".join(parts), text, "nenhuma linha some")
        self.assertEqual((L.text_parts("oi"), L.text_parts(""), "".join(L.text_parts("x" * 30_000))), (["oi"], [""], "x" * 30_000))
        self.assertEqual([len(p) for p in L.pages(list(range(14)))], [6, 6, 2])

    def test_a_ia_continua_de_onde_parou(self):
        asked = []

        def ask(files, text, before):
            asked.append(before)
            start = 100 * (len(asked) - 1)
            return json.dumps({"lancamentos": [row(n) for n in range(start, start + 100)], "investimentos": [], "continua": len(asked) < 3})
        got, missing = L.read_all([([b"pdf"], "")], ask)
        self.assertEqual(([x["valor"] for x in got["lancamentos"]], missing), (list(range(1, 301)), 0), "as 300, na ordem")
        self.assertEqual(asked[0], "")
        self.assertIn("Você já leu os 200 primeiros; o último foi «2026-11-02 · Compra 199 · 200»", asked[2])

    def test_a_emenda_que_repete_o_ultimo(self):
        answers = [{"itens": [row(1), row(2)], "continua": True}, {"itens": [row(2), row(3)], "continua": False}]
        got, _ = L.read_all([([], "a")], lambda *a: answers.pop(0))
        self.assertEqual([x["valor"] for x in got["itens"]], [2, 3, 4])

    def test_a_parte_que_falha_e_dita(self):
        def ask(files, text, before):
            if text == "b":
                raise ValueError("A IA não respondeu.")
            return [row(ord(text))]
        got, missing = L.read_all([([], x) for x in "abc"], ask)
        self.assertEqual((len(got["itens"]), missing), (2, 1))
        self.assertIn("não conseguiu ler tudo", L.notice(missing))
        self.assertEqual(L.notice(0), "")
        with self.assertRaisesRegex(ValueError, "não respondeu"):
            L.read_all([([], "b")], ask)

    def test_a_ia_que_nunca_termina(self):
        got, missing = L.read_all([([], "a")], lambda *a: {"itens": [row(1)], "continua": True})
        self.assertEqual((len(got["itens"]), missing), (1, 1), "diz que falta e só repete: para, e a tela avisa")
        n = [0]

        def forever(*a):
            n[0] += 1
            return {"itens": [row(n[0])], "continua": True}
        got, missing = L.read_all([([], "a")], forever)
        self.assertEqual((n[0], missing), (L.MOST, 1))


if __name__ == "__main__":
    unittest.main()
