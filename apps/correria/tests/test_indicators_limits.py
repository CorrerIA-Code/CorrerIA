"""Os indicadores da casa no limite: o zero sem sinal de menos, a nota que muda de cor, quem fez mais, o que piorou por um, o gasto 10% acima e o corte que cabe."""
import json
import unittest
from datetime import date

from services import indicators as I


def item(i="x", value=1, unit="", signal="neutro", **k):
    return {"id": i, "titulo": i, "valor": value, "unidade": unit, "sinal": signal, "detalhe": "", **k}


def app(name="gerencia", items=(), monthly=(), **k):
    return {"app": name, "nome": name.capitalize(), "itens": list(items), "mensal": list(monthly), **k}


class TheNumbers(unittest.TestCase):
    def test_zero_is_not_negative(self):
        self.assertEqual([I._fmt(v, "R$") for v in (0, 1, -1, -1234)], ["R$ 0", "R$ 1", "−R$ 1", "−R$ 1.234"])
        self.assertEqual([I._written(v, "R$") for v in (0, 0.5, -0.5, 1)], ["R$ 0", "R$ 0,50", "−R$ 0,50", "R$ 1"])

    def test_the_balance_only_when_it_changes(self):
        """O primeiro dia entra sempre, mesmo que o último tenha o mesmo saldo; o dia igual ao anterior, não."""
        balances = [{"dia": f"2026-12-0{n}", "saldo": v} for n, v in enumerate((100, 100, 50, 50, 100), 1)]
        r = {"mensal": [], "itens": [], "saldo_previsto": balances}
        self.assertEqual(I.as_text(r, "2026-11", date(2026, 12, 1)), "### No dia 01/12/2026\n\n- Saldo em caixa previsto: R$ 100 em 01/12/2026; R$ 50 em 03/12/2026; R$ 100 em 05/12/2026")


class TheHouse(unittest.TestCase):
    def test_the_color_of_the_note(self):
        """A partir de 80 está bem; abaixo de 60, mal."""
        for bad, signal in ((20, "bom"), (21, "neutro"), (40, "neutro"), (41, "ruim")):
            items = [item(signal="ruim" if n < bad else "bom") for n in range(100)]
            self.assertEqual((I.health([app(items=items)])["sinal"], bad), (signal, bad))

    def shares(self, **done):
        r = I.workload([app("resolvia", pessoas={n: {"feitas_30_dias": v} for n, v in done.items()})])
        return r["sinal"], r["frase"]

    def test_who_does_the_most(self):
        """A partir de 70% está mal dividido. Com uma pessoa só, ou sem nada feito, não há o que dividir."""
        self.assertEqual(self.shares(Ana=70, Beto=30), ("ruim", "Ana fez 70% do que foi feito em 30 dias: dá para dividir melhor."))
        self.assertEqual(self.shares(Ana=69, Beto=31), ("bom", "O que foi feito em 30 dias está dividido: quem mais fez, Ana, ficou com 69%."))
        self.assertEqual(self.shares(Ana=1, Beto=0), ("ruim", "Ana fez 100% do que foi feito em 30 dias: dá para dividir melhor."))
        self.assertEqual([self.shares(Ana=9), self.shares(Ana=0, Beto=0)], [("neutro", "Quem faz o quê nos módulos.")] * 2)

    def worse(self, before, now, i="parados", **k):
        r = I.got_worse([app("resolvia", k.get("items", ()), [{"mes": "2026-10", i: before}, {"mes": "2026-11", i: now}])])
        return len(r["linhas"]), r["frase"]

    def test_what_got_worse(self):
        """Um a mais já conta num número pequeno, e um a mais num que é bom crescer, não; num por cento, a partir de 5 pontos."""
        one = (1, "1 número piorou em novembro contra o mês anterior.")
        none = (0, "Nada piorou no último mês contra o anterior.")
        for a, b, i, says in ((5, 6, "parados", one), (5, 5, "parados", none), (6, 5, "parados", none), (20, 22, "parados", one), (20, 21, "parados", none), (6, 5, "checks_feitos", one),
                              (5, 6, "checks_feitos", none), (50, 55, "cartao_uso_pct", one), (50, 54, "cartao_uso_pct", none), (55, 50, "poupanca_pct", one)):
            self.assertEqual(self.worse(a, b, i), says, (a, b, i))
        two = I.got_worse([app("resolvia", (), [{"mes": "2026-10", "parados": 1, "atrasadas": 1}, {"mes": "2026-11", "parados": 3, "atrasadas": 3}])])
        self.assertEqual(two["frase"], "2 números pioraram em novembro contra o mês anterior.")

    def test_above_the_average(self):
        """Acima é mais de 10% sobre a média dos três meses; o que está um pouco abaixo dela não é."""
        for now, above in ((9.5, False), (11, False), (11.5, True)):
            months = [{"mes": f"2026-{m}", "mercado": 10} for m in ("08", "09", "10")] + [{"mes": "2026-11", "mercado": now}]
            self.assertEqual(I.budget([app(monthly=months)])["linhas"][0]["acima"], above, now)

    def test_the_day_the_cash_is_negative(self):
        for balances, says in (((5, 0, 0.5), []), ((5, 0, -3), [("−R$ 3", "no dia 03/12")])):
            r = I.runs_out([app(saldo_previsto=[{"dia": f"2026-12-0{n}", "saldo": v} for n, v in enumerate(balances, 1)])])
            self.assertEqual([(x["valor"], x["detalhe"]) for x in r["linhas"]], says)


class TheCut(unittest.TestCase):
    @staticmethod
    def out():
        return {"apps": [app(monthly=[{"mes": n} for n in range(12)], graficos=[{"serie": list(range(24))}]), app("resolvia", graficos=None)]}

    @staticmethod
    def size(out):
        return len(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode())

    def shape(self, limit):
        a = I.compact(self.out(), limit)["apps"][0]
        return len(a["graficos"][0]["serie"]) if "graficos" in a else None, len(a["mensal"]) if "mensal" in a else None

    def test_only_what_does_not_fit(self):
        """No tamanho certo nada é cortado; com um a menos, corta o passo seguinte, e só ele."""
        full = self.size(self.out())
        self.assertEqual((self.shape(full), self.shape(full - 1)), ((24, 12), (12, 12)))
        least = self.out()
        for a in least["apps"]:
            a["mensal"] = a["mensal"][-3:]
            a["graficos"] = a["graficos"] and [{"serie": a["graficos"][0]["serie"][-3:]}]
        self.assertEqual((self.shape(self.size(least)), self.shape(self.size(least) - 1)), ((3, 3), (None, 3)))
        for a in least["apps"]:
            del a["graficos"]
        self.assertEqual((self.shape(self.size(least)), self.shape(self.size(least) - 1)), ((None, 3), (None, None)))


if __name__ == "__main__":
    unittest.main()
