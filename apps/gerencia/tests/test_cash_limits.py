"""O dia, o valor e o mês bem no limite: o que entra no caixa de hoje, no mês que fecha em outro dia, no atrasado e no que se repete. Números feitos à mão."""
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import (account_spending, accounts, cash_box, due_notices, goal_math, month_dates, overdue, piggy_bank, purchase_parts, recurring, split_purchase,  # noqa: E402
                      statement_payment, working_days)

TODAY = date(2026, 6, 20)
ANA, BETO = {"id": "c-ana", "pessoa": "Ana", "cartao": True}, {"id": "c-beto", "pessoa": "Beto", "cartao": True}


def spent(value, day, **more):
    return {"id": f"l-{day}-{value}", "tipo": "despesa", "descricao": "Mercado Sol", "valor": value, "data": day, "pago": True, **more}


def fixed(id, value, day, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "dia": day, "inicio": "2026-01", "fim": None, **more}


def home(**more):
    d = S.empty()
    d["ajustes"] = {**d["ajustes"], **more.pop("ajustes", {})}
    return {**d, **more}


class TheMonth(unittest.TestCase):
    def test_what_was_bought_today_already_left(self):
        d = home(lancamentos=[spent(50, "2026-06-20"), spent(30, "2026-06-21", pago=False)])
        r = cash_box.month_forecast(d, TODAY)
        self.assertEqual((r["ate_hoje"], r["marcado"], r["previsto"]), (50, 30, 80))

    def test_a_month_with_a_single_real_is_a_month_with_spending(self):
        r = cash_box.month_forecast(home(lancamentos=[spent(1, "2026-05-10"), spent(3, "2026-04-10")]), TODAY)
        self.assertEqual((r["meses_base"], r["media"]), (2, 2))
        self.assertEqual(cash_box.until_same_day(home(lancamentos=[spent(0.8, "2026-05-10"), spent(5.8, "2026-06-10")]), TODAY)["dif"], 5)

    def test_a_torn_date_counts_in_no_month(self):
        self.assertFalse(cash_box.counts_in_month(spent(10, "2026-06"), "2026-06"))
        self.assertFalse(cash_box.counts_in_month(spent(10, "2026-05-02"), "2026-06"), "a compra de maio não é de junho")
        self.assertTrue(cash_box.counts_in_month(spent(10, "2026-06-02"), "2026-06", 2))

    def test_the_limit_warns_from_one_to_a_hundred(self):
        self.assertEqual([cash_box.limit_warns({"limite_avisa": v}) for v in (1, 100, 0, 101, True)], [1, 100] + [cash_box.LIMIT_WARNS] * 3)

    def test_what_the_weekend_pulls_from_the_next_month(self):
        """1º de agosto de 2026 é um sábado: o fixo que vai para o dia útil de antes sai em 31 de julho, dentro de julho."""
        d = home(recorrencias=[fixed("Aluguel", 900, 1, fds="sex", inicio="2026-08")])
        self.assertEqual(cash_box.box(d, date(2026, 7, 20))["a_pagar_mes"], 900)

    def test_a_small_refund_does_not_turn_into_income(self):
        self.assertEqual(accounts.without_negative(10, 0.5), (10, 0.5))
        self.assertEqual(accounts.without_negative(10, -4), (14, 0))


class WhenTheMonthCloses(unittest.TestCase):
    def test_the_closing_day(self):
        days = {1: 1, 28: 28, 0: 10, 29: 10, 40: 10, None: 10}
        self.assertEqual({v: recurring.close_cfg(home(ajustes={"mes_fecha": "dia", "mes_dia": v}))[1] for v in days}, days)

    def test_until_the_fifteenth_it_closes_in_the_next_month(self):
        self.assertEqual(recurring.end_comp({}, "2026-06", ("dia", 15, None)), date(2026, 7, 15))
        self.assertEqual(recurring.end_comp({}, "2026-06", ("dia", 16, None)), date(2026, 6, 16))

    def test_it_closes_with_the_salary_that_came_and_not_with_another_entry(self):
        """O salário é do dia 5, e o de julho entrou em 3/7. O aluguel de julho e o salário de junho têm outros dias."""
        rent, salary = fixed("aluguel", 900, 9), fixed("salario", 5000, 5, tipo="receita")
        came = [spent(900, "2026-07-09", recorrencia="aluguel", competencia="2026-07"), spent(5000, "2026-06-04", tipo="receita", recorrencia="salario", competencia="2026-06"),
                spent(5000, "2026-07-03", tipo="receita", recorrencia="salario", competencia="2026-07")]
        d = home(ajustes={"mes_fecha": "salario", "mes_fixo": "salario"}, recorrencias=[rent, salary], lancamentos=came)
        self.assertEqual(recurring.close_cfg(d)[2]["id"], "salario")
        self.assertEqual(recurring.end_comp(d, "2026-06"), date(2026, 7, 3))
        came[2]["pulado"] = True
        self.assertEqual(recurring.end_comp(d, "2026-06"), date(2026, 7, 5), "o salário pulado não fecha o mês: vale o dia do fixo")


class WhatRepeats(unittest.TestCase):
    def test_every_five_months(self):
        r = fixed("Filtro", 80, 3, freq="meses", cada=5, inicio="2026-11")
        self.assertEqual([m for m in ("2027-03", "2027-04", "2027-05", "2027-09") if recurring.active_in(r, m)], ["2027-04", "2027-09"])

    def test_the_yearly_one_goes_on_after_this_year(self):
        r = fixed("IPVA", 1800, 20, freq="anual", inicio="2025-06")
        self.assertTrue(recurring.still_valid(r, "2026-06"), "o próximo é em junho de 2027, doze meses à frente")
        self.assertFalse(recurring.still_valid({**r, "fim": "2027-05"}, "2026-06"))

    def test_a_discount_of_one_real_leaves_the_salary(self):
        pay = {"tipo": "receita", "valor": 100, "data": "2026-06-05", "descontos": [{"descricao": "Taxa", "valor": 1}, {"descricao": "Nada", "valor": 0}]}
        self.assertEqual([(x["descricao"], x["valor"]) for x in recurring.discounts_of(pay)], [("Taxa", 1)])

    def test_changing_the_day_reaches_the_first_month_too(self):
        """O dia 10 vira 15 a partir de junho: o de junho muda, o de maio fica."""
        before, now = fixed("luz", 90, 10), fixed("luz", 90, 15)
        months = [spent(90, f"2026-{m}-10", recorrencia="luz", competencia=f"2026-{m}", pago=False) for m in ("05", "06", "07")]
        d = home(lancamentos=months)
        self.assertEqual(month_dates.realign(d, before, now, "2026-06"), 2)
        self.assertEqual([l["data"] for l in months], ["2026-05-10", "2026-06-15", "2026-07-15"])

    def test_the_holiday_moves_the_first_month_too(self):
        """Tiradentes, 21/04/2026, é uma terça: o fixo do dia 21 passa para a quarta."""
        bill = spent(90, "2026-04-21", recorrencia="gas", competencia="2026-04", pago=False)
        self.assertEqual(month_dates.realign_holidays(home(recorrencias=[fixed("gas", 90, 21, fds="seg")], lancamentos=[bill]), "2026-04"), 1)
        self.assertEqual(bill["data"], "2026-04-22")

    def test_business_days_after_a_friday(self):
        self.assertEqual(working_days.since("2026-06-12", date(2026, 6, 16)), 1, "de sexta a terça passou só a segunda")


class WhatIsLate(unittest.TestCase):
    def test_due_today_is_not_late(self):
        d = home(lancamentos=[spent(40, "2026-06-20", pago=False), spent(70, "2026-06-19", pago=False)])
        self.assertEqual(overdue.total(d, TODAY), 70)

    def test_five_lines_fit_without_and_more(self):
        rows = [f"Conta {k}" for k in range(1, 7)]
        self.assertNotIn("e mais", due_notices._text("💸", ("Conta", "Contas"), rows[:5])["message"])
        self.assertTrue(due_notices._text("💸", ("Conta", "Contas"), rows)["message"].endswith("e mais 1"))


class WhoseItIs(unittest.TestCase):
    def test_an_account_without_an_id_is_skipped(self):
        bank = {"id": "b", "nome": "Banco Sol", "contas": [{"pessoa": "Davi"}, ANA, BETO]}
        inv = {"banco": "b", "conta": "c-beto"}
        self.assertEqual(accounts.invest_account(inv, [bank]), "c-beto")
        self.assertEqual(accounts.bank_and_person(inv, [bank]), ("Banco Sol", "Beto"))

    def test_each_one_has_only_their_own_money_in_the_bank(self):
        cdb = lambda value, **more: {"tipo": "cdb", "indexador": "nenhum", "valor": value, "data_valor": "2026-06-20", "banco": "b", **more}  # noqa: E731
        d = home(bancos=[{"id": "x", "nome": "Banco Lua", "contas": []}, {"id": "b", "nome": "Banco Sol", "contas": [ANA, BETO]}],
                 investimentos=[cdb(1000, conta="c-ana"), cdb(300, conta="c-beto"), cdb(20, titular="terceiros", terceiro="Beto"), cdb(7, titular="terceiros", terceiro="Davi")])
        self.assertEqual(account_spending.invested_in_account(ANA, "b", d, TODAY), 1000)
        self.assertEqual(account_spending.invested_in_account(BETO, "b", d, TODAY), 320, "o dele e o que a casa guarda no nome dele, sem o do Davi")

    def test_an_account_that_left_has_no_card_spending(self):
        d = home(bancos=[{"id": "b", "nome": "Banco Sol", "contas": [{"id": "c-sem", "pessoa": "Ana"}]}])
        self.assertIsNone(account_spending.card_expense(d, "c-que-saiu", TODAY))
        self.assertIsNone(account_spending.card_expense(d, "c-sem", TODAY))


class InParts(unittest.TestCase):
    def test_half_the_lines_are_not_a_card_bill(self):
        card, cash = {"cartao": True}, {"cartao": False}
        self.assertEqual([statement_payment.majority_card(x) for x in ([card, cash], [card, card, cash, cash, cash], [card, card, cash, "?"], [card, card, cash])], [False, False, False, True])

    def test_the_bought_today_of_a_split_purchase_is_paid(self):
        d = home(bancos=[{"id": "b", "nome": "Banco Sol", "contas": [ANA]}])
        body = {"compra": "nota-1234", "descricao": "Mercado Sol", "data": "2026-06-20", "conta": "c-ana", "partes": [{"categoria": d["categorias"][0]["id"], "valor": 12.5}]}
        split_purchase.new_one(d, body, TODAY)
        self.assertEqual([(l["valor"], l["pago"]) for l in d["lancamentos"]], [(12.5, True)])
        split_purchase.new_one(d, {**body, "compra": "nota-1235", "data": "2026-06-21"}, TODAY)
        self.assertFalse(d["lancamentos"][-1]["pago"], "a de amanhã ainda não saiu")

    def test_a_part_keeps_the_bill_until_the_payment_changes(self):
        other = spent(5, "2026-06-10", compra="nota-1", conta="c-ana", cartao=True, fatura="2026-07")
        mine = spent(9, "2026-06-10", compra="nota-1", conta="c-ana", cartao=True)
        d = home(lancamentos=[other, mine])
        purchase_parts.match_purchase(d, mine)
        self.assertEqual(other.get("fatura"), "2026-07", "nada mudou no pagamento")
        mine["conta"] = "c-beto"
        purchase_parts.match_purchase(d, mine)
        self.assertEqual((other["conta"], other.get("fatura")), ("c-beto", None))


class TheGoals(unittest.TestCase):
    def test_reached_when_it_is_exactly_what_it_asks(self):
        d = home(bancos=[{"id": "b", "nome": "Banco Sol", "contas": [ANA]}], recorrencias=[fixed("Cine Lua", 30, 5)],
                 investimentos=[{"tipo": "cdb", "indexador": "nenhum", "valor": 5000, "data_valor": "2026-06-20", "banco": "b"}])
        goal = {"tipo": "investido", "origem": "conta:c-ana", "valor": 5000}
        r = goal_math.goal_progress(goal, d, TODAY)
        self.assertEqual((r["ja"], r["falta"], r["pct"]), (True, 0, 100))
        self.assertEqual(goal_math.goal_progress({**goal, "valor": 0}, d, TODAY)["pct"], 0, "sem o valor, nada a dividir")
        plan = {"tipo": "plano", "origem": "fixo:Cine Lua", "valor": 30}
        self.assertTrue(goal_math.goal_progress(plan, d, TODAY)["ja"], "o plano custa o mesmo de hoje")

    def test_one_real_in_the_piggy_bank_came_in(self):
        box = {"mov": []}
        self.assertEqual([piggy_bank.touch(box, v, "", "2026-06-20", lambda: "1")["nome"] for v in (1, -1)], ["Entrou", "Gastou"])
        d = home()
        piggy_bank.receive(d, {"pessoa": "Davi", "valor": 1_000_000, "ref": "r1"}, TODAY, lambda: "2")
        self.assertEqual(d["cofrinhos"][0]["mov"][0]["valor"], 1_000_000)
        with self.assertRaises(ValueError):
            piggy_bank.receive(d, {"pessoa": "Davi", "valor": 1_000_000.01, "ref": "r2"}, TODAY, lambda: "3")
