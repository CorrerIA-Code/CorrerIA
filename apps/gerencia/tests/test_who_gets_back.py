"""Quem deve a quem, o que o plano devolve, o que abate no imposto e o ano da casa, no limite de cada conta. Números feitos à mão."""
import re
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import income_tax, refund, who_owes, year_gerencia  # noqa: E402

TODAY = date(2026, 6, 20)
CPF = "00002220202"  # inventado, e a conta dele fecha com dois algarismos só


def spent(id, value, day, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "data": day, "pago": True, **more}


def got(id, value, day, **more):
    return spent(id, value, day, tipo="receita", **more)


def home(ls=(), recs=()):
    return {**S.empty(), "lancamentos": list(ls), "recorrencias": list(recs)}


def split(paid, with_, how="tudo", **more):
    return {"pagou": paid, "com": with_, "quanto": how, **more}


class WhoOwes(unittest.TestCase):
    def test_a_small_balance_keeps_its_side(self):
        """Ana pagou R$ 1 do Beto, e Beto pagou R$ 0,50 dela: falta o Beto passar R$ 0,50."""
        r = who_owes.adjustments(home([spent("Pão", 1, "2026-06-02", racha=split("Ana", "Beto")), spent("Café", 0.5, "2026-06-01", racha=split("Beto", "Ana"))]), TODAY)
        self.assertEqual([(p["deve"], p["recebe"], p["valor"]) for p in r], [("Beto", "Ana", 0.5)])
        self.assertEqual([(i["nome"], i["parte"]) for i in r[0]["itens"]], [("Pão", 1), ("Café", -0.5)], "do mais novo ao mais antigo")

    def test_nothing_to_pass_is_not_listed(self):
        self.assertEqual(who_owes.adjustments(home([spent("Pão", 0, "2026-06-02", racha=split("Ana", "Beto"))]), TODAY), [])

    def test_the_oldest_comes_first_whatever_the_order(self):
        ls = [spent(n, 10, f"2026-06-{d}", racha=split("Ana", "Beto")) for n, d in (("c", "09"), ("a", "01"), ("b", "05"))]
        self.assertEqual([l["id"] for l, _ in who_owes.open_items(home(ls), TODAY)], ["a", "b", "c"])

    def test_the_fixed_on_the_card(self):
        """O Cine no cartão, dividido desde maio, conta maio e junho; a Internet no cartão, sem divisão, não atrapalha."""
        cine = {"id": "r-cine", "tipo": "despesa", "descricao": "Cine", "valor": 40, "dia": 5, "inicio": "2026-01", "cartao": True, "racha": split("Ana", "Beto", "metade", desde="2026-05")}
        net = {"id": "r-net", "tipo": "despesa", "descricao": "Internet", "valor": 90, "dia": 5, "inicio": "2026-01", "cartao": True}
        r = who_owes.adjustments(home(recs=[net, cine]), TODAY)
        self.assertEqual([(p["deve"], p["valor"], len(p["itens"])) for p in r], [("Beto", 40, 2)])
        for module in (who_owes, refund):
            self.assertTrue(module.virtual({"virtual": True, "recorrencia": "r-cine", "id": "v:r-cine:2026-06"}))
            self.assertFalse(module.virtual({"recorrencia": "r-cine", "id": "l-1"}), "o mês já lançado vale pelo que tem nele")

    def test_what_the_entry_takes_from_the_fixed(self):
        self.assertEqual(who_owes.without_since(split("Ana", "Beto", desde="2026-05")), split("Ana", "Beto"))


class ThePix(unittest.TestCase):
    def test_which_key_it_is(self):
        keys = {"(11) 98765-0034": ("+5511987650034", "celular"),  # os mesmos números fecham um CPF: os parênteses dizem que é celular
                "+5511987650034": ("+5511987650034", "celular"), "11987650034": ("11987650034", "CPF"),
                "55 99999-1234": ("+5555999991234", "celular"),  # o 55 é o DDD de Santa Maria, e não o do Brasil
                "1234567890123": ("", ""), "a" * 64 + "@" + "b" * 8 + ".com": ("a" * 64 + "@" + "b" * 8 + ".com", "e-mail"), "a" * 64 + "@" + "b" * 9 + ".com": ("", "")}
        self.assertEqual({k: who_owes.pix_key(k) for k in keys}, keys)

    def test_half_a_real_can_be_charged_and_the_square_has_its_margin(self):
        r = who_owes.charge("ana@exemplo.com", "Ana", 0.5)
        self.assertIn("54040.50", r["codigo"])
        bands = [tuple(map(int, m)) for m in re.findall(r"M(\d+) (\d+)h(\d+)v1", r["desenho"])]
        left, top, right, bottom = min(x for x, _, _ in bands), min(y for _, y, _ in bands), max(x + n for x, _, n in bands), max(y + 1 for _, y, _ in bands)
        self.assertEqual((left, top, r["lado"] - right, r["lado"] - bottom), (4, 4, 4, 4), "quatro quadradinhos em branco dos quatro lados")


class TheRefund(unittest.TestCase):
    def one(self, *ls, **more):
        d = home([*ls, spent("Consulta", 300, "2026-06-01", reembolso={"a": "plano", **more})])
        return d, next(i for i in refund.items(d, TODAY) if i["nome"] == "Consulta")

    def test_where_each_one_is(self):
        self.assertEqual(self.one(entrada="e-que-saiu", ok="2026-06-10")[1]["estado"], "pedir", "a entrada foi apagada: volta a esperar")
        self.assertEqual(self.one(got("e1", 200, "2026-06-10"), entrada="e1", pedido="2026-06-02")[1]["estado"], "pedido", "sem o dia em que caiu, ainda espera")
        late = self.one(pedido="2026-06-17", prazo=1)[1]
        self.assertEqual((late["dias"], late["passou"]), (3, True), "um dia de prazo, e já foram três")

    def test_the_skipped_one_waits_for_nothing(self):
        d = home([spent("Consulta", 300, "2026-06-01", pulado=True, reembolso={"a": "plano"}), got("e1", 300, "2026-06-02", reembolso={"a": "plano"})])
        self.assertEqual(refund.items(d, TODAY), [])

    def test_the_entry_most_like_it_comes_first(self):
        """Espera R$ 200: o de R$ 190 erra por 5%, e o de R$ 100, por 50%. O nome do Davi vale mais que isso."""
        ls = [got("Cem", 100, "2026-06-03"), got("Noventa", 190, "2026-06-02"), got("Pix do Davi", 150, "2026-06-04"), got("Troco", 0.5, "2026-06-05")]
        d, i = self.one(*ls, a="pessoa", nome="Davi", espera=200)
        self.assertEqual([(e["nome"], e["livre"]) for e in refund.inputs(d, i, TODAY)], [("Pix do Davi", 150), ("Noventa", 190), ("Cem", 100), ("Troco", 0.5)])
        d, i = self.one(got("Mil", 1000, "2026-06-03"), got("Cinco", 105, "2026-06-02"), espera=100)
        self.assertEqual([e["nome"] for e in refund.inputs(d, i, TODAY)], ["Cinco", "Mil"])
        d, i = self.one(got("Pix de mim", 180, "2026-06-03"), got("Pix de uma loja", 200, "2026-06-02"), a="pessoa", nome="Rui de Mim", espera=200)
        self.assertEqual(refund.inputs(d, i, TODAY)[0]["nome"], "Pix de uma loja", "uma palavra de três letras não diz de quem é")

    def test_what_goes_out_to_correria(self):
        d, i = self.one(got("e1", 200, "2026-06-10"))
        self.assertNotIn("entradas_que_podem_ser", refund.outward(i), "sem os dados da casa, só o reembolso")
        self.assertEqual([e["id"] for e in refund.outward(i, d, TODAY)["entradas_que_podem_ser"]], ["e1"])
        d = home([spent("Exame", 300, "2026-06-01", pago=False, reembolso={"a": "plano"}), got("e1", 200, "2026-06-10")])
        self.assertNotIn("entradas_que_podem_ser", refund.outward(refund.items(d, TODAY)[0], d, TODAY), "ainda nem foi pago")

    def test_one_real_and_one_day_are_enough(self):
        self.assertEqual(refund.clear_one({"a": "plano", "espera": 1})["espera"], 1)
        refund.check_table({"reembolso": 1})


class TheTax(unittest.TestCase):
    def health(self, id, value, day, **go_to):
        return spent(id, value, day, categoria="c-saude", ir={"quem": "Ana", **go_to})

    def test_the_document_that_closes_with_two_figures(self):
        self.assertEqual(income_tax.read_doc("000.022.202-02"), CPF)
        self.assertEqual(income_tax.read_doc("000.000.000-00"), "", "um algarismo só não é de ninguém")

    def test_today_counts_and_what_came_back_whole_does_not(self):
        ls = [self.health("Hoje", 100, "2026-06-20"), self.health("Amanhã", 70, "2026-06-21"), self.health("Devolvido", 80, "2026-06-02", volta=80),
              self.health("Quase todo", 81, "2026-06-01", volta=80)]
        self.assertEqual([(x["nome"], x["valor"]) for x in income_tax.expenses(home(ls), TODAY)], [("Quase todo", 1), ("Hoje", 100)], "do mais antigo ao mais novo")

    def test_the_same_document_is_one_line(self):
        ls = [self.health("Consulta", 100, "2026-06-01", doc=CPF), self.health("Retorno", 50, "2026-06-02", doc=CPF), self.health("Exame", 30, "2026-06-03"), self.health("Vacina", 20, "2026-06-04")]
        r = income_tax.summary(home(ls), TODAY)
        self.assertEqual([(x["nome"], x["valor"]) for x in r["pessoas"][0]["saude"]["itens"]], [("Retorno", 150), ("Exame", 30), ("Vacina", 20)])
        self.assertIn("Os gastos de 2026, para a declaração de 2027", income_tax.notes_list(r)[0])


class TheYear(unittest.TestCase):
    def year(self, ls, year=2026, recs=(), **kw):
        return year_gerencia.of_home(home(ls, recs), year, today=TODAY, **kw)

    def test_this_year_goes_until_today(self):
        rent = {"id": "r", "tipo": "despesa", "descricao": "Aluguel", "valor": 900, "dia": 5, "inicio": "2026-04"}
        r = self.year([spent("Pão", 5, "2026-06-20"), spent("Bolo", 5, "2026-06-21", pago=False)], recs=[rent])
        self.assertEqual(r["meses"], {"2026-04": 1, "2026-05": 1, "2026-06": 2}, "nem o bolo de amanhã nem o aluguel dos meses que vêm")

    def test_in_how_many_months_money_was_left(self):
        """Janeiro sobrou, fevereiro empatou, em março nada entrou, abril entrou R$ 1, e junho ainda não acabou."""
        ls = [got("a", 100, "2026-01-05"), spent("b", 60, "2026-01-06"), got("c", 50, "2026-02-05"), spent("d", 50, "2026-02-06"), spent("e", 10, "2026-03-06"),
              got("h", 1, "2026-04-05"), got("f", 500, "2026-06-05")]
        self.assertIn("Sobrou dinheiro em 2 de 3 meses.", self.year(ls)["mais"])
        self.assertIn("Sobrou dinheiro em 1 de 2 meses.", self.year(ls[:5])["mais"])
        self.assertEqual([x for x in self.year(ls[:2])["mais"] if "Sobrou" in x], [], "um mês só não diz nada")

    def test_the_category_with_most_spending(self):
        ls = [spent("a", 1, "2026-01-05", categoria="c-saude"), spent("b", 0.5, "2026-01-05", categoria="c-educacao"), spent("c", 9, "2026-01-05", categoria="c-que-saiu"),
              spent("d", 9, "2026-02-05", categoria="c-que-saiu")]
        self.assertEqual([x for x in self.year(ls)["mais"] if "categoria" in x], ["A categoria com mais gastos foi Saúde."])
        self.assertEqual([x for x in self.year([ls[0], *ls[2:]])["mais"] if "categoria" in x], [], "com uma só, não há o que comparar")
        self.assertEqual([x for x in self.year([ls[0], spent("v", 0, "2026-01-05", categoria="c-educacao")])["mais"] if "categoria" in x], [], "nem com a outra zerada")

    def test_the_money_lines(self):
        only_in = self.year([got("a", 100, "2026-01-05"), got("c", 50, "2026-02-05")], money=True)["dinheiro"]
        self.assertEqual(len(only_in), 1, "sem gasto, nenhum mês é o de mais gastos")
        self.assertEqual(len(self.year([spent("b", 60, "2026-01-06")], money=True)["dinheiro"]), 1, "nem com um mês só")
        self.assertIn("fevereiro", self.year([spent("b", 60, "2026-01-06"), spent("d", 70, "2026-02-06")], money=True)["dinheiro"][1])
