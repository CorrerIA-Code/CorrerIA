"""As contas dos Gráficos no limite: os 11 meses de antes, o empate no nome, a garantia que acaba no último dia do mês, o bem que ganha R$ 1, os
odiados em uso e o sinal do consumo; e o consertar ou trocar no dia, no mês e no real exatos. Nomes inventados; as contas, à mão."""
import unittest
from datetime import date

import _boot  # noqa: F401

from services import charts_inventaria as charts, repair_or_replace as repair

TODAY = date(2026, 11, 4)  # uma quarta-feira


def flat(value, *_):
    return value


class Charts(unittest.TestCase):
    def test_the_eleven_months_before(self):
        """Os 12 meses do gráfico são o de hoje e 11 de antes: de dezembro de 2025 a outubro de 2026."""
        months = charts.months_before(TODAY)
        self.assertEqual((len(months), months[0], months[-1]), (11, ("2025-12", date(2025, 12, 31)), ("2026-10", date(2026, 10, 31))))

    def test_a_tie_goes_by_the_name(self):
        """No mesmo dia e no mesmo valor, a ordem é a do nome."""
        two = [{"name": "Vela", "fim": "2026-11-06"}, {"name": "Arroz", "fim": "2026-11-06"}]
        self.assertEqual(charts.runs_out(two, TODAY, lambda it: it["fim"])["em14"], ["Arroz", "Vela"])
        rows = charts.warranties([{"name": n, "warranty": "2026-11-20"} for n in ("Som", "Fogão")], TODAY, lambda it: 16)["linhas"]
        self.assertEqual([x["nome"] for x in rows], ["Fogão", "Som"])
        rows = charts.valuables([{"name": "Som"}, {"name": "Fogão"}], lambda it: 1500, minimum=1000)["linhas"]
        self.assertEqual([x["nome"] for x in rows], ["Fogão", "Som"])

    def test_the_warranty_that_ended_on_the_last_day_of_the_month(self):
        """Acabou em 31/10: no fim de outubro ainda valia, e conta como acabando; no fim de setembro também estava a 31 dias, só na janela de 90."""
        monthly = charts.warranties([{"name": "TV", "warranty": "2026-10-31"}], TODAY, lambda it: -4, window=90)["mensal"]
        self.assertEqual(monthly["2026-10"], {"garantias_30_dias": 1, "garantias_90_dias": 1})
        self.assertEqual(monthly["2026-09"], {"garantias_30_dias": 0, "garantias_90_dias": 1})

    def test_the_value_in_words(self):
        """Até 999 mil, «mil»; um milhão justo já é por extenso."""
        self.assertEqual([charts.reais(v) for v in (1000, 999_000)], ["R$ 1 mil", "R$ 999 mil"])
        self.assertIn("1.000.000", charts.reais(1_000_000))

    def test_who_marked_the_tastes(self):
        """Só o que o EconomIA marcou conta como dele, também nas marcas de fora do inventário."""
        loved = [{"nome": "Lua", "by": "EconomIA"}, {"nome": "Sol", "by": "Ana"}, {"nome": "Mar", "by": "Beto"}]
        self.assertEqual(charts.tastes([], loved, [], {})["economia"], 1)

    def test_the_hated_still_in_use(self):
        """O indicador diz o nome do odiado que ainda está em uso; sem nenhum, «nenhum»."""
        detail = lambda archived: next(x["detalhe"] for x in charts.items({"gostos": charts.tastes(  # noqa: E731
            [{"name": "Café amargo", "gosto": {"v": "odiei"}, "archived": archived}], [], [], {})}) if x["id"] == "odiados_em_uso")
        self.assertEqual((detail(False), detail(True)), ("Café amargo", "nenhum"))

    def test_three_names_in_the_pdf(self):
        """O PDF mostra dois nomes de cada grupo e diz que há mais só quando há."""
        for n, want in ((2, "Item 1, Item 2"), (3, "Item 1, Item 2…")):
            out = charts.runs_out([{"name": f"Item {k + 1}", "fim": "2026-11-01"} for k in range(n)], TODAY, lambda it: it["fim"])
            self.assertEqual(charts.to_pdf({"acaba": out})[0]["linhas"][0]["sub"], want)

    def test_the_consumption_against_the_average(self):
        """Exatamente 10% acima da média ainda é bom; mais que isso, ruim."""
        for value, want in ((11, "bom"), (12, "ruim")):
            row = {"id": "consumo_mes", "valor": value, "detalhe": "", "sinal": "neutro"}
            charts._consumption_signal([row], [{"mes": "2026-10", "consumo_mes": 10}])
            self.assertEqual(row["sinal"], want)


class Assets(unittest.TestCase):
    def depreciation(self, *assets, value=flat):
        return charts.depreciation(list(assets), lambda it: 10, TODAY, value)

    def test_which_assets_count(self):
        """Conta o bem com data e com valor, mesmo de R$ 1; sem data ou sem valor, não."""
        day = "2026-01-10"
        out = self.depreciation({"value": 1, "valueAt": day}, {"value": 500}, {"value": 0, "valueAt": day}, {"valueAt": day})
        self.assertEqual((out["n"], out["hoje"]), (1, 1))

    def test_the_months_of_the_line(self):
        """De dezembro de 2025 a novembro de 2027, com hoje no 12º ponto."""
        line = self.depreciation({"value": 100, "valueAt": "2020-01-01"})["serie"]
        self.assertEqual([line[k]["rotulo"].lower() for k in (0, 11, 23)], ["dez/25", "nov/26", "nov/27"])

    def test_a_gain_of_one_real(self):
        """Um bem que sobe R$ 1 em um ano ganha; o que fica igual, não perde nem ganha."""
        grows = lambda value, _at, _rate, d: value + (d > TODAY)  # noqa: E731
        up, same = self.depreciation({"value": 100, "valueAt": "2020-01-01"}, value=grows), self.depreciation({"value": 100, "valueAt": "2020-01-01"})
        self.assertEqual((up["sinal"], same["sinal"], up["dif"]), ("bom", "neutro", 1))

    def test_bought_on_the_last_day_of_the_month(self):
        """Comprado em 31/10: já era da casa no fim de outubro, e não no de setembro."""
        monthly = self.depreciation({"value": 900, "valueAt": "2026-10-31"})["mensal"]
        self.assertEqual(monthly, {"2026-10": {"bens_valor_hoje": 900, "bens_12_meses": 0}})


class Repair(unittest.TestCase):
    def test_whole_months(self):
        """No mesmo dia do mês, o mês fechou; um dia antes, ainda não."""
        self.assertEqual([repair.months(date(2026, 10, d), TODAY) for d in (4, 5)], [1, 0])

    def test_the_age(self):
        """Comprado hoje tem idade certa; só cadastrado, a partir de um mês justo."""
        self.assertEqual(repair.age("2026-11-04", "2026-01-01", TODAY), {"meses": 0, "certa": True, "desde": "2026-11-04"})
        self.assertEqual(repair.age("", "2026-10-04", TODAY), {"meses": 1, "certa": False, "desde": "2026-10-04"})
        self.assertIsNone(repair.age("", "2026-10-05", TODAY))

    def test_the_warranty_that_ends_today(self):
        """A garantia que acaba hoje ainda vale, a da fábrica e a do cartão; a do cartão só quando há o bilhete."""
        title = lambda **war: repair.guess(100, {"garantia": {"ate": "2026-11-04", **war}, "novo": {"valor": 1000}})["titulo"]  # noqa: E731
        self.assertEqual([title(dias=0), title(dias=0, cartao=True), title(dias=-1, cartao=True)],
                         ["acionar a garantia", "acionar a garantia do cartão", "consertar"])

    def test_half_of_its_life(self):
        """30 meses de um item que dura 5 anos é a metade justa: já pesa para trocar; 29 meses, não."""
        do = lambda months: repair.guess(600, {"novo": {"valor": 1000}, "vida": 5, "idade": {"meses": months, "certa": True}})["acao"]  # noqa: E731
        self.assertEqual([do(30), do(29)], ["trocar", "consertar"])

    def test_what_was_already_spent(self):
        """Os consertos que somam o preço de um novo ainda não passam dele; um real a mais, passam."""
        do = lambda spent: repair.guess(400, {"novo": {"valor": 1000}, "gasto": {"valor": spent}})["acao"]  # noqa: E731
        self.assertEqual([do(0), do(100), do(600), do(601)], ["consertar", "consertar", "consertar", "trocar"])


if __name__ == "__main__":
    unittest.main()
