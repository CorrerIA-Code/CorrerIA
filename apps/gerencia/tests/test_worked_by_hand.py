"""Contas conferidas à mão, por fora do código: um sinal, um dia ou uma divisão trocada aqui mudam o valor que a pessoa lê. Números inventados."""
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from data import exports  # noqa: E402
from services import accounts, bank_statement, benefit_math, calc, financing, income_tax, month_dates, refund, split_purchase, who_owes, yearly_bills  # noqa: E402

TODAY = date(2026, 6, 20)
CDI_10 = {"indices": {"cdi": 10}}


def invested(id, value, rate, **more):
    return {"id": id, "nome": id, "tipo": "cdb", "indexador": "pre", "taxa": rate, "valor": value, "data_valor": TODAY.isoformat(), **more}


class Money(unittest.TestCase):
    def test_the_yearly_plan_against_the_monthly_one(self):
        """12 × R$ 100 ou R$ 1.000 no ano, com 1% ao mês: pagar por mês deixa o dinheiro render R$ 50,98 já sem o imposto."""
        r = calc.actual_economia(100, 1000, {"r": 1.01 ** 12 - 1, "tax": [[180, 22.5], [360, 20], [720, 17.5], [None, 15]]})
        self.assertEqual({k: round(v, 2) for k, v in r.items()}, {"real": 149.02, "rende": 50.98, "desconto": 200})

    def test_what_the_reserve_yields_is_the_average_by_value(self):
        d = {**CDI_10, "investimentos": [invested("a", 1000, 10), invested("b", 3000, 14)]}
        self.assertAlmostEqual(calc.income_reserve(d, TODAY)["r"], 0.13, msg="R$ 1.000 a 10% e R$ 3.000 a 14%")
        self.assertAlmostEqual(calc.income_reserve({**d, "investimentos": [invested("a", 0.5, 10)]}, TODAY)["r"], 0.10, msg="menos de um real também conta")
        self.assertAlmostEqual(calc.income_reserve(CDI_10, TODAY)["r"], 0.10, msg="sem nada guardado, o CDI")

    def test_paying_a_loan_early_against_investing(self):
        """R$ 1.000 a 2% ao mês em 12 vezes, quitado hoje, com o CDI a 10% ao ano."""
        loan = financing.clear([{"id": "f", "nome": "Carro", "tipo": "carro", "valor": 1000, "juros": 2, "juros_em": "mes", "vezes": 12, "primeira": "2026-07-10"}])[0]
        r = financing.simulate(CDI_10, loan, 1000, "parcelas", TODAY)
        self.assertEqual((r["economia"], r["renderia"], r["melhor"]), (134.70, 39.73, "antecipar"))

    def test_a_loan_without_interest_paid_early(self):
        loan = financing.clear([{"id": "f", "nome": "Curso", "tipo": "outro", "valor": 1200, "juros": 0, "juros_em": "mes", "vezes": 12, "primeira": "2026-07-10"}])[0]
        r = financing.summary(loan, TODAY, {"id": "", "data": TODAY.isoformat(), "valor": 250, "corta": "parcelas"})
        self.assertEqual((r["faltam"], r["soma"]), (10, 950), "R$ 950 em parcelas de R$ 100: nove e mais uma de R$ 50")

    def test_what_is_already_set_aside_for_the_yearly_bills(self):
        d = S.empty()
        yearly = {"tipo": "despesa", "dia": 20, "fim": None, "categoria": "", "conta": "", "cartao": False, "freq": "anual", "inicio": "2026-01"}
        d["recorrencias"] = [{**yearly, "id": "r-ipva", "descricao": "IPVA", "valor": 1800}, {**yearly, "id": "r-ap", "descricao": "Aporte", "valor": 600, "aporte": True, "investimento": "i-c"}]
        d["investimentos"] = [{"id": "i-c", "nome": "Poupança", "tipo": "outro", "valor": 0, "indexador": "nenhum", "data_valor": "2026-06-20"}]
        d["ajustes"]["ano_inv"] = "i-c"
        r = yearly_bills.summary(d, TODAY)
        self.assertEqual((r["mes"], r["guarda"], r["falta_mes"]), (150, 50, 100), "R$ 600 uma vez por ano são R$ 50 por mês")


class Days(unittest.TestCase):
    def test_the_last_day_of_a_card_statement(self):
        """Fecha no dia 3 e vence no dia 10: a compra do dia 2 ainda entra; a do dia 3, só na seguinte."""
        card = {"fechamento": 3, "vencimento": 10}
        self.assertEqual(accounts.day_in_statement(card, date(2026, 7, 10), date(2026, 12, 1)), date(2026, 7, 2))
        self.assertEqual(accounts.day_in_statement(card, date(2026, 7, 10), TODAY), TODAY, "a que está aberta vai até hoje")

    def test_the_old_weekend_rule(self):
        for day, to, wants in ((date(2026, 1, 31), "seg", date(2026, 2, 2)), (date(2026, 2, 1), "seg", date(2026, 2, 2)), (date(2026, 1, 31), "sex", date(2026, 1, 30)),
                               (date(2026, 2, 1), "sex", date(2026, 1, 30)), (date(2026, 2, 2), "seg", date(2026, 2, 2))):
            self.assertEqual(month_dates._so_fds(day, to), wants, (day, to))

    def test_next_month_on_the_card_moved_to_this_one(self):
        """O fixo do dia 1º de fevereiro de 2026, um domingo, vai para a sexta, 30 de janeiro: nesse dia já conta na divisão e no reembolso."""
        last = date(2026, 1, 30)
        d = S.empty()
        d["bancos"] = [{"id": "b", "nome": "Banco Azul", "contas": [{"id": "k", "pessoa": "Ana", "cartao": {"fechamento": 25, "vencimento": 5}}]}]
        d["recorrencias"] = [{"id": "r", "tipo": "despesa", "descricao": "Internet", "valor": 100, "dia": 1, "fds": "sex", "inicio": "2026-02", "fim": None, "categoria": "", "conta": "k",
                              "cartao": True, "racha": {"com": "Beto", "quanto": "metade", "desde": "2026-02"}, "reembolso": {"a": "empresa", "prazo": 15, "desde": "2026-02"}}]
        d["ajustes"].update(dividir=True, reembolsos=True)
        self.assertEqual([(p["deve"], p["recebe"], p["valor"]) for p in who_owes.adjustments(d, last)], [("Beto", "Ana", 50)])
        self.assertEqual([(i["nome"], i["estado"]) for i in refund.items(d, last)], [("Internet", "pedir")])
        self.assertEqual((who_owes.adjustments(d, date(2026, 1, 29)), refund.items(d, date(2026, 1, 29))), ([], []), "na véspera ainda não")


class Others(unittest.TestCase):
    def test_the_digit_of_a_cpf(self):
        self.assertEqual(income_tax.read_doc("123.456.789-09"), "12345678909", "o resto 2 dá o dígito 9")
        self.assertEqual(income_tax.read_doc("123.456.789-00"), "")

    def test_the_installments_of_one_category_add_up(self):
        d = {"lancamentos": [{"id": str(k), "compra": "c1", "categoria": c, "valor": v} for k, (c, v) in enumerate((("casa", 100), ("casa", 100), ("", 30), ("", 20), ("pet", 5)))]}
        self.assertEqual(split_purchase._response(d, "c1", False)["partes"], [{"categoria": "casa", "valor": 200}, {"categoria": "", "valor": 50}, {"categoria": "pet", "valor": 5}])

    def test_a_benefit_used_on_the_day_it_renews(self):
        """Renova todo dia 10: o uso do dia 10 já é do período novo, e o do dia 9, do que acabou. No dia da validade ainda vale."""
        b = {"tipo": "contagem", "total": 4, "renova": "mes", "desde": "2026-01-10", "validade": "2026-07-15",
             "usos": [{"data": "2026-06-09", "qtd": 1}, {"data": "2026-06-10", "qtd": 1}, {"data": "2026-07-10", "qtd": 2}]}
        self.assertEqual([benefit_math.benefit_cycle(b, date(2026, *d))["usado"] for d in ((6, 9), (7, 9), (7, 10))], [1, 1, 2])
        self.assertEqual([benefit_math.benefit_cycle(b, date(2026, 7, d))["vencido"] for d in (15, 16)], [False, True])

    def test_cents_in_a_bank_statement(self):
        """O rendimento de R$ 0,35 é uma entrada, também no banco que manda tudo sem o sinal."""
        line = "<STMTTRN><TRNTYPE>{}<DTPOSTED>{}<TRNAMT>{}<FITID>{}<MEMO>{}\n</STMTTRN>"
        ofx = "<OFX>" + line.format("DEBIT", "20261203", "120.00", "1", "Mercado") + line.format("CREDIT", "20261204", "0.35", "2", "Rendimento") + "</OFX>"
        csv = "Data;Histórico;Valor\n03/12/2026;Mercado;-120,00\n04/12/2026;Rendimento;0,35\n"
        for text in (ofx, csv):
            rows = bank_statement.to_check(bank_statement.read(text.encode()), date(2026, 12, 10))
            self.assertEqual([(x["tipo"], x["descricao"], x["valor"]) for x in rows], [("despesa", "Mercado", 120), ("receita", "Rendimento", 0.35)], text[:5])

    def test_the_discount_of_a_salary_keeps_the_date_in_the_exported_file(self):
        d = S.empty()
        d["lancamentos"] = [{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": 3000, "data": "2026-06-05", "pago": True,
                             "descontos": [{"id": "x", "descricao": "INSS", "modo": "pct", "valor": 10, "base": ""}]}]
        rows = [r.split(";") for r in exports.generate_entries_csv(d).decode("utf-8-sig").splitlines()[1:]]
        self.assertEqual([(r[0], r[1], r[2], r[7]) for r in rows], [("2026-06-05", "2026-06-05", "Recebimento", "3.000,00"), ("2026-06-05", "2026-06-05", "Desconto do recebimento", "300,00")])


if __name__ == "__main__":
    unittest.main()
