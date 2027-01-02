"""As contas dos Gráficos no limite: o que é caro, o que é economia, a inflação da casa, a Reposição e o combustível. Hoje é 20/06/2026; itens e lojas inventados."""
import importlib
import unittest

from support import OneServer

TODAY = "2026-06-20"


class Base(OneServer):
    def setUp(self):
        self.C = self.S.charts


class Numbers(Base):
    def test_short_numbers(self):
        """Centavos abaixo de R$ 10, inteiro até mil, e «mil» depois; o zero não tem sinal."""
        for v, want in ((0, "0,00"), (0.5, "0,50"), (9.99, "9,99"), (10, "10"), (999, "999"), (1000, "1 mil"), (1500, "1,5 mil"), (-1500, "−1,5 mil"), (-0.5, "−0,50"), (1_000_000, "1.000 mil")):
            self.assertEqual(self.C.short(v), want, v)
        self.assertEqual([self.C.compact(v) for v in (0, 0.9, 999, 1000, -2000)], ["0", "1", "999", "1 mil", "−2 mil"])

    def test_the_steps_of_the_scale(self):
        for x, want in ((0, 1), (1, 1), (1.5, 2), (2, 2), (2.2, 2.5), (2.5, 2.5), (3, 5), (5, 5), (5.5, 10), (9, 10), (20, 20), (55, 100)):
            self.assertEqual(self.C.step(x), want, x)


class Expense(Base):
    def spent(self, may, before=100, june=0):
        days = {f"2026-{m:02d}-10": [{"loja": "Mercado Sol", "total": before}] for m in (2, 3, 4)}
        days["2026-05-10"] = [{"loja": "Mercado Sol", "total": may}]
        days["2026-06-10"] = [{"loja": "Mercado Sol", "total": june}]
        return self.C.expense({"dias": days}, TODAY)

    def test_when_it_is_a_lot(self):
        """Mais de 15% acima dos três meses de antes é ruim; mais de 10% abaixo, bom."""
        for may, pct, signal in ((115, 15, "neutro"), (116, 16, "ruim"), (90, -10, "neutro"), (89, -11, "bom"), (0, None, "neutro"), (0.4, -100, "bom"), (300, 200, "ruim")):
            g = self.spent(may)
            self.assertEqual((g["pct"], g["sinal"]), (pct, signal), may)

    def test_cents_count(self):
        """Uma compra de menos de um real entra no mês e na média."""
        g = self.spent(0.8, 0.8, 0.9)
        self.assertEqual((g["atual"], g["media"], g["pct"], g["dias"]), (0.9, 0.8, 0, 5))
        self.assertIn("1% acima", self.C.expense_text(self.spent(101)))
        self.assertIn("1% abaixo", self.C.expense_text(self.spent(99)))


class Paid(Base):
    def comps(self, *rows):
        """(dia, item, pago, menor, média)."""
        return [{"data": d, "mes": d[:7], "item": i, "pago": p, "menor": m, "media": a, "loja": "", "n": 1} for d, i, p, m, a in rows]

    def test_what_is_compared(self):
        """O preço da loja no dia, com a loja e a média (também a igual ao menor); uma linha torta não derruba as outras."""
        prices = {"cafe": {"nome": "Café", "dias": {"2026-06-09": [20, "x", 20], "2026-06-15": 5}}, "sal": {"dias": {"2026-06-09": [3]}}, "mel": {"dias": {}}}
        got = self.C.comparisons({"cafe": [["2026-06-10", 21, "Mercado Sol"], ["2026-06-16", 21, "x"], ["2026-06-10", 22]], "sal": None, "mel": [["2026-06-10", 9]]}, prices)
        self.assertEqual([(c["item"], c["pago"], c["menor"], c["media"], c["loja"]) for c in got], [("Café", 21, 20, 20, "Mercado Sol"), ("Café", 22, 20, 20, "")])

    def test_up_to_two_percent_is_the_smallest(self):
        """Com o menor a R$ 100, pagar 102 ainda é o menor preço; 103 já é pagar a mais."""
        for p, smallest, above in ((102, 1, 0), (103, 0, 3)):
            got = self.C.paid_above(self.comps((TODAY, "Café", p, 100, None)), TODAY)
            month = got["meses"][-1]
            self.assertEqual((got["no_menor"], got["acima"], month["no_menor"], month["acima"]), (smallest, above, smallest, above), p)
            self.assertEqual((got["caros"], got["pct"]), (["Café"] if above else [], 100 * smallest))

    def test_the_last_ninety_days(self):
        """23/03 está dentro dos 90 dias; 22/03 já não."""
        comps = self.comps(("2026-03-22", "Café", 130, 100, 110), ("2026-03-23", "Café", 120, 100, 110))
        self.assertEqual((self.C.paid_above(comps, TODAY)["n"], self.C.economia(comps, TODAY)["n90"]), (1, 1))

    def test_the_most_expensive_items(self):
        """O que soma mais vem primeiro: duas vezes R$ 6 passam de uma de R$ 10."""
        got = self.C.paid_above(self.comps((TODAY, "Café", 110, 100, None), (TODAY, "Arroz", 106, 100, None), (TODAY, "Arroz", 106, 100, None), (TODAY, "Sal", 105, 100, None)), TODAY)
        self.assertEqual((got["caros"], got["acima"]), (["Arroz", "Café"], 27))

    def test_the_signal(self):
        """De 70% para cima no menor preço é bom; menos da metade, ruim; com uma compra só, não diz."""
        for good, bad, want in ((1, 0, "neutro"), (2, 0, "bom"), (7, 3, "bom"), (69, 31, "neutro"), (1, 1, "neutro"), (4, 6, "ruim")):
            comps = self.comps(*[(TODAY, "Café", 100, 100, None)] * good, *[(TODAY, "Café", 150, 100, None)] * bad)
            self.assertEqual(self.C.paid_above(comps, TODAY)["sinal"], want, (good, bad))

    def test_the_savings(self):
        """Cinquenta centavos já é economia; empatar também não é pagar a mais. Cada mês conta as suas."""
        e = self.C.economia(self.comps((TODAY, "Café", 10, 9, 10.25), (TODAY, "Sal", 5, 5, 5.25), ("2026-05-10", "Sal", 5, 5, 5)), TODAY)
        self.assertEqual((e["v90"], e["sinal"], [m["n"] for m in e["meses"][-3:]]), (0.5, "bom", [0, 1, 2]))
        self.assertIn("economizou R$\u00a00,50", self.C.economy_text(e))
        self.assertIn("economizou R$\u00a00,00", self.C.economy_text({"n90": 2, "v90": 0, "total": 0}))
        self.assertIn("R$\u00a00,50 acima da média", self.C.economy_text({"n90": 2, "v90": -0.5, "total": 0}))


class Restock(Base):
    def test_before_and_after(self):
        """Dura 3 dias de 4, ou 133 de 100: ainda é o planejado. Um dia a menos ou a mais, não."""
        for planned, last, want in ((4, "2026-01-04", "ok"), (100, "2026-03-16", "antes"), (100, "2026-03-17", "ok"), (100, "2026-05-14", "ok"), (100, "2026-05-15", "depois")):
            r = self.C.restock([{"nome": "Café", "cada": planned, "unidade": "dia"}], {"cafe": ["2026-01-01", last]})
            self.assertEqual(r["itens"][0]["estado"], want, (planned, last))

    def test_the_sentence(self):
        say = lambda *names: self.C.restock_text({"n": 9, "antes": list(names), "depois": []})
        self.assertTrue(say("A").startswith("A acaba antes"))
        self.assertTrue(say("A", "B", "C").startswith("A, B e C acabam"))
        self.assertTrue(say("A", "B", "C", "D").startswith("A, B, C e mais 1 acabam"))
        self.assertTrue(say("A", "B", "C", "D", "E").startswith("A, B, C e mais 2 acabam"))


class Basket(Base):
    def basket(self, months, **extra):
        """{mês: o preço de cada um dos três itens}, um preço no dia 20 de cada mês."""
        prices = {k: {"nome": k.title(), "dias": {f"{m}-20": [v] for m, v in months.items()}} for k in ("arroz", "cafe", "sal")}
        return self.C.basket_br({**prices, **extra}, [], {}, TODAY)

    def test_the_signal_of_the_basket(self):
        """Até 5% a mais não é má notícia, e até 2% a menos não é boa. O preço de hoje entra."""
        for now, pct, signal in ((105, 5, "neutro"), (106, 6, "ruim"), (98, -2, "neutro"), (97, -3, "bom"), (100, 0, "neutro"), (155, 55, "ruim")):
            c = self.basket({"2026-05": 100, "2026-06": now})
            self.assertEqual((c["pct"], c["sinal"], c["ate"]), (pct, signal, "2026-06"), now)

    def test_who_pulled_it(self):
        """Subiu 1%: quem puxou é o que subiu, não o que baixou. E o que custa menos de um real também conta."""
        prices = {"arroz": (100, 106), "cafe": (100, 98), "sal": (100, 99), "bala": (0.9, 0.9)}
        c = self.C.basket_br({k: {"nome": k.title(), "dias": {"2026-05-20": [a], "2026-06-20": [b]}} for k, (a, b) in prices.items()}, [], {}, TODAY)
        self.assertEqual((c["pct"], c["puxou"], c["itens"]), (1, ["Arroz"], 4))
        self.assertEqual(self.C.basket_text(c), "A lista de sempre subiu 1% em um mês. O que mais puxou: Arroz")
        down = self.basket({"2026-05": 100, "2026-06": 97})
        self.assertTrue(self.C.basket_text(down).startswith("A lista de sempre baixou 3% em um mês. O que mais baixou: Arroz"))

    def test_a_month_with_only_one_rare_item(self):
        """Um item visto num mês só não corta a conta dos outros naquele mês."""
        c = self.basket({"2026-03": 100, "2026-05": 110}, raro={"nome": "Raro", "dias": {"2026-04-10": [7]}})
        self.assertEqual((c["de"], c["ate"], c["pct"], c["itens"]), ("2026-03", "2026-05", 10, 3))


class Fuel(Base):
    @staticmethod
    def chart():
        return importlib.import_module("services.fuel_chart")

    def fuel(self, **gas):
        return self.chart().by_month({"cidade": "Exemplópolis", "meses": {"2026-" + m[1:]: {"gasolina": [v, 9]} for m, v in gas.items()}}, TODAY)

    def test_against_three_months_ago(self):
        c = self.fuel(m02=4, m03=5, m04=5.5, m05=5.8, m06=6)
        self.assertEqual((c["ref"], c["pct"], c["cidade"]), ("2026-03", 20.0, "Exemplópolis"))
        self.assertEqual(self.chart().by_month(None, TODAY)["cidade"], "")

    def test_the_signal_of_fuel(self):
        """Até 2% para cima ou para baixo é «quase o mesmo»."""
        for now, signal, said in ((10.2, "neutro", ", quase o mesmo de maio"), (10.3, "ruim", ", 3% mais cara que em maio"), (10.25, "ruim", ", 2,5% mais cara que em maio"), (9.8, "neutro", ", quase o mesmo de maio"), (9.75, "bom", ", 2,5% mais barata que em maio")):
            c = self.fuel(m05=10, m06=now)
            self.assertEqual(c["sinal"], signal, now)
            self.assertTrue(self.chart().phrase(c).endswith(said), self.chart().phrase(c))


class Cards(Base):
    def all_data(self, paid=None, prices=None, spent=None, comb=None, restock=(), purchases=None):
        return self.C.data(paid or {}, prices or {}, {"dias": spent or {}}, list(restock), purchases or {}, TODAY, comb)

    def blocks(self, *a, **k):
        drawn = []
        self.swap(self.C, bars=lambda labels, stacks, **kw: drawn.append((stacks, kw)) or {"h": 1, "formas": []})
        return {b["id"]: b for b in self.C.blocks(self.all_data(*a, **k))}, drawn[-3:]

    def test_two_make_a_chart(self):
        """Com uma compra, a tela diz o que falta; com duas, mostra o gráfico e a frase."""
        prices = {"cafe": {"nome": "Café", "dias": {"2026-06-09": [10, "x", 11]}}}
        for n in (1, 2, 3):
            bs, _ = self.blocks({"cafe": [["2026-06-10", 10.5, "x"]] * n}, prices, {f"2026-06-{i + 1:02d}": [{"loja": "Sol", "total": 9}] for i in range(n)})
            for k in ("pago_acima", "economia", "gasto"):
                self.assertEqual((bool(bs[k]["texto"]), bool(bs[k]["vazio"])), (n >= 2, n < 2), (k, n))

    def test_what_is_written_on_the_bars(self):
        """Um centavo já tem o número em cima, e o zero não; o mês de agora é o do destaque."""
        prices = {"cafe": {"nome": "Café", "dias": {"2026-06-09": [0.5, "x", 0.52], "2026-05-09": [0.1, "x", 0.12]}}}
        _, drawn = self.blocks({"cafe": [["2026-06-10", 0.53, "x"], ["2026-05-10", 0.11, "x"]]}, prices, {"2026-06-10": [{"loja": "Sol", "total": 0.01}], "2026-05-10": [{"loja": "Sol", "total": 0.5}]})
        self.assertEqual([kw["top"][-3:] for _, kw in drawn], [["0,01", "0,03"], ["0,01", "−0,01"], ["0,50", "0,01"]], "de maio, o primeiro mês com compra, em diante")
        self.assertEqual([kw["emphasis"] for _, kw in drawn], [1, 1, 1])
        self.assertEqual([s[0][1] for s in drawn[1][0][-3:]], ["bom", "ruim"])

    def test_what_goes_to_correria(self):
        """A frase da Reposição, o mês que só tem o gasto, e o mês em que a ANP só trouxe a gasolina."""
        comb = {"meses": {"2026-05": {"gasolina": [6, 9]}, "2026-06": {"etanol": [4, 9]}}}
        d = self.all_data(spent={"2026-06-10": [{"loja": "Sol", "total": 9}]}, comb=comb)
        out = self.C.indicators(d, True)
        self.assertEqual({i["id"]: i["detalhe"] for i in out["itens"]}["repor_antes"], "Sem itens da Reposição com 2 compras")
        self.assertEqual(out["mensal"], [{"mes": "2026-05", "gasolina": 6}, {"mes": "2026-06", "gasto_mes": 9}])
        self.assertEqual({g["id"]: g for g in out["graficos"]}["combustivel"]["serie"], [{"mes": "2026-05", "gasolina": 6}, {"mes": "2026-06", "etanol": 4}])
        d = self.all_data(restock=[{"nome": "Café", "cada": 5, "unidade": "dia"}], purchases={"cafe": ["2026-06-01", "2026-06-06"]})
        self.assertEqual({i["id"]: i["detalhe"] for i in self.C.indicators(d)["itens"]}["repor_antes"], "As compras batem com a Reposição")


if __name__ == "__main__":
    unittest.main()
