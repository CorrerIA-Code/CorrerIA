"""O Outro em toda escolha de tempo, do lado do servidor: o fixo de tantos em tantos meses, a renovação do benefício, o período da oportunidade e as
buscas sozinhas. Com a casa inventada (Ana, Beto)."""
import copy
import csv
import io
import json
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import import_server
S = import_server()
from services import calc  # noqa: E402
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from integrations import shared_data as I  # noqa: E402
from services import promotion_search as P  # noqa: E402
from assistant import benefits  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from assistant import registers  # noqa: E402
from tests.test_integration import data  # noqa: E402

TODAY = date(2026, 11, 2)
THREE_ITEMS = {"id": "r-3", "tipo": "despesa", "descricao": "Condomínio", "valor": 300, "dia": 31, "inicio": "2026-08", "freq": "meses", "cada": 3}
TWO_YEARS = {"id": "r-24", "tipo": "despesa", "descricao": "Revisão do carro", "valor": 1200, "dia": 15, "inicio": "2026-03", "freq": "meses", "cada": 24}


def months(r, src, n):
    """Em que meses, dos n a partir de `de`, o fixo acontece."""
    return [ym for ym in (calc._ym_plus(src, k) for k in range(n)) if calc.active_in(r, ym)]


class TestNumber(unittest.TestCase):
    def test_a_faixa(self):
        for unit, n in (("dias", 1), ("dias", 365), ("meses", 120), ("meses", 3.0)):
            self.assertEqual(calc.other_number(unit, n), n)
            self.assertIsInstance(calc.other_number(unit, n), int)
        for unit, n in (("dias", 0), ("dias", 366), ("meses", 121), ("meses", -3), ("meses", 2.5), ("meses", "3"), ("meses", True), ("meses", None), ("dias", float("nan")), ("dias", float("inf"))):
            with self.subTest(un=unit, n=n), self.assertRaisesRegex(ValueError, r"^De 1 a (365 dias|120 meses)\.$"):
                calc.other_number(unit, n)

    def test_em_palavras(self):
        self.assertEqual([calc.every_months(n) for n in (1, 2, 3, 12, 18, 24, 120)], ["todo mês", "a cada 2 meses", "a cada 3 meses", "todo ano", "a cada 18 meses", "a cada 2 anos", "a cada 10 anos"])
        self.assertEqual([calc.by_time(calc.every_months(n)) for n in (1, 3, 12)], ["por mês", "a cada 3 meses", "por ano"])


class TestRecurring(unittest.TestCase):
    def test_o_que_fica_guardado(self):
        for (repeats, each), stays in ((("mensal", None), {}), (("anual", None), {"freq": "anual"}), (("meses", 3), {"freq": "meses", "cada": 3}), (("meses", 24), {"freq": "meses", "cada": 24}),
                                     (("meses", 1), {}), (("meses", 12), {"freq": "anual"}), (("mensal", 7), {})):
            with self.subTest(repete=repeats, cada=each):
                self.assertEqual(calc.repetition(repeats, each), stays)
        for each in (0, 121, 2.5, "3", None, True):
            with self.subTest(cada=each), self.assertRaises(ValueError):
                calc.repetition("meses", each)

    def test_em_que_meses_acontece(self):
        self.assertEqual(months(THREE_ITEMS, "2026-01", 24), ["2026-08", "2026-11", "2027-02", "2027-05", "2027-08", "2027-11"], "a contagem é do começo, e atravessa o ano")
        self.assertEqual(months(dict(THREE_ITEMS, fim="2027-02"), "2026-01", 24), ["2026-08", "2026-11", "2027-02"])
        self.assertEqual(months(TWO_YEARS, "2026-01", 60), ["2026-03", "2028-03", "2030-03"])
        self.assertEqual(months(dict(THREE_ITEMS, inicio="2026-12", cada=2), "2026-11", 6), ["2026-12", "2027-02", "2027-04"])
        self.assertEqual(months(dict(THREE_ITEMS, inicio="torto"), "2026-01", 24), [], "um começo estragado não derruba a conta")

    def test_o_de_antes_continua_igual(self):
        monthly, yearly = {"id": "m", "dia": 5, "inicio": "2026-03"}, {"id": "a", "dia": 5, "inicio": "2026-03", "freq": "anual"}
        self.assertEqual(months(monthly, "2026-01", 14), [calc._ym_plus("2026-03", k) for k in range(12)])
        self.assertEqual(months(yearly, "2026-01", 30), ["2026-03", "2027-03", "2028-03"])
        self.assertEqual((calc.months_recurring(monthly), calc.months_recurring(yearly)), (1, 12))
        for bad in (None, 0, 500, "3", 1.5):
            self.assertEqual(calc.months_recurring(dict(THREE_ITEMS, cada=bad)), 1, "o cada estragado: todo mês, como sem o freq")
        d = dict(S.empty(), recorrencias=[monthly, yearly, copy.deepcopy(THREE_ITEMS)])
        self.assertEqual(S.normalize(d)["recorrencias"], [monthly, yearly, THREE_ITEMS], "nada do que está gravado muda")

    def test_as_ocorrencias_no_fim_do_mes_e_no_bissexto(self):
        d = {"recorrencias": [THREE_ITEMS], "lancamentos": [], "bancos": [], "categorias": []}
        at = lambda ym: [(l["descricao"], l["data"], l["valor"]) for l in calc.month_instances(d, ym)]
        self.assertEqual([at(ym) for ym in ("2026-10", "2026-11", "2026-12", "2027-02", "2028-02")],
                         [[], [("Condomínio", "2026-11-30", 300)], [], [("Condomínio", "2027-02-28", 300)], [("Condomínio", "2028-02-29", 300)]])

    def test_a_media_por_mes(self):
        self.assertEqual([calc.recurrence_monthly(r) for r in (THREE_ITEMS, TWO_YEARS, dict(THREE_ITEMS, freq="anual"), {"valor": 300})], [100, 50, 25, 300])

    def test_ainda_vale(self):
        self.assertTrue(calc.still_valid(TWO_YEARS, "2026-11"), "só volta em 2028, mas continua")
        self.assertFalse(calc.still_valid(dict(TWO_YEARS, fim="2028-02"), "2026-11"), "acaba antes da próxima vez")
        self.assertFalse(calc.still_valid(dict(THREE_ITEMS, fim="2027-01"), "2026-11"))
        self.assertTrue(calc.still_valid({"dia": 1, "inicio": "2027-06"}, "2026-11"))

    def test_quando(self):
        self.assertEqual([calc.recurring_when(r) for r in (THREE_ITEMS, TWO_YEARS, dict(THREE_ITEMS, freq="anual"), {"dia": 10, "inicio": "2026-01"})],
                         ["a cada 3 meses, dia 31", "a cada 2 anos, dia 15/03", "todo ano, dia 31/08", "todo dia 10"])


class TestContract(unittest.TestCase):
    """O CronologIA lança e lê as contas pela API de integração: freq meses com o cada, igual dos dois lados."""
    NEW_ONE = {"descricao": "Condomínio", "valor": 300, "vencimento": "2026-11-30", "repete": "meses"}

    def test_nova_de_tantos_em_tantos_meses(self):
        d = data()
        cid = I.new_one(d, dict(self.NEW_ONE, cada=3))
        r = d["recorrencias"][-1]
        self.assertEqual((cid, r["freq"], r["cada"], r["dia"], r["inicio"]), (f"v:{r['id']}:2026-11", "meses", 3, 30, "2026-11"))
        of_it = lambda src, until: [c["vencimento"] for c in I.list_items(d, src, until, TODAY)["contas"] if c["descricao"] == "Condomínio"]
        self.assertEqual([of_it(date(2026, 11, 1), date(2027, 2, 28)), of_it(date(2026, 12, 1), date(2027, 1, 31))], [["2026-11-30", "2027-02-28"], []])

    def test_doze_e_um(self):
        d = data()
        for each, freq in ((12, "anual"), (1, None)):
            I.new_one(d, dict(self.NEW_ONE, cada=each))
            self.assertEqual((d["recorrencias"][-1].get("freq"), d["recorrencias"][-1].get("cada")), (freq, None))

    def test_fora_da_faixa_nada_e_gravado(self):
        d = data()
        before = copy.deepcopy(d)
        for each in (None, 0, 121, 2.5, "3"):
            with self.subTest(cada=each), self.assertRaisesRegex(ValueError, "De 1 a 120 meses"):
                I.new_one(d, dict(self.NEW_ONE, cada=each))
        self.assertEqual(d, before)

    def test_o_que_ele_entende(self):
        self.assertEqual(I.list_items(data(), date(2026, 11, 1), date(2026, 11, 30), TODAY)["repete"], ["nao", "mensal", "anual", "meses"])


class TestTools(unittest.TestCase):
    def setUp(self):
        self.d = data()
        self.d.update(ajustes={}, categorias=calc.default_categories() + self.d["categorias"], beneficios=[], metas=[])

    def use(self, tool, **a):
        return F.call_fn(tool, a, self.d, TODAY)[0]

    def error(self, part, tool, **a):
        before = copy.deepcopy(self.d)
        with self.assertRaisesRegex(definitions.ToolError, part):
            F.call_fn(tool, a, self.d, TODAY)
        self.assertEqual(self.d, before, "nada foi gravado")

    def test_novo_fixo(self):
        t = self.use("novo_fixo", tipo="despesa", descricao="Condomínio", valor=300, data="2026-11-10", repete="meses", cada=3)
        self.assertIn("a cada 3 meses, dia 10", t)
        r = self.d["recorrencias"][-1]
        self.assertEqual((r["freq"], r["cada"], r["inicio"]), ("meses", 3, "2026-11"))
        self.assertIn("a cada 2 anos, dia 10/11", self.use("novo_fixo", tipo="despesa", descricao="Revisão", valor=900, data="2026-11-10", repete="meses", cada=24))
        self.use("novo_fixo", tipo="despesa", descricao="IPVA", valor=900, data="2026-11-10", repete="meses", cada=12)
        self.assertEqual((self.d["recorrencias"][-1]["freq"], "cada" in self.d["recorrencias"][-1]), ("anual", False))
        new_item = dict(tipo="despesa", descricao="X", valor=3, data="2026-11-10")
        self.error("de 2 a 120 meses", "novo_fixo", **new_item, repete="meses")
        self.error("de 2 a 120 meses", "novo_fixo", **new_item, repete="meses", cada=300)
        self.error("mensal, anual ou meses", "novo_fixo", **new_item, repete="semanal")
        # o cada sem o repete meses: antes, o fixo ficava de todo mês sem dizer nada
        for a, stays in (({"cada": 3}, ("meses", 3)), ({"cada": 3, "repete": "mensal"}, ("meses", 3)), ({"cada": 12}, ("anual", None)), ({"cada": 1}, (None, None)),
                        ({"cada": 1, "repete": "anual"}, ("anual", None)), ({"cada": 12, "repete": "anual"}, ("anual", None))):
            self.use("novo_fixo", **new_item, **a)
            r = self.d["recorrencias"][-1]
            self.assertEqual((r.get("freq"), r.get("cada")), stays, a)
        self.error("a cada 2 anos é repete meses com cada 24", "novo_fixo", **new_item, repete="anual", cada=2)

    def test_os_fixos_nas_leituras(self):
        self.d["recorrencias"] += [copy.deepcopy(THREE_ITEMS), dict(TWO_YEARS, descricao="Deezer anual")]
        recurrings = {f["descricao"]: f for f in json.loads(self.use("cadastros"))["fixos"]}
        self.assertEqual([(recurrings[n]["repete"], recurrings[n].get("cada")) for n in ("Internet", "Condomínio", "Deezer anual")], [("mensal", None), ("meses", 3), ("meses", 24)])
        self.assertIn("a cada 3 meses, dia 12", self.use("editar_fixo", id="r-3", dia=12))
        self.assertEqual(json.loads(registers.subscriptions_text(self.d, TODAY)), {"total_mes": 50, "assinaturas": [{"nome": "Deezer anual", "valor_mes": 50}]}, "a média por mês, sem o dia")

    def test_o_beneficio(self):
        vip = dict(nome="Sala VIP", tipo="contagem", total=6, descricao="Acesso à sala do aeroporto.")
        self.assertIn("renova a cada 6 meses", self.use("novo_beneficio", **vip, renova="meses", cada=6))
        b = self.d["beneficios"][-1]
        self.assertEqual((b["renova"], b["cada"]), ("meses", 6))
        self.assertIn("renova a cada 15 dias", self.use("editar_beneficio", beneficio=b["id"], renova="dias", cada=15))
        self.assertIn("renova a cada 20 dias", self.use("editar_beneficio", beneficio=b["id"], cada=20))
        self.assertEqual((b["renova"], b["cada"]), ("dias", 20), "só o cada: a unidade fica")
        self.error("de 1 a 120 meses", "editar_beneficio", beneficio=b["id"], renova="meses")  # os 20 dias não viram 20 meses
        self.error("de 1 a 365 dias", "editar_beneficio", beneficio=b["id"], cada=0)
        self.assertIn("renova todo ano", self.use("editar_beneficio", beneficio=b["id"], renova="meses", cada=12))
        self.assertEqual((b["renova"], "cada" in b), ("ano", False))
        self.error("só com renova dias ou meses", "editar_beneficio", beneficio=b["id"], cada=3)
        self.error("mes, ano, dias ou meses", "editar_beneficio", beneficio=b["id"], renova="semana")
        read_data = benefits.read_file_text("beneficios", {"beneficios": [dict(vip, renova="ano"), dict(vip, nome="Vale", renova="nunca")]})
        self.assertIn("Sala VIP: 6 (contagem), renova todo ano [", read_data)
        self.assertIn("Vale: 6 (contagem) [", read_data)

    def test_a_oportunidade(self):
        t = self.use("nova_meta", tipo="gasto", origem="Banco Azul", valor=9000, ganha="Sala VIP", periodo="meses", cada=3)
        self.assertTrue(t.endswith("Sala VIP: com R$ 9.000,00 gastos na conta a cada 3 meses."), t)
        m = self.d["metas"][-1]
        self.assertEqual((m["periodo"], m["cada"], calc.goal_progress(m, self.d, TODAY)["pede"]), ("meses", 3, 3000.0))
        self.assertIn("a cada 6 meses", self.use("editar_meta", meta=m["id"], cada=6))
        self.assertIn("por ano", self.use("editar_meta", meta=m["id"], periodo="ano"))
        self.assertEqual((m["periodo"], "cada" in m), ("ano", False))
        self.error("só com periodo meses", "editar_meta", meta=m["id"], cada=3)
        self.error("de 2 a 120 meses", "editar_meta", meta=m["id"], periodo="meses")
        self.error("mes, ano ou meses", "nova_meta", tipo="gasto", origem="Banco Azul", valor=90, ganha="X", periodo="semana")


class TestReadings(unittest.TestCase):
    def test_a_planilha(self):
        d = dict(S.empty(), recorrencias=[THREE_ITEMS, dict(TWO_YEARS, aporte=True), {"id": "m", "tipo": "despesa", "descricao": "Aluguel", "valor": 1, "dia": 5, "inicio": "2026-01", "aporte": True},
                                          {"id": "a", "tipo": "despesa", "descricao": "IPVA", "valor": 1, "dia": 5, "inicio": "2026-01", "freq": "anual"}])
        rows = list(csv.reader(io.StringIO(S.generate_entries_csv(d).decode("utf-8-sig")), delimiter=";"))[1:]
        self.assertEqual([(l[3], l[0], l[2], l[10]) for l in rows],
                         [("Condomínio", "a cada 3 meses, dia 31", "Despesa fixa", "A cada 3 meses"), ("Revisão do carro", "a cada 2 anos, dia 15/03", "Aporte fixo", "A cada 2 anos"),
                          ("Aluguel", "todo dia 5", "Aporte mensal", "Sim"), ("IPVA", "todo ano, dia 5/01", "Despesa fixa", "Anual")])

    def test_a_conversa(self):
        t = chat.summary(dict(S.empty(), recorrencias=[THREE_ITEMS, dict(THREE_ITEMS, descricao="IPVA", freq="anual")]), TODAY)
        self.assertIn("a cada 3 meses, dia 31, desde 08/2026", t)
        self.assertIn("| todo ano, dia 31/08 |", t)

    def test_as_assinaturas(self):
        r = lambda name, each: {"id": name, "tipo": "despesa", "descricao": name, "valor": 120, "dia": 1, "inicio": "2026-01", "freq": "meses", "cada": each}
        s = S.user_subscriptions(dict(S.empty(), recorrencias=[r("Deezer", 3), r("Spotify", 24)]), today=TODAY)
        self.assertEqual([(x["descricao"], x["valor"], x["freq_anual"]) for x in s], [("Deezer", 40, False), ("Spotify", 60, True)], "a média por mês, ou por ano")
        self.assertEqual(P.whose_payer({"recorrencias": [r("Netflix", 3)]}, TODAY), {"netflix": 40.0})

    def test_o_fixo_do_remetente(self):
        d = S.empty()
        d["recorrencias"] = [dict(TWO_YEARS)]
        d["ajustes"]["email_remetentes"] = {"oficina@exemplo.com": {"acao": "fixo", "fixo": "r-24"}}
        with mock.patch.object(S.emails, "rule_def", return_value={"acao": "fixo", "fixo": "r-24"}), mock.patch.object(S, "date", mock.Mock(today=lambda: TODAY)):
            self.assertEqual(S._email_recurring({"endereco": "oficina@exemplo.com"}, d), "r-24", "a próxima vez é em 2028")
            d["recorrencias"][0]["fim"] = "2026-12"
            self.assertEqual(S._email_recurring({"endereco": "oficina@exemplo.com"}, d), "")


class TestRenews(unittest.TestCase):
    B = {"id": "bn", "nome": "Sala VIP", "tipo": "contagem", "total": 6, "desde": "2026-10-20", "usos": [{"data": "2026-10-25", "qtd": 2}, {"data": "2026-11-02", "qtd": 1}]}

    def cycle(self, today=TODAY, **m):
        c = calc.benefit_cycle(dict(self.B, **m), today)
        return c["inicio"], c["fim"], c["usado"]

    def test_o_que_fica_guardado(self):
        for (renews, each), stays in ((("mes", None), {"renova": "mes"}), (("nunca", 3), {"renova": "nunca"}), (("dias", 15), {"renova": "dias", "cada": 15}), (("meses", 6), {"renova": "meses", "cada": 6}),
                                     (("meses", 1), {"renova": "mes"}), (("meses", 12), {"renova": "ano"}), (("dias", 1), {"renova": "dias", "cada": 1}), (("torto", 3), {"renova": "nunca"})):
            with self.subTest(renova=renews, cada=each):
                self.assertEqual(calc.renewal(renews, each), stays)
        for renews, each in (("dias", 366), ("dias", None), ("meses", 121), ("meses", 0)):
            with self.subTest(renova=renews, cada=each), self.assertRaises(ValueError):
                calc.renewal(renews, each)

    def test_o_periodo_de_agora(self):
        self.assertEqual(self.cycle(renova="dias", cada=15), ("2026-10-20", "2026-11-04", 3.0))
        self.assertEqual(self.cycle(renova="dias", cada=13), ("2026-11-02", "2026-11-15", 1.0), "renova hoje: só o uso de hoje conta")
        self.assertEqual(self.cycle(renova="dias", cada=1), ("2026-11-02", "2026-11-03", 1.0))
        self.assertEqual(self.cycle(renova="dias", cada=30, desde="2026-12-01"), ("2026-12-01", "2026-12-31", 0), "ainda não começou")
        self.assertEqual(self.cycle(renova="meses", cada=6, desde="2025-08-31"), ("2026-08-31", "2027-02-28", 3.0))
        self.assertEqual(self.cycle(date(2028, 2, 29), renova="meses", cada=6, desde="2025-08-31"), ("2028-02-29", "2028-08-31", 0))
        for bad in ({"renova": "dias"}, {"renova": "meses", "cada": 0}, {"renova": "dias", "cada": "15"}):
            self.assertEqual(self.cycle(**bad)[1], None, "sem um número que vale, não renova")

    def test_em_palavras_e_no_relatorio(self):
        self.assertEqual([calc.renewal_txt(b) for b in ({"renova": "mes"}, {"renova": "ano"}, {"renova": "nunca"}, {"renova": "dias", "cada": 1}, {"renova": "dias", "cada": 15}, {"renova": "meses", "cada": 24})],
                         ["todo mês", "todo ano", "", "todo dia", "a cada 15 dias", "a cada 2 anos"])
        d = dict(S.empty(), beneficios=[dict(self.B, renova="dias", cada=15), dict(self.B, id="b2", nome="Crédito", renova="mes")])
        r = S.ob_report_data(d, "beneficios", now=datetime(2026, 11, 2, 9), inputs_data={"avaliadas": [], "tesouro_dia": "", "promos": [], "dicas": [], "ia": True})
        self.assertEqual({l["nome"]: l["c2"] for l in r["secoes"][0]["linhas"]}, {"Sala VIP": "6 a cada 15 dias · renova em 04/11/2026", "Crédito": "6 por mês · renova em 20/11/2026"})


class TestPeriod(unittest.TestCase):
    def test_o_que_fica_guardado_e_quanto_pede_por_mes(self):
        for (date_range, each), stays in ((("mes", None), {"periodo": "mes"}), (("ano", None), {"periodo": "ano"}), (("meses", 3), {"periodo": "meses", "cada": 3}), (("meses", 12), {"periodo": "ano"}), (("meses", 1), {"periodo": "mes"})):
            with self.subTest(periodo=date_range, cada=each):
                self.assertEqual(calc.goal_date_range(date_range, each), stays)
        with self.assertRaises(ValueError):
            calc.goal_date_range("meses", 0)
        d = dict(S.empty(), recorrencias=[{"id": "r", "descricao": "Nuvem", "valor": 30, "dia": 1, "inicio": "2026-01", "tipo": "despesa"}])
        asks = lambda **m: calc.goal_progress(dict({"tipo": "plano", "origem": "fixo:r", "valor": 120}, **m), d, TODAY)["pede"]
        self.assertEqual([asks(periodo="mes"), asks(periodo="ano"), asks(periodo="meses", cada=3), asks(periodo="meses", cada=24), asks(periodo="meses")], [120, 10, 40, 5, 120])
        self.assertEqual(calc.goal_progress({"tipo": "investido", "origem": "", "valor": 120, "periodo": "meses", "cada": 3}, d, TODAY)["pede"], 120, "o investido não tem período")


class TestTheSearches(unittest.TestCase):
    def test_o_preco_do_kwh_a_cada_dez_dias(self):
        d = S.normalize(dict(S.empty(), ajustes=dict(S.DEFAULT_SETTINGS, en_cada=10)))
        self.assertEqual(d["ajustes"]["en_cada"], 10)
        self.assertEqual([S.days_or(v, 0) for v in (1, 365, 366, "7", None, True)], [1, 365, 0, 0, 0, 0])


if __name__ == "__main__":
    unittest.main()
