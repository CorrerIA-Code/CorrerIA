"""O Salário por hora, os financiamentos e a Páscoa no limite de cada conta. Números feitos à mão."""
import unittest
from datetime import date, datetime

from tests.base import import_server
S = import_server()
from services import financing, hourly_salary  # noqa: E402
from shared import holidays  # noqa: E402

TODAY = date(2026, 6, 19)


def home(*hours, **settings):
    """O salário da Ana, todo dia 5, a R$ 50 por hora. hours: (o dia, as horas, e o resto da linha)."""
    return {"ajustes": {"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 200, **settings}, "lancamentos": [],
            "horas": [{"id": f"h{k}", "data": day, "horas": h, **(more[0] if more else {})} for k, (day, h, *more) in enumerate(hours)],
            "recorrencias": [{"id": "r-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 10000, "dia": 5, "inicio": "2026-01"}]}


def loan(**more):
    return financing.clear([{"id": "f", "nome": "Carro", "tipo": "carro", "valor": 1200, "juros": 0, "juros_em": "mes", "vezes": 12, "primeira": "2026-07-10", **more}])[0]


def values(f):
    return [p["valor"] for p in financing.installments(f)[1]]


class TheHours(unittest.TestCase):
    def test_how_they_are_written(self):
        self.assertEqual([hourly_salary.fmt_h(h) for h in (0.25, 0.5)], ["0,3", "0,5"])
        self.assertEqual([hourly_salary.pause_txt(n) for n in (121, 361)], ["2h01", "6h01"])

    def test_a_day_without_a_pause_keeps_its_times(self):
        r = hourly_salary.clear_hour_entries([{"id": "h1", "data": "2026-06-02", "horas": 6, "ini": "08:00", "fim": "14:00", "pausa": 0}])
        self.assertEqual((r[0]["ini"], r[0]["fim"], r[0]["pausa"]), ("08:00", "14:00", 0))

    def test_the_notice_waits_for_the_chosen_hour(self):
        friday = lambda hour: datetime(2026, 6, 19, hour, 0)  # noqa: E731
        self.assertEqual([hourly_salary.is_time_to_notify({"hora_aviso_hora": "20:00"}, friday(h)) for h in (19, 20)], [False, True])

    def test_the_first_hour_already_counts(self):
        """Uma hora em maio vira R$ 50 no salário de junho, e uma em junho aparece na observação do de julho."""
        d = home(("2026-05-29", 1), ("2026-06-01", 1))
        self.assertTrue(hourly_salary.apply(d, TODAY, lambda: "novo"))
        june = next(l for l in d["lancamentos"] if l["competencia"] == "2026-06")
        self.assertEqual((june["valor"], june["obs"]), (50, "Horas: maio, 1 h"))
        self.assertTrue(hourly_salary.forecast_obs({"mes": "2026-06", "fonte": "estimativa", "horas": 1, "previsao": 200}).startswith("Horas: junho, 1 h até agora"))

    def test_a_new_rate_reaches_the_months_already_there(self):
        d = home(("2026-05-29", 10))
        hourly_salary.apply(d, TODAY, lambda: "novo")
        d["ajustes"]["hora_valor"] = 60
        self.assertTrue(hourly_salary.apply(d, TODAY, lambda: "outro"), "as horas e a observação são as mesmas, e o valor não")
        self.assertEqual([l["valor"] for l in d["lancamentos"] if l["competencia"] == "2026-06"], [600])

    def test_two_shifts_in_the_order_they_happened(self):
        d = home(("2026-06-02", 4, {"ini": "14:00", "fim": "18:00", "pausa": 0}), ("2026-06-02", 3, {"ini": "08:00", "fim": "11:00", "pausa": 0}))
        self.assertEqual([x[1] for x in hourly_salary.time_log(d, TODAY)[0]["linhas"]], ["08:00 às 11:00", "14:00 às 18:00"])


class TheLoans(unittest.TestCase):
    def test_a_single_installment(self):
        self.assertEqual(values(loan(vezes=1)), [1200])
        self.assertEqual(values(loan(banco={"valor": 100, "faltam": 1, "data": "2026-07-15"})), [100])
        self.assertNotIn("banco", loan(banco={"valor": 0, "faltam": 3, "data": "2026-07-15"}))

    def test_the_installment_of_the_day_the_bank_informed_is_paid(self):
        before, left = financing.installments(loan(banco={"valor": 1100, "faltam": 11, "data": "2026-07-10"}))
        self.assertEqual((before, left[0]["data"], len(left)), (1, "2026-08-10", 11))

    def test_it_ends_when_nothing_is_left(self):
        """Cinco centavos em dez vezes são cinco parcelas de um centavo, e nenhuma de zero."""
        self.assertEqual(values(loan(valor=0.05, vezes=10)), [0.01] * 5)

    def test_high_interest_still_takes_the_two_payments(self):
        """R$ 100 a 30% ao mês em duas vezes: 100 × 0,3 ÷ (1 − 1/1,69) = R$ 73,48."""
        self.assertEqual(values(loan(valor=100, juros=30, vezes=2)), [73.48, 73.48])

    def test_what_is_paid_early_on_the_day_comes_after_the_installment(self):
        """R$ 1.000 a 10% em duas vezes, R$ 576,19 cada; R$ 200 no dia da primeira: o juro dela é sobre os R$ 1.000."""
        ps = financing.installments(loan(valor=1000, juros=10, vezes=2, extras=[{"data": "2026-07-10", "valor": 200, "corta": "parcelas"}]))[1]
        self.assertEqual([(p["juros"], p["saldo"]) for p in ps], [(100, 1000), (32.38, 323.81)])

    def test_first_fewer_and_then_smaller_installments(self):
        """R$ 1.200 em 12: antecipar R$ 600 deixa 6 de R$ 100; mais R$ 100 no valor deixa 6 de R$ 83,33."""
        early = [{"data": "2026-07-01", "valor": 600, "corta": "parcelas"}, {"data": "2026-07-02", "valor": 100, "corta": "valor"}]
        for sac in (False, True):
            self.assertEqual(values(loan(sac=sac, extras=early)), [83.33] * 5 + [83.35])


class TheEaster(unittest.TestCase):
    def test_the_days_everyone_knows(self):
        days = ("1981-04-19", "2008-03-23", "2011-04-24", "2021-04-04", "2025-04-20", "2026-04-05", "2038-04-25", "2049-04-18", "2076-04-19", "2100-03-28")
        self.assertEqual([holidays.easter(int(d[:4])).isoformat() for d in days], list(days))
