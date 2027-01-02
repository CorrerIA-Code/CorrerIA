"""O que a IA lança, muda e lê no GerencIA, no limite: o centavo da última parcela, o que entra ou não no investimento, o recebimento que leva a despesa junto e a
frase que volta. Casa inventada (Ana, Beto, Banco Sol), hoje 20/06/2026."""
import json
import unittest
from datetime import date
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import tools_gerencia as F  # noqa: E402
from assistant import benefits, definitions_gerencia as definitions, email_bills, entries, fixed, investments, registers, statement_rows as R  # noqa: E402
from services import accounts  # noqa: E402

TODAY = date(2026, 6, 20)
ToolError = definitions.ToolError


def l(id, value, day="2026-06-10", /, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "data": day, "pago": True, "conta": "", "categoria": "", "cartao": False, **more}


def fixed_bill(id, value, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "dia": 10, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "", "cartao": False, **more}


def home(ls=(), recs=(), **more):
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Sol", "cor": "#4ED3A6", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10}, {"id": "k-beto", "pessoa": "Beto"}]},
                   {"id": "b2", "nome": "Banco Lua", "contas": [{"id": "k-lua", "pessoa": "Ana"}]}]
    d["ajustes"] |= more.pop("ajustes", {})
    return {**d, "lancamentos": list(ls), "recorrencias": list(recs), **more}


def invested(id, value, **more):
    return {"id": id, "nome": id, "tipo": "cdb", "indexador": "nenhum", "valor": value, "data_valor": "2026-06-20", **more}


def call(name, d, **args):
    return F.call_fn(name, args, d, TODAY)[0]


def read(name, d, **args):
    return json.loads(call(name, d, **args))


class Posting(unittest.TestCase):
    def post(self, d, total, times, **more):
        call("lancar", d, tipo="despesa", descricao="Loja Sol", valor=round(total / times, 2) or 0.01, valor_total=total, parcelas=times, data="2026-06-20", conta="k-ana", cartao=True, **more)
        return d["lancamentos"]

    def test_the_installments_close_the_price(self):
        """R$ 100 em 3 vezes: 33,33, 33,33 e 33,34. Dois centavos em 2, um em cada; um centavo em 2 não dá."""
        self.assertEqual([x["valor"] for x in self.post(home(), 100, 3)], [33.33, 33.33, 33.34])
        self.assertEqual([x["valor"] for x in self.post(home(), 0.02, 2)], [0.01, 0.01])
        with self.assertRaises(ToolError):
            self.post(home(), 0.01, 2)

    def test_the_part_of_who_divides_in_the_installments(self):
        """R$ 50 dos R$ 100 são do Beto: um pedaço em cada parcela. A compra toda também pode ser dele; mais que ela, não."""
        for part, total in ((50, 50), (100, 100)):
            d = home(ajustes={"dividir": True})
            self.assertEqual(round(sum(x["racha"]["valor"] for x in self.post(d, 100, 3, dividir_com="Beto", parte_de_quem_divide=str(part))), 2), total)
        self.assertEqual([x["racha"]["quanto"] for x in self.post(home(ajustes={"dividir": True}), 100, 3, dividir_com="Beto", parte_de_quem_divide="metade")], ["metade"] * 3)
        with self.assertRaises(ToolError):
            self.post(home(ajustes={"dividir": True}), 100, 3, dividir_com="Beto", parte_de_quem_divide="100.01")
        d = home(ajustes={"dividir": True})
        call("lancar", d, tipo="despesa", descricao="Pão", valor=10, data="2026-06-20", conta="k-ana", dividir_com="Beto", parte_de_quem_divide="4")
        self.assertEqual(d["lancamentos"][0]["racha"]["valor"], 4, "sem parcelas, a parte é inteira")

    def test_today_is_paid_and_tomorrow_is_not(self):
        d = home()
        for day in ("2026-06-20", "2026-06-21"):
            call("lancar", d, tipo="despesa", descricao="Pão", valor=5, data=day, conta="k-beto")
        self.assertEqual([x["pago"] for x in d["lancamentos"]], [True, False])

    def test_the_same_entry_twice(self):
        """Avisa quando já há um igual no dia: o mesmo valor ao centavo, e não um pulado."""
        for before, warns in ((l("Pão", 5, "2026-06-20"), True), (l("Pão", 5.5, "2026-06-20"), False), (l("Pão", 5, "2026-06-20", pulado=True), False), (l("Pão", 5, "2026-06-19"), False)):
            text = call("lancar", home([before]), tipo="despesa", descricao="Pão", valor=5, data="2026-06-20")
            self.assertEqual("gual" in text, warns, text)

    def test_only_a_contribution_goes_to_the_investment(self):
        d = home(investimentos=[invested("CDB", 1000)])
        call("lancar", d, tipo="despesa", descricao="Pão", valor=5, data="2026-06-20")
        self.assertEqual(d["investimentos"][0]["valor"], 1000)
        text = call("lancar", d, tipo="despesa", descricao="Guardar", valor=200, data="2026-06-20", categoria="c-investimentos", investimento="CDB")
        self.assertEqual((d["investimentos"][0]["valor"], "1.200,00" in text), (1200, True))


class Reading(unittest.TestCase):
    def test_each_line_says_where_it_went(self):
        d = home([l("Mercado", 50, "2026-06-10", conta="k-ana", cartao=True, pago=False, obs="com a lista"), l("Pão", 5, "2026-06-11", conta="k-ana"), l("Troco", 3, "2026-06-12", conta="k-beto", cartao=True), {**l("Torto", 1, ""), "data": "2026-06-13", "conta": "k-que-saiu"}])
        rows = {x["descricao"]: x for x in read("lancamentos", d)["lancamentos"]}
        self.assertEqual({k: (v.get("conta"), v.get("data_caixa")) for k, v in rows.items()},
                         {"Mercado": ("Banco Sol · Ana · cartão de crédito", "2026-07-10"), "Pão": ("Banco Sol · Ana", None), "Troco": ("Banco Sol · Beto", None), "Torto": (None, None)})
        self.assertEqual(list(rows), ["Torto", "Troco", "Pão", "Mercado"], "do mais novo ao mais antigo")
        self.assertIn("(cartão de crédito, fatura de 10/07/2026)", entries._describe(d, d["lancamentos"][0]))
        self.assertNotIn("cartão", entries._describe(d, d["lancamentos"][1]) + entries._describe(d, d["lancamentos"][2]))

    def test_the_filters(self):
        d = home([l("B", 1, "2026-06-10", categoria="c-mercado"), l("A", 2, "2026-06-10", categoria="c-saude"), l("C", 3, "2026-06-10", tipo="receita")])
        d["categorias"] = [{"id": "c-mercado", "nome": "Mercado", "tipo": "despesa"}, {"id": "c-saude", "nome": "Saúde", "tipo": "despesa"}]
        names = lambda **a: [x["descricao"] for x in read("lancamentos", d, **a)["lancamentos"]]  # noqa: E731
        self.assertEqual([names(), names(categoria="c-saude"), names(categoria="Saúde"), names(categoria="Mercado", tipo="despesa"), names(de="2026-06-10", ate="2026-06-10")], [["C", "B", "A"], ["A"], ["A"], ["B"], ["C", "B", "A"]], "um dia só também é um período")

    def test_the_registers(self):
        d = home(recs=[fixed_bill("Filmes", 30, categoria="c-assinaturas"), fixed_bill("Teste", 20, gratis={"dias": 30}), fixed_bill("Luz", 90, dia=31)], investimentos=[invested("CDB", 1, titular="terceiros", terceiro="Davi"), invested("LCI", 1, terceiro="Beto")])
        d["bancos"] += [{"id": "b3", "nome": "Banco Mar", "cor": "#123456", "contas": [{"id": "k-mar", "pessoa": "Ana", "cartao": True, "limite": 500, "fechamento": 3, "vencimento": 10, "debito_global": "USD", "debito_global_para": "Beto",
                                                                                                 "adicionais": [{"pessoa": "Davi", "limite": 100}, {"pessoa": "Aurora", "limite": 0}]}]}]
        r = read("cadastros", d)
        account = next(x for x in r["contas"] if x["id"] == "k-mar")
        self.assertEqual(account["cartao_de_credito"]["adicionais"], [{"pessoa": "Davi", "limite": 100}, {"pessoa": "Aurora"}])
        self.assertEqual(r["de_terceiros"] if "de_terceiros" in r else next(v for k, v in r.items() if v == ["Davi"]), ["Davi"], "só quem tem dinheiro guardado aqui")
        trial = {x["descricao"]: x.get("teste_gratis_ate") for x in r["fixos"]}
        self.assertEqual({k: bool(v) for k, v in trial.items()}, {"Filmes": False, "Teste": True, "Luz": False})
        self.assertNotIn("adicional_para", account["cartao_de_debito_global"], "sem o cartão adicional, não há para quem")
        self.assertEqual(json.dumps(r, ensure_ascii=False).count("Davi"), 2, "o dono do adicional e o de quem é o CDB")
        subs = json.loads(registers.subscriptions_text(d, TODAY))
        self.assertEqual([x["nome"] for x in subs["assinaturas"]], ["Filmes"])
        d["recorrencias"][0]["dia"] = 1
        self.assertEqual(json.loads(registers.subscriptions_text(d, TODAY))["assinaturas"][0]["dia"], 1)

    def test_the_subscription_by_its_category(self):
        d = {"categorias": [{"id": "c-1", "nome": "Lazer"}, {"id": "c-2", "nome": "Assinaturas"}]}
        self.assertEqual([registers._is_subscription(d, fixed_bill("Clube", 9, categoria=c)) for c in ("c-assinaturas", "c-2", "c-1", "")], [True, True, False, False])

    def test_the_expenses_of_a_month_by_category(self):
        d = home([l("a", 10, categoria="c-1"), l("b", 5, categoria="c-saiu")])
        d["categorias"] = [{"id": "c-1", "nome": "Mercado", "tipo": "despesa"}]
        r = read("gastos_mes", d)
        self.assertIn("Mercado", json.dumps(r, ensure_ascii=False))


class Changing(unittest.TestCase):
    def test_what_changes_the_bill(self):
        """A compra que muda de dia, de conta ou de cartão vai para a fatura de agora; a que muda de nome, fica."""
        for change, stays in (({"descricao": "Outro nome"}, True), ({"data": "2026-06-11"}, False), ({"data": "2026-06-10"}, True)):
            d = home([l("Mercado", 50, conta="k-ana", cartao=True, fatura="2026-07-10")])
            call("editar_lancamento", d, id="Mercado", **change)
            self.assertEqual("fatura" in d["lancamentos"][0], stays, change)

    def test_the_contribution_that_was_undone(self):
        """Desfazer o aporte tira do investimento e diz; mudar o valor de um pago não muda o investimento, e diz o que ficou nele."""
        d = home([l("Guardar", 200, aporte=True, pago=False)], investimentos=[invested("CDB", 1000)])
        text = call("marcar_pago", d, id="Guardar", investimento="CDB")
        self.assertEqual((d["investimentos"][0]["valor"], "R$ 1.200,00" in text), (1200, True), text)
        text = call("editar_lancamento", d, id="Guardar", valor=150)
        self.assertEqual(d["investimentos"][0]["valor"], 1200)
        self.assertIn("200,00", text.split("Antes:")[1], "o que ficou no investimento")
        text = call("editar_lancamento", d, id="Guardar", obs="com a Ana")
        self.assertNotIn("200,00", text, "o valor não mudou agora: nada a dizer do investimento")
        text = call("editar_lancamento", d, id="Guardar", descricao="Reserva")
        d2 = home([l("Guardar", 200, aporte=True, pago=False)], investimentos=[invested("CDB", 1000)])
        call("marcar_pago", d2, id="Guardar", investimento="CDB")
        text = call("marcar_pago", d2, id="Guardar", pago=False)
        self.assertEqual(d2["investimentos"][0]["valor"], 1000)
        self.assertTrue("Tirou R$ 200,00 de CDB" in text, text)
        text = call("marcar_pago", d2, id="Guardar", investimento="CDB")
        self.assertTrue("Somou R$ 200,00 em CDB" in text, text)
        for more, applied in (({}, 0), ({"investimento": "CDB"}, 200)):
            self.assertEqual(entries._contribution_text(d2, l("x", 200, aporte=True, aplicado=applied, **more), True, applied, TODAY), "", "nada andou, nada a dizer")

    def test_a_contribution_without_an_investment_asks_which(self):
        d = home([l("Guardar", 200, aporte=True, pago=False), l("Pão", 2, pago=False)], investimentos=[invested("CDB", 1000), invested("LCI", 1000)])
        self.assertIn("Não somou em nenhum investimento", call("editar_lancamento", d, id="Guardar", pago=True))
        self.assertNotIn("Não somou", call("editar_lancamento", d, id="Guardar", descricao="Reserva"), "já estava pago antes")

    def test_the_contribution_to_a_share_says_how_many(self):
        """R$ 200 numa ação de R$ 2 são mais 100 ações."""
        d = home([l("Guardar", 200, aporte=True, pago=False)], investimentos=[invested("SOL", 20, tipo="acoes", ticker="SOLA3", qtd=10, cotacao={"preco": 2, "em": "x"})])
        text = call("editar_lancamento", d, id="Guardar", pago=True)
        self.assertEqual(d["investimentos"][0]["qtd"], 110)
        self.assertIn("foi de 10 para 110 de SOLA3", text)

    def test_what_is_left_in_the_investment(self):
        d = home(investimentos=[{"nome": "sem id"}, invested("CDB", 1000)])
        say = lambda *a: entries._left_in_investment(d, *a)  # noqa: E731
        self.assertEqual([say(0, "CDB", 50), say(200, "outro", 0), say(200, "CDB", 200), say(200, None, 0)], [""] * 4)
        self.assertIn("200,00", say(200, "CDB", 199.5))
        self.assertIn("200,00", say(200, "CDB", 0))

    def test_the_salary_takes_the_linked_bills_with_it(self):
        """O salário que entra na conta da Ana paga o plano de saúde (fixo) e a mensalidade (avulsa) ligados a ele, no mesmo dia."""
        for account, want in (("k-ana", "k-ana"), ("", "k-beto")):
            d = home([l("Salário de junho", 5000, "2026-06-05", tipo="receita", recorrencia="salario", competencia="2026-06", conta=account), l("Mensalidade", 80, "2026-06-20", vinculo="salario", pago=False, conta="k-beto"),
                      l("De maio", 70, "2026-05-20", vinculo="salario", pago=False)], [fixed_bill("salario", 5000, tipo="receita"), fixed_bill("plano", 300, vinculo="salario", conta="k-beto")])
            entries._write_off_linked(d, d["lancamentos"][0])
            got = {x["descricao"]: (x["pago"], x["data"], x["conta"]) for x in d["lancamentos"][1:]}
            self.assertEqual(got, {"Mensalidade": (True, "2026-06-05", want), "De maio": (False, "2026-05-20", ""), "plano": (True, "2026-06-05", want)})
            d["lancamentos"][0]["pago"] = False
            entries._write_off_linked(d, d["lancamentos"][0])
            self.assertEqual([(x["pago"], x["conta"]) for x in d["lancamentos"][1:]], [(False, want), (False, ""), (False, want)])
        no_month = l("Salário", 5000, "2026-06-05", tipo="receita", recorrencia="salario")
        d = home([no_month], [fixed_bill("salario", 5000, tipo="receita"), fixed_bill("plano", 300, vinculo="salario")])
        entries._write_off_linked(d, no_month)
        self.assertEqual(d["lancamentos"][1]["competencia"], "2026-06", "sem a competência, o mês da data")

    def test_many_at_once(self):
        d = home([l(f"c{k}", 10, categoria="" if k else "c-1", pago=False) for k in range(3)] + [l("Ajuste", 1, desconto=True)])
        d["categorias"] = [{"id": "c-1", "nome": "Mercado", "tipo": "despesa"}]
        text = call("alterar_lancamentos", d, ids=["c0", "c1", "c2"], categoria="Mercado")
        self.assertEqual(([x["categoria"] for x in d["lancamentos"][:3]], "2 lançamentos alterados" in text, "1 já estavam assim" in text), (["c-1"] * 3, True, True))
        with self.assertRaises(ToolError):
            call("alterar_lancamentos", d, ids=["c0", "Ajuste"], pago=True)

    def test_the_part_of_a_purchase(self):
        d = home([l("arroz", 10, compra="nota-1234"), l("sabão", 5, compra="nota-1234"), l("Pão", 2)])
        self.assertIn("compra", call("apagar_lancamento", d, id="arroz"), "diz que há outra parte")
        self.assertEqual([x["id"] for x in d["lancamentos"]], ["sabão", "Pão"])
        self.assertNotIn("compra_inteira", call("apagar_lancamento", d, id="sabão"), "era a última parte")

    def test_settling_one_or_two(self):
        for n, word in ((1, "1 gasto."), (2, "2 gastos.")):
            d = home([l(f"Pão {k}", 10, conta="k-ana", racha={"com": "Beto", "quanto": "metade"}) for k in range(n)], ajustes={"dividir": True})
            self.assertTrue(call("acertar", d, quem_deve="Beto", quem_recebe="Ana").endswith(word))

    def test_the_refund_goes_back_to_the_rule_of_the_plan(self):
        """Ao passar para o plano, o prazo de quem devolvia antes sai; com outro, o prazo que já tinha fica."""
        refund = {"a": "pessoa", "nome": "Davi", "prazo": 7}
        for args, term in (({"a_quem": "plano"}, None), ({"a_quem": "pessoa", "nome": "Aurora"}, 7), ({"a_quem": "plano", "prazo_dias": 20}, 20)):
            x = l("Consulta", 100, reembolso=dict(refund))
            self.assertEqual(entries._mark_refund(home([x], ajustes={"reembolsos": True}), args, x).get("prazo"), term, args)

    def test_who_cannot_be_divided(self):
        for more in ({"tipo": "receita"}, {"aporte": True}, {"vinculo": "salario"}):
            with self.assertRaisesRegex(ToolError, "só numa despesa", msg=more):
                entries._divide(home(ajustes={"dividir": True}), {"dividir_com": "Beto", "quem_pagou": "Ana"}, l("x", 10, **more), {})
        for ym, mark in (("", None), ("2026-06", "nada")):
            x = l("x", 10, racha={"com": "Beto", "quanto": "metade"})
            entries._divide(home(ajustes={"dividir": True}), {"dividir_com": ""}, x, {"racha": {"com": "Beto"}}, ym)
            self.assertEqual(x.get("racha", "nada"), mark, "parar num mês só guarda o não; no fixo, ele sai")
        x = l("x", 10)
        entries._divide(home(ajustes={"dividir": True}), {"dividir_com": ""}, x, {})
        self.assertNotIn("racha", x)

    def test_the_tax_mark_taken_off_and_put_by_who(self):
        x = l("Consulta", 100, categoria="c-saude")
        entries._write_off(home(), {"gasto_de": "Ana"}, x, {})
        self.assertEqual(x["ir"]["quem"], "Ana", "dizer de quem é já marca")
        entries._write_off(home(), {"abate_no_imposto": False}, x, {})
        self.assertFalse(x.get("ir"))


class Fixed(unittest.TestCase):
    def test_when_it_ends(self):
        """Parar a partir de janeiro é acabar em dezembro do ano de antes."""
        for month, end in (("2027-01", "2026-12"), ("2026-12", "2026-11"), ("2027-02", "2027-01")):
            d = home(recs=[fixed_bill("Luz", 90)])
            call("encerrar_fixo", d, id="Luz", a_partir=month)
            self.assertEqual(d["recorrencias"][0]["fim"], end)
        with self.assertRaises(ToolError):
            call("encerrar_fixo", d, id="Luz", a_partir="2027-03")

    def test_the_days_of_the_month(self):
        for day in (1, 31):
            d = home(recs=[fixed_bill("Luz", 90)])
            self.assertIn(f"todo dia {day}", call("editar_fixo", d, id="Luz", dia=day))
            self.assertEqual(d["recorrencias"][0]["dia"], day)
        for day in (0, 32):
            with self.assertRaises(ToolError):
                call("editar_fixo", d, id="Luz", dia=day)

    def test_the_value_that_comes_from_the_hours(self):
        recs = [fixed_bill("salario", 5000, tipo="receita"), fixed_bill("Luz", 90)]
        with self.assertRaises(ToolError):
            call("editar_fixo", home(recs=recs, ajustes={"hora_on": True, "hora_fixo": "salario"}), id="salario", valor=6000)
        for id, on in (("Luz", True), ("salario", False)):
            d = home(recs=[dict(r) for r in recs], ajustes={"hora_on": on, "hora_fixo": "salario"})
            call("editar_fixo", d, id=id, valor=70)
            self.assertIn(70, [r["valor"] for r in d["recorrencias"]])

    def test_the_card_only_where_there_is_one(self):
        d = home(recs=[fixed_bill("Luz", 90, conta="k-beto", cartao=True)])
        call("editar_fixo", d, id="Luz", cartao=False)
        self.assertFalse(d["recorrencias"][0]["cartao"], "tirar do cartão vale em qualquer conta")
        with self.assertRaises(ToolError):
            call("editar_fixo", d, id="Luz", cartao=True)

    def test_how_it_is_said_and_found(self):
        self.assertEqual([fixed._when_recurring(fixed_bill("x", 1, inicio="2026-03", **more)) for more in ({"freq": "anual"}, {}, {"freq": "meses", "cada": 3})], ["todo ano em 10/03", "todo dia 10", "a cada 3 meses, dia 10"])
        d = home(recs=[fixed_bill("v:1", 1), fixed_bill("Luz", 1)])
        self.assertEqual([fixed._recurring(d, v)["id"] for v in ("v:Luz:2026-06", "v:1", "luz")], ["Luz", "v:1", "Luz"])
        d = home(recs=[fixed_bill("IPVA", 900, freq="anual", inicio="2026-03")])
        self.assertNotIn("dia 10", call("editar_fixo", d, id="IPVA", valor=950).replace("10/", ""))
        with self.assertRaisesRegex(ToolError, r"Os fixos: IPVA \(IPVA\)\."):
            fixed._recurring(d, "gás")


class Registers(unittest.TestCase):
    def test_a_new_bank_and_its_card(self):
        d = home()
        for missing in ({"fecha_dia": 3}, {"vence_dia": 10}, {}):
            with self.assertRaises(ToolError):
                call("novo_banco", d, banco="Banco Mar", cartao_de_credito=True, **missing)
        call("novo_banco", d, banco="Banco Mar", pessoa="Ana", limite=500)
        bank = d["bancos"][-1]
        self.assertEqual(("limite" in bank["contas"][0], bank["cor"] != "#4ED3A6"), (False, True), "sem cartão não há limite, e a cor é a menos usada")
        with self.assertRaises(ToolError):
            call("editar_banco", d, banco="b1", nome="Banco Lua")
        call("editar_banco", d, banco="b1", nome="Banco sol")
        self.assertEqual(d["bancos"][0]["nome"], "Banco sol", "o nome dele mesmo, escrito de outro jeito")
        with self.assertRaisesRegex(ToolError, r"Ana \(k-ana\); Beto \(k-beto\)"):
            call("editar_banco", d, banco="b1", limite=100)

    def test_the_next_color_and_the_code(self):
        d = home()
        d["bancos"][0]["cor"] = definitions.BANK_COLORS[0].lower()
        call("novo_banco", d, banco="Banco Mar", pessoa="Ana")
        self.assertEqual(d["bancos"][-1]["cor"], definitions.BANK_COLORS[1])
        with mock.patch.object(registers, "_bank_code", lambda code: {"codigo": "998", "ispb": "12345678", "nome": "Banco Sol"}):
            call("editar_banco", d, banco="b1", codigo="998")
        self.assertEqual((d["bancos"][0]["codigo"], d["bancos"][0]["ispb"]), ("998", "12345678"))

    def test_the_error_says_what_was_asked(self):
        d = home(ajustes={"mesadas": True})
        for name, args in (("editar_banco", {"banco": "Banco Que Não Há", "nome": "x"}), ("editar_categoria", {"categoria": "Banco Que Não Há", "nome": "x"}), ("depreciacao", {"categoria": "Banco Que Não Há", "taxa": 1})):
            with self.assertRaisesRegex(ToolError, "Banco Que Não Há", msg=name):
                call(name, d, **args)
        with self.assertRaisesRegex(ToolError, "^Davi não tem cofrinho"):
            investments._change_piggy_bank(d, {"acao": "gastar", "pessoa": "Davi", "valor": 5, "nome": "Sorvete"}, TODAY)

    def test_the_extra_card_keeps_its_number(self):
        d = home()
        call("editar_banco", d, banco="b1", conta="k-ana", adicionais=[{"pessoa": "Beto", "limite": 100}])
        first = d["bancos"][0]["contas"][0]["adicionais"][0]["id"]
        call("editar_banco", d, banco="b1", conta="k-ana", adicionais=[{"pessoa": "beto", "limite": 200}, {"pessoa": "Davi", "limite": 50}])
        now = d["bancos"][0]["contas"][0]["adicionais"]
        self.assertEqual((now[0]["id"], bool(now[1]["id"]), now[1]["id"] != first), (first, True, True))

    def test_a_new_category_takes_the_least_used_color(self):
        d = home()
        d["categorias"] = [{"id": "c", "nome": "Casa", "tipo": "despesa", "cor": registers.CATEGORY_COLORS[0].lower()}]
        call("nova_categoria", d, nome="Lazer", tipo="despesa")
        self.assertEqual(d["categorias"][-1]["cor"], registers.CATEGORY_COLORS[1])

    def test_only_a_plan_has_a_plan(self):
        d = home(recs=[fixed_bill("Clube", 30)])
        call("nova_meta", d, origem="Banco Lua", tipo="investido", valor=100, ganha="Cashback", plano="Mais")
        call("nova_meta", d, origem="Clube", tipo="plano", valor=60, ganha="Frete", plano="Mais")
        self.assertEqual([m.get("plano") for m in d["metas"]], [None, "Mais"])


class Benefits(unittest.TestCase):
    def home(self):
        d = home()
        d["beneficios"] = [{"id": "x1", "nome": "Sala", "tipo": "contagem", "total": 4, "renova": "nunca", "desde": "2026-06-01"}, {"id": "x2", "nome": "Clube", "pessoa": "Ana", "tipo": "contagem", "total": 1, "renova": "ano", "desde": "2026-06-01"},
                           {"id": "x3", "nome": "Clube", "pessoa": "Beto", "tipo": "contagem", "total": 2, "renova": "ano", "desde": "2026-01-01"}, {"id": "m", "nome": "Milhas", "tipo": "milhas", "saldo": 1000, "saldo_em": "2026-06-01", "usos": ["x", {"id": "u", "data": "2026-06-20", "qtd": 100}]}]
        return d

    def test_which_one_it_is(self):
        d = self.home()
        d["beneficios"].append({"id": "x4", "nome": "Sala grande", "tipo": "vantagem"})
        self.assertEqual([benefits._benefit(d, v)["id"] for v in ("Sala", "clube ana", "beto", "x3", "grande")], ["x1", "x2", "x3", "x3", "x4"])
        with self.assertRaises(ToolError):
            benefits._benefit(d, "clube")
        d["beneficios"] = [{"id": "a", "nome": "Clube", "pessoa": "Ana"}, {"id": "b", "nome": "Clube de vinhos", "pessoa": ""}, {"id": "c", "nome": "Clube", "pessoa": "Ana Sol"}]
        self.assertEqual(benefits._benefit(d, "Clube Ana")["id"], "a", "o nome inteiro vale antes do que só começa igual")
        self.assertEqual(benefits._benefit({"beneficios": d["beneficios"][:2]}, "clube")["id"], "a")

    def test_using_it(self):
        d = self.home()
        for _ in range(2):
            call("usar_beneficio", d, beneficio="x1", data="2026-05-20")
        self.assertEqual((len(d["beneficios"][0]["usos"]), d["beneficios"][0]["desde"]), (2, "2026-05-20"), "já valia antes do dia em que foi cadastrado")
        call("usar_beneficio", d, beneficio="x2", data="2026-06-02")
        self.assertEqual(d["beneficios"][1]["desde"], "2026-06-01")

    def test_the_balance_of_today_already_has_what_was_spent_today(self):
        d = self.home()
        call("atualizar_milhas", d, beneficio="m", saldo=900)
        self.assertEqual(benefits.calc.miles_of(d["beneficios"][3], TODAY)["saldo"], 900)
        call("atualizar_milhas", d, beneficio="m", saldo=0)
        self.assertEqual(benefits.calc.miles_of(d["beneficios"][3], TODAY)["saldo"], 0)

    def test_how_it_is_said(self):
        say = lambda **b: benefits._benefit_text({"nome": "X", "tipo": "contagem", "renova": "nunca", **b})  # noqa: E731
        self.assertEqual([say(total=1), say(total=2)], ["X: 1 uso", "X: 2 usos"])
        warranty = lambda n: say(nome="Garantia estendida", tipo="contagem", total=1, origem="conta:k", garantia_meses=n)  # noqa: E731
        self.assertIn("até 1 mês a mais", warranty(1))
        self.assertIn("até 2 meses a mais", warranty(2))


class Money(unittest.TestCase):
    def test_what_goes_in_and_out_of_an_investment(self):
        d = home(investimentos=[invested("CDB", 1000), invested("LCI", 500)])
        self.assertIn("(aporte de R$ 0,50)", call("atualizar_investimento", d, id="CDB", aporte=0.5))
        self.assertIn("(resgate de R$ 0,50)", call("atualizar_investimento", d, id="CDB", resgate=0.5))
        self.assertIn("sem mudança", call("atualizar_investimento", d, id="CDB", saldo=1000))
        with self.assertRaises(ToolError):
            call("transferir_investimento", d, de="CDB", para="LCI", valor=1000.5)
        call("transferir_investimento", d, de="CDB", para="LCI", valor=0.5)
        self.assertEqual([i["valor"] for i in d["investimentos"]], [999.5, 500.5])
        with self.assertRaises(ToolError):
            call("transferir_investimento", d, de="CDB", para="LCI", valor=999, apagar_origem=True)

    def test_the_balance_adjusted(self):
        for now, kind, sign in ((100.5, "receita", "+"), (99.5, "despesa", "-"), (150, "receita", "+"), (20, "despesa", "-")):
            d = home([l("Salário", 100, tipo="receita")])
            text = call("ajustar_saldo", d, saldo=now)
            x = d["lancamentos"][-1]
            self.assertEqual((x["tipo"], x["valor"], f"ajuste de {sign}R$" in text), (kind, round(abs(now - 100), 2), True), text)
        self.assertIn("já está certo", call("ajustar_saldo", home([l("Salário", 100, tipo="receita")]), saldo=100))

    def test_the_new_investment_takes_the_rate_of_its_kind(self):
        _, index, rate, _ = definitions.INV_KINDS["cdb"]
        d = home()
        call("novo_investimento", d, nome="CDB Novo", tipo="cdb", valor=100, banco="Banco Sol Digital")
        self.assertEqual((d["investimentos"][0]["indexador"], d["investimentos"][0]["taxa"], d["investimentos"][0]["banco"], len(d["bancos"])), (index, rate, "b1", 2), "o banco que já existe, com o nome maior")

    def test_the_rate_of_a_kind_of_good(self):
        """10% nos móveis: o bem inteiro e a parte que é móvel mudam, e as outras ficam."""
        good = lambda id, **more: invested(id, 100, tipo="bens", indexador="deprecia", taxa=3, **more)  # noqa: E731
        d = home(investimentos=[good("sofá", categoria_bem="moveis"), good("casa", categoria_bem="varias", partes=[{"categoria": "moveis", "valor": 50, "taxa": 3}, {"categoria": "imoveis", "valor": 50, "taxa": 0}]), good("carro", categoria_bem="veiculos"),
                                good("lote", categoria_bem="varias", partes=[{"categoria": "imoveis", "valor": 50, "taxa": 0}]), invested("CDB", 1, categoria_bem="inventada")])
        self.assertIn("perde 0,5% por ano", call("depreciacao", d, categoria="moveis", taxa=0.5))
        self.assertEqual([(i["taxa"], [p["taxa"] for p in i.get("partes", [])]) for i in d["investimentos"][:4]], [(0.5, []), (0.25, [0.5, 0]), (3, []), (3, [0])], "a casa toda perde a média das partes")
        for unknown in ("varias", "inventada"):
            with self.assertRaises(ToolError):
                call("depreciacao", d, categoria=unknown, taxa=1)

    def test_the_list_of_investments(self):
        d = home(investimentos=[invested("CDB", 1000, cnpj="11222333000144", qtd=3), invested("Fundo", 10, tipo="fundo", cnpj="11222333000144", qtd=3)])
        r = json.loads(investments._investments(d, TODAY, {"ok": True, "hoje": 5, "n": 1, "aviso": "Os bens são os de ontem."}))
        self.assertEqual([(i["informado_em"], i.get("quantidade")) for i in r["investimentos"]], [("2026-06-20", None), ("2026-06-20", 3)])
        d["ajustes"]["bens"] = False
        self.assertNotIn("aviso", json.loads(investments._investments(d, TODAY, {"aviso": "Os bens são os de ontem."}))["patrimonio"])

    def test_the_quantity_of_a_share_and_of_a_fund(self):
        d = home(investimentos=[invested("SOL", 200, tipo="acoes", ticker="SOLA3", qtd=100, cnpj="11222333000144", cotacao={"preco": 2, "em": "x"}), invested("Fundo", 200, tipo="fundo", cnpj="11222333000144", qtd=100, cotacao={"preco": 2, "em": "x"})])
        for id in ("SOL", "Fundo"):
            call("atualizar_investimento", d, id=id, quantidade=10.12345678)
        self.assertEqual([i["qtd"] for i in d["investimentos"]], [10.123457, 10.12345678], "a ação com seis casas, a cota com oito")

    def test_one_installment_left(self):
        loan = {"id": "f", "nome": "Carro", "tipo": "carro", "valor": 1000, "juros": 0, "juros_em": "mes", "vezes": 10, "primeira": "2026-01-10", "sac": False, "extras": []}
        say = lambda n: call("mudar_financiamento", home(financiamentos=[dict(loan)], ajustes={"financia": True}), acao="banco", financiamento="f", valor=100, parcelas=n)  # noqa: E731
        self.assertEqual([say(1).split(", em ")[1], say(2).split(", em ")[1]], ["1 parcela.", "2 parcelas."])

    def test_one_or_more(self):
        self.assertEqual([investments._quotas(n) for n in (1, 2, 1.5)], ["1 cota", "2 cotas", "1,5 cotas"])


class StatementRows(unittest.TestCase):
    """A linha do extrato que já está no caixa."""

    def row(self, k=0, **more):
        return {"_k": k, "tipo": "despesa", "descricao": "Mercado Sol", "valor": 50, "data": "2026-06-10", "parcela_atual": 0, "parcelas_total": 0, "id_banco": "", "situacao": "feito", **more}

    def find(self, d, *rows, on_card=False, account=""):
        return {k: v[0]["id"] for k, v in R.find_here(d, list(rows), on_card, account).items()}

    def test_the_same_purchase(self):
        here = lambda value=50, day="2026-06-10", name="Mercado Sol", **more: self.find(home([l("a", value, day, descricao=name, **more)]), self.row())  # noqa: E731
        self.assertEqual(here(), {0: "a"})
        self.assertEqual([here(tipo="receita"), here(pulado=True), here(51), here(20), here(day="2026-06-20"), here(name="Farmácia", day="2026-06-05")], [{}] * 6)

    def test_the_installment_allows_ten_cents_and_more_days(self):
        d = home([l("a", 33.34, "2026-06-25", descricao="Loja Sol", parcela="2/3")])
        self.assertEqual(self.find(d, self.row(valor=33.43, descricao="Loja Sol", parcela_atual=2, parcelas_total=3)), {0: "a"})
        self.assertEqual(self.find(d, self.row(valor=33.43, descricao="Loja Sol", parcela_atual=1, parcelas_total=3)), {})
        self.assertEqual(self.find(d, self.row(valor=33.43, descricao="Loja Sol")), {})

    def test_two_numbers_of_the_bank_are_two_purchases(self):
        d = home([l("a", 50, descricao="Mercado Sol", id_banco="20260610-001")])
        far = home([l("a", 50, "2026-06-01", descricao="Farmácia", id_banco="20260610-001")])
        self.assertEqual([self.find(far, self.row(id_banco=i, valor=v)) for i, v in (("20260610-001", 50), ("20260610-001", 70), ("20260610-002", 50))], [{0: "a"}, {}, {}], "o mesmo número com o mesmo valor é ela, em qualquer dia")
        self.assertEqual([self.find(d, self.row(id_banco=i)) for i in ("20260610-001", "20260610-002", "outro jeito")], [{0: "a"}, {}, {0: "a"}])

    def test_the_fixed_bill_by_its_name_inside(self):
        """A conta de luz da casa no que o banco escreveu, com o valor do mês."""
        d = home(recs=[fixed_bill("Energia do sítio", 100)])
        row = lambda **more: self.row(**{"descricao": "DEB AUT ENERGIA ELETRICA", "valor": 160, **more})  # noqa: E731
        self.assertEqual(list(R.find_here(d, [row()], False, "")), [0])
        water = home(recs=[fixed_bill("Água", 100)])
        self.assertEqual(list(R.find_here(water, [row(descricao="DEB AUT AGUA E ESGOTO")], False, "")), [0], "quatro letras já são um nome")
        self.assertEqual([list(R.find_here(d, [x], False, "")) for x in (row(valor=59), row(valor=171), row(data="2026-06-21"), row(descricao="DEB AUT AGUA"))], [[], [], [], []])

    def test_the_bill_that_waits_has_more_days(self):
        """A que ainda espera a baixa, ou é de um fixo, vale até dez dias de diferença; a paga, até três."""
        for more, days, found in (({"pago": False}, 9, True), ({"pago": False}, 11, False), ({}, 3, True), ({}, 4, False), ({"recorrencia": "r"}, 9, True)):
            d = home([l("a", 50, f"2026-06-{10 + days:02d}", descricao="Outra coisa", **more)])
            self.assertEqual(bool(self.find(d, self.row())), found, (more, days))

    def test_the_line_that_pays_the_card(self):
        """A fatura de 10/7, de R$ 80: a linha de R$ 80 perto do dia, ou a que diz que é o pagamento da fatura."""
        d = home([l("a", 80, "2026-06-10", conta="k-ana", cartao=True, pago=False)])
        rows = [self.row(0, valor=80, data="2026-07-12", descricao="Débito"), self.row(1, valor=79, data="2026-07-10", descricao="Débito"), self.row(2, valor=80, data="2026-07-25", descricao="Débito"), self.row(3, valor=80, data="2026-07-10", tipo="receita"),
                self.row(4, valor=80, data="2026-07-20", descricao="Débito")]
        self.assertEqual(R.paid_statements(d, rows, accounts.accounts_map(d)), {0, 4})
