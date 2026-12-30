"""O Salário por hora (hourly_salary.py) e o O mês fecha (calc: close_cfg, end_comp, period_start, comp_ym), com as ferramentas do CorrerIA e o servidor.. Dados
inventados (Ana, Beto)."""
import json
import os
import unittest
from datetime import date, timedelta

from tests.base import import_server

S = import_server()
from services import calc, month_dates  # noqa: E402
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from services import hourly_salary  # noqa: E402
from assistant import analysis  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 12, 7)  # uma segunda; dezembro de 2026 tem 22 dias úteis (23 de segunda a sexta, menos o Natal)


def ids():
    n = iter(range(1000))
    return lambda: f"n{next(n)}"


def home(**aj):
    a = {"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 200}
    a.update(aj)
    return {"ajustes": a, "lancamentos": [], "horas": [], "categorias": calc.default_categories(),
            "recorrencias": [{"id": "r-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 1000, "dia": 5, "inicio": "2026-01",
                              "categoria": "c-salario", "conta": ""},
                             {"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 200, "dia": 3, "inicio": "2026-01"}]}


def throw_entry(day, h, i=None, obs=""):
    o = {"id": i or f"h{day}", "data": day, "horas": h}
    if obs:
        o["obs"] = obs
    return o


def call_fn(name, a, d, today=TODAY):
    return F.call_fn(name, a, d, today)


class TestHoursOf(unittest.TestCase):
    def test_como_a_pessoa_escreve(self):
        for v, h in (("6", 6), ("6,5", 6.5), ("7.5", 7.5), ("6:30", 6.5), ("6h30", 6.5), ("6h", 6), (" 7 h 30 ", 7.5), (8, 8), (7.25, 7.25),
                     ("744", 744), ("6:30min", 6.5)):
            self.assertEqual(hourly_salary.hours_of(v), h, v)

    def test_o_que_nao_vale(self):
        for v in (True, None, "0", 0, "745", "6:75", "abc", "", -2):
            self.assertIsNone(hourly_salary.hours_of(v), v)

    def test_fmt_h(self):
        self.assertEqual([hourly_salary.fmt_h(x) for x in (7.5, 172.0, 7.25, -1.25, 0)], ["7,5", "172", "7,3", "-1,3", "0"])
        # A linha diz as horas como foram lançadas (com uma casa, as 9,25 de uma pausa de 45 minutos viravam 9,3)
        self.assertEqual([hourly_salary.fmt_move(x) for x in (9.25, 9.67, 7.5, 8.0, 100, 0.1, "8", None)], ["9,25", "9,67", "7,5", "8", "100", "0,1", "8", "0"])
        self.assertEqual([hourly_salary.pause_txt(n) for n in (5, 45, 60, 75, 90, 120, 600)], ["5 min", "45 min", "1 h", "1h15", "1h30", "2 h", "10 h"])


class TestAdjustmentsAndEntries(unittest.TestCase):
    def test_config_e_limpar(self):
        self.assertEqual(hourly_salary.config({}), {"ligado": False, "fixo": "", "valor": 0, "estimativa": 160})
        aj = {"hora_on": "sim", "hora_fixo": 3, "hora_valor": -1, "hora_mes": 800}
        hourly_salary.clean_settings(aj)
        self.assertEqual(aj, {"hora_on": False, "hora_fixo": "", "hora_valor": 0, "hora_mes": 160,  # E o aviso das horas
                              "hora_aviso": False, "hora_aviso_hora": "18:00", "hora_aviso_dias": [1, 2, 3, 4, 5],
                              "hora_folgas": []})  # O Não trabalhei
        aj = {"hora_on": True, "hora_fixo": "r" * 50, "hora_valor": 52.555, "hora_mes": 180}
        hourly_salary.clean_settings(aj)
        self.assertEqual((aj["hora_fixo"], aj["hora_valor"], aj["hora_mes"]), ("r" * 40, 52.56, 180))
        aj = {"hora_valor": True, "hora_mes": False}
        hourly_salary.clean_settings(aj)
        self.assertEqual((aj["hora_valor"], aj["hora_mes"]), (0, 160))

    def test_limpar_lances(self):
        ls = hourly_salary.clear_hour_entries([throw_entry("2026-12-01", "8", obs="  projeto   azul  "), "lixo", {"id": "x", "data": "2026-13-01", "horas": 8},
                                  {"id": "x", "data": "2026-12-1", "horas": 8}, {"id": "y", "data": "2026-12-02", "horas": "nada"},
                                  {"data": "2026-12-02", "horas": 8}, {"id": "", "data": "2026-12-02", "horas": 8},
                                  {"id": "z" * 50, "data": "2026-12-03", "horas": 4, "obs": "o" * 300}])
        self.assertEqual(ls[0], {"id": "h2026-12-01", "data": "2026-12-01", "horas": 8, "obs": "projeto azul"})
        self.assertEqual((len(ls), len(ls[1]["id"]), len(ls[1]["obs"])), (2, 40, 200))
        self.assertEqual(hourly_salary.clear_hour_entries("lixo"), [])
        many = [throw_entry("2026-12-01", 1, f"i{k}") for k in range(hourly_salary.MAX_HOUR_ENTRIES + 3)]
        self.assertEqual(hourly_salary.clear_hour_entries(many)[0]["id"], "i3", "ficam as últimas")

    def test_o_horario_das_horas(self):
        # O Início, o Fim e a Pausa
        ok = dict(throw_entry("2026-12-01", 9), ini="07:30", fim="17:30", pausa=60)
        self.assertEqual(hourly_salary.clear_hour_entries([ok])[0], {"id": "h2026-12-01", "data": "2026-12-01", "horas": 9, "ini": "07:30", "fim": "17:30", "pausa": 60})
        for bad in ({"ini": "7:30", "fim": "17:30", "pausa": 60}, {"ini": "07:30", "fim": "24:00", "pausa": 60},
                     {"ini": "07:30", "fim": "17:30", "pausa": "60"}, {"ini": "07:30", "fim": "17:30", "pausa": True},
                     {"ini": "07:30", "fim": "17:30", "pausa": 601}, {"ini": "07:30", "pausa": 0}):
            self.assertNotIn("ini", hourly_salary.clear_hour_entries([dict(throw_entry("2026-12-01", 9), **bad)])[0], bad)

    def test_apontamento_do_relatorio(self):
        d = home()
        d["horas"] = [dict(throw_entry("2026-12-02", 9, "a"), ini="07:30", fim="17:30", pausa=60, obs="Projeto Azul"), throw_entry("2026-12-01", 4, "b"),
                      throw_entry("2026-11-28", 6, "c"), throw_entry("2026-10-10", 8, "d")]
        ap = hourly_salary.time_log(d, date(2026, 12, 10))
        self.assertEqual([m["mes"] for m in ap], ["novembro de 2026", "dezembro de 2026"], "o mês passado e o de hoje")
        self.assertEqual(ap[1]["linhas"], [("ter, 01/12", "", "4 h", ""), ("qua, 02/12", "07:30 às 17:30 (1 h de pausa)", "9 h", "Projeto Azul")])
        self.assertEqual((ap[1]["total"], ap[1]["salario"]), ("13 h", calc.fmt_brl(650, 0)))
        self.assertEqual(hourly_salary.time_log(home(hora_on=False), date(2026, 12, 10)), [], "sem o Salário por hora, nada")
        self.assertEqual([m["mes"] for m in hourly_salary.time_log(d, date(2027, 1, 5))], ["dezembro de 2026"], "em janeiro, o dezembro")
        self.assertEqual(hourly_salary.time_log(home(hora_valor=0) | {"horas": d["horas"]}, date(2026, 12, 10))[1]["salario"], "")


class TestMonth(unittest.TestCase):
    def test_sem_horas_a_estimativa(self):
        e = hourly_salary.state(home(), TODAY)
        self.assertEqual((e["fonte"], e["previsao"], e["projetado"], e["uteis_mes"], e["pronto"]), ("estimativa", 200, 10000, 22, True))
        self.assertEqual((e["para"], e["entra"], e["fixo_nome"]), ("2027-01", "2027-01-05", "Salário da Ana"))

    def test_a_media_dos_dias_uteis(self):
        """(sábado e domingo fora)."""
        d = home()
        d["horas"] = [throw_entry("2026-12-01", 8), throw_entry("2026-12-02", 7.5), throw_entry("2026-12-03", 8.5), throw_entry("2026-12-04", 6)]
        e = hourly_salary.state(d, TODAY)
        self.assertEqual((e["horas"], e["uteis"], e["media"], e["previsao"], e["projetado"]), (30, 4, 7.5, 165, 8250))
        d["horas"].append(throw_entry("2026-12-07", 9))
        e = hourly_salary.state(d, TODAY)
        self.assertEqual((e["horas"], e["uteis"], e["media"]), (39, 5, 7.8), "hoje conta quando já tem horas")
        self.assertEqual(hourly_salary.forecast_obs(e), "Horas: dezembro, 39 h em 5 dias úteis (7,8 h por dia) · previsão de 171,6 h em 22 dias úteis")

    def test_um_dia_util_e_o_fim_de_semana(self):
        d = home()
        d["horas"] = [throw_entry("2026-12-01", 8)]
        e = hourly_salary.state(d, date(2026, 12, 1))
        self.assertEqual((e["uteis"], e["media"], e["previsao"]), (1, 8, 176))
        self.assertIn("1 dia útil (8 h por dia)", hourly_salary.forecast_obs(e))
        # novembro de 2026 começa num domingo: horas no dia 1 não têm dia útil para a média, e a previsão fica na estimativa
        d["horas"] = [throw_entry("2026-11-01", 12)]
        e = hourly_salary.state(d, date(2026, 11, 1))
        self.assertEqual((e["fonte"], e["previsao"]), ("estimativa", 200))
        self.assertEqual(hourly_salary.forecast_obs(e), "Horas: novembro, 12 h até agora · previsão de 200 h pela estimativa")
        self.assertEqual(hourly_salary.forecast_obs(hourly_salary.state(home(), TODAY)), "Horas: dezembro, previsão de 200 h pela estimativa")
        d["horas"] = [throw_entry("2026-11-01", 250)]
        self.assertEqual(hourly_salary.state(d, date(2026, 11, 1))["previsao"], 250, "nunca menos do que já foi lançado")

    def test_o_feriado_nao_e_dia_util(self):
        """Os feriados nacionais saem dos dias úteis, como o sábado e o domingo (02/11/2026 é Finados, uma segunda; 20/11, a Consciência negra, uma
        sexta): novembro de 2026 tem 19."""
        d = home()
        d["horas"] = [throw_entry("2026-11-02", 4)]
        e = hourly_salary.state(d, date(2026, 11, 2))
        self.assertEqual((e["uteis"], e["uteis_mes"], e["fonte"], e["previsao"]), (0, 19, "estimativa", 200), "horas no feriado: sem dia útil")
        d["horas"].append(throw_entry("2026-11-03", 8))
        e = hourly_salary.state(d, date(2026, 11, 3))
        self.assertEqual((e["horas"], e["uteis"], e["media"], e["previsao"]), (12, 1, 12, 228), "as do feriado entram na média do dia útil")
        self.assertEqual(hourly_salary.workdays(2026, 11, 30), 19)
        self.assertEqual(hourly_salary.workdays(2026, 12, 31), 22)
        month_dates.HOLIDAYS = {2026: {"2026-11-03": "Feriado inventado"}}
        self.addCleanup(setattr, month_dates, "HOLIDAYS", {})
        self.assertEqual(hourly_salary.state(d, date(2026, 11, 3))["uteis"], 1, "os da BrasilAPI no lugar da conta: 02/11 conta e 03/11 não")

    def test_nao_pronto(self):
        for aj in ({"hora_on": False}, {"hora_fixo": "r-luz"}, {"hora_fixo": "nada"}, {"hora_valor": 0}):
            e = hourly_salary.state(home(**aj), TODAY)
            self.assertFalse(e["pronto"], aj)
        e = hourly_salary.state(home(hora_fixo=""), TODAY)
        self.assertEqual((e["entra"], e["fixo_nome"]), ("", ""))
        self.assertFalse(hourly_salary.apply(home(hora_on=False), TODAY, ids()))

    def test_entra_pelo_lancamento(self):
        d = home()
        d["lancamentos"] = [{"id": "l1", "tipo": "receita", "recorrencia": "r-sal", "competencia": "2027-01", "data": "2027-01-08", "valor": 1}]
        self.assertEqual(hourly_salary.state(d, TODAY)["entra"], "2027-01-08")
        d["lancamentos"][0]["pulado"] = True
        self.assertEqual(hourly_salary.state(d, TODAY)["entra"], "2027-01-05", "pulado: o dia do fixo")


class TestDaysWithoutHours(unittest.TestCase):
    """Os dias da linha dos Avisos e do número do Agora. A mesma conta na tela: tests/test_screen_number.py."""

    def days(self, today, *hour_entries, d=None, **aj):
        d = d or home(**aj)
        d["horas"] = [throw_entry(x, 8) if isinstance(x, str) else x for x in hour_entries]
        return hourly_salary.days_without_time(d, today)

    def received(self, ym, **more):
        d = home()
        d["lancamentos"] = [dict({"id": "l1", "tipo": "receita", "valor": 1, "data": ym + "-05", "recorrencia": "r-sal", "competencia": ym}, **more)]
        return d

    def test_so_os_dias_uteis_ate_ontem(self):
        self.assertEqual(self.days(TODAY, "2026-12-01", "2026-12-03"), ["2026-12-02", "2026-12-04"], "o sábado, o domingo e a segunda de hoje, fora")
        self.assertEqual(self.days(date(2026, 12, 5), "2026-12-01", "2026-12-03"), ["2026-12-02", "2026-12-04"], "a sexta já passou")
        self.assertEqual(self.days(date(2026, 12, 4), "2026-12-01", "2026-12-03"), ["2026-12-02"], "a sexta de hoje ainda não")
        self.assertEqual(self.days(TODAY, *[f"2026-12-0{n}" for n in range(1, 5)]), [])

    def test_o_feriado_fica_de_fora(self):
        self.assertEqual(self.days(date(2026, 11, 4), "2026-10-29"), ["2026-10-30", "2026-11-03"], "02/11 é Finados")
        self.assertEqual(self.days(date(2026, 12, 29), "2026-12-23", d=self.received("2026-12", pago=True)), ["2026-12-24", "2026-12-28"], "25/12, o Natal")

    def test_nunca_antes_do_primeiro_dia_com_horas(self):
        self.assertEqual(self.days(TODAY), [], "nenhuma hora lançada: nada")
        self.assertEqual(self.days(date(2026, 12, 23), "2026-12-22"), [], "quem começou ontem não abre com o mês inteiro")
        self.assertEqual(self.days(date(2026, 12, 23), "2026-12-18"), ["2026-12-21", "2026-12-22"])

    def test_o_mes_passado_enquanto_o_salario_dele_nao_entrou(self):
        only_ten = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]
        self.assertEqual(self.days(TODAY, "2026-11-26", *only_ten), ["2026-11-27", "2026-11-30"], "o salário de dezembro ainda não entrou")
        self.assertEqual(self.days(TODAY, "2026-11-26", *only_ten, d=self.received("2026-12")), ["2026-11-27", "2026-11-30"], "lançado e não recebido")
        for more in ({"pago": True}, {"pulado": True}):
            self.assertEqual(self.days(TODAY, "2026-11-26", *only_ten, d=self.received("2026-12", **more)), [], more)
        self.assertEqual(self.days(TODAY, "2026-11-26", *only_ten, d=self.received("2027-01", pago=True)), ["2026-11-27", "2026-11-30"], "o de janeiro é o das horas de dezembro")
        d = home()
        d["recorrencias"][0]["fim"] = "2026-11"
        self.assertEqual(self.days(TODAY, "2026-11-26", *only_ten, d=d), [], "o fixo acabou: não há salário por entrar")
        self.assertEqual(self.days(TODAY, "2026-10-29", *only_ten)[0], "2026-11-03", "nunca os de dois meses atrás")

    def test_as_viradas(self):
        self.assertEqual(self.days(date(2027, 1, 4), "2026-12-29"), ["2026-12-30", "2026-12-31"], "01/01 é feriado; 2 e 3, o fim de semana")
        self.assertEqual(self.days(date(2027, 3, 1), "2027-02-25"), ["2027-02-26"])
        self.assertEqual(self.days(date(2036, 3, 3), "2036-02-27"), ["2036-02-28", "2036-02-29"], "o ano bissexto")
        self.assertEqual(self.days(date(2028, 3, 1), "2028-02-25"), [], "28 e 29/02/2028 são o Carnaval")
        self.assertEqual(self.days(date(2026, 12, 1), "2026-11-27"), ["2026-11-30"])

    def test_so_ligado_e_pronto(self):
        for aj in ({"hora_on": False}, {"hora_fixo": ""}, {"hora_fixo": "r-luz"}, {"hora_valor": 0}):
            self.assertEqual(self.days(TODAY, "2026-12-01", **aj), [], aj)

    def test_o_mes_lancado_de_uma_vez(self):
        self.assertEqual(self.days(TODAY, "2026-12-01", throw_entry("2026-12-04", 24)), ["2026-12-02", "2026-12-03"], "24 h cabem num dia")
        self.assertEqual(self.days(TODAY, "2026-12-01", throw_entry("2026-12-04", 40)), [], "o total da semana cobre os outros dias")
        self.assertEqual(self.days(TODAY, "2026-11-25", throw_entry("2026-11-30", 160), "2026-12-01"), ["2026-12-02", "2026-12-03", "2026-12-04"], "só o mês do total")

    def test_nao_trabalhei(self):
        self.assertEqual(self.days(TODAY, "2026-12-01", hora_folgas=["2026-12-02", "2026-12-04"]), ["2026-12-03"])
        d = home(hora_folgas=["2026-12-07"])
        self.assertFalse(hourly_salary.left_today(d, "2026-12-07"), "o aviso das horas do dia também não chega")
        self.assertTrue(hourly_salary.left_today(d, "2026-12-08"))
        before = hourly_salary.state(home(), TODAY)
        self.assertEqual({k: v for k, v in hourly_salary.state(d, TODAY).items()}, before, "a previsão e o salário não mudam")

    def test_as_folgas_limpas(self):
        bad = ["2026-12-04", "2026-12-02", "2026-12-02", "2026-02-30", "04/12/2026", 3, None, ["2026-12-01"]]
        self.assertEqual(hourly_salary.clear_days_off(bad), ["2026-12-02", "2026-12-04"])
        for v in (None, "2026-12-02", {}, 3):
            self.assertEqual(hourly_salary.clear_days_off(v), [])
        many_list = [(date(2024, 1, 1) + timedelta(days=n)).isoformat() for n in range(500)]
        self.assertEqual(hourly_salary.clear_days_off(many_list), many_list[-hourly_salary.MAX_DAYS_OFF:], "as últimas")
        self.assertEqual(hourly_salary.days_off({}), set())


class TestInvest(unittest.TestCase):
    def test_o_salario_deste_mes_e_do_seguinte(self):
        """As horas de novembro viram o salário de dezembro; a previsão de dezembro, o de janeiro."""
        d = home()
        d["horas"] = [throw_entry("2026-11-03", 80), throw_entry("2026-11-20", 80), throw_entry("2026-12-01", 8), throw_entry("2026-12-02", 7)]
        d["lancamentos"] = [{"id": "l0", "tipo": "receita", "descricao": "Salário da Ana", "valor": 1000, "recorrencia": "r-sal",
                             "competencia": "2026-12", "data": "2026-12-05", "pago": False, "obs": "Pix · Horas: velho"}]
        self.assertTrue(hourly_salary.apply(d, TODAY, ids()))
        ten = next(l for l in d["lancamentos"] if l["competencia"] == "2026-12")
        jan = next(l for l in d["lancamentos"] if l["competencia"] == "2027-01")
        self.assertEqual((ten["valor"], ten["obs"]), (8000, "Pix · Horas: novembro, 160 h"))
        e = hourly_salary.state(d, TODAY)
        self.assertEqual((jan["valor"], jan["obs"], jan["id"], jan["data"], jan["pago"]), (e["projetado"], hourly_salary.forecast_obs(e), "n0", "2027-01-05", False))
        self.assertEqual(d["recorrencias"][0]["valor"], 10000, "o valor padrão: a estimativa vezes a hora")
        self.assertFalse(hourly_salary.apply(d, TODAY, ids()), "nada mudou")

    def test_recebido_pulado_e_fixo_encerrado_ficam(self):
        d = home()
        d["horas"] = [throw_entry("2026-11-03", 100)]
        d["lancamentos"] = [{"id": "l0", "tipo": "receita", "valor": 7777, "recorrencia": "r-sal", "competencia": "2026-12", "data": "2026-12-05", "pago": True},
                            {"id": "l1", "tipo": "receita", "valor": 1, "recorrencia": "r-sal", "competencia": "2027-01", "data": "2027-01-05", "pulado": True}]
        hourly_salary.apply(d, TODAY, ids())
        self.assertEqual([l["valor"] for l in d["lancamentos"]], [7777, 1])
        d = home()
        d["recorrencias"][0]["fim"] = "2026-12"
        d["recorrencias"][0]["valor"] = 10000
        self.assertTrue(hourly_salary.apply(d, TODAY, ids()) is False or len(d["lancamentos"]) == 0)
        self.assertEqual(d["lancamentos"], [], "janeiro fora do fixo")
        d = home(hora_mes=0)
        hourly_salary.apply(d, TODAY, ids())
        self.assertEqual(d["recorrencias"][0]["valor"], 1000, "estimativa zero: o valor do fixo fica")
        d = home()
        d["recorrencias"][0]["descontos"] = [{"nome": "INSS", "valor": 100}]
        hourly_salary.apply(d, TODAY, ids())
        self.assertEqual(d["lancamentos"][0]["descontos"], [{"nome": "INSS", "valor": 100}], "leva os descontos do fixo")

    def test_travado(self):
        d = home()
        l = {"recorrencia": "r-sal", "tipo": "receita", "competencia": "2026-12"}
        self.assertTrue(hourly_salary.stuck(d, l, TODAY))
        self.assertFalse(hourly_salary.stuck(d, dict(l, competencia="2026-11"), TODAY), "um mês que passou")
        self.assertFalse(hourly_salary.stuck(d, dict(l, pago=True), TODAY))
        self.assertFalse(hourly_salary.stuck(d, dict(l, recorrencia="r-luz"), TODAY))
        self.assertFalse(hourly_salary.stuck(home(hora_on=False), l, TODAY))
        self.assertTrue(hourly_salary.stuck(d, {"recorrencia": "r-sal", "tipo": "receita", "data": "2027-02-05"}, TODAY))


class TestMonthCloses(unittest.TestCase):
    def d(self, **aj):
        d = home(hora_on=False)
        d["ajustes"].update(aj)
        return d

    def test_fecha_cfg(self):
        self.assertEqual(calc.close_cfg({}), ("ultimo", 31, None))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="dia", mes_dia=29))[:2], ("dia", 10))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="dia", mes_dia=True))[:2], ("dia", 10))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="dia", mes_dia=20))[:2], ("dia", 20))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="salario", mes_fixo="nada")), ("ultimo", 31, None))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="salario", mes_fixo="r-luz")), ("ultimo", 31, None), "um gasto não fecha o mês")
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="salario", mes_fixo="r-sal"))[:2], ("salario", 5))
        self.assertEqual(calc.close_cfg(self.d(mes_fecha="outro"))[0], "ultimo")

    def test_dia_10_o_mes_de_onde_comeca(self):
        """Com o dia 10, «novembro» vai de 11/11 a 10/12: a fatura de 3/12 e o salário de 10/12 entram nele."""
        d = self.d(mes_fecha="dia", mes_dia=10)
        self.assertEqual((calc.period_start(d, "2026-11"), calc.end_comp(d, "2026-11")), (date(2026, 11, 11), date(2026, 12, 10)))
        self.assertEqual([calc.comp_ym(d, date(2026, 12, k)) for k in (3, 10, 11)], ["2026-11", "2026-11", "2026-12"])
        self.assertEqual(calc.comp_ym(d, date(2026, 11, 10)), "2026-10")

    def test_dia_20_o_mes_de_onde_termina(self):
        d = self.d(mes_fecha="dia", mes_dia=20)
        self.assertEqual((calc.period_start(d, "2026-12"), calc.end_comp(d, "2026-12")), (date(2026, 11, 21), date(2026, 12, 20)))
        self.assertEqual([calc.comp_ym(d, date(2026, 11, k)) for k in (20, 21)], ["2026-11", "2026-12"])
        self.assertEqual(calc.comp_ym(d, date(2026, 12, 25)), "2027-01")

    def test_no_salario_o_dia_em_que_entrou(self):
        d = self.d(mes_fecha="salario", mes_fixo="r-sal")
        self.assertEqual(calc.end_comp(d, "2026-11"), date(2026, 12, 5))
        d["lancamentos"] = [{"id": "l1", "tipo": "receita", "recorrencia": "r-sal", "competencia": "2026-12", "data": "2026-12-08", "valor": 1}]
        self.assertEqual(calc.end_comp(d, "2026-11"), date(2026, 12, 8), "o salário caiu no dia 8: o mês fecha nele")
        self.assertEqual(calc.comp_ym(d, date(2026, 12, 7)), "2026-11")
        d["lancamentos"][0]["pulado"] = True
        self.assertEqual(calc.end_comp(d, "2026-11"), date(2026, 12, 5))
        self.assertEqual(calc.comp_ym({}, date(2026, 12, 7)), "2026-12")

    def test_caixa_previsao_e_fim_do_mes(self):
        d = self.d(mes_fecha="dia", mes_dia=10)
        d["lancamentos"] = [
            {"id": "a", "tipo": "despesa", "descricao": "Mercado", "valor": 100, "data": "2026-11-05", "pago": True},
            {"id": "b", "tipo": "despesa", "descricao": "Fatura", "valor": 300, "data": "2026-12-03", "pago": False},
            {"id": "c", "tipo": "receita", "descricao": "Salário da Ana", "valor": 5000, "data": "2026-12-10", "pago": False},
            {"id": "e", "tipo": "despesa", "descricao": "Feira", "valor": 40, "data": "2026-12-11", "pago": False},
        ]
        d["recorrencias"] = []
        c = calc.box(d, TODAY)
        self.assertEqual((c["mes"], c["inicio"], c["fim"]), ("2026-11", "2026-11-11", "2026-12-10"))
        self.assertEqual((c["saiu_mes"], c["a_pagar_mes"], c["a_receber_mes"], c["saldo"], c["atrasado"]), (0, 300, 5000, -100, 300))
        p = calc.month_forecast(d, TODAY)
        self.assertEqual((p["mes"], p["dia"], p["dias_mes"], p["ate_hoje"], p["marcado"]), ("2026-11", 27, 30, 300, 0))
        f = calc.month_end(d, TODAY)
        self.assertEqual((f["inicio"], f["dias_mes"], f["entra"], f["sai"]), ("2026-11-11", 30, 5000, 300))
        self.assertEqual([l["id"] for l in calc.period_instances(d, date(2026, 11, 11), date(2026, 12, 10))], ["b", "c"])


class TestTools(unittest.TestCase):
    def test_ler_desligado_e_ligado(self):
        self.assertIn("desligado", call_fn("horas", {}, home(hora_on=False))[0])
        d = home()
        d["horas"] = [throw_entry("2026-12-01", 8, obs="projeto"), throw_entry("2026-11-03", 120)]
        t, changed = call_fn("horas", {}, d)
        self.assertFalse(changed)
        self.assertIn("R$ 50,00 a hora, estimativa de 200 h por mês, no fixo Salário da Ana (r-sal).", t)
        self.assertIn("- ter, 01/12: 8 h · projeto · id: h2026-12-01", t)
        self.assertIn("(entra em 05/01/2027)", t)
        t = call_fn("horas", {"mes": "2026-11"}, d)[0]
        self.assertIn("Horas de novembro de 2026: 120 h, R$ 6.000,00 no salário (entra em 05/12/2026).", t)
        self.assertIn("pela estimativa", call_fn("horas", {}, home())[0])
        self.assertIn("Nenhuma hora lançada", call_fn("horas", {}, home())[0])
        self.assertIn("Falta escolher o fixo", call_fn("horas", {}, home(hora_fixo=""))[0])
        with self.assertRaisesRegex(definitions.ToolError, "mes inválido"):
            call_fn("horas", {"mes": "2026-13"}, d)
        with self.assertRaisesRegex(definitions.ToolError, "mes inválido"):
            call_fn("horas", {"mes": "nov"}, d)

    def test_lancar_e_apagar(self):
        d = home()
        t, changed = call_fn("lancar_horas", {"horas": "7:30", "data": "2026-12-01", "obs": "  Ana  "}, d)
        self.assertTrue(changed)
        self.assertTrue(t.startswith("Lançadas 7,5 h em ter, 01/12. Previsão de dezembro:"))
        self.assertEqual(d["horas"][0]["obs"], "Ana")
        self.assertTrue(any(l["competencia"] == "2027-01" for l in d["lancamentos"]), "o salário de janeiro já pela previsão")
        t = call_fn("lancar_horas", {"horas": "4", "data": "2026-11-30"}, d)[0]
        self.assertIn("Total de novembro: 4 h, R$ 200,00.", t)
        call_fn("lancar_horas", {"horas": "2", "data": "2026-12-01"}, d)
        with self.assertRaisesRegex(definitions.ToolError, "tem 2 linhas"):
            call_fn("apagar_horas", {"data": "2026-12-01"}, d)
        self.assertEqual(call_fn("apagar_horas", {"data": "2026-11-30"}, d)[0], "Apagadas 4 h de seg, 30/11.")
        hid = d["horas"][0]["id"]
        self.assertEqual(call_fn("apagar_horas", {"id": hid}, d)[0], "Apagadas 7,5 h de ter, 01/12.")
        for a, error in (({"id": "nada"}, "não encontradas"), ({"data": "2026-12-05"}, "Nenhuma hora"), ({}, "Diga o id")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("apagar_horas", a, d)
        for a, error in (({"horas": "abc"}, "inválidas"), ({"horas": "8", "data": "2026-12-08"}, "até hoje")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("lancar_horas", a, d)
        for aj, error in (({"hora_on": False}, "desligado"), ({"hora_fixo": ""}, "Falta escolher o fixo"), ({"hora_valor": 0}, "Falta o valor")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("lancar_horas", {"horas": "8"}, home(**aj))

    def test_salario_por_hora(self):
        d = home(hora_on=False, hora_fixo="", hora_valor=0)
        t = call_fn("salario_por_hora", {"ligado": True}, d)[0]
        self.assertEqual(t, "Salário por hora: ligado. Falta o fixo ou o valor da hora.")
        self.assertEqual(d["ajustes"]["hora_fixo"], "r-sal", "ligou sem fixo: o primeiro recebimento")
        t = call_fn("salario_por_hora", {"valor_hora": 40, "estimativa_mes": 180, "fixo": "Salário da Ana"}, d)[0]
        self.assertIn("fixo Salário da Ana, hora a R$ 40,00, estimativa de 180 h. Previsão de dezembro: 180 h, R$ 7.200,00", t)
        self.assertEqual(call_fn("salario_por_hora", {"ligado": False}, d)[0], "Salário por hora: desligado.")
        for a, error in (({"fixo": "Luz"}, "é um gasto"), ({"valor_hora": -1}, "valor_hora"), ({"estimativa_mes": 800}, "estimativa_mes"), ({}, "Diga o que muda")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("salario_por_hora", a, d)
        d = home(hora_on=False, hora_fixo="")
        d["recorrencias"] = d["recorrencias"][1:]
        call_fn("salario_por_hora", {"ligado": True}, d)
        self.assertEqual(d["ajustes"]["hora_fixo"], "", "sem recebimento fixo, nada escolhido")

    def test_mes_fecha(self):
        d = home()
        self.assertEqual(call_fn("mes_fecha", {"modo": "dia", "dia": 10}, d)[0],
                         "O mês do caixa fecha no dia 10. O mês de agora (novembro) vai de 11/11/2026 a 10/12/2026.")
        t = call_fn("previsao_mes", {}, d)[0]
        self.assertIn("novembro de 2026 (de 11/11 a 10/12)", t)
        self.assertIn("dezembro) vai de 06/12/2026 a 05/01/2027", call_fn("mes_fecha", {"modo": "salario"}, d)[0])
        self.assertEqual(d["ajustes"]["mes_fixo"], "r-sal", "sem recebimento: o do salário por hora")
        self.assertIn("último dia", call_fn("mes_fecha", {"modo": "ultimo"}, d)[0])
        self.assertNotIn("(de ", call_fn("previsao_mes", {}, d)[0])
        for a, error in (({"modo": "x"}, "modo"), ({"modo": "dia", "dia": 29}, "de 1 a 28"), ({"modo": "salario", "recebimento": "Luz"}, "é um gasto")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("mes_fecha", a, d)
        with self.assertRaisesRegex(definitions.ToolError, "Diga o fixo"):
            call_fn("mes_fecha", {"modo": "salario"}, home(hora_fixo=""))

    def test_a_trava_do_valor(self):
        d = home()
        call_fn("lancar_horas", {"horas": "8", "data": "2026-12-01"}, d)
        lid = next(l["id"] for l in d["lancamentos"] if l["competencia"] == "2027-01")
        with self.assertRaisesRegex(definitions.ToolError, "vem das horas lançadas"):
            call_fn("editar_lancamento", {"id": lid, "valor": 100}, d)
        call_fn("editar_lancamento", {"id": lid, "descricao": "Salário"}, d)
        self.assertIn("recebido", call_fn("editar_lancamento", {"id": lid, "valor": 9000, "pago": True}, d)[0])
        with self.assertRaisesRegex(definitions.ToolError, "vem das horas"):
            call_fn("editar_fixo", {"id": "r-sal", "valor": 100}, d)
        call_fn("editar_fixo", {"id": "r-sal", "valor": 100}, home(hora_on=False))

    def test_agora(self):
        def line_of(d, today=TODAY):
            return next(x for x in json.loads(analysis.now_text(d, today))["linhas"] if x["tipo"] == "horas")
        d = home()
        row = line_of(d)
        self.assertEqual(row, {"texto": "Horas de dezembro", "detalhe": "hoje sem horas · nenhuma hora lançada · estimativa de 200 h",
                                 "tom": "hoje", "tipo": "horas", "novo": "horas"})
        d["horas"] = [throw_entry("2026-12-07", 8)]
        row = line_of(d)
        self.assertEqual(row["detalhe"], "8 h lançadas · previsão de 35,2 h · R$ 1.760,00")
        self.assertNotIn("tom", row)
        self.assertNotIn("tom", line_of(home(), date(2026, 12, 6)), "domingo: sem o hoje sem horas")
        self.assertNotIn("horas", [x["tipo"] for x in json.loads(analysis.now_text(home(hora_on=False), TODAY))["linhas"]])
        self.assertNotIn("tom", line_of(home(), date(2026, 11, 2)), "Finados: também não")
        self.assertNotIn("tom", line_of(home(hora_folgas=["2026-12-07"])), "Não trabalhei hoje")

    def test_1_192_os_dias_sem_horas(self):
        def rows(d, today=TODAY):
            return [x for x in json.loads(analysis.now_text(d, today))["linhas"] if x["tipo"] == "horas"]
        d = home()
        d["horas"] = [throw_entry("2026-12-01", 8), throw_entry("2026-12-03", 8), throw_entry("2026-12-04", 8)]
        self.assertEqual(rows(d)[0], {"texto": "1 dia sem horas", "detalhe": "qua, 02/12", "tom": "atrasado", "tipo": "horas"})
        self.assertEqual(rows(d)[1]["texto"], "Horas de dezembro", "a de hoje continua")
        self.assertEqual(rows(d, date(2026, 12, 15))[0]["detalhe"], "qua, 02/12 · seg, 07/12 · ter, 08/12 · qua, 09/12 · qui, 10/12 · mais 2")
        self.assertEqual(rows(d, date(2026, 12, 15))[0]["texto"], "7 dias sem horas")
        t = call_fn("horas", {}, d)[0]
        self.assertIn("\n1 dia sem horas: qua, 02/12.", t)
        self.assertNotIn("Não trabalhei", t)
        t, changed = call_fn("nao_trabalhei", {"datas": ["2026-12-02"]}, d)
        self.assertEqual((t, changed), ("Não trabalhei: qua, 02/12.", True))
        self.assertEqual(d["ajustes"]["hora_folgas"], ["2026-12-02"])
        self.assertEqual(len(rows(d)), 1, "saiu do Agora")
        t = call_fn("horas", {}, d)[0]
        self.assertIn("\nNão trabalhei: qua, 02/12.", t)
        self.assertNotIn("sem horas", t)
        self.assertNotIn("Não trabalhei", call_fn("horas", {"mes": "2026-11"}, d)[0], "a de outro mês não")

    def test_1_192_nao_trabalhei(self):
        d = home()
        d["horas"] = [throw_entry("2026-12-01", 8)]
        t = call_fn("nao_trabalhei", {"datas": ["2026-12-03", "2026-12-01", "02/12/2026", "2026-12-05", "hoje", "2026-12-03"]}, d)[0]
        self.assertEqual(t, "Não trabalhei: qua, 02/12 · qui, 03/12 · seg, 07/12. Ficaram de fora: ter, 01/12 (com horas lançadas), sáb, 05/12 (fim de semana ou feriado).")
        self.assertEqual(d["ajustes"]["hora_folgas"], ["2026-12-02", "2026-12-03", "2026-12-07"])
        t = call_fn("nao_trabalhei", {"datas": ["2026-12-03", "2026-12-04"], "desfazer": True}, d)[0]
        self.assertEqual(t, "Desfeito o Não trabalhei: qui, 03/12.")
        self.assertEqual(d["ajustes"]["hora_folgas"], ["2026-12-02", "2026-12-07"])
        for a, error in (({"datas": ["2026-12-03"], "desfazer": True}, "Nenhum desses dias"), ({"datas": ["2026-12-08"]}, "até hoje"),
                        ({"datas": ["2026-12-05", "2026-12-06"]}, "Nada para marcar: sáb, 05/12"), ({"datas": ["ontem x"]}, "inválida")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                call_fn("nao_trabalhei", a, d)
        self.assertEqual(d["ajustes"]["hora_folgas"], ["2026-12-02", "2026-12-07"], "o erro não grava")
        for a in ({}, {"datas": []}, {"datas": None}, {"datas": [], "desfazer": True}):
            with self.assertRaisesRegex(definitions.ToolError, "Falta dizer os dias"):
                call_fn("nao_trabalhei", a, d)
        t = call_fn("nao_trabalhei", {"datas": ["2026-12-03"], "desfazer": "false"}, d)[0]
        self.assertEqual(t, "Não trabalhei: qui, 03/12.", "só o true desfaz")
        with self.assertRaisesRegex(definitions.ToolError, "desligado"):
            call_fn("nao_trabalhei", {"datas": ["2026-12-02"]}, home(hora_on=False))

    def test_resumo_da_conversa(self):
        d = home()
        d.update(bancos=[], investimentos=[], indices={"cdi": 10, "selic": 10, "ipca": 4, "tr": 0})
        self.assertIn("Salário por hora (Salário da Ana, R$ 50,00 a hora): em dezembro, 0 h lançadas", chat.summary(d, TODAY))
        d["ajustes"]["hora_on"] = False
        self.assertNotIn("Salário por hora", chat.summary(d, TODAY))


class TestServer(unittest.TestCase):
    def setUp(self):
        self.before = S.load()
        self.addCleanup(lambda: S.save(self.before, version=False))

    def test_normalizar(self):
        d = S.normalize({"ajustes": {"mes_fecha": "dia", "mes_dia": 12.0, "mes_fixo": 3, "hora_on": True, "hora_valor": 30},
                          "horas": [throw_entry("2026-12-01", "8"), "lixo"]})
        aj = d["ajustes"]
        self.assertEqual((aj["mes_fecha"], aj["mes_dia"], aj["mes_fixo"], aj["hora_on"], aj["hora_valor"]), ("dia", 12, "", True, 30))
        self.assertEqual(d["horas"], [throw_entry("2026-12-01", 8)])
        aj = S.normalize({"ajustes": {"mes_fecha": "x", "mes_dia": 12.5}})["ajustes"]
        self.assertEqual((aj["mes_fecha"], aj["mes_dia"], aj["hora_mes"]), ("ultimo", 10, 160))
        self.assertEqual((aj["hora_folgas"], aj["avisos_vistos"]), ([], []))

    def test_1_192_as_folgas_e_os_vistos(self):
        """As folgas e o «já vi» dos avisos ficam nos ajustes: limpos ao gravar, no arquivo que se baixa e no backup."""
        many = [f"promo:{n}" for n in range(130)]
        aj = S.normalize({"ajustes": {"hora_folgas": ["2026-12-02", "x", "2026-12-01", "2026-12-02"], "avisos_vistos": many + ["promo:129", "", 3, None, "y" * 161]}})["ajustes"]
        self.assertEqual(aj["hora_folgas"], ["2026-12-01", "2026-12-02"])
        self.assertEqual(aj["avisos_vistos"], many[-100:], "sem repetir; os últimos 100")
        for bad in (None, "a", {}, 3):
            self.assertEqual(S.normalize({"ajustes": {"avisos_vistos": bad, "hora_folgas": bad}})["ajustes"]["avisos_vistos"], [])
        d = S.normalize(home(hora_folgas=["2026-12-02"], avisos_vistos=["promo:a"]))
        S.save(d, version=False)
        read_data = S.load()["ajustes"]
        self.assertEqual((read_data["hora_folgas"], read_data["avisos_vistos"]), (["2026-12-02"], ["promo:a"]))

    def test_na_hora_e_no_correria(self):
        today = date.today()
        d = S.normalize(home())
        d["ajustes"]["correria"] = True
        d["horas"] = [throw_entry((today - timedelta(days=40)).isoformat(), 10)]
        S.save(d, version=False)
        self.assertTrue(S.hours_on_the_spot(today))
        self.assertFalse(S.hours_on_the_spot(today), "nada mudou")
        self.assertTrue(S.hours_in_new(S.load()))
        S.publish_to_correria(S.load())
        with open(os.path.join(S.SHARE_DIR, "correria.json"), encoding="utf-8") as f:
            new_ones = [n["tipo"] for n in json.load(f)["novos"]]
        self.assertEqual(new_ones[-1], "horas")
        r = S.use_tool({"nome": "salario_por_hora", "argumentos": {"ligado": False}, "cliente": "WhatsApp"})
        self.assertEqual(r["texto"], "Salário por hora: desligado.")
        with open(os.path.join(S.SHARE_DIR, "correria.json"), encoding="utf-8") as f:
            self.assertNotIn("horas", [n["tipo"] for n in json.load(f)["novos"]], "desligado pela conversa: some do Adicionar do CorrerIA")
        self.assertFalse(S.hours_on_the_spot(today))
        with self.assertRaises((ValueError, LookupError)):  # Desligado, a ferramenta também sai
            S.use_tool({"nome": "nao_trabalhei", "argumentos": {"datas": ["hoje"]}, "cliente": "WhatsApp"})
        r = S.use_tool({"nome": "agora", "argumentos": {}, "cliente": "CorrerIA"})
        self.assertNotIn('"novo": "horas"', r["texto"])


if __name__ == "__main__":
    unittest.main()


class TestWeekend1152(unittest.TestCase):
    def test_o_salario_entra_na_segunda(self):
        # O dia do salário pelo fim de semana do fixo; o de janeiro de 2027 (10, um domingo) entra na segunda, 11
        d = home()
        r = d["recorrencias"][0]
        r.update(dia=10, fds="seg")
        self.assertEqual(hourly_salary._enters(d, r, "2027-01"), "2027-01-11")
        self.assertEqual(hourly_salary.state(d, TODAY)["entra"], "2027-01-11")
        hourly_salary.apply(d, TODAY, ids())
        self.assertEqual(next(l for l in d["lancamentos"] if l["competencia"] == "2027-01")["data"], "2027-01-11", "o salário de janeiro, lançado")
