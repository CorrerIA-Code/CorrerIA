"""O que rende, a reserva, as contas do ano, à vista ou parcelado e a categoria aprendida, no limite de cada conta. Números feitos à mão."""
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import (card_iof, cash_or_installments, categories, emergency_fund, investment_compare, investment_quantity, investment_tax, investment_value,  # noqa: E402
                      savings_rule, yearly_bills)

TODAY = date(2026, 6, 20)
CDI_10 = {"indices": {"cdi": 10}}
YEAR_AGO, YEAR_AFTER = "2025-01-06", date(2026, 1, 6)  # entre os dois, os 252 dias úteis de um ano


def spent(value, day, **more):
    return {"id": f"l-{day}-{value}", "tipo": "despesa", "descricao": "Mercado Sol", "valor": value, "data": day, "pago": True, **more}


def fixed(id, value, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "dia": 10, "inicio": "2025-12", "fim": None, **more}


def invested(value, rate=10, **more):
    return {"id": f"i-{value}", "nome": f"CDB {value}", "tipo": "cdb", "indexador": "pre", "taxa": rate, "valor": value, "data_valor": TODAY.isoformat(), **more}


def home(**more):
    d = S.empty()
    d["ajustes"] = {**d["ajustes"], **more.pop("ajustes", {})}
    return {**d, **more}


class WhatItYields(unittest.TestCase):
    def test_the_selic_plus_a_rate(self):
        self.assertAlmostEqual(investment_value.annual_rate({"indexador": "selic_mais", "taxa": 2}, {"selic": 10}), 0.122)

    def test_a_little_loss_is_still_a_loss(self):
        self.assertEqual([investment_value.rate_label({"indexador": "deprecia", "taxa": t}) for t in (0.5, 0, -0.5)], ["perde 0,5% a.a.", "mantém o valor", "valoriza 0,5% a.a."])

    def test_each_part_loses_its_own_rate(self):
        car = {"indexador": "deprecia", "tipo": "bens", "valor": 1500, "data_valor": YEAR_AGO, "partes": [{"categoria": "carro", "valor": 1000, "taxa": 10}, {"valor": 500, "taxa": 20}]}
        r = investment_value.parts_today(car, {}, True, YEAR_AFTER)
        self.assertEqual([(p["categoria"], round(p["valor"], 2)) for p in r], [("carro", 900), ("outros", 400)])
        self.assertEqual(sum(p["valor"] for p in investment_value.parts_today(car, {}, False, YEAR_AFTER)), 1500, "sem o Corrigir, o valor guardado")
        still = {"indexador": "nenhum", "tipo": "bens", "valor": 700, "data_valor": YEAR_AGO, "partes": car["partes"], "categoria_bem": "joias"}
        self.assertEqual([(p["categoria"], p["valor"]) for p in investment_value.parts_today(still, {}, True, YEAR_AFTER)], [("joias", 700)], "o que não perde valor é um só")
        self.assertEqual(investment_value.value_at({**car, "partes": [], "taxa": 0}, {}, 1, True, YEAR_AFTER), 1500)

    def test_a_new_value_is_split_to_the_last_cent(self):
        car = {"indexador": "deprecia", "tipo": "bens", "partes": [{"valor": v, "taxa": 0} for v in (1, 1, 1)], "data_valor": "2026-06-20"}
        investment_value.set_value(car, 100, TODAY, {}, True, TODAY)
        self.assertEqual([p["valor"] for p in car["partes"]], [33.33, 33.33, 33.34])
        empty = {"indexador": "deprecia", "tipo": "bens", "partes": [{"valor": 0}, {"valor": 0}], "data_valor": "2026-06-20"}
        investment_value.set_value(empty, 500, TODAY, {}, True, TODAY)
        self.assertEqual([p["valor"] for p in empty["partes"]], [0, 500], "sem uma proporção, vai tudo para a última")

    def test_what_yields_nothing_does_not_pull_the_average_down(self):
        d = {**CDI_10, "investimentos": [invested(1000), invested(3000, 0)]}
        self.assertAlmostEqual(investment_value.income_reserve(d, TODAY)["r"], 0.10)
        self.assertEqual(investment_value.income_reserve({**CDI_10, "investimentos": [invested(0)]}, TODAY)["r"], 0)

    def test_the_savings_follow_the_rule_of_the_day(self):
        """Com a Selic até 8,5%, 70% dela; acima, 0,5% ao mês."""
        half = {"selic": 8.5}
        self.assertAlmostEqual(savings_rule.yearly_rate(half, 0.085, 0, "2026-06-20"), 0.0595)
        self.assertAlmostEqual(savings_rule.yearly_rate(half, 0.0845, 0, "2026-06-20"), 0.05915)
        before = savings_rule._table
        self.addCleanup(savings_rule.use_table, before)
        savings_rule.use_table({"regras": [*before["regras"], {"desde": "2026-06-20", "selic_acima_de": 1, "mensal": 1, "parte_da_selic": 70}]})
        self.assertAlmostEqual(savings_rule.yearly_rate(half, 0.085, 0, "2026-06-20"), 1.01 ** 12 - 1, msg="a regra nova vale no dia em que começa")
        self.assertAlmostEqual(savings_rule.yearly_rate(half, 0.085, 0, "2026-06-19"), 0.0595)

    def test_the_same_rate_is_neither_better_nor_worse(self):
        """Três CDBs, de 100%, 110% e 90% do CDI, perto de um de 100%."""
        cdb = lambda rate, name="": {"tipo": "cdb", "indexador": "cdi_pct", "taxa": rate, "nome": name, "valor": 500}  # noqa: E731
        mine, ind = [cdb(100, "CDB Sol"), cdb(110, "CDB Lua"), cdb(90, "CDB Mar")], {"cdi": 10, "ipca": 4}
        self.assertEqual(investment_compare.compare_mine(cdb(100), mine, ind, TODAY), {"n": 3, "abaixo": 1, "melhor": {"nome": "CDB Lua", "valor": 110}})
        self.assertEqual(investment_compare.equivalent(cdb(100), {}, TODAY), {"grupo": "pos", "valor": 0}, "sem o CDI, nada a comparar")


class TheTables(unittest.TestCase):
    def test_a_torn_table_is_refused(self):
        for bands in ([[180, 22.5, 1], [None, 15]], [None, [None, 15]], [[0, 22.5], [None, 15]]):
            with self.subTest(faixas=bands), self.assertRaises(ValueError):
                investment_tax._check_bands(bands)
        self.assertEqual(investment_tax.brief([[180, 22.5], [None, 15]]), "22,5% a 15%")
        card_iof.check_table({"exterior": [{"desde": "2026-01-01", "aliquota": 0.38}]})


class TheQuantity(unittest.TestCase):
    def test_who_follows_a_quote(self):
        quote = {"cotacao": {"preco": 0.8}}
        cases = [({"tipo": "acoes", "ticker": "SOLA3", **quote}, True), ({"tipo": "fundo", "cnpj": "00000000000191", **quote}, True), ({"tipo": "fundo", **quote}, False),
                 ({"tipo": "cdb", "cnpj": "00000000000191", **quote}, False), ({"tipo": "acoes", "ticker": "SOLA3", "cotacao": {"preco": 0}}, False)]
        self.assertEqual([investment_quantity.follows_quote(i) for i, _ in cases], [w for _, w in cases])

    def test_the_fund_keeps_eight_places_and_the_share_six(self):
        fund, share = {"tipo": "fundo", "cnpj": "00000000000191", "qtd": 0, "cotacao": {"preco": 3}}, {"tipo": "acoes", "ticker": "SOLA3", "qtd": 0, "cotacao": {"preco": 3}}
        self.assertEqual((investment_quantity.move(fund, 1), investment_quantity.move(share, 1)), (0.33333333, 0.333333))


class TheReserve(unittest.TestCase):
    def spending(self, *months, **more):
        """Os gastos de maio para trás, um por mês."""
        return home(lancamentos=[spent(v, f"{2026 if k < 5 else 2025}-{5 - k if k < 5 else 17 - k:02d}-10") for k, v in enumerate(months)], **more)

    def test_the_month_in_the_middle(self):
        for months, middle in (((100, 900, 300), 300), ((100, 200, 300, 500, 900, 1000), 400), ((1, 3), 2), ((100, 100, 100, 100, 100, 100, 9000), 100)):
            with self.subTest(meses=months):
                self.assertEqual(emergency_fund.month_expense(self.spending(*months), TODAY), (middle, min(6, len(months))))

    def test_neither_the_contribution_nor_the_yearly_bill_is_a_usual_month(self):
        """O IPVA de R$ 1.200 entra por R$ 100 ao mês, e o aporte não é gasto."""
        d = self.spending(100, 100, recorrencias=[fixed("Aporte", 700, aporte=True), fixed("IPVA", 1200, freq="anual", inicio="2026-04")])
        d["lancamentos"] += [spent(1200, "2026-04-10", recorrencia="IPVA", competencia="2026-04"), spent(700, "2026-05-10", recorrencia="Aporte", competencia="2026-05", aporte=True)]
        self.assertEqual(emergency_fund.month_expense(d, TODAY)[0], 200)

    def test_the_money_in_the_reserve_is_worth_today(self):
        d = self.spending(100, investimentos=[invested(1000, 100, indexador="cdi_pct", liquidez="diaria", data_valor=YEAR_AGO)], indices={"cdi": 10})
        self.assertEqual(emergency_fund.summary({**d, "lancamentos": [spent(100, "2025-12-10")]}, YEAR_AFTER)["tem"], 1100)


class TheYearlyBills(unittest.TestCase):
    def test_every_other_month_counts_and_the_last_contribution_too(self):
        """R$ 600 de 2 em 2 meses pedem R$ 300 por mês; o aporte de R$ 100 que acaba neste mês ainda guarda."""
        d = home(recorrencias=[fixed("Filtro", 600, freq="meses", cada=2), fixed("Aporte", 100, aporte=True, investimento="i-50", fim="2026-06")], investimentos=[invested(50)], ajustes={"ano_inv": "i-50"})
        r = yearly_bills.summary(d, TODAY)
        self.assertEqual((r["mes"], r["guarda"], r["falta_mes"]), (300, 100, 200))

    def test_the_thirteenth_of_the_same_day_pays_the_bill(self):
        d = home(recorrencias=[fixed("IPVA", 1000, freq="anual"), fixed("Décimo terceiro", 1000, freq="anual", tipo="receita")], investimentos=[invested(0)],
                 ajustes={"ano_inv": "i-0", "ano_conta": ["Décimo terceiro"]})
        r = yearly_bills.summary(d, TODAY)
        self.assertEqual([(x["descricao"], x.get("falta")) for x in r["itens"]], [("Décimo terceiro", None), ("IPVA", 0)])


class CashOrInstallments(unittest.TestCase):
    def test_twenty_four_times(self):
        """24 × R$ 100 com o CDI a 10%, e o imposto de cada mês (22,5%, 20%, 17,5% e, na última, 15%): valem R$ 2.212,75 hoje."""
        r = cash_or_installments.compare(home(**CDI_10), 2100, 24, 100, TODAY)
        self.assertEqual((r["melhor"], r["dif"], r["falta"]), ("avista", 112.75, 0))

    def test_the_month_that_closes_at_zero_lacks_the_whole_price(self):
        pay = lambda value: home(**CDI_10, lancamentos=[spent(1000, "2026-06-05", tipo="receita"), spent(value, "2026-06-06")])  # noqa: E731
        self.assertEqual([cash_or_installments.compare(pay(v), 300, 2, 200, TODAY)["falta"] for v in (1000, 999.5, 1001)], [300, 299.5, 0], "quem já ia ficar no vermelho não ouve de novo")


class TheLearnedCategory(unittest.TestCase):
    def learn(self, name, *pairs, kind="despesa"):
        cats = [{"id": c, "nome": c, "tipo": kind} for c in ("c-a", "c-b", "c-outros-gastos", "c-outros-receb")]
        return categories.learned_category(home(categorias=cats, lancamentos=[spent(10, "2026-06-01", descricao=n, categoria=c, tipo=kind, **more) for n, c, more in pairs]), kind, name)

    def test_four_out_of_five_agree(self):
        like = lambda *cats: [(f"Café {n}", c, {}) for n, c in zip(("Sol", "Lua", "Mar", "Rio", "Serra"), cats)]  # noqa: E731
        self.assertEqual(self.learn("Café Novo", *like("c-a", "c-a", "c-a", "c-a", "c-b")), "c-a", "quatro letras e quatro de cinco bastam")
        self.assertEqual(self.learn("Café Novo", *like("c-a", "c-a", "c-a")), "c-a", "três bastam")
        self.assertEqual(self.learn("Café Novo", *like("c-a", "c-a", "c-b")), "", "dois de três não")
        self.assertEqual(self.learn("Café Novo", *like("c-a", "c-a")), "")

    def test_the_others_teach_nothing(self):
        self.assertEqual(self.learn("Padaria", ("Padaria", "c-outros-gastos", {})), "")
        self.assertEqual(self.learn("Venda", ("Venda", "c-outros-receb", {}), kind="receita"), "")
        self.assertEqual(self.learn("Ajuste", ("Ajuste", "c-a", {"ajuste": True})), "")
        self.assertEqual(self.learn("Padaria", ("Padaria", "c-que-saiu", {})), "", "nem a categoria que saiu")
