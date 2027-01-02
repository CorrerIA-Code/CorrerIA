"""Os quadros do voo e dos limites das integrações (board/flights.py) minuto a minuto: quanto falta, o que já passou, o atraso, a rota incompleta, e a conta que fica vermelha a partir de 80%. Voos e cidades inventados."""
import json
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests.base import import_server

import_server()
from board import flights as F  # noqa: E402

NOW = datetime(2026, 12, 25, 10, 0)


def flight(code="XX100", day="2026-12-25", note="", leaves=None, lands=None, **status):
    """Um voo que sai daqui a tantos minutos."""
    when = lambda m: (NOW + timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    st = {**({"partida_prev": when(leaves)} if leaves is not None else {}), **({"chegada_prev": when(lands)} if lands is not None else {}), **status}
    return {"codigo": code, "data": day, "nota": note, "status": st}


class TheFlight(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(F.tables, "airport_city", {"AAA": "Aurora", "BBB": "Brisa"}.get)
        p.start()
        self.addCleanup(p.stop)

    def rows(self, *flights, **k):
        return F._flight(json.dumps({"voos": list(flights), **k}), NOW)

    def one(self, **k):
        (row,) = self.rows(flight(**k))
        return row

    def left(self, **k):
        row = self.one(**k)
        return row["voo"]["falta"], row.get("tom")

    def test_how_long(self):
        self.assertEqual([F._minutes_left(m) for m in (-5, 0, 0.4, 1, 59, 60, 61, 1439, 1440, 2880)], ["Agora", "Agora", "Agora", "Em 1 min", "Em 59 min", "Em 1h", "Em 1h 01min", "Em 23h 59min", "Amanhã", "Faltam 2 dias"])

    def test_until_it_leaves(self):
        """Nas últimas 24 horas, em horas e com a cor de hoje; antes disso, em dias; passou da hora, está embarcando."""
        for leaves, says in ((-1, ("Embarcando", "hoje")), (0, ("Agora", "hoje")), (1, ("Em 1 min", "hoje")), (1439, ("Em 23h 59min", "hoje")), (1440, ("Amanhã · 10:00", "hoje")), (1441, ("Amanhã · 10:01", None)), (1470, ("Amanhã · 10:30", None)), (2880, ("Faltam 2 dias", None)), (4 * 1440, ("Faltam 4 dias", None))):
            self.assertEqual(self.left(leaves=leaves, day="2026-12-26"), says, leaves)

    def test_the_delay(self):
        """A partir de dez minutos é um atraso, e vai em vermelho."""
        for delay, leaves, says, status in ((9, 30, ("Em 30 min", "hoje"), "Programado"), (10, 30, ("Em 30 min", "atrasado"), "Atrasado 10 min"), (9, -5, ("Embarcando", "hoje"), "Programado"), (10, -5, ("Atrasado 10 min", "atrasado"), "Atrasado 10 min"), (11, -5, ("Atrasado 11 min", "atrasado"), "Atrasado 11 min")):
            row = self.one(leaves=leaves, atraso_min=delay)
            self.assertEqual(((row["voo"]["falta"], row.get("tom")), row["voo"]["situacao"]), (says, status), (delay, leaves))

    def test_in_the_air(self):
        """No ar, quanto falta para pousar; sem a hora, ou com ela já passada, «Em voo»."""
        for lands, says in ((90, "Pouso em 1h 30min"), (0, "Em voo"), (-10, "Em voo"), (None, "Em voo")):
            row = self.one(lands=lands, situacao="active")
            self.assertEqual((row["voo"]["falta"], row["voo"]["situacao"], row["tom"]), (says, "Em voo", "hoje"), lands)
        for situation, says in (("landed", ("Pousou", "hoje")), ("cancelled", ("Cancelado", "atrasado")), ("diverted", ("Desviado", "atrasado"))):
            self.assertEqual(self.left(situacao=situation, leaves=30), says)
        self.assertEqual(self.one(situacao="x", situacao_txt="No portão")["voo"]["situacao"], "No portão")

    def test_only_the_day(self):
        """Sem a hora, vale o dia; um dia que não se entende não vira uma conta."""
        for day, says in (("2026-12-24", ("Passou", None)), ("2026-12-25", ("É hoje", "hoje")), ("2026-12-26", ("Amanhã", "hoje")), ("2026-12-27", ("Faltam 2 dias", None)), ("2026-12-3", ("Acompanhado", None)), ("25/12/2026", ("Acompanhado", None)), ("", ("Acompanhado", None))):
            row = self.one(day=day)
            self.assertEqual(((row["voo"]["falta"], row.get("tom")), row["voo"]["data"]), (says, f"{day[8:]}/12" if len(day) == 10 and day[4] == "-" else ""), day)
        self.assertEqual(self.left(day="", situacao_txt="Na pista"), ("Na pista", None))

    def test_which_ones_are_shown(self):
        """O de anteontem sai, a não ser que ainda voe; o de ontem fica até pousar."""
        for day, situation, shown in (("2026-12-23", "scheduled", 0), ("2026-12-23", "active", 1), ("2026-12-24", "scheduled", 1), ("2026-12-24", "landed", 0), ("2026-12-25", "landed", 1), ("", "landed", 1)):
            rows = [r for r in self.rows(flight(day=day, situacao=situation)) if "voo" in r]
            self.assertEqual(len(rows), shown, (day, situation))
        self.assertEqual(len([r for r in self.rows(5, {"data": "2026-12-25"}, flight()) if "voo" in r]), 1)
        for bad in (None, "", "{}", '{"voos": 5}', "texto"):
            self.assertEqual(F._flight(bad, NOW), [])
        self.assertNotEqual(self.rows(), self.rows(tem_chave=True))

    def test_the_order(self):
        """O que voa antes de todos; depois pelo dia, pela hora e pelo código. O que não tem hora, depois dos que têm."""
        rows = self.rows(flight("E", "2026-12-26", leaves=1500), flight("D", "2026-12-25"), flight("C", "2026-12-25", leaves=300), flight("B", "2026-12-25", leaves=200), flight("A", "2026-12-25", leaves=300), flight("F", "2026-12-27", situacao="active"), flight("G", None))
        self.assertEqual([r["voo"]["codigo"] for r in rows], ["F", "G", "B", "A", "C", "D", "E"])

    def test_the_route(self):
        """A rota inteira, ou o que se sabe dela; com o nome da cidade para onde vai, o portão e o terminal."""
        for status, title, value, small in (({"origem": "AAA", "destino": "BBB"}, "AAA → BBB", "AAA → BBB (Brisa)", "Brisa"), ({"destino": "BBB"}, "BBB", "BBB (Brisa)", "Brisa"), ({"origem": "AAA"}, "AAA", "AAA", "25/12"), ({"origem": "AAA", "destino": "ZZZ"}, "AAA → ZZZ", "AAA → ZZZ", "25/12"), ({}, "XX100", None, "25/12")):
            row = self.one(**status)
            self.assertEqual((row["cartao"]["titulo"], row["valor"], row["cartao"]["pequeno"]), (title, " · ".join(x for x in ("É hoje", value, "25/12") if x), small), status)
        row = self.one(leaves=60, origem="aaa", destino="bbb", portao_partida=" 7 ", terminal_partida=2, note=" Férias ")
        self.assertEqual((row["nome"], row["valor"], row["voo"]["terminal"]), ("XX100 · Férias", "Em 1h · AAA → BBB (Brisa) · 11:00 · Portão 7", "2"))
        self.assertEqual((self.one()["nome"], self.one()["voo"]["terminal"], self.one()["voo"]["nota"]), ("XX100", "", ""))


class TheLimits(unittest.TestCase):
    def rows(self, *apis, app="GerencIA"):
        return F._quotas([{"app": app, "apis": list(apis)}])

    def test_near_the_limit(self):
        """A partir de 80%, ou sem nenhuma sobra; e a porcentagem é a do que já se usou."""
        for used, limit, left, near, big in ((79, 100, None, False, "79%"), (80, 100, None, True, "80%"), (10, 100, 0, True, "10%"), (10, 100, 1, False, "10%"), (150, 100, None, True, "100%"), (1, 3, None, False, "33%"), (1, 1, None, True, "100%")):
            head, row = self.rows({"nome": "Busca", "periodo": "dia", "usadas": used, "limite": limit, "restam": left})
            self.assertEqual((row.get("tom") == "atrasado", row["cartao"]["grande"], head.get("tom") == "atrasado"), (near, big, near), (used, limit, left))

    def test_without_a_limit(self):
        for used, limit, says in ((1, None, "1 consulta hoje"), (2, None, "2 consultas hoje"), (5, 0, "5 consultas hoje"), (None, None, "Sem consulta ainda")):
            self.assertEqual(self.rows({"nome": "Busca", "periodo": "dia", "usadas": used, "limite": limit})[1]["valor"], says)

    def test_what_is_not_a_limit(self):
        self.assertEqual([r["nome"] for r in F._quotas([5, {"app": "GerencIA", "apis": [5, {"usadas": 1}, {"nome": "Busca", "usadas": 1}]}, {"apis": 5}])][1:], ["Busca · GerencIA"])


if __name__ == "__main__":
    unittest.main()
