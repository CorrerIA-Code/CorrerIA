"""As frases dos e-mails de encomenda: a tabela que serve, cada tipo de frase recusada, a situação e o número sem a IA, e uma frase nova que vale sem reiniciar. Tudo inventado."""
import copy
import importlib
import unittest
from datetime import date

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from data import tables
from services import parcel_phrases as P, parcel_rules

DAY = date(2027, 1, 12)  # terça-feira


class Phrases(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(tables.OTHERS.data(P.TABLE))
        self.addCleanup(P.use_table, tables.OTHERS.data(P.TABLE))

    def test_the_bundled_one(self):
        P.check_table(self.data)
        self.assertEqual(P.gmail_query(), 'subject:(pedido OR encomenda OR entrega OR rastreio OR rastreamento OR enviado OR "a caminho") -in:sent')
        self.assertFalse(P.mentions("Novidades da semana", P.ANY_MAIL), "um e-mail qualquer não é encomenda")

    def test_what_is_refused(self):
        for bad in ("", "  ", "oi", "chega", "seu", "para você", "para deixar de receber", "entrega grátis", "sua fatura chegou", "free delivery", "este e-mail foi enviado", ".*", "pedido|compra", "(seu) pedido", "pedido [0-9]+", "seu pedido?", "{n}", "… pedido",
                    "seu pedido …", "pedido {n} {n}", "x" * 61, 7, None):
            for where in ("compra", "talvez"):
                with self.subTest(phrase=bad, where=where), self.assertRaises(ValueError):
                    P.check_table({**self.data, where: [*self.data[where], bad]})
            with self.subTest(phrase=bad, where="saiu"), self.assertRaises(ValueError):
                P.check_table({**self.data, "situacoes": {**self.data["situacoes"], "saiu": [bad]}})
        for change in ({"situacoes": {}}, {"situacoes": {**self.data["situacoes"], "outra": ["saiu para entrega"]}}, {"compra": []}, {"talvez": None}, {"procura": []}, {"procura": ["pedido) OR (from:banco"]}, {"procura": ['"pedido"']},
                       {"procura": ["in:sent"]}, {"chegada": []}, {"chegada": ["dia"]}, {"chegada": ["chega.*"]}):
            with self.subTest(change), self.assertRaises(ValueError):
                P.check_table({**self.data, **change})
        for bad in (None, [], {}):
            with self.assertRaises(ValueError):
                P.check_table(bad)

    def test_the_situation_without_the_ai(self):
        for subject, text, want in (("Seu pedido foi confirmado", "Pagamento aprovado.", "comprada"), ("Seu pedido foi enviado", "", "a_caminho"), ("Sua encomenda SAIU PARA ENTREGA", "", "saiu"), ("Oi, Ana", "Seu pedido 1234 está pronto para retirada.", "retirar"),
                                    ("Tentativa de entrega", "Não conseguimos entregar a sua encomenda.", "falhou"), ("Your order has been shipped", "", "a_caminho"), ("Your package is out for delivery", "", "saiu"),
                                    ("Seu pedido", "Foi entregue. O caminho: pedido recebido, enviado, saiu para entrega.", "entregue"), ("Pedido recebido", "Seu pedido foi cancelado.", "comprada"),
                                    ("Frete grátis", "A compra acima de R$ 99 chega amanhã.", ""), ("Acompanhe seu pedido", "Ofertas da semana.", ""), ("Novidades", "Acompanhe seu pedido no site\nEste e-mail foi enviado para você", ""), ("Novidades", "Veja o seu pedido. O boletim foi enviado para você", ""), ("Pedido enviado", "Para a loja da esquina.", "")):
            with self.subTest(subject=subject, text=text):
                self.assertEqual(P.situation(subject, text), want)

    def test_the_number_and_the_day_without_the_ai(self):
        for text, want in (("Pedido nº 777-12345 a caminho", "777-12345"), ("pedido: #ABC-99812", "abc-99812"), ("Your order 1029384756", "1029384756"), ("Pedido de 2 itens", ""), ("sem nada", "")):
            self.assertEqual(P.order_number(text, ""), want, text)
        read = lambda subject, text: parcel_rules.without_ai(subject, text, DAY)  # noqa: E731
        self.assertEqual({k: v for k, v in read("Seu pedido 777-12345 foi enviado", "Compra de 08/01/2027. Previsão de entrega: entre 14/01/2027 e 16/01/2027.").items() if v},
                         {"situacao": "a_caminho", "numero": "77712345", "data": "2027-01-14", "ate": "2027-01-16"}, "o dia da compra não é o da chegada")
        self.assertEqual(read("Seu pedido foi enviado", "Chega amanhã.")["data"], "2027-01-13")
        self.assertIsNone(read("Só hoje", "Compre e receba amanhã."))

    def test_a_new_phrase_without_restarting(self):
        self.assertEqual(P.situation("Seu pedido está chegando", ""), "")
        self.data["situacoes"]["a_caminho"].append("está chegando")
        P.check_table(self.data)
        P.use_table(self.data)
        self.assertEqual(P.situation("Seu pedido está chegando", ""), "a_caminho")


if __name__ == "__main__":
    unittest.main()
