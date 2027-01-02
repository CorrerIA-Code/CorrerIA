"""As linhas de uma fatura lida, antes e depois de lançar, e as contas do mês que a IA responde: o dia 31, o centavo, o fixo sem valor, a parcela da vez, o que foge
do costume. Casa inventada (Ana, Beto, Banco Sol, Mercado Sol), hoje 20/06/2026."""
import json
import unittest
from datetime import date
from unittest import mock

from tests.base import import_server
S = import_server()
from assistant import analysis, definitions_gerencia as definitions, email_bills as E  # noqa: E402

TODAY = date(2026, 6, 20)
ToolError = definitions.ToolError


def l(id, value, day="2026-06-10", /, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "data": day, "pago": True, "conta": "", "categoria": "", "cartao": False, **more}


def home(ls=(), recs=(), **more):
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Sol", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10}, {"id": "k-beto", "pessoa": "Beto"}]}]
    return {**d, "lancamentos": list(ls), "recorrencias": list(recs), **more}


def line(name, value, day="2026-06-10", **more):
    return {"descricao": name, "valor": value, "data": day, "tipo": "despesa", "categoria": "c-mercado", **more}


def rows(d, *lines, **args):
    return E.email_rows(d, {"lancamentos": list(lines)}, args.pop("recurring", ""), args.pop("today", TODAY), **args)


def bill(*lines, **more):
    return {"id": "e1", "de": "Banco Sol", "estado": "conferir", "recebido_em": "2026-06-18T10:00", "data": "2026-06-01", "resultado": {"lancamentos": list(lines)}, **more}


class Rows(unittest.TestCase):
    def test_only_what_has_a_value(self):
        got = rows(home(), "torto", line("Nada", 0), line("Bala", 0.5), {"valor": 3, "tipo": "receita"}, {"valor": 4})
        self.assertEqual([(i["_k"], i["descricao"], i["valor"]) for i in got], [(2, "Bala", 0.5), (3, "Recebimento", 3), (4, "Despesa", 4)])
        self.assertEqual(rows(home(), {"valor": 3}, today=None)[0]["data"], date.today().isoformat(), "sem data, a de hoje")
        self.assertEqual(rows(home(), {"valor": 3})[0]["data"], "2026-06-20")

    def test_the_state_the_bank_gave(self):
        self.assertEqual([i["situacao"] for i in rows(home(), line("a", 1, situacao="pendente"), line("b", 1))], ["pendente", ""])

    def test_most_of_the_lines_on_the_card(self):
        """Mais da metade no cartão, e a fatura é do cartão; metade, não."""
        d = home()
        d["bancos"][0]["contas"].reverse()
        card, cash = line("a", 1, cartao=True), line("b", 1)
        self.assertEqual([i["conta"] for i in rows(d, card, cash)], ["k-beto", "k-beto"])
        self.assertEqual([i["conta"] for i in rows(d, card, card, cash)], ["k-ana"] * 3)
        self.assertEqual([i["conta"] for i in rows(d, card, card, cash, cash, cash)], ["k-beto"] * 5)

    def test_a_bank_that_is_not_here_has_no_account(self):
        self.assertEqual([i["conta"] for i in rows(home(), line("a", 1), line("b", 1, banco="Banco Mar"))], ["", ""])
        d = home()
        got = rows(d, line("a", 1, banco="Banco Sol", cartao=True), line("b", 1, banco="Banco Mar"))
        self.assertEqual([i["conta"] for i in got], ["k-ana", ""])

    def test_the_payment_of_the_bill_itself(self):
        """O pagamento da própria fatura não se lança; o estorno e o salário, sim."""
        pay = {"tipo": "receita", "descricao": "Pagamento recebido", "valor": 80, "data": "2026-06-10"}
        buy = line("a", 1, cartao=True)
        self.assertEqual([i["desconsiderado"] for i in rows(home(), buy, buy, buy, buy, pay, dict(pay, descricao="Estorno Loja Sol"), line("Pagamento recebido", 5))], [False, False, False, False, True, False, False])
        self.assertEqual([i["desconsiderado"] for i in rows(home(), pay, dict(pay, cartao=True), line("Fatura", 80, pagamento_fatura=True))], [False, True, True])

    def test_a_bill_of_the_same_value_as_the_card(self):
        """Só no extrato do banco a linha de mesmo valor é o pagamento do cartão: a conta que veio por e-mail é uma conta."""
        d = home([l("Mercado", 80, conta="k-ana", cartao=True, pago=False)])
        self.assertEqual([rows(d, line("Luz", 80, "2026-07-10"), statement=s)[0]["desconsiderado"] for s in (True, False)], [True, False])

    def test_the_category_when_nobody_knows(self):
        d = home()
        d["categorias"] = [{"id": "c-1", "nome": "Casa", "tipo": "despesa"}, {"id": "c-2", "nome": "Salário", "tipo": "receita"}]
        self.assertEqual([i["categoria"] for i in rows(d, line("a", 1, categoria=""), {"tipo": "receita", "valor": 5})], ["c-1", "c-2"])
        d = home()
        self.assertEqual([i["categoria"] for i in rows(d, line("a", 1, categoria=""), {"tipo": "receita", "valor": 5})], ["c-outros-gastos", "c-outros-receb"])

    def test_the_installment_goes_to_its_own_month(self):
        """Na fatura de 30/6, a parcela 3/10 comprada em 15/4 é a de 15/6. A comprada há 31 dias ainda fica no dia dela."""
        at = lambda day, n, *more: rows(home(), line("x", 9, "2026-06-30"), line("Loja Sol", 50, day, parcela_atual=n, parcelas_total=10), *more)[1]["data"]  # noqa: E731
        self.assertEqual([at("2026-04-15", 3), at("2026-05-30", 2), at("2026-05-29", 2), at("2026-04-15", 1)], ["2026-06-15", "2026-05-30", "2026-06-29", "2026-04-15"])
        its = lambda day, n: [{"data": "2026-06-30", "parcela_atual": 0}, {"data": day, "parcela_atual": n}]  # noqa: E731
        for day, n, want in (("2026-04-30", 4, "2026-07-30"), ("2026-04-30", 5, "2026-04-30"), ("2026-05-01", 3, "2026-07-01"), ("2026-03-31", 5, "2026-07-31"), ("2026-02-01", 7, "2026-02-01")):
            x = its(day, n)
            E.installment_dates(x)
            self.assertEqual(x[1]["data"], want, (day, n))
        x = [{"data": "2026-06-30", "parcela_atual": 1}, {"data": "2026-08-31", "parcela_atual": 2}, {"data": "2026-04-30", "parcela_atual": 5}]
        E.installment_dates(x)
        self.assertEqual(x[2]["data"], "2026-04-30", "o fim é o da compra à vista mais nova")

    def test_the_bill_that_this_line_pays(self):
        """Com o número do banco: a conta a pagar de mesmo valor, a mais perto do dia. Sem ele, no extrato ou no cartão, não."""
        d = home([l("Luz", 80, "2026-06-15", pago=False), l("Gás", 80, "2026-06-11", pago=False), l("Água", 80.01, "2026-06-10", pago=False)])
        self.assertEqual([rows(d, line("DEBITO", 80, id_banco="n1"), **more)[0]["baixa"] for more in ({}, {"statement": True})][0], "Gás")
        self.assertEqual(rows(d, line("DEBITO", 80))[0]["baixa"], "")
        self.assertEqual(rows(d, line("DEBITO", 80, id_banco="n1", banco="Banco Sol", cartao=True))[0]["baixa"], "", "a compra no cartão não paga uma conta")
        self.assertEqual(rows(d, line("DEBITO", 79.5, id_banco="n1"))[0]["baixa"], "")
        self.assertEqual(rows(home([l("", 80, pago=False)]), line("DEBITO", 80, id_banco="n1"))[0]["baixa"], "")
        paid = home([l("Luz", 80, pago=False), l("DEBITO", 80)])
        got = rows(paid, line("DEBITO", 80, id_banco="n1"))[0]
        self.assertEqual((got["dup"], got["baixa"]), (True, ""))

    def test_the_fixed_bill_of_the_sender(self):
        rec = {"id": "luz", "tipo": "despesa", "descricao": "Luz", "valor": 80, "dia": 10, "inicio": "2026-01", "categoria": "c-casa", "conta": "k-beto"}
        month = lambda **more: l("m", 90, recorrencia="luz", competencia="2026-06", **more)  # noqa: E731
        other = [l("o1", 90, recorrencia="outro", competencia="2026-06"), l("o2", 90, recorrencia="luz", competencia="2026-05")]
        for ls, dup in ((other, False), ([month()], True), ([month(pago=False)], False), ([dict(month(), pulado=True)], False)):
            self.assertEqual(rows(home(ls, [rec]), line("Conta", 90), recurring="luz")[0]["dup"], dup)
        self.assertEqual([rows(home([], [rec]), line("Conta", 90), recurring=r)[0]["fixo"] for r in ("luz", "", "outro")], ["luz", "", ""])

    def test_what_looks_entered_already(self):
        ls = [l("Loja Sol", 50, parcela="2/3"), l("Mercado", 20, "2026-06-08")]
        it = lambda **more: rows(home(ls), line("Loja Sol", 50, "2026-06-25", **more))[0]["dup"]  # noqa: E731
        self.assertEqual([it(parcela_atual=2, parcelas_total=3), it(parcela_atual=1, parcelas_total=3), it()], [True, False, False])


class Text(unittest.TestCase):
    def say(self, *items, d=None, rule=None, today=TODAY, unread=0):
        return E.email_statements_text(d or home(), list(items), rule or {}, today, unread)

    def test_the_list_of_what_waits(self):
        text = self.say(bill(line("Pão", 5), assunto="Sua fatura"))
        self.assertTrue(text.startswith("1 fatura esperando a conferência:"), text)
        self.assertIn("chegou em 18/06", text)
        self.assertIn("  1. − Pão · R$ 5,00 · 10/06", text)
        self.assertTrue(self.say(bill(), bill()).startswith("2 faturas "))
        self.assertIn("chegou em 01/06", self.say(bill(recebido_em="")))
        self.assertNotIn("chegou", self.say(bill(recebido_em="", data="")))
        self.assertIn("- id e1: WhatsApp", self.say(bill(de="", origem="whatsapp")))
        self.assertIn("- id e1: e-mail", self.say(bill(de="")))
        self.assertEqual(("aviso" in self.say(), "1 aviso" in self.say(unread=1), "2 avisos" in self.say(unread=2)), (False, True, True))

    def test_only_an_error_shows_the_error(self):
        said = [self.say(bill(estado=state, erro=error)) for state, error in (("erro", "sem chave"), ("erro", ""), ("lendo", "sem chave"))]
        self.assertEqual([("(sem chave)" in t, "()" in t) for t in said], [(True, False), (False, False), (False, False)])

    def test_the_payment_line_is_explained(self):
        pay = line("PAGTO", 80, pagamento_fatura=True)
        self.assertIn("as compras já contam", self.say(bill(pay, origem="banco")))
        for other in (bill(pay), bill(dict(pay, tipo="receita"), origem="banco")):
            self.assertIn("da própria fatura", self.say(other))

    def test_today_when_nobody_says(self):
        self.assertIn(date.today().strftime("%d/%m"), self.say(bill({"valor": 4}), today=None))

    def test_the_rules_of_the_senders(self):
        d = home(ajustes={"email_remetentes": [{"de": "sol@exemplo.com", "acao": "nunca"}, {"acao": "nunca"}, "torta"]})
        said = E._sender_rule(d, {}, TODAY)
        self.assertEqual(said, "As regras: sol@exemplo.com: nunca entra.")
        with self.assertRaises(ToolError):
            E._sender_rule(d, {"acao": "fixo"}, TODAY)


class Post(unittest.TestCase):
    def post(self, d, it, recurring="", **a):
        with mock.patch.object(E.shared_data, "uid", side_effect=(f"u{k}" for k in range(99))):
            return E.post_email(d, it, a, recurring, TODAY)

    def test_which_lines(self):
        for bad in ("1", 1, ["1"], [True], [3]):
            with self.assertRaises(ToolError, msg=bad):
                self.post(home(), bill(line("Pão", 5), line("Ovo", 6)), linhas=bad)
        d = home()
        self.assertEqual(self.post(d, bill(line("Pão", 5), line("Ovo", 6)), linhas=[2])[1]["lancamentos"], [0])
        self.assertEqual([x["descricao"] for x in d["lancamentos"]], ["Ovo"])

    def test_paid_or_not(self):
        """O que é de hoje já saiu; o de amanhã, não; no cartão, quando a fatura vence; e o que o banco disse vale fora do cartão."""
        d = home()
        self.post(d, bill(line("hoje", 1, "2026-06-20"), line("amanhã", 1, "2026-06-21"), line("pendente", 1, situacao="pendente"), line("feito", 1, "2026-06-25", situacao="feito"),
                          line("cartão", 1, "2026-06-10", banco="Banco Sol", cartao=True, situacao="feito"), line("cartão velho", 1, "2026-05-10", banco="Banco Sol", cartao=True, situacao="pendente")))
        self.assertEqual([x["pago"] for x in d["lancamentos"]], [True, False, False, True, False, True])

    def test_the_fixed_bill_takes_the_value(self):
        """Um fixo sem valor e sem conta fica com os da fatura; o que já tem, guarda os dele."""
        rec = lambda **more: {"id": "luz", "tipo": "despesa", "descricao": "Luz", "valor": 0, "dia": 10, "inicio": "2026-01", "categoria": "", "conta": "", **more}  # noqa: E731
        for before, value, account in ((rec(), 90, "k-beto"), (rec(valor=0.5, conta="k-ana"), 0.5, "k-ana")):
            d = home([], [before])
            self.post(d, bill(line("Conta", 90)), "luz", conta="k-beto")
            self.assertEqual((before["valor"], before["conta"]), (value, account))
            x = d["lancamentos"][0]
            self.assertEqual((x["recorrencia"], x["competencia"], x["valor"], x["categoria"], x["descricao"], x["pago"]), ("luz", "2026-06", 90, "c-mercado", "Luz", True))

    def test_the_month_that_already_had_it(self):
        other = [l("outro", 1, recorrencia="outro", competencia="2026-06"), l("maio", 1, recorrencia="luz", competencia="2026-05")]
        d = home([*other, l("junho", 80, recorrencia="luz", competencia="2026-06", pago=False, pulado=True)], [{"id": "luz", "tipo": "despesa", "descricao": "Luz", "valor": 80, "dia": 10, "inicio": "2026-01"}])
        self.post(d, bill(line("Conta", 90, "2026-06-12")), "luz")
        self.assertEqual([(x["id"], x["valor"]) for x in d["lancamentos"]], [("outro", 1), ("maio", 1), ("junho", 90)])
        self.assertEqual((d["lancamentos"][2]["data"], d["lancamentos"][2]["pago"], "pulado" in d["lancamentos"][2]), ("2026-06-12", True, False))

    def test_the_installments_that_follow(self):
        """A 2 de 4 de R$ 33,33, com a compra de R$ 133,33: entram a 2, a 3 e a 4, que fecha em R$ 33,34. Só a da vez conta no que foi lançado."""
        d = home()
        text = self.post(d, bill(line("Loja Sol", 33.33, parcela_atual=2, parcelas_total=4, valor_total=133.33, id_banco="n1")))[0]
        self.assertEqual([(x["parcela"], x["data"], x["valor"], x["pago"], "id_banco" in x) for x in d["lancamentos"]],
                         [("2/4", "2026-06-10", 33.33, True, True), ("3/4", "2026-07-10", 33.33, False, False), ("4/4", "2026-08-10", 33.34, False, False)])
        self.assertEqual((text.count("Loja Sol"), "10/06/2026" in text), (1, True), text)
        for more in ({"parcela_atual": 2}, {"parcelas_total": 4}):
            d = home()
            self.post(d, bill(line("Loja Sol", 33.33, **more)))
            self.assertEqual(["parcela" in x for x in d["lancamentos"]], [False], "sem os dois números não é parcela")


class Month(unittest.TestCase):
    def test_two_months_side_by_side(self):
        d = home([l("a", 100, "2026-04-10", categoria="c-1"), l("b", 50, "2026-04-10", categoria="c-2"), l("c", 100, "2026-05-10", categoria="c-1"), l("d", 50.5, "2026-05-10", categoria="c-2")])
        d["categorias"] = [{"id": "c-1", "nome": "Casa", "tipo": "despesa"}, {"id": "c-2", "nome": "Lazer", "tipo": "despesa"}]
        text = analysis._compare_months(d, {"mes": "2026-05", "com": "2026-04"}, TODAY)
        self.assertIn("Subiram (1):", text)
        self.assertNotIn("Casa", text, "o que ficou igual não aparece")
        self.assertIn("+R$ 0,50", text.replace("+ R$", "+R$"))
        d["lancamentos"] = d["lancamentos"][::2][:1] + [l("c", 100, "2026-05-10", categoria="c-1")]
        self.assertIn(", +0%.", analysis._compare_months(d, {"mes": "2026-05", "com": "2026-04"}, TODAY), "igual não é menos")
        for only in ("2026-04-10", "2026-05-10"):
            self.assertNotIn("Nenhum gasto nos dois", analysis._compare_months(home([l("a", 10, only)]), {"mes": "2026-05", "com": "2026-04"}, TODAY))

    def pattern(self, *ls):
        return analysis._off_pattern(home(ls), TODAY)

    def months(self, name, *values):
        return [l(name, v, f"2026-0{5 - k}-10") for k, v in enumerate(values)]

    def test_dearer_than_usual(self):
        """Luz de R$ 100 e R$ 100 nos meses de antes: R$ 130 já foge (30% e R$ 30); R$ 129,99, não. Um mês só não é costume."""
        text = self.pattern(l("Luz", 130), *self.months("Luz", 100, 100))
        self.assertIn("Luz: R$ 130,00 (a média de 2 meses é R$ 100,00; +R$ 30,00, +30%)", text)
        for now, before in ((129.99, (100, 100)), (130, (100,)), (65, (50, 50)), (119, (100, 100))):
            self.assertIn("Nada fora do padrão", self.pattern(l("Luz", now), *self.months("Luz", *before)), (now, before))
        self.assertIn("+R$ 20,00", self.pattern(l("Luz", 60), *self.months("Luz", 40, 40)), "R$ 20 a mais já conta")

    def test_the_dearest_first(self):
        text = self.pattern(l("Luz", 1000), *self.months("Luz", 700, 700), l("Gás", 800), *self.months("Gás", 400, 400))
        self.assertLess(text.index("- Gás"), text.index("- Luz"), "o que mais passou da média, e não o mais caro")
        self.assertIn("+100%)", text)

    def test_twice_the_same(self):
        self.assertIn("2 vezes de R$ 5,00", self.pattern(l("Pão", 5), l("Pão", 5)))
        self.assertIn("Nada fora do padrão", self.pattern(l("Pão", 4.99), l("Pão", 4.99)))

    def test_a_big_purchase(self):
        """Com cinco compras de antes, de R$ 10, 20, 70, 80 e 90 (a do meio é R$ 70): R$ 210 é três vezes ela. Com seis, o meio é a média das duas."""
        names = lambda *vs: [l(f"Coisa {'abcdef'[k]}", v, "2026-05-10") for k, v in enumerate(vs)]  # noqa: E731
        text = self.pattern(l("Sofá", 210), *names(10, 20, 70, 80, 90))
        self.assertIn("Sofá: R$ 210,00 em 10/06 (uma compra de costume fica perto de R$ 70,00)", text)
        self.assertIn("perto de R$ 66,00", self.pattern(l("Sofá", 200), *names(10, 20, 62, 70, 80, 90)))
        self.assertIn("perto de R$ 50,00", self.pattern(l("Sofá", 200), *names(50, 50, 50, 50, 50)))
        nine = [*names(10, 10, 10, 10), *(l(f"Outra {c}", v, "2026-04-10") for c, v in zip("vwxyz", (68, 90, 90, 90, 90)))]
        self.assertIn("perto de R$ 68,00", self.pattern(l("Sofá", 300), *nine), "a do meio de nove")
        for value, before in ((209.99, (10, 20, 70, 80, 90)), (199.99, (50,) * 5), (210, (10, 70, 80, 90))):
            self.assertIn("Nada fora do padrão", self.pattern(l("Sofá", value), *names(*before)), value)

    def test_what_has_no_name_or_no_value(self):
        self.assertIn("Nada fora do padrão", self.pattern(l("", 5), l("", 5), l("Zero", 0), l("Zero", 0)))
        self.assertEqual([x[2] for x in analysis._month_expenses(home([l("a", 0), l("b", 0.5), l("", 7)]), "2026-06", 20)], [0.5])

    def forecast(self, d=None, f=None, **more):
        p = {"mes": "2026-06", "inicio": "2026-06-01", "fim": "2026-06-30", "dias_mes": 30, "dia": 29, "previsto": 100, "ate_hoje": 90, "marcado": 5, "meses_base": 2, "por_dia": 5, "dia_a_dia": 5, "media": 100, **more}
        with mock.patch.object(analysis.calc, "month_forecast", lambda d, today: p), mock.patch.object(analysis.calc, "month_end", lambda d, today: {"resultado": 0, "sai": 1, "entra": 1, "dia_a_dia": 0, **(f or {})}):
            return analysis._forecast_month(d or home(), TODAY)

    def test_how_the_month_ends(self):
        self.assertEqual([self.forecast(f={"resultado": r}).split(": ")[1].split(" (")[0] for r in (0.4, 1, -1)], ["fecha no zero", "vai sobrar R$ 1,00", "vai faltar R$ 1,00"])
        text = self.forecast()
        self.assertIn("em 1 dia)", text)
        self.assertIn("0% acima", text, "na média não está abaixo")
        self.assertIn("A média dos últimos 2 meses", text)
        self.assertIn("50% abaixo", self.forecast(previsto=50))
        self.assertIn("em 2 dias)", self.forecast(dia=28))
        one = self.forecast(meses_base=1)
        self.assertIn("a média de 1 mês", one)
        self.assertIn("O mês anterior com gastos somou", one)
        self.assertNotIn("Dia a dia", self.forecast(dia=30), "no último dia não falta nenhum")
        self.assertNotIn("Dia a dia", self.forecast(meses_base=0))

    def test_the_overdue_apart(self):
        d = home([l("velha", 30, "2026-06-18", pago=False), l("nova", 50, "2026-06-25", pago=False)])
        r = json.loads(analysis._bills_to_pay(d, {}, TODAY))
        self.assertEqual((r["a_pagar"], r["atrasadas"]), (80, 30))

    def test_the_limits_of_what_is_asked(self):
        for bad in ({}, {"parcelas": True}, {"parcelas": 1}, {"parcelas": 3}, {"parcelas": 3, "preco_a_vista": 10}):
            with self.assertRaises(ToolError, msg=bad):
                analysis._cash_price(home(), bad, TODAY)
        self.assertTrue(analysis._cash_price(home(), {"parcelas": 2, "preco_a_vista": 1, "valor_da_parcela": 0.6}, TODAY))
        with self.assertRaises(ToolError):
            analysis._projection(home(), {"meses": 481}, TODAY)


if __name__ == "__main__":
    unittest.main()
