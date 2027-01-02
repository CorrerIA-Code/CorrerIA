"""Os números dos Gráficos e dos indicadores no limite: o que empata, o que fecha em zero, o mês que falta e a frase que a pessoa lê. Casa inventada, hoje
20/06/2026."""
import unittest
from datetime import date
from unittest import mock

from tests.base import import_server
S = import_server()
from services import charts_gerencia as G  # noqa: E402

TODAY = date(2026, 6, 20)


def l(value, day, kind="despesa", **more):
    return {"id": f"{kind}-{day}-{value}", "tipo": kind, "descricao": "Mercado Sol", "valor": value, "data": day, "pago": day <= "2026-06-20", **more}


def fixed(id, value, day=5, kind="despesa", **more):
    return {"id": id, "tipo": kind, "descricao": id, "valor": value, "dia": day, "inicio": "2026-01", **more}


def home(ls=(), recs=(), **more):
    d = S.empty()
    d["ajustes"] |= more.pop("ajustes", {})
    return {**d, "lancamentos": list(ls), "recorrencias": list(recs), **more}


def card(limit=1000):
    return [{"id": "b", "nome": "Banco Sol", "contas": [{"id": "k", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10, **({"limite": limit} if limit else {})}]}]


def months(pairs):
    """De janeiro para a frente, (o que entrou, o que saiu) em cada mês."""
    return [x for k, (a, b) in enumerate(pairs, 1) for x in (([l(a, f"2026-{k:02d}-05", "receita")] if a else []) + ([l(b, f"2026-{k:02d}-06")] if b else []))]


class Income(unittest.TestCase):
    def test_exactly_at_the_line_is_not_red(self):
        recs = lambda rent: [fixed("Salário", 1100, kind="receita", descontos=[{"descricao": "INSS", "valor": 100}]), fixed("Aluguel", rent)]  # noqa: E731
        for rent, reason, pct in ((700, "", 70), (701, "passou", 70.1)):
            r = G.data(home(recs=[{**x, "inicio": "2026-06"} for x in recs(rent)]), TODAY)["renda"]
            self.assertEqual((r["motivo"], r["pct"], r["meses"][-1]["renda"]), (reason, pct, 1000), "a renda é a que chega, sem o desconto na fonte")

    def test_what_is_a_subscription(self):
        d = {"categorias": [{"id": "c-assinaturas", "nome": "Filmes"}, {"id": "c-1", "nome": "assinaturas"}, {"id": "c-2", "nome": "Lazer"}]}
        self.assertEqual([G.is_subscription(d, c) for c in ("c-assinaturas", "c-1", "c-2", "c-que-saiu")], [True, True, False, False])


class Leftover(unittest.TestCase):
    def leftover(self, *pairs):
        r = G.data(home(months(pairs)), TODAY)["sobra"]
        return [x["sobrou"] for x in r["meses"]], r["seguidos"], r["sinal"], G.leftover_text(r)

    def test_three_in_a_row_are_good_and_zero_breaks_the_row(self):
        self.assertEqual(self.leftover((100, 90), (100, 100), (100, 50), (100, 50), (100, 75)), ([10, 0, 50, 50, 25], 3, "bom", "Em maio, sobrou R$ 25 (25% da renda); 3 meses seguidos sobrando"))
        self.assertEqual(self.leftover((0, 0), (0, 0), (100, 50), (100, 50), (100, 100)), ([50, 50, 0], 0, "neutro", "Em maio, sobrou R$ 0 (0% da renda)"), "zero não é vermelho")
        self.assertEqual(self.leftover((0, 0), (0, 0), (0, 0), (100, 50), (100, 50))[1:3], (2, "neutro"))
        self.assertEqual(self.leftover((0, 0), (0, 0), (0, 0), (0, 0), (100, 101))[2:], ("ruim", "Maio fechou no vermelho: faltaram R$ 1"))

    def test_the_contribution_of_a_fixed_is_not_spent(self):
        """O aporte lançado de um fixo de aporte conta pelo fixo, e o salário conta sem o desconto na fonte."""
        d = home([l(1000, "2026-05-05", "receita", descontos=[{"descricao": "INSS", "valor": 100}]), l(300, "2026-05-06", recorrencia="guardar", competencia="2026-05"), l(200, "2026-05-07")],
                 [fixed("guardar", 300, aporte=True, inicio="2026-05", fim="2026-05")])
        m = G.data(d, TODAY)["sobra"]["meses"][-1]
        self.assertEqual((m["renda"], m["gastos"], m["aportes"], m["sobrou"]), (900, 200, 300, 700))

    def test_what_the_weekend_pulls_into_the_month(self):
        """1º de agosto de 2026 é um sábado: o aluguel que vai para o dia útil de antes sai em julho."""
        d = home([l(1000, "2026-07-05", "receita", pago=True)], [fixed("Aluguel", 900, 1, fds="sex", inicio="2026-08")])
        self.assertEqual(G.data(d, date(2026, 8, 20))["sobra"]["meses"][-1]["gastos"], 900)


class Rose(unittest.TestCase):
    def test_it_takes_both_the_money_and_the_percent(self):
        up = lambda now, before, least=(20, 10): G.rose({"atual": now, "anterior": before}, least=least)  # noqa: E731
        self.assertEqual([up(120, 100), up(119.99, 100), up(220, 200), up(221, 201), up(20, 0), up(120, 100, (20, 20))], [True, False, True, False, True, True])

    def test_the_biggest_rise_comes_first(self):
        items = [{"nome": n, "atual": a, "anterior": b} for n, a, b in (("Casa", 1100, 1000), ("Lazer", 300, 50), ("Luz", 200, 100), ("Pet", 90, 30))]
        self.assertEqual(G.rose_text({"itens": items, "linha": (20, 5)}), "Lazer +R$ 250, Casa +R$ 100, Luz +R$ 100")
        d = home([l(1000, "2026-05-02", categoria="c-moradia"), l(1010, "2026-06-02", categoria="c-moradia"), l(50, "2026-05-02", categoria="c-saude"), l(400, "2026-06-02", categoria="c-saude")])
        chart = next(x for x in G.compact_charts(d, TODAY, G.data(d, TODAY)) if x["id"] == "o_que_mais_subiu")
        self.assertEqual([x["atual"] for x in chart["serie"]], [400, 1010], "a que mais mudou, e não a maior")


class Hours(unittest.TestCase):
    def hours(self, hours, forecast=160, estimate=160, source="media"):
        state = {"pronto": True, "mes": "2026-06", "horas": hours.get("2026-06", 0), "previsao": forecast, "estimativa": estimate, "fonte": source, "valor": 50, "para": "2026-07"}
        with mock.patch.object(G.hourly_salary, "state", lambda d, today: state), mock.patch.object(G.hourly_salary, "of_month", lambda d, ym: hours.get(ym, 0)):
            return G._hours({}, TODAY)

    def test_which_months(self):
        last_six = [f"2026-{m:02d}" for m in range(1, 7)]
        self.assertEqual([m["mes"] for m in self.hours(dict.fromkeys(last_six, 10))["meses"]], last_six)
        self.assertEqual([m["mes"] for m in self.hours({"2026-06": 10})["meses"]], ["2026-06"], "os meses de antes, sem hora nenhuma, saem")
        self.assertEqual([(m["mes"], m["horas"]) for m in self.hours({})["meses"]], [("2026-06", 0)], "o de agora fica, mesmo sem hora")

    def test_half_an_hour_already_counts(self):
        for forecast, diff, signal in ((160.5, 0.5, "bom"), (159.5, -0.5, "ruim"), (160.4, 0, "neutro"), (160.8, 0.8, "bom"), (159.2, -0.8, "ruim"), (160, 0, "neutro")):
            r = self.hours({"2026-06": 10}, forecast)
            self.assertEqual((r["dif_h"], r["sinal"], r["dif_valor"]), (diff, signal, diff * 50), forecast)
        self.assertEqual(G.hours_text(self.hours({"2026-06": 10}, 160.8)), "Previsão de 160,8 h, 0,8 h acima da estimativa: o salário de julho vem R$ 40 maior")
        self.assertEqual(self.hours({}, 999, source="estimativa")["dif_h"], 0)


class Cards(unittest.TestCase):
    def test_exactly_at_the_line_is_not_red(self):
        line = G.lines(S.empty())["cartao"]
        for more, red in ((0, False), (1, True)):
            d = home([l(line * 10 + more, "2026-06-10", conta="k", cartao=True, pago=False)], bancos=card())
            g = G.data(d, TODAY)
            self.assertEqual((g["cartoes"]["sinal"] == "ruim", "passou de" in G.card_text(g["cartoes"]), [s["id"] for s in G.signals(d, TODAY)].count("cartao")), (red, red, int(red)))

    def test_a_card_without_a_limit_has_no_signal(self):
        d = home([l(5000, "2026-06-10", conta="k", cartao=True, pago=False)], bancos=card(None))
        self.assertEqual([c["pct"] for c in G.data(d, TODAY)["cartoes"]["cartoes"]], [None])
        self.assertNotIn("cartao", [s["id"] for s in G.signals(d, TODAY)])

    def test_the_bill_of_the_next_month_has_the_purchases_of_its_beginning(self):
        """A fatura que fecha em 3/7 e vence em 10/7 já tem a compra marcada para 1/7."""
        d = home([l(80, "2026-07-01", conta="k", cartao=True), l(40, "2026-06-20", conta="k", cartao=True)], bancos=card())
        self.assertEqual(G.data(d, TODAY)["cartoes"]["cartoes"][0]["faturas"][-1], {"mes": "2026-07", "total": 120})


class Ahead(unittest.TestCase):
    def test_each_day_until_the_last(self):
        d = home([l(100, "2026-06-01", "receita"), l(30, "2026-07-04", pago=False), l(5, "2026-07-05", pago=False), l(20, "2026-06-19", pago=False), {**l(7, "x"), "data": "sem dia", "pago": False}])
        r = G.expected_balance(d, TODAY)
        self.assertEqual((r["atrasado"], len(r["dias"]), r["dias"][0]["saldo"], r["dias"][-2]["saldo"], r["dias"][-1]), (20, 15, 80, 80, {"dia": "2026-07-04", "saldo": 50}))

    def test_what_has_been_late_since_the_first_day_of_a_month(self):
        """A conta de 1º de maio, aberta há quase dois meses, sai hoje."""
        d = home([l(100, "2026-06-01", "receita"), l(60, "2026-05-01", pago=False)])
        self.assertEqual(G.expected_balance(d, TODAY)["dias"][0]["saldo"], 40)

    def test_the_bills_of_two_weeks(self):
        bills = lambda *ls: G.bills_14_days(home(ls), TODAY, {"dias": []})  # noqa: E731
        one = bills(l(10, "2026-06-10", pago=False, descricao="Luz"), l(0, "2026-06-11", pago=False, descricao="Nada"), l(0.5, "2026-06-25", pago=False, descricao="Taxa"))
        self.assertEqual((one["valor"], one["sinal"], one["detalhe"]), (10.5, "ruim", "1 atrasada (R$ 10); Taxa 25/06 R$ 1"))
        self.assertTrue(bills(l(10, "2026-06-10", pago=False), l(10, "2026-06-11", pago=False))["detalhe"].startswith("2 atrasadas (R$ 20)"))


class NetWorth(unittest.TestCase):
    def test_a_little_up_is_up(self):
        history = lambda *ps: {"historico": [{"d": day, "meu": v} for day, v in ps]}  # noqa: E731
        self.assertEqual(G.net_worth_change(history(("2026-01-31", 1000), ("2026-06-30", 1005)))["texto"], "Subiu 0,5% em 5 meses")
        self.assertIsNone(G.net_worth_change(history(("2026-01-31", 0), ("2026-06-30", 1005))))

    def test_the_points_that_serve(self):
        self.assertEqual(G.trend({"historico": ["2026-06-01", {"d": None}, {"d": "2026"}, {"d": "2026-05", "meu": 7}, {"d": "2026-06-01", "total": 9}]}), [{"mes": "2026-05", "valor": 7}, {"mes": "2026-06", "valor": 9}])


class Indicators(unittest.TestCase):
    def items(self, *ls, **more):
        return {x["id"]: x for x in G.indicators(home(ls, **more), TODAY)["itens"]}

    def test_the_end_of_the_month(self):
        for out, value, signal, text in ((1000, 0, "bom", "vai sobrar R$ 0 em junho"), (999, 1, "bom", "vai sobrar R$ 1 em junho"), (1001, -1, "ruim", "vai faltar R$ 1 em junho")):
            i = self.items(l(1000, "2026-06-05", "receita"), l(out, "2026-06-06"))["saldo_previsto_mes"]
            self.assertEqual((i["valor"], i["sinal"], i["detalhe"]), (value, signal, text))
        self.assertIn("saldo_previsto_mes", self.items(l(1000, "2026-06-05", "receita")), "só com o que entrou já dá para dizer")
        self.assertNotIn("saldo_previsto_mes", self.items())

    def test_who_has_a_box(self):
        self.assertEqual([G.has_box(d) for d in (home([l(1, "2026-06-01")]), home(recs=[fixed("a", 1)]), home())], [True, True, False])

    def test_four_subscriptions_fit(self):
        recs = lambda n: [fixed(f"Filmes {k}", 10 + k, categoria="c-assinaturas") for k in range(n)]  # noqa: E731
        text = [self.items(recs=recs(n))["assinaturas_mes"]["detalhe"] for n in (4, 5)]
        self.assertEqual((text[0].count("Filmes"), "mais" in text[0], text[1].count("Filmes"), text[1][-9:]), (4, False, 4, " e mais 1"))

    def test_the_months(self):
        full = G.indicators(home([l(10, f"{y}-{m:02d}-02") for y, m in [(2025, k) for k in range(5, 13)] + [(2026, k) for k in range(1, 7)]]), TODAY)["mensal"]
        self.assertEqual((len(full), full[0]["mes"], full[-1]["mes"], full[-1].get("parcial")), (12, "2025-07", "2026-06", True))
        self.assertEqual([m["mes"] for m in G.indicators(home(), TODAY)["mensal"]], ["2026-06"])
        self.assertEqual([m["mes"] for m in G.indicators(home([l(10, "2026-06-02")]), TODAY)["mensal"]], ["2026-06"])
        june = G.indicators(home([l(100, "2026-06-02", "receita"), l(40, "2026-06-02", "receita", ajuste=True), l(10, "2026-06-03")]), TODAY)["mensal"][-1]
        self.assertEqual((june["receita_total"], june["gasto_total"]), (100, 10), "o ajuste de saldo não é renda")
