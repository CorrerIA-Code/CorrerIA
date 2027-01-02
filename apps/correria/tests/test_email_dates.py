"""O dia e a hora escritos num e-mail (email_events.py), lidos como a pessoa leria: o mês por extenso e abreviado, em português e em inglês, o dia sem o
ano, a hora com AM e PM, e o que já passou. Os e-mails são inventados; hoje é terça, 29/12/2026."""
import unittest
from datetime import date, datetime

from tests.base import import_server

import_server()
from services import email_events as E  # noqa: E402

TODAY, NOW = date(2026, 12, 29), datetime(2026, 12, 29, 10, 0)


class TestReading(unittest.TestCase):
    def one(self, text):
        """O único dia do texto, como AAAA-MM-DD."""
        found = E.dates(text, TODAY)
        self.assertEqual(len(found), 1, (text, found))
        return found.pop().isoformat()

    def test_o_mes_de_cada_jeito(self):
        for text, day in (("Embarque: 10 jan 2027", "2027-01-10"), ("10/FEV/27", "2027-02-10"), ("10 de março de 2027", "2027-03-10"), ("1º de maio de 2027", "2027-05-01"), ("Jan 10, 2027", "2027-01-10"),
                          ("Feb 3, 2027", "2027-02-03"), ("Apr 5, 2027", "2027-04-05"), ("May 6, 2027", "2027-05-06"), ("Aug 7th, 2027", "2027-08-07"), ("Sep 8, 2027", "2027-09-08"), ("Sept 9, 2027", "2027-09-09"),
                          ("Oct 10, 2027", "2027-10-10"), ("Dec 11, 2027", "2027-12-11"), ("05/01/2027", "2027-01-05")):
            self.assertEqual(self.one(text), day, text)
        self.assertEqual(E.dates("31 fev 2027, e mais nada", TODAY), set())

    def test_o_dia_sem_o_ano_e_o_mais_perto_sem_ser_velho(self):
        for text, day in (("5 de janeiro", "2027-01-05"), ("30 dez", "2026-12-30"), ("20 de dezembro", "2026-12-20"), ("30 de outubro", "2026-10-30"), ("29 de outubro", "2027-10-29")):
            self.assertEqual(self.one(text), day, text)

    def test_a_hora_de_cada_jeito(self):
        for text, hour in (("às 14:30", "14:30"), ("às 14h30", "14:30"), ("às 14 horas", "14:00"), ("às 9h", "09:00"), ("2:30 PM", "14:30"), ("1:00 pm", "13:00"), ("11:59 p.m", "23:59"), ("12:15 PM", "12:15"),
                           ("12:05 AM", "00:05"), ("9:40 am", "09:40"), ("às 12:30", "12:30"), ("às 7:05", "07:05"), ("23:59", "23:59"), ("00:00", "00:00")):
            self.assertEqual(E.hour_list(text), {hour}, text)
        for text in ("24:00", "13:60", "10:30:99:1", "R$ 12,30"):
            self.assertEqual(E.hour_list(text), set(), text)


class TestChecks(unittest.TestCase):
    TEXT = "Consulta confirmada para {day} às {hour}, na Clínica Boa Vista. Retorno em 15/02/2027."

    def check(self, said, hour="10:30", written=None, **more):
        text = self.TEXT.format(day=f"{(written or said)[8:]}/{(written or said)[5:7]}/{(written or said)[:4]}", hour=hour)
        return E.checks({"tipo": "compromisso", "titulo": "Consulta", "data": said, "hora": hour, "local": "", "outra": "", **more}, text, "Confirmação", NOW)

    def test_o_que_ja_passou_nao_vira_pergunta(self):
        for day, hour, asks in (("2026-12-29", "10:00", False), ("2026-12-29", "10:01", True), ("2026-12-29", "09:59", False), ("2026-12-28", "18:00", False), ("2026-12-30", "08:00", True)):
            self.assertIs(self.check(day, hour) is not None, asks, (day, hour))
        self.assertEqual([self.check(day) is not None for day in ("2028-12-28", "2028-12-29")], [True, False], "até dois anos à frente")

    def test_so_vale_o_dia_e_a_hora_escritos(self):
        self.assertIsNone(self.check("2027-01-06", written="2027-01-05"), "o dia que não está no e-mail")
        self.assertEqual(self.check("2026-01-05", written="2027-01-05")["data"], "2027-01-05", "o ano errado, com o mesmo dia e mês: vale o escrito")
        it = self.check("2027-01-05", hora="11:00", local="Clínica Boa Vista", outra="2027-02-15")
        self.assertEqual((it["hora"], it["local"], it["outra"]), ("", "Clínica Boa Vista", "2027-02-15"), "a hora que não está escrita fica vazia")
        self.assertEqual((self.check("2027-01-05", local="Hospital da Lua")["local"], self.check("2027-01-05", outra="2027-01-05")["outra"]), ("", ""))


if __name__ == "__main__":
    unittest.main()
