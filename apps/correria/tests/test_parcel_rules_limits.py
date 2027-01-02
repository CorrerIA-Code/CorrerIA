"""As encomendas (services/parcel_rules.py) no limite: o nome que não diz nada, a mesma compra por metade do nome, o número curto, o último dia e a ordem na tela. Tudo inventado."""
import unittest
from datetime import date

from services import parcel_rules as R

TODAY = date(2027, 1, 12)


def read(**k):
    return {"tipo": "encomenda", "situacao": "a_caminho", "produto": "", "numero": "", "data": "", "ate": "", "hora": "", **k}


def parcel(**k):
    return {"id": "m1", "de": "Loja Sol", "site": "lojasol.exemplo", "dia": "2027-01-12", "situacao": "a_caminho", "produto": "", "numero": "", "data": "", "ate": "", "hora": "", **k}


class TheEmail(unittest.TestCase):
    def test_a_name_that_says_nothing(self):
        """O nome só fica com uma palavra dele escrita no e-mail; «de» e «pacote» não dizem o que vem, «fio» diz."""
        text = "O seu pacote de hoje saiu: um fio novo."
        for product, kept in (("Pacote", ""), ("Seu pedido", ""), ("Caixa de som", ""), ("Fio", "Fio"), ("Fio azul", "Fio azul"), ("Ração", "")):
            self.assertEqual(R.checks(read(produto=product), text, "", TODAY)["produto"], kept, product)

    def test_the_number_of_the_order(self):
        """Pelo menos cinco letras ou algarismos, e um algarismo no meio."""
        self.assertEqual([R.number_key(n) for n in ("10-203", "1020", "ABCDE", "ab.cd-1", "", None)], ["10203", "", "", "ABCD1", "", ""])

    def test_without_ai_today_counts(self):
        x = R.without_ai("Seu pedido saiu para entrega", "Seu pedido chega hoje.", TODAY)
        self.assertEqual((x["situacao"], x["data"]), ("saiu", "2027-01-12"))

    def test_what_goes_to_the_ai(self):
        """O texto vai inteiro; o e-mail vazio diz que está vazio, e nunca «None»."""
        self.assertIn("Assunto: Oi\n\nA Ração saiu\n</email>", R.instructions("Loja", "Oi", "A Ração saiu", TODAY))
        for empty in ("", None):
            asked = R.instructions("Loja", empty, empty, TODAY)
            self.assertIn("Assunto: \n\n(sem texto)\n</email>", asked)


class TheList(unittest.TestCase):
    def test_the_same_purchase(self):
        """Sem o número, pela loja e por pelo menos metade das palavras do nome mais curto; «de» e «pacote» não contam."""
        for a, b, same in (("Ração gatos", "Ração cães", True), ("Ração seca gatos", "Ração cães pequenos", False), ("Caixa de som", "Jogo de chá", False), ("Pacote azul", "Pacote verde", False), ("Pacote de bolo", "Pacote de chá", False),
                           ("Fio", "Fio azul", True), ("", "Ração", False)):
            self.assertEqual(R.identical(parcel(produto=a), parcel(produto=b)), same, (a, b))

    def test_how_long_it_stays(self):
        """Trinta dias depois do último dia que se conhece: o do e-mail ou o em que ela devia chegar."""
        for k, last in (({}, date(2027, 2, 11)), ({"data": "2027-02-20"}, date(2027, 3, 22)), ({"data": "2027-02-01", "ate": "2027-02-20"}, date(2027, 3, 22))):
            self.assertEqual([len(R.tidy([parcel(**k)], day)) for day in (last, date.fromordinal(last.toordinal() + 1))], [1, 0], k)

    def test_between_two_days(self):
        """No primeiro dos dois dias já não é mais «entre»: é até o último."""
        for first, says in (("2027-01-13", "Chega entre 13/01/2027 e 15/01/2027"), ("2027-01-12", "Chega até 15/01/2027"), ("2027-01-11", "Chega até 15/01/2027")):
            self.assertEqual(R.sentence(parcel(data=first, ate="2027-01-15"), TODAY), says)

    def test_the_order_on_the_screen(self):
        """Pelo último dia possível; a que não tem dia, no fim."""
        rows = [parcel(produto="sem dia"), parcel(produto="entre", data="2027-01-13", ate="2027-01-20"), parcel(produto="dia 18", data="2027-01-18"), parcel(produto="dia 14", data="2027-01-14")]
        self.assertEqual([x["produto"] for x in sorted(rows, key=lambda e: R.order(e, TODAY))], ["dia 14", "dia 18", "entre", "sem dia"])


if __name__ == "__main__":
    unittest.main()
