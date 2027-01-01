"""Os quatro avisos do OdisseIA no celular (o que sai hoje, o que entrou num streaming, o que vai sair dele e a continuação de uma saga): cada pessoa só
com o que é dela ou de todos, nunca um aviso vazio, e na janela de duas horas depois do Horário. Tudo inventado (Ana, Beto e Carla); hoje é 24/11/2026."""
import os
import unittest
import unittest.mock as mock
from datetime import datetime

from tests import test_leaving_soon as SA
from tests.support import S

TODAY, ANA, BETO, CARLA = SA.TODAY, SA.ANA, SA.BETO, "person.carla"
EVERYONE = [ANA, BETO, CARLA]
PEOPLE = [{"id": ANA, "nome": "Ana", "user_id": "u-ana", "celulares": ["cel_ana", "tablet_ana"]}, {"id": BETO, "nome": "Beto", "user_id": "u-beto", "celulares": ["cel_beto"]},
          {"id": CARLA, "nome": "Carla", "user_id": "u-carla", "celulares": ["cel_carla"]}]


def at(time, day=TODAY):
    return datetime.fromisoformat(f"{day}T{time}:00")


class Base(SA.Base):
    def setUp(self):
        super().setUp()
        for file in (S.ENTERED_FILE, S.RELEASES_DATES_FILE, S.SAGAS_FILE):
            if os.path.exists(file):
                os.remove(file)
        self.gone = []

        def submit(phones, text, _tag, **_k):
            self.gone.append((list(phones), text["title"], text["message"].split("\n")))
            return len(phones)
        for name, value in (("people_list", lambda: PEOPLE), ("submit", submit)):
            p = mock.patch.object(S.NOTICES, name, value)
            p.start()
            self.addCleanup(p.stop)

    def rows(self):
        """{o primeiro celular de cada um: as linhas do aviso}, e a lista zera."""
        out, self.gone = {phones[0]: rows for phones, _title, rows in self.gone}, []
        return out

    def window(self, send):
        """Com o Horário às 10:30: em quais destas horas o aviso sai."""
        out = []
        for time in ("00:10", "10:29", "10:30", "12:29", "12:30"):
            send(time)
            if self.gone:
                out.append(time)
            self.gone = []
        return out


class LeavesToday(Base):
    def test_cada_um_com_o_dele_e_ninguem_com_um_aviso_vazio(self):
        films = (SA.tit(1, "filme", "Da Ana", data=TODAY, quem=[ANA]), SA.tit(2, "jogo", "Do Beto", data=TODAY, quem=[BETO]))
        self.home(*films, sai_aviso=True, sai_para=EVERYONE, quem=True)
        self.assertEqual(S.leave_return(at("10:00")), 3, "os dois aparelhos da Ana e o do Beto")
        self.assertEqual(self.rows(), {"cel_ana": ["Da Ana: estreia do filme"], "cel_beto": ["Do Beto: lançamento do jogo"]}, "para a Carla não há nada: nenhum aviso")

    def test_ate_sete_linhas_cabem_e_com_oito_as_ultimas_viram_a_conta(self):
        texts = {"Filme {}: estreia do filme": lambda n: S.leaves_text([(f"Filme {i}", "filme", "") for i in range(1, n + 1)]),
                 "Filme {}: Netflix": lambda n: S.entered_text([(f"Filme {i}", ["Netflix"]) for i in range(1, n + 1)])}
        for row, text in texts.items():
            self.assertEqual([text(n)["message"].split("\n")[5:] for n in (7, 8)], [[row.format(6), row.format(7)], [row.format(6), "e mais 2"]])


class Entered(Base):
    def item_list(self, **settings):
        self.home(SA.tit(1, "filme", "Da Ana", quem=[ANA]), SA.tit(2, "filme", "De todos"), SA.tit(3, "filme", "Do Beto", quem=[BETO]),
                  **{"ser_aviso": True, "ser_para": EVERYONE, "quem": True, "servicos": {"Netflix": True}, **settings})
        S.entered_back(at("08:00"))
        d = S.read()
        for t in d["titulos"][:1]:
            t["onde"] = {"assinatura": ["Netflix"], "gratis": [], "alugar": [], "comprar": [], "link": ""}
        S.save_titles(d)

    def test_cada_um_com_o_dele(self):
        self.item_list()
        self.assertEqual(S.entered_back(at("10:00")), 2)
        self.assertEqual(self.rows(), {"cel_ana": ["Da Ana: Netflix"]})

    def test_a_janela_depois_do_horario(self):
        self.item_list(ser_hora="10:30")

        def send(time):
            kept = S.entered_read()
            S.entered_back(at(time))
            S._write_json(S.ENTERED_FILE, kept)  # a mesma fila em cada hora
        self.assertEqual(self.window(send), ["10:30", "12:29"])


class LeavesTheStreaming(Base):
    def setUp(self):
        super().setUp()
        d = self.home(SA.tit(1, "filme", "Da Ana", quem=[ANA]), SA.tit(2, "filme", "De todos"), SA.tit(3, "filme", "Em oito dias"), ser_saida=True, ser_para=[ANA, BETO], ser_hora="10:30", quem=True)
        days = dict(zip([t["id"] for t in d["titulos"]], ("2026-12-01", "2026-11-26", "2026-12-02")))
        p = mock.patch.object(S, "list_exits", return_value={i: {"dia": day, "onde": "Netflix"} for i, day in days.items()})
        p.start()
        self.addCleanup(p.stop)

    def test_o_que_sai_em_sete_dias_para_cada_um(self):
        self.assertEqual(S.exits_notify(S.read(), at("10:30")), 3)
        self.assertEqual(self.rows(), {"cel_ana": ["De todos: Netflix, 26/11", "Da Ana: Netflix, 01/12"], "cel_beto": ["De todos: Netflix, 26/11"]}, "o que sai antes, primeiro")
        self.assertEqual([S.exits_notify(S.read(), at("10:30", f"2026-11-{day}")) for day in (25, 30)], [0, 0], "uma vez por semana")
        self.assertGreater(S.exits_notify(S.read(), at("10:30", "2026-12-01")), 0)

    def test_a_janela_depois_do_horario(self):
        def send(time):
            S.exits_notify(S.read(), at(time))
            os.path.exists(S.RELEASES_DATES_FILE) and os.remove(S.RELEASES_DATES_FILE)
        self.assertEqual(self.window(send), ["10:30", "12:29"])


class NextPart(Base):
    def setUp(self):
        super().setUp()
        saga = {"colecao": {"id": 7, "nome": "A Saga", "capa": ""}, "data": "2020-01-01", "situacao": "visto"}
        other = {**saga, "colecao": {"id": 8, "nome": "Outra", "capa": ""}}
        self.home(SA.tit(1, "filme", "Um", tmdb=101, quem=[ANA], **saga), SA.tit(2, "filme", "Um da outra", tmdb=201, **other), sagas=True, sai_aviso=True, sai_para=EVERYONE, sai_hora="10:30", quem=True)

        def part(n, day):
            return {"id": n, "nome": f"Parte {n}", "data": day, "capa": ""}
        self.m = {"avisados": {}, "colecoes": {"filme:7": {"em": "x", "nome": "A Saga", "itens": [part(101, "2020-01-01"), part(102, TODAY), part(103, "2026-11-23")]},
                                               "filme:8": {"em": "x", "nome": "Outra", "itens": [part(201, "2020-01-01"), part(202, "2027-03-12")]}}}

    def test_a_quem_viu_e_o_que_ainda_vai_sair(self):
        self.assertEqual(S.sagas_notify(S.read(), self.m, at("10:30")), 4)
        later = "Parte 202: sai em 12/03/2027"
        self.assertEqual(self.rows(), {"cel_ana": ["Parte 102: sai hoje", later], "cel_beto": [later], "cel_carla": [later]}, "a que saiu ontem não vai")
        self.assertEqual(S.sagas_notify(S.read(), self.m, at("10:40")), 0, "uma vez cada")

    def test_a_janela_depois_do_horario(self):
        self.assertEqual(self.window(lambda time: S.sagas_notify(S.read(), dict(self.m, avisados={}), at(time))), ["10:30", "12:29"])


if __name__ == "__main__":
    unittest.main()
