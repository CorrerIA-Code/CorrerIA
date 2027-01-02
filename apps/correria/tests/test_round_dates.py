"""Quando uma ronda está atrasada (round_steps.py): os dias contados à mão, na virada do mês e do ano, o cômodo que nunca teve, a ronda sem cômodo, o pular a
que vence hoje, e as frases do aviso (notices.py). Tudo inventado."""
import unittest
import unittest.mock as mock
from datetime import datetime

from tests.base import import_server

S = import_server()
from data import store  # noqa: E402
from services import config, notices, round_steps  # noqa: E402

NOW = datetime(2026, 12, 31, 8, 0)
HOME = {"id": "casa", "nome": "Ronda da casa", "onde": ["Sala", "Cozinha", "Quarto"]}
MONTH = {"id": "mes", "nome": "Ronda do mês", "sem_onde": True}


class Base(unittest.TestCase):
    def house(self, history, limits, jumps=None):
        self.jumps = jumps or {}
        rows = [{"ronda": rid, "onde": where, "em": at} for rid, where, at in history]
        for target, name, value in ((round_steps, "rounds_history", lambda: rows), (config, "load_config", lambda: {"ronda_prazos": limits}), (store, "read_json", lambda _file: self.jumps),
                                    (store, "write_file", lambda _file, d: setattr(self, "jumps", d))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def late(self, *rounds, now=NOW):
        return [(x["ronda"], x["onde"], x["dias"]) for x in round_steps.all_late(list(rounds), now)]


class TestLate(Base):
    def test_trinta_dias_ainda_e_em_dia_e_trinta_e_um_ja_e_atrasada(self):
        # de 1/12 às 23:59 a 31/12 às 8:00 são 30 dias do calendário
        self.house([("casa", "Sala", "2026-12-01T23:59:00"), ("casa", "Cozinha", "2026-11-30T07:00:00"), ("casa", "Quarto", "2026-10-02T10:00:00"), ("casa", "Quarto", "2026-12-30T10:00:00"),
                    ("compras", "Sala", "2026-01-01T10:00:00")], {"casa": 30})
        self.assertEqual(self.late(HOME), [("casa", "Cozinha", 31)], "vale a última vez de cada cômodo, e só desta ronda")
        self.assertEqual(self.late(HOME, now=datetime(2027, 1, 1, 0, 5)), [("casa", "Sala", 31), ("casa", "Cozinha", 32)], "passou da meia-noite do ano")
        self.assertEqual([(x["onde"], x["dias"], x["atrasada"]) for x in round_steps.rounds_with_due_date([HOME], NOW)], [("Sala", 30, False), ("Cozinha", 31, True), ("Quarto", 1, False)])

    def test_o_comodo_que_nunca_teve_so_conta_depois_da_primeira(self):
        self.house([], {"casa": 30, "mes": 30})
        self.assertEqual(self.late(HOME, MONTH), [("mes", "", None)], "a sem cômodo avisa também quando nunca foi feita")
        self.house([("casa", "Sala", "2026-12-30T10:00:00")], {"casa": 30, "mes": 0})
        self.assertEqual(self.late(HOME, MONTH), [("casa", "Cozinha", None), ("casa", "Quarto", None)], "sem prazo, a do mês não conta")

    def test_a_ronda_sem_comodo_vale_a_ultima_vez(self):
        self.house([("mes", "", "2026-11-01T10:00:00"), ("mes", "", "2026-12-24T10:00:00"), ("mes", "", "2026-12-02T10:00:00")], {"mes": 7})
        self.assertEqual((self.late(MONTH), self.late(MONTH, now=datetime(2027, 1, 1))), ([], [("mes", "", 8)]))


class TestSkip(Base):
    def test_pular_so_a_que_vence_hoje_e_o_prazo_recomeca(self):
        self.house([("casa", "Sala", "2026-12-01T10:00:00"), ("casa", "Cozinha", "2026-11-30T10:00:00"), ("casa", "Quarto", "2026-12-02T10:00:00")], {"casa": 30}, {"casa": {"Porão": "2025-11-01T08:00:00"}, "mes": {"": "ontem"}})
        r = round_steps.skip_round({"ronda": "casa", "onde": ["Sala", "Cozinha", "Quarto"]}, NOW)
        self.assertEqual((r["pulados"], r["volta"]), (["Sala"], 30), "a Cozinha venceu ontem, e o Quarto vence amanhã")
        self.assertEqual(self.jumps["casa"], {"Sala": "2026-12-31T08:00:00"}, "o pulo de mais de 400 dias saiu")
        self.assertEqual(self.late(HOME, now=datetime(2027, 1, 30, 9)), [("casa", "Cozinha", 61), ("casa", "Quarto", 59)])
        self.assertEqual(self.late(HOME, now=datetime(2027, 1, 31, 9))[0], ("casa", "Sala", 31), "trinta dias depois do pulo")
        for body, error in (({"ronda": "casa", "onde": ["Cozinha"]}, "não vence hoje"), ({"ronda": "mes"}, "não tem prazo"), ({"ronda": "nada"}, "não tem prazo")):
            with self.assertRaisesRegex(ValueError, error):
                round_steps.skip_round(body, NOW)

    def test_feita_depois_do_pulo_vale_a_feita(self):
        self.house([("casa", "Sala", "2026-12-28T10:00:00")], {"casa": 2}, {"casa": {"Sala": "2026-12-20T08:00:00"}})
        self.assertEqual(self.late({**HOME, "onde": ["Sala"]}), [("casa", "Sala", 3)])


class TestWords(Base):
    def row(self, where, days, rid="casa", name="Ronda da casa", limit=30):
        return {"ronda": rid, "nome": name, "onde": where, "dias": days, "prazo": limit}

    def test_as_frases_do_aviso(self):
        one, two = self.row("Sala", 31), self.row("Cozinha", 45)
        month = self.row("", 40, "mes", "Ronda do mês", 35)
        self.assertEqual(notices.notice_text([one]), "Sala está sem ronda há mais de 30 dias.")
        self.assertEqual(notices.notice_text([one, month, two]), "2 cômodos estão sem ronda há mais de 30 dias: Sala, Cozinha. Ronda do mês: sem fazer há mais de 35 dias.")
        self.assertEqual(notices.notice_text([dict(month, dias=None), self.row("Sala", 9, "compras", "Ronda de compras", 8)]), "Ronda do mês: ainda não foi feita. Ronda de compras: sala está sem ronda há mais de 8 dias.")
        for n, end in ((8, "Cômodo 8."), (9, "Cômodo 8…")):
            self.assertTrue(notices.notice_text([self.row(f"Cômodo {i}", 40) for i in range(1, n + 1)]).endswith(end), n)


if __name__ == "__main__":
    unittest.main()
