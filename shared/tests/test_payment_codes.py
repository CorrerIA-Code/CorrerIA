"""Como a compra foi paga, pelo código da nota (payment_codes.py e a tabela payment-codes.json): o que a tabela diz, o código que ninguém conhece e a tabela que não entra."""
import copy
import json
import os
import unittest

from shared import payment_codes as P

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{P.TABLE}.json"), encoding="utf-8") as _f:
    TABLE = json.load(_f)["data"]


class PaymentCodesTest(unittest.TestCase):
    def setUp(self):
        P.use_table(TABLE)
        self.addCleanup(P.use_table, TABLE)

    def test_the_code_of_the_note(self):
        for code, kind, name in (("01", "dinheiro", "Dinheiro"), ("1", "dinheiro", "Dinheiro"), ("03", "credito", "Cartão de crédito"), ("4", "debito", "Cartão de débito"), ("05", "loja", "Cartão ou crediário da loja"), ("11", "vale", "Vale refeição"),
                                 ("15", "boleto", "Boleto"), ("17", "pix", "PIX"), ("23", "pix", "PIX automático"), ("91", "depois", "Pagamento depois"), ("99", "outro", "Outra forma"), ("99 - Outros", "outro", "Outra forma")):
            self.assertEqual(P.read(code), {"meio": kind, "rotulo": name}, code)
        self.assertEqual(P.read(""), {"meio": "", "rotulo": ""})
        self.assertEqual(P.read(None, None), {"meio": "", "rotulo": ""})

    def test_the_brand_only_goes_with_a_card(self):
        self.assertEqual(P.read("03", "01")["rotulo"], "Cartão de crédito (Visa)")
        self.assertEqual(P.read("3 - Cartão de Crédito", "02 - Mastercard")["rotulo"], "Cartão de crédito (Mastercard)")
        self.assertEqual(P.read("04", "26")["rotulo"], "Cartão de débito (VR)", "as bandeiras depois da 09 também")
        self.assertEqual(P.read("Crédito", "99 - Outros"), {"meio": "credito", "rotulo": "Cartão de crédito"})
        self.assertEqual(P.read("Dinheiro", "Visa"), {"meio": "dinheiro", "rotulo": "Dinheiro"})
        self.assertEqual(P.read("Débito", "Bandeira Exemplo")["rotulo"], "Cartão de débito (Bandeira Exemplo)")

    def test_a_code_nobody_knows_never_stops_the_reading(self):
        self.assertEqual(P.read("98"), {"meio": "outro", "rotulo": "Outra forma", "codigo": "98"})
        self.assertEqual(P.read("98 - Moeda nova"), {"meio": "outro", "rotulo": "Outra forma", "codigo": "98"})
        self.assertEqual(P.read("03", "42"), {"meio": "credito", "rotulo": "Cartão de crédito", "bandeira": "42"})
        self.assertEqual(P.read("03", "42 - Bandeira Exemplo"), {"meio": "credito", "rotulo": "Cartão de crédito (Bandeira Exemplo)"}, "a página diz o nome")

    def test_the_words_of_each_page(self):
        for text, kind, name in (("Cartão de Crédito", "credito", "Cartão de crédito"), ("Cartao de debito", "debito", "Cartão de débito"), ("Pagamento Instantâneo", "pix", "PIX"), ("Pagamento Instantâneo (PIX) - Dinâmico", "pix", "PIX"),
                                 ("Boleto Bancário", "boleto", "Boleto"), ("Vale Refeição", "vale", "Vale refeição"), ("VALE", "vale", "Vale"), ("Crédito em Loja", "loja", "Crédito em loja"), ("Valor pago R$", "", "")):
            self.assertEqual(P.read(text), {"meio": kind, "rotulo": name}, text)

    def test_a_new_code_from_the_table(self):
        data = copy.deepcopy(TABLE)
        data["formas"].append({"codigo": "98", "meio": "outro", "nome": "Moeda nova"})
        data["bandeiras"].append({"codigo": "42", "nome": "Bandeira Exemplo"})
        P.check_table(data)
        P.use_table(data)
        self.assertEqual((P.read("98"), P.read("03", "42")["rotulo"]), ({"meio": "outro", "rotulo": "Moeda nova"}, "Cartão de crédito (Bandeira Exemplo)"))

    def test_a_wrong_table_does_not_enter(self):
        P.check_table(TABLE)
        for change in (lambda d: d.pop("formas"), lambda d: d.pop("bandeiras"), lambda d: d.update(formas=d["formas"][:3]), lambda d: d.update(bandeiras=[]), lambda d: d["formas"].append("01"), lambda d: d["formas"].append(dict(d["formas"][0])),
                       lambda d: d["bandeiras"].append({"codigo": "50", "nome": "VISA"}), lambda d: d["formas"][0].update(codigo="1"), lambda d: d["formas"][0].update(codigo=1), lambda d: d["formas"][0].update(codigo="0A"), lambda d: d["formas"][0].update(nome=""),
                       lambda d: d["formas"][0].update(nome="Dinheiro " * 5), lambda d: d["formas"][0].update(nome="Dinheiro\n"), lambda d: d["formas"][0].update(meio="ouro"), lambda d: d["formas"][0].pop("meio"), lambda d: d["formas"][0].update(oficial=3)):
            data = copy.deepcopy(TABLE)
            change(data)
            with self.subTest(data=str(data)[:120]), self.assertRaises(ValueError):
                P.check_table(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                P.check_table(data)


if __name__ == "__main__":
    unittest.main()
