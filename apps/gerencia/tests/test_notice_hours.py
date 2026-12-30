"""O aviso para lançar as horas do dia (hourly_salary.py, phone_notices.py e o server.py): os ajustes limpos, o dia e o horário, uma vez por dia, só sem as horas de
hoje, Quem recebe e o Testar. O Home Assistant é de mentira; pessoas e aparelhos inventados (Ana, Beto)."""
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.test_notices import S, A, Replacing, fake_ha, fake_ws
from services import hourly_salary  # noqa: E402

SEC_19 = datetime(2026, 11, 2 + 7, 19, 0)  # segunda, 09/11/2026, 19:00


def data(**aj):
    a = {"hora_on": True, "hora_aviso": True, "hora_aviso_hora": "18:00", "hora_aviso_dias": [1, 2, 3, 4, 5], "hora_aviso_para": ["person.ana"]}
    a.update(aj)
    return {"ajustes": a, "horas": []}


class TestSettings(unittest.TestCase):
    def test_limpar(self):
        aj = {}
        hourly_salary.clean_settings(aj)
        self.assertEqual((aj["hora_aviso"], aj["hora_aviso_hora"], aj["hora_aviso_dias"]), (False, "18:00", [1, 2, 3, 4, 5]))
        aj = {"hora_aviso": True, "hora_aviso_hora": "07:30", "hora_aviso_dias": [6, 0, 6, 9, True, "1"]}
        hourly_salary.clean_settings(aj)
        self.assertEqual((aj["hora_aviso"], aj["hora_aviso_hora"], aj["hora_aviso_dias"]), (True, "07:30", [0, 6]))
        aj = {"hora_aviso": "sim", "hora_aviso_hora": "25:00", "hora_aviso_dias": []}
        hourly_salary.clean_settings(aj)
        self.assertEqual((aj["hora_aviso"], aj["hora_aviso_hora"], aj["hora_aviso_dias"]), (False, "18:00", [1, 2, 3, 4, 5]), "nenhum dia: o de sempre")

    def test_quem_recebe_e_o_padrao(self):
        d = S.normalize({"ajustes": {"hora_aviso_para": ["person.ana", "person.ana", "x y", 3]}})
        self.assertEqual(d["ajustes"]["hora_aviso_para"], ["person.ana"])
        self.assertEqual(S.normalize({})["ajustes"]["hora_aviso"], False)

    def test_dia_e_horario(self):
        aj = data()["ajustes"]
        self.assertTrue(hourly_salary.is_time_to_notify(aj, SEC_19))
        self.assertFalse(hourly_salary.is_time_to_notify(aj, SEC_19.replace(hour=17, minute=59)), "antes do horário")
        self.assertTrue(hourly_salary.is_time_to_notify(aj, SEC_19.replace(hour=18, minute=0)))
        self.assertFalse(hourly_salary.is_time_to_notify(aj, datetime(2026, 11, 8, 19, 0)), "domingo não está nos dias")
        self.assertTrue(hourly_salary.is_time_to_notify(dict(aj, hora_aviso_dias=[0]), datetime(2026, 11, 8, 19, 0)))

    def test_falta_hoje(self):
        self.assertTrue(hourly_salary.left_today({"horas": [{"data": "2026-11-06", "horas": 8}]}, "2026-11-09"))
        self.assertFalse(hourly_salary.left_today({"horas": [{"data": "2026-11-09", "horas": 8}]}, "2026-11-09"))
        self.assertTrue(hourly_salary.left_today({}, "2026-11-09"))


class TestNotify(unittest.TestCase):
    def setUp(self):
        self.sent = []
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None), TOKEN="t",
               NOTICE_HOURS_FILE=os.path.join(os.path.dirname(os.environ["GERENCIA_DATA"]), "horas_aviso_teste.json"))
        self.addCleanup(lambda: os.path.exists(S.NOTICE_HOURS_FILE) and os.remove(S.NOTICE_HOURS_FILE))

    def test_avisa_uma_vez_no_dia(self):
        self.assertEqual(S.notice_hours_turn(data(), SEC_19), 2, "os dois celulares da Ana")
        env = self.sent[0][1]
        self.assertEqual((env["title"], env["message"]), ("GerencIA · 🕒 Horas de hoje", "Faltam as horas de hoje. Toque para lançar."))
        self.assertEqual((env["data"]["tag"], env["data"]["group"]), ("gerencia-horas", "gerencia-horas"))
        self.assertEqual(S.notice_hours_turn(data(), SEC_19.replace(hour=20)), 0, "uma vez por dia")
        self.assertEqual(S.notice_hours_turn(data(), SEC_19.replace(day=10)), 2, "no outro dia, de novo")
        with mock.patch.object(S.TIP_NOTICES, "submit", return_value=1) as env2:
            S.notice_hours_turn(data(), SEC_19.replace(day=11))
        self.assertEqual(env2.call_args.kwargs["full_path"], "/horas", "o toque abre o Horas trabalhadas")

    def test_com_as_horas_lancadas_nao_avisa(self):
        d = data()
        d["horas"] = [{"id": "h1", "data": "2026-11-09", "horas": 8}]
        self.assertEqual(S.notice_hours_turn(d, SEC_19), 0)
        self.assertEqual(self.sent, [])
        d["horas"] = []
        self.assertEqual(S.notice_hours_turn(d, SEC_19.replace(hour=21)), 0, "o dia ficou anotado")

    def test_desligado_fora_do_horario_ou_sem_ninguem(self):
        for d, now in ((data(hora_aviso=False), SEC_19), (data(hora_on=False), SEC_19), (data(hora_aviso_para=[]), SEC_19),
                         (data(), SEC_19.replace(hour=9)), (data(), datetime(2026, 11, 8, 19, 0))):
            self.assertEqual(S.notice_hours_turn(d, now), 0)
        self.assertEqual(self.sent, [])
        self.assertFalse(os.path.exists(S.NOTICE_HOURS_FILE), "nada anotado: avisa quando chegar a hora")

    def test_sem_celular_ou_sem_ver_as_pessoas(self):
        self.assertEqual(S.notice_hours_turn(data(hora_aviso_para=["person.beto"]), SEC_19), 0, "o Beto não tem celular")
        os.remove(S.NOTICE_HOURS_FILE)
        with mock.patch.object(S, "_phones_of", side_effect=RuntimeError("caiu")):
            self.assertEqual(S.notice_hours_turn(data(), SEC_19), 0)
        self.assertFalse(os.path.exists(S.NOTICE_HOURS_FILE), "tenta de novo na próxima volta")

    def test_o_home_assistant_recusou_tenta_de_novo_no_mesmo_dia(self):
        S._hours_refusal["ate"] = None
        self.addCleanup(S._hours_refusal.update, ate=None)
        with mock.patch.object(S.TIP_NOTICES, "submit", return_value=0) as env:
            self.assertEqual(S.notice_hours_turn(data(), SEC_19), 0)
            self.assertFalse(os.path.exists(S.NOTICE_HOURS_FILE), "o dia não fica anotado")
            S.notice_hours_turn(data(), SEC_19.replace(minute=9))
            self.assertEqual(env.call_count, 1, "espera 10 minutos")
            S.notice_hours_turn(data(), SEC_19.replace(minute=10))
            self.assertEqual(env.call_count, 2)
        self.assertEqual(S.notice_hours_turn(data(), SEC_19.replace(minute=20)), 2, "voltou: avisa")
        self.assertEqual(S.notice_hours_turn(data(), SEC_19.replace(minute=40)), 0, "e uma vez só")

    def test_testar(self):
        self.assertEqual(S.testar_aviso("u-ana", "horas"), {"enviados": 2})
        env = self.sent[-1][1]
        self.assertEqual((env["data"]["tag"], env["message"]), ("gerencia-horas-teste", "Faltam as horas de hoje. Toque para lançar."))
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(failure={"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None))
        with self.assertRaisesRegex(ValueError, "não chegou"):
            S.testar_aviso("u-ana", "horas")


if __name__ == "__main__":
    unittest.main()
