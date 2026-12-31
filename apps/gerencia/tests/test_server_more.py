"""server.py, o resto: índices do Banco Central, sensores no Home Assistant, dicas de economia (assinaturas,
página oficial, dólar), status da IA, imagens dos investimentos, backups, versões e a rotina (contra serviços de mentira)."""
import json
import re
import tempfile
import threading
import os
import time
import unittest
import unittest.mock as mock
from datetime import date, timedelta

from tests.base import FakeServer, empty_out, import_server, ROOT, read_pdf, pdf_places
from tests.fakes import closed_port
from tests.pdf_reader import problems, read
S = import_server()
from services import app_color  # noqa: E402
from shared import safe_files  # noqa: E402

SOURCES = os.path.join(ROOT, "tests", "e2e", "fixtures", "fonts")
JPG = b"\xff\xd8\xff\xe0" + b"\2" * 400 + b"\xff\xd9"


class Replacing:
    """Troca variáveis do server.py durante um teste e devolve as de antes no fim."""

    def __init__(self, case_item, **do_change):
        self.before = {k: getattr(S, k) for k in do_change}
        for k, v in do_change.items():
            setattr(S, k, v)
        case_item.addCleanup(lambda: [setattr(S, k, v) for k, v in self.before.items()])


def data(**more):
    d = S.empty()
    d.update(more)
    return d


# ---------------------------------------------------------------------------------------------------------------
class TestCentralBank(unittest.TestCase):
    def setUp(self):
        S.save(S.empty(), version=False)

    def test_o_numero_de_cada_serie_vem_da_tabela(self):
        """O Banco Central trocou uma série: a tabela muda, e a taxa volta a andar sem uma versão nova."""
        from data import tables
        from shared.live_tables import bundled
        data = bundled("service-addresses")
        self.bcb({"/serie/9432/ultimos/1": (200, [{"data": "31/10/2026", "valor": "15,00"}])})
        with mock.patch.object(tables.TABLES, "data", lambda name: {**data, "bcb_series_numbers": {**data["bcb_series_numbers"], "selic": 9432}}):
            S.refresh_indexes()
        self.assertEqual(S.load()["indices"]["selic"], 15)
        for bad in (None, {}, {**data["bcb_series_numbers"], "tr": "226"}, {**data["bcb_series_numbers"], "cdi": 0}):
            with self.assertRaises(ValueError):
                tables.check_services({**data, "bcb_series_numbers": bad})

    def bcb(self, route_list):
        srv = FakeServer(route_list)
        self.addCleanup(srv.close)
        Replacing(self, BCB=srv.url + "/serie/{s}")
        return srv

    def test_atualiza_os_quatro(self):
        self.bcb({f"/serie/{s}/ultimos/1": (200, [{"data": "31/10/2026", "valor": v}]) for s, v in ((432, "15,00"), (4389, "14.90"), (13522, "0,35"), (226, "0.1234"))})
        d = S.refresh_indexes()
        ind = d["indices"]
        self.assertEqual((ind["selic"], ind["cdi"], ind["ipca"], ind["tr"]), (15.0, 14.9, 0.35, 0.1234))
        self.assertEqual((ind["fonte"], ind["erro"], ind["datas"]["cdi"]), ("bcb", None, "31/10/2026"))
        self.assertTrue(ind["atualizado_em"])
        self.assertEqual(S.load()["indices"]["selic"], 15.0, "gravado")

    def test_the_savings_yield_comes_with_the_others_and_leaves_when_it_does_not_come(self):
        routes = {f"/serie/{s}/ultimos/1": (200, [{"data": "31/10/2026", "valor": "10"}]) for s in (432, 4389, 13522, 226)}
        self.bcb({**routes, "/serie/195/ultimos/1": (200, [{"data": "31/10/2026", "dataFim": "30/11/2026", "valor": "0.6714"}])})
        ind = S.refresh_indexes()["indices"]
        self.assertEqual((ind["poupanca"], ind["datas"]["poupanca"], ind["erro"]), (0.6714, "31/10/2026", None))
        self.bcb(routes)
        ind = S.refresh_indexes()["indices"]
        self.assertEqual(("poupanca" in ind, ind["erro"]), (False, None), "sem ela, vale a conta da lei: não é uma falta que a pessoa precise ver")

    def test_sem_o_cdi_usa_a_selic_menos_0_10(self):
        self.bcb({"/serie/432/ultimos/1": (200, [{"data": "31/10/2026", "valor": "15"}])})
        ind = S.refresh_indexes()["indices"]
        self.assertEqual(ind["cdi"], 14.9)
        self.assertEqual(ind["erro"], "Faltou: cdi, ipca, tr")

    def test_tenta_o_periodo_quando_o_ultimo_falha(self):
        srv = self.bcb({"/serie/432": (200, [{"data": "30/10/2026", "valor": "14"}, {"data": "31/10/2026", "valor": "15"}])})
        self.assertEqual(S.bcb_last(432), (15.0, "31/10/2026"), "o último da lista")
        self.assertIn("dataInicial=", srv.requests[-1][1])

    def test_banco_central_fora(self):
        Replacing(self, BCB=f"http://127.0.0.1:{closed_port()}/serie/{{s}}")
        before = S.load()["indices"]
        ind = S.refresh_indexes()["indices"]
        self.assertEqual(ind["erro"], "Sem resposta do Banco Central")
        self.assertEqual((ind["cdi"], ind["fonte"]), (before["cdi"], before["fonte"]), "fica com os de antes")
        with self.assertRaisesRegex(RuntimeError, "série 432"):
            S.bcb_last(432)


# ---------------------------------------------------------------------------------------------------------------
class TestSensors(unittest.TestCase):
    def setUp(self):
        # A publicação em segundo plano de um teste de antes (publish_sensors_async) podia chegar a este Home Assistant falso e trocar o estado que
        # o teste confere (no GitHub, a próxima conta virou "unknown"): espera
        for t in threading.enumerate():
            if getattr(t, "_target", None) in (S.publish_app_sensors, S._publish_in_turn):
                t.join(10)
        self.ha = FakeServer({})
        self.ha.route_list = _Everything200()
        self.addCleanup(self.ha.close)
        Replacing(self, TOKEN="token-teste", HA_API=self.ha.url, IA_MOCK=False)
        before = dict(S._sensors)
        self.addCleanup(lambda: S._sensors.update(before))
        S._sensors.update(ligado=None, faturas=set(), pub=set(), visto=0.0)  # Sem os mandados de um teste de antes
        usage = dict(S._sensor_of_usage)
        self.addCleanup(lambda: (S._sensor_of_usage.clear(), S._sensor_of_usage.update(usage)))
        S._sensor_of_usage.pop("apagado", None)

    def sent(self, method):
        return {p[1].split("/states/")[1]: json.loads(p[3] or b"{}") for p in self.ha.requests if p[0] == method and "/states/" in p[1]}

    def test_sem_acesso_ao_home_assistant_nao_faz_nada(self):
        Replacing(self, TOKEN=None)
        S.publish_app_sensors(data())
        self.assertEqual(self.ha.requests, [])

    def test_desligado_apaga_os_sensores_uma_vez(self):
        S.publish_app_sensors(data())
        self.assertEqual(set(self.sent("DELETE")), set(S.ALL_SENSORS))
        n = len(self.ha.requests)
        S.publish_app_sensors(data())
        self.assertEqual(len(self.ha.requests), n, "já apagados: não pede de novo")

    def test_ligado_publica_patrimonio_e_caixa(self):
        d = data(investimentos=[{"id": "a", "valor": 1000, "indexador": "parado"}, {"id": "b", "valor": 300, "indexador": "parado", "titular": "terceiros", "terceiro": "Carla"}],
                  lancamentos=[{"id": "l", "tipo": "receita", "valor": 200, "data": date.today().isoformat(), "pago": True}])
        d["ajustes"]["sensores"] = d["ajustes"]["financia"] = True
        d["financiamentos"] = [{"id": "f", "nome": "Carro", "tipo": "carro", "valor": 900, "juros": 0, "juros_em": "mes", "vezes": 9, "primeira": "2099-01-10", "sac": False, "extras": []}]
        Replacing(self, assets_state=lambda d, force=False: {"ok": True, "hoje": 5000, "registrado": 6000, "perde_ano": 400, "n": 3})
        S.publish_app_sensors(d)
        s = self.sent("POST")
        p = s["sensor.gerencia_patrimonio"]
        self.assertEqual(p["state"], 1000, "o patrimônio é só o seu")
        self.assertEqual((p["attributes"]["de_terceiros"], p["attributes"]["com_terceiros"], p["attributes"]["com_bens"]), (300, 1300, 6000))
        self.assertEqual(p["attributes"]["financiamentos"], 900)
        self.assertEqual((p["attributes"]["unit_of_measurement"], p["attributes"]["device_class"]), ("BRL", "monetary"))
        self.assertEqual(s["sensor.gerencia_terceiros"]["attributes"]["por_pessoa"], {"Carla": 300})
        self.assertEqual(s["sensor.gerencia_saldo_caixa"]["state"], 200)
        self.assertEqual(s["sensor.gerencia_bens"]["attributes"]["itens"], 3)
        # sem resposta do InventarIA, o sensor dos bens fica com o último valor; com os bens desligados, ele some, e não fica com o valor velho
        Replacing(self, assets_state=lambda d, force=False: {"ok": False, "motivo": "fora"})
        S.publish_app_sensors(d)
        self.assertNotIn("sensor.gerencia_bens", self.sent("DELETE"))
        Replacing(self, assets_state=lambda d, force=False: {"ok": False, "desligado": True})
        S.publish_app_sensors(d)
        self.assertIn("sensor.gerencia_bens", self.sent("DELETE"))
        self.assertEqual(self.ha.requests[0][2]["Authorization"], "Bearer token-teste")

    # A próxima conta, a conta vencida e a fatura de cada cartão
    def test_contas_e_faturas(self):
        today = date.today()
        d = data(bancos=[{"id": "b", "nome": "Banco Azul", "contas": [{"id": "c1", "pessoa": "Ana", "cartao": True, "fechamento": 5, "vencimento": 10, "limite": 2000}]}],
                  lancamentos=[{"id": "l", "tipo": "despesa", "descricao": "Luz", "valor": 150, "data": (today + timedelta(days=3)).isoformat(), "pago": False},
                               {"id": "k", "tipo": "despesa", "descricao": "Mercado", "valor": 500, "data": today.isoformat(), "conta": "c1", "cartao": True, "pago": False}])
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        s = self.sent("POST")
        self.assertEqual((s["sensor.gerencia_proxima_conta"]["state"], s["sensor.gerencia_proxima_conta"]["attributes"]["dias"]), (150, 3))
        self.assertEqual(s["binary_sensor.gerencia_conta_vencida"]["state"], "off")
        f = s["sensor.gerencia_fatura_banco_azul_ana"]
        self.assertEqual((f["state"], f["attributes"]["uso_limite"]), (500, 25.0))
        self.assertEqual(S._sensors["faturas"], {"sensor.gerencia_fatura_banco_azul_ana"})
        # Quem tem muitas contas vê todas; só o que passa do que o Home Assistant guarda fica de fora, e o «mais» diz quantas
        for n, left in ((25, 0), (400, 1)):
            d["lancamentos"] = [{"id": f"l{i}", "tipo": "despesa", "descricao": f"Conta {i}", "valor": 10, "data": (today + timedelta(days=day)).isoformat(), "pago": False}
                                for i in range(n) for day in (3, -3)]
            S.publish_app_sensors(d)
            for ent, key in (("sensor.gerencia_proxima_conta", "proximas"), ("binary_sensor.gerencia_conta_vencida", "contas")):
                a = self.sent("POST")[ent]["attributes"]
                self.assertEqual((len(a[key]) + a.get("mais", 0), bool(a.get("mais"))), (n, bool(left)), ent)
        # o cartão mudou de nome: o sensor de antes some
        d["bancos"][0]["contas"][0]["pessoa"] = "Beto"
        S.publish_app_sensors(d)
        self.assertIn("sensor.gerencia_fatura_banco_azul_ana", self.sent("DELETE"))
        self.assertIn("sensor.gerencia_fatura_banco_azul_beto", self.sent("POST"))
        # desligado: os de todos os cartões somem
        self.ha.requests.clear()
        d["ajustes"]["sensores"] = False
        S.publish_app_sensors(d)
        self.assertEqual(set(self.sent("DELETE")), set(S.ALL_SENSORS) | {"sensor.gerencia_fatura_banco_azul_beto"})
        self.assertEqual(S._sensors["faturas"], set())

    def test_uma_publicacao_de_cada_vez_e_a_mais_nova_vence(self):
        """Cada salvar publica numa thread: duas ao mesmo tempo mexiam juntas no _sensors (as faturas, o ligado), e a de
        dados mais velhos que chegava depois deixava o Home Assistant com eles. Agora uma espera a outra, e a velha que
        chega depois da nova não publica."""
        seen_items, inside, together = [], [0], []
        holds = threading.Event()

        def publish(d):
            inside[0] += 1
            together.append(inside[0])
            if d["n"] == 1:
                holds.wait(5)
            seen_items.append(d["n"])
            inside[0] -= 1
        Replacing(self, publish_app_sensors=publish)
        before = dict(S._sensors)
        S.publish_sensors_async({"n": 1})
        S.publish_sensors_async({"n": 2})
        time.sleep(0.2)
        holds.set()
        for t in threading.enumerate():
            if getattr(t, "_target", None) is S._publish_in_turn:
                t.join(10)
        self.assertEqual(max(together), 1, "nunca duas ao mesmo tempo")
        self.assertEqual(seen_items[-1], 2, "a última publicada é a dos dados mais novos")
        # a velha chegando depois da nova: não publica
        seen_items.clear()
        occasion = S._sensors["vez"]
        S._publish_in_turn({"n": 3}, occasion)
        S._publish_in_turn({"n": 4}, occasion - 1)
        self.assertEqual(seen_items, [3])
        self.assertEqual(S._sensors["publicada"], occasion)
        self.assertGreater(S._sensors["vez"], before["vez"])

    def test_home_assistant_recusando_para_no_primeiro(self):
        self.ha.route_list = _Everything(500)
        d = data()
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        self.assertEqual(len([p for p in self.ha.requests if p[0] == "POST"]), 1)

    def test_fim_do_mes_e_renda_comprometida(self):
        """SE-GE1 e SE-GE2: os mesmos números do saldo_previsto_mes e do renda_comprometida_pct do indicadores."""
        today = date.today()
        d = data(lancamentos=[{"id": "r", "tipo": "receita", "descricao": "Salário", "valor": 1000, "data": today.isoformat(), "pago": True},
                               {"id": "a", "tipo": "despesa", "descricao": "Aluguel", "valor": 1600, "data": today.isoformat(), "pago": False}])
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        s = self.sent("POST")
        f, a = s["sensor.gerencia_saldo_previsto_mes"], s["sensor.gerencia_saldo_previsto_mes"]["attributes"]
        ind = {x["id"]: x for x in S.chart_list.indicators(d, today)["itens"]}
        self.assertEqual(f["state"], ind["saldo_previsto_mes"]["valor"])
        self.assertLess(f["state"], 0)
        self.assertEqual((a["negativo_em"], a["entra"], a["sai"], a["mes"]), (today.isoformat(), 1000, 1600, S.calc.comp_ym(d, today)))
        self.assertEqual((a["friendly_name"], a["unit_of_measurement"], a["device_class"], a["icon"]), ("GerencIA: fim do mês", "BRL", "monetary", "mdi:cash-minus"))
        self.assertNotIn("state_class", a, "não é um total que só cresce")
        r = s["sensor.gerencia_renda_comprometida"]
        self.assertEqual(r["state"], 0, "renda sem fixos: nada comprometido")
        self.assertEqual(S.month_sensors(data(), today)["sensor.gerencia_renda_comprometida"]["state"], "unknown", "sem movimento: sem a porcentagem")
        self.assertEqual((r["attributes"]["unit_of_measurement"], r["attributes"]["state_class"], r["attributes"]["friendly_name"]),
                         ("%", "measurement", "GerencIA: renda comprometida"))
        # o caixa positivo: sem o negativo_em
        d["lancamentos"][1]["valor"] = 100
        a = S.month_sensors(d, today)["sensor.gerencia_saldo_previsto_mes"]["attributes"]
        self.assertEqual((a["negativo_em"], a["icon"]), (None, "mdi:cash-plus"))

    def test_renda_comprometida_com_fixos(self):
        today = date.today()
        ini = (today.replace(day=1) - timedelta(days=62)).isoformat()[:7]
        d = data(recorrencias=[{"id": "f1", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 1, "inicio": ini, "freq": "mensal"},
                                {"id": "f2", "tipo": "despesa", "descricao": "Aluguel", "valor": 2000, "dia": 1, "inicio": ini, "freq": "mensal"}])
        r = S.month_sensors(d, today)["sensor.gerencia_renda_comprometida"]
        g = S.chart_list.data(d, today)["renda"]
        self.assertEqual(r["state"], 40.0, "2.000 de 5.000")
        self.assertEqual((r["state"], r["attributes"]["sinal"], r["attributes"]["detalhe"]), (g["pct"], g["sinal"], S.chart_list.income_text(g) or None))

    def test_last_reset_no_comeco_do_mes(self):
        """SE-GE3: o que entrou e o que saiu no mês levam o começo do mês do caixa no last_reset."""
        d = data()
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        s = self.sent("POST")
        ini = S.calc.box(d)["inicio"]
        for ent in ("sensor.gerencia_entradas_mes", "sensor.gerencia_saidas_mes"):
            lr = s[ent]["attributes"]["last_reset"]
            self.assertTrue(lr.startswith(ini + "T00:00:00"), lr)
            self.assertEqual(s[ent]["attributes"]["state_class"], "total")
        self.assertNotIn("last_reset", s["sensor.gerencia_saldo_caixa"]["attributes"])

    def test_nomes_com_dois_pontos(self):
        """SE-VA3: «GerencIA: nome», como nos outros apps."""
        d = data(bancos=[{"id": "b", "nome": "Banco Azul", "contas": [{"id": "c1", "pessoa": "Ana", "cartao": True, "fechamento": 5, "vencimento": 10}]}])
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        names = {e: c["attributes"]["friendly_name"] for e, c in self.sent("POST").items()}
        self.assertTrue(all(n.startswith("GerencIA: ") for n in names.values()), names)
        self.assertEqual(names["sensor.gerencia_patrimonio"], "GerencIA: patrimônio")

    def test_volta_depois_do_home_assistant_reiniciar(self):
        """SE-VA2: a cada 5 minutos, um GET do primeiro mandado; o 404 manda todos de novo na hora."""
        d = data()
        d["ajustes"]["sensores"] = True
        Replacing(self, load=lambda: d, publish_usage_of_sensor=lambda: None)
        S._sensors["visto"] = 0.0
        self.assertFalse(S.sensors_iteration(now=1000.0), "nada mandado: nem pergunta")
        self.assertEqual(self.ha.requests, [])
        S.publish_app_sensors(d)
        self.assertEqual(S.sent_sensors()[0], "binary_sensor.gerencia_conta_vencida")
        self.ha.requests.clear()
        self.assertFalse(S.sensors_iteration(now=1100.0), "antes dos 5 minutos")
        self.assertEqual(self.ha.requests, [])
        self.assertFalse(S.sensors_iteration(now=1400.0), "está lá: nada")
        self.assertEqual([p[:2] for p in self.ha.requests], [("GET", "/states/binary_sensor.gerencia_conta_vencida")])
        self.ha.route_list = _Everything(404)  # o Home Assistant reiniciou
        did_send = []
        Replacing(self, publish_sensors_async=did_send.append)
        self.assertTrue(S.sensors_iteration(now=1800.0))
        self.assertEqual(did_send, [d])
        d["ajustes"]["sensores"] = False
        self.assertFalse(S.sensors_iteration(now=2200.0), "desligados entre uma volta e outra: não manda")
        Replacing(self, HA_API=f"http://127.0.0.1:{closed_port()}")
        d["ajustes"]["sensores"] = True
        self.assertFalse(S.sensors_iteration(now=2600.0), "fora do ar: a volta seguinte vê")
        Replacing(self, TOKEN=None)
        self.assertFalse(S.sensors_iteration(now=9000.0))

    def test_desligar_esquece_os_mandados(self):
        d = data()
        d["ajustes"]["sensores"] = True
        S.publish_app_sensors(d)
        self.assertIn("sensor.gerencia_saldo_previsto_mes", S.sent_sensors())
        d["ajustes"]["sensores"] = False
        S.publish_app_sensors(d)
        self.assertEqual(S.sent_sensors(), [])
        self.assertIn("sensor.gerencia_renda_comprometida", self.sent("DELETE"))

    def test_o_laco_chama_a_rodada_e_segue_com_erro(self):
        laps = []

        def iteration():
            laps.append(1)
            if len(laps) == 1:
                raise RuntimeError("falhou")
            raise SystemExit  # para o laço no teste
        Replacing(self, sensors_iteration=iteration)
        with mock.patch.object(S.time, "sleep"), mock.patch.object(S, "log") as log:
            with self.assertRaises(SystemExit):
                S.sensors_loop()
        self.assertEqual(len(laps), 2)
        log.assert_called_once()


class _Everything:
    """Rotas que respondem tudo com o mesmo status."""

    def __init__(self, status):
        self.status = status

    def get(self, full_path, default_value=None):
        return (self.status, {"ok": self.status < 400})


def _Everything200():
    return _Everything(200)


# ---------------------------------------------------------------------------------------------------------------
class TestUserSubscriptions(unittest.TestCase):
    TODAY = date(2026, 11, 2)

    def subs(self, recurrences=(), entries=()):
        return S.user_subscriptions(data(recorrencias=list(recurrences), lancamentos=list(entries)), today=self.TODAY)

    def test_fixos(self):
        s = self.subs(recurrences=[
            {"id": "r1", "tipo": "despesa", "descricao": "Spotify Família", "valor": 40.9, "dia": 22, "conta": "k", "cartao": True},
            {"id": "r2", "tipo": "despesa", "descricao": "Aluguel", "valor": 2000},
            {"id": "r3", "tipo": "despesa", "descricao": "Deezer", "valor": 20, "fim": "2026-12"},
            {"id": "r4", "tipo": "receita", "descricao": "Spotify (reembolso)", "valor": 10}])
        self.assertEqual([(x["servico"], x["origem"], x["valor"], x["dia"], x["cartao"]) for x in s], [("spotify", "fixo", 40.9, 22, True)])

    def test_ja_no_anual_nao_repete_o_mensal(self):
        s = self.subs(recurrences=[{"id": "a", "descricao": "Nabu Casa anual", "valor": 325, "freq": "anual"}, {"id": "m", "descricao": "Nabu Casa", "valor": 32.5}])
        self.assertEqual([(x["rid"], x["freq_anual"]) for x in s], [("a", True)])

    def test_cobrancas_que_se_repetem(self):
        l = lambda d, v, desc="Claude.ai": {"tipo": "despesa", "descricao": desc, "valor": v, "data": d}
        s = self.subs(entries=[l("2026-09-05", 110), l("2026-10-05", 112), l("2026-11-01", 111)])
        self.assertEqual([(x["servico"], x["origem"], x["valor"], x["dia"]) for x in s], [("claude", "lancamentos", 111, 1)])
        self.assertEqual(self.subs(entries=[l("2026-10-05", 110), l("2026-10-25", 110)]), [], "um mês só: não dá para saber")
        self.assertEqual(self.subs(entries=[l("2026-09-05", 110), l("2026-10-05", 300)]), [], "valores muito diferentes")
        self.assertEqual(self.subs(entries=[l("2026-01-05", 110), l("2026-02-05", 110)]), [], "mais de 100 dias atrás")
        covered = self.subs(recurrences=[{"id": "r", "descricao": "Claude", "valor": 110}], entries=[l("2026-09-05", 110), l("2026-10-05", 110)])
        self.assertEqual([x["origem"] for x in covered], ["fixo"], "já tem o fixo: as cobranças não contam de novo")


class TestOfficialSource(unittest.TestCase):
    def setUp(self):
        Replacing(self, SOURCES_MOCK=SOURCES, IA_MOCK=True)

    def test_pagina_conferida(self):
        f = S.check_source(S.subscription_tips.BY_ID["spotify"], data())
        self.assertEqual(f["status"], "ok")
        self.assertIn("Premium Individual", [p["plano"] for p in f["planos"]])
        self.assertEqual(f["conferido"], date.today().isoformat())

    def test_preco_inventado_pela_ia_e_recusado(self):
        f = S.check_source(S.subscription_tips.BY_ID["claude"], data())
        p = f["planos"][0]
        self.assertEqual((p["mensal"], p["anual"], p["anual_recusado"]), (20.0, 0.0, True), "o anual que a página não mostra sai")
        Replacing(self, SIMULATED_TIPS={"claude": {"planos": [{"plano": "Pro", "moeda": "USD", "mensal": 19, "trecho_mensal": "$19 por mês"}]}})
        self.assertEqual(S.check_source(S.subscription_tips.BY_ID["claude"], data())["status"], "nao_confere", "nada confere")
        Replacing(self, SIMULATED_TIPS={"claude": "não é JSON"})
        self.assertEqual(S.check_source(S.subscription_tips.BY_ID["claude"], data())["status"], "erro_ia")

    def test_sem_pagina_sem_precos_e_sem_ia(self):
        self.assertEqual(S.check_source(S.subscription_tips.BY_ID["deezer"], data())["status"], "sem_acesso", "sem a página de teste")
        blank = S.subscription_tips.BY_ID["deezer"]
        folder = os.path.join(S.DATA_DIR, "fontes-vazias")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "deezer.html"), "w") as f:
            f.write("<html><body>Planos em breve</body></html>")
        Replacing(self, SOURCES_MOCK=folder)
        self.assertEqual(S.check_source(blank, data())["status"], "sem_precos")
        Replacing(self, SOURCES_MOCK=SOURCES)
        d = data()
        d["ajustes"]["ia"] = False
        self.assertEqual(S.check_source(S.subscription_tips.BY_ID["spotify"], d)["status"], "ia_desligada")
        Replacing(self, IA_MOCK=False, TOKEN=None)
        self.assertEqual(S.check_source(S.subscription_tips.BY_ID["spotify"], data())["status"], "sem_ia")

    def test_velha(self):
        today = date.today()
        f = lambda days, status="ok": {"conferido": (today - timedelta(days=days)).isoformat(), "status": status}
        self.assertTrue(S._stale(None))
        self.assertTrue(S._stale({"conferido": "ontem"}))
        self.assertFalse(S._stale(f(29)))
        self.assertTrue(S._stale(f(30)), "confere de novo a cada 30 dias")
        self.assertFalse(S._stale(f(0, "sem_acesso")))
        self.assertTrue(S._stale(f(1, "sem_acesso")), "o que deu errado tenta de novo no dia seguinte")
        self.assertFalse(S._stale(f(0), force=True), "Conferir agora: o de hoje já basta")
        self.assertTrue(S._stale(f(1), force=True))

    def test_dolar(self):
        Replacing(self, FIXED_DOLLAR=None)
        today = date.today().isoformat()
        self.assertEqual(S.current_dollar({"dolar": {"valor": 5.1, "buscado": today}})["valor"], 5.1, "o de hoje, guardado")
        srv = FakeServer({"/serie/1/ultimos/1": (200, [{"data": "31/10/2026", "valor": "5,4321"}])})
        self.addCleanup(srv.close)
        Replacing(self, BCB=srv.url + "/serie/{s}")
        self.assertEqual(S.current_dollar({}), {"valor": 5.4321, "data": "31/10/2026", "buscado": today})
        Replacing(self, BCB=f"http://127.0.0.1:{closed_port()}/{{s}}")
        self.assertEqual(S.current_dollar({"dolar": {"valor": 5.0, "buscado": "2026-01-01"}}), {"valor": 5.0, "buscado": today}, "fora do ar: o último que tinha")
        Replacing(self, FIXED_DOLLAR="5.04")
        self.assertEqual(S.current_dollar({})["valor"], 5.04)


class TestTipsState(unittest.TestCase):
    def setUp(self):
        Replacing(self, SOURCES_MOCK=SOURCES, IA_MOCK=True, FIXED_DOLLAR="5.04")
        self.d = data(recorrencias=[
            {"id": "r-sp", "tipo": "despesa", "descricao": "Spotify", "valor": 23.9, "dia": 22},
            {"id": "r-nabu", "tipo": "despesa", "descricao": "Nabu Casa", "valor": 35.1, "dia": 9},
            {"id": "r-ms", "tipo": "despesa", "descricao": "Microsoft 365 anual", "valor": 599, "freq": "anual", "inicio": "2026-03"}])
        S.save(self.d, version=False)
        if os.path.exists(S.TIPS_FILE):
            os.remove(S.TIPS_FILE)

    def test_desligadas(self):
        self.d["ajustes"]["dicas"] = False
        r = S.tips_state(self.d)
        self.assertEqual((r["desligadas"], r["dicas"]), (True, []))
        self.assertIn("Spotify", r["catalogo"])

    def test_confere_na_origem_e_mostra_a_economia(self):
        S._verifying.set()
        S._check(False)  # roda direto (no app, numa linha separada)
        self.assertFalse(S._verifying.is_set())
        cache = S.read_tips()
        self.assertEqual(sorted(cache["fontes"]), ["nabucasa", "spotify"], "o anual já não precisa conferir")
        r = S.tips_state(self.d, fire=False)
        st = {a["servico"]: a["status"] for a in r["assinaturas"]}
        self.assertEqual(st, {"spotify": "ok", "nabucasa": "ok", "microsoft365": "ja_anual"})
        self.assertEqual([x["servico"] for x in r["dicas"]], ["nabucasa", "spotify"], "a maior economia primeiro")
        sp = next(x for x in r["dicas"] if x["servico"] == "spotify")
        self.assertEqual((sp["preco_anual"], sp["dominio"], sp["economia_ano"]), (239.0, "spotify.com", round(12 * 23.9 * (1 - 239 / (12 * 23.9)), 2)))

    def test_pendente_vira_conferindo(self):
        S._verifying.set()
        try:
            r = S.tips_state(self.d, fire=False)
        finally:
            S._verifying.clear()
        self.assertEqual({a["status"] for a in r["assinaturas"] if a["servico"] != "microsoft365"}, {"conferindo"})
        self.assertTrue(r["conferindo"])

    # (era bug: com a IA ligada de novo, cada assinatura dizia "A IA está desligada…" até o dia seguinte)
    def test_visto_com_a_ia_desligada_e_ligada_de_novo(self):
        self.d["ajustes"]["ia"] = False
        S.save(self.d, version=False)
        S._verifying.set()
        S._check(False)
        sp = lambda r: next(a for a in r["assinaturas"] if a["servico"] == "spotify")
        self.assertEqual(sp(S.tips_state(self.d, fire=False))["status"], "ia_desligada")
        self.d["ajustes"]["ia"] = True
        self.assertEqual({k: sp(S.tips_state(self.d, fire=False))[k] for k in ("status", "texto")},
                         {"status": "pendente", "texto": "Falta conferir."})

    def test_disparar_confere_em_segundo_plano(self):
        S.tips_state(self.d)
        for _ in range(100):
            if not S._verifying.is_set() and S.read_tips().get("fontes"):
                break
            time.sleep(0.05)
        self.assertEqual(sorted(S.read_tips()["fontes"]), ["nabucasa", "spotify"])


# ---------------------------------------------------------------------------------------------------------------
class TestAIStatus(unittest.TestCase):
    def setUp(self):
        self.states = [{"entity_id": "ai_task.texto", "attributes": {"friendly_name": "IA de texto", "supported_features": 1}},
                        {"entity_id": "ai_task.google", "attributes": {"friendly_name": "Google", "supported_features": 3}},
                        {"entity_id": "light.sala", "attributes": {}}]
        self.ha = FakeServer({"/states": lambda h, c: (200, self.states)})
        self.addCleanup(self.ha.close)
        Replacing(self, TOKEN="t", HA_API=self.ha.url, IA_MOCK=False)

    def test_entidades_com_imagem_primeiro(self):
        self.assertEqual(S.ai_entities(), [{"id": "ai_task.google", "nome": "Google", "imagens": True}, {"id": "ai_task.texto", "nome": "IA de texto", "imagens": False}])

    def test_status(self):
        d = data()
        self.assertTrue(S.ia_status(d)["pronta"])
        d["ajustes"]["ia_entidade"] = "ai_task.texto"
        self.assertTrue(S.ia_status(d)["pronta"], "a escolhida existe")
        d["ajustes"]["ia_entidade"] = "ai_task.sumiu"
        st = S.ia_status(d)
        self.assertEqual((st["pronta"], st["motivo"]), (False, "A IA escolhida não está mais no Home Assistant."))
        d["ajustes"].update(ia_entidade="ai_task.texto", ia_fotos="ai_task.google", ia_pesquisa="ai_task.sumiu")
        self.assertFalse(S.ia_status(d)["pronta"], "1.76.0: a de pesquisar saiu do Home Assistant")
        d["ajustes"]["ia_pesquisa"] = ""
        st = S.ia_status(d)
        self.assertEqual((st["pronta"], st["selecionada"]), (True, "ai_task.texto"), "a selecionada é a de conversar")
        self.assertEqual((S.ai_entity(d), S.ai_entity(d, "fotos"), S.ai_entity(d, "pesquisa")), ("ai_task.texto", "ai_task.google", "ai_task.texto"),
                         "a de pesquisar vazia é a de conversar")
        self.states = self.states[:1]
        d["ajustes"].update(ia_entidade="", ia_fotos="")
        self.assertFalse(S.ia_status(d)["pronta"], "só IA de texto: não lê imagens")
        self.states = []
        self.assertIn("Nenhuma IA configurada", S.ia_status(d)["motivo"])
        d["ajustes"]["ia"] = False
        self.assertEqual(S.ia_status(d)["motivo"], "A IA está desligada.")

    def test_fora_do_home_assistant_e_erro(self):
        d = data()
        Replacing(self, TOKEN=None)
        self.assertIn("Fora do Home Assistant", S.ia_status(d)["motivo"])
        self.assertFalse(S.is_ai_available(d))
        Replacing(self, TOKEN="t", HA_API=f"http://127.0.0.1:{closed_port()}")
        self.assertEqual(S.ia_status(d)["motivo"], "O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        self.assertFalse(S.is_ai_available(d))

    def test_disponivel_para_texto(self):
        d = data()
        self.assertTrue(S.is_ai_available(d))
        d["ajustes"]["ia_entidade"] = "ai_task.texto"
        self.assertTrue(S.is_ai_available(d), "para ler a página basta uma IA de texto")
        d["ajustes"]["ia_entidade"] = "ai_task.sumiu"
        self.assertFalse(S.is_ai_available(d))

    def test_ha_request_explica_o_erro(self):
        self.ha.route_list["/erro"] = (400, {"message": "Entidade não existe"})
        with self.assertRaisesRegex(S.HaError, "recusou o pedido: Entidade não existe"):
            S.ha_request("GET", "/erro")
        self.ha.route_list["/vazio"] = (200, b"")
        self.assertIsNone(S.ha_request("GET", "/vazio"))


# ---------------------------------------------------------------------------------------------------------------
class TestImagesBackupsVersions(unittest.TestCase):
    def test_imagens(self):
        r = S.save_photo({"jpg": "data:image/jpeg;base64," + __import__("base64").b64encode(JPG).decode()})
        self.assertRegex(r["arquivo"], r"^\d{8}-\d{6}-[0-9a-f]{6}\.jpg$")
        for body, msg in (({"jpg": "!!"}, "Imagem inválida"), ({"jpg": "QUJD"}, "Envie a imagem em JPG"),
                           ({"jpg": __import__("base64").b64encode(b"\xff\xd8" + b"0" * (9 * 1024 * 1024)).decode()}, "grande demais")):
            with self.assertRaisesRegex(ValueError, msg):
                S.save_photo(body)

    def test_limpar_imagens_sem_uso(self):
        os.makedirs(S.PHOTOS, exist_ok=True)
        names = {"usada": "20260101-000000-aaaaaa.jpg", "velha": "20260101-000000-bbbbbb.jpg", "nova": "20260101-000000-cccccc.jpg", "outra": "leia-me.txt"}
        for n in names.values():
            open(os.path.join(S.PHOTOS, n), "wb").close()
        old = time.time() - 8 * 86400
        for k in ("usada", "velha", "outra"):
            os.utime(os.path.join(S.PHOTOS, names[k]), (old, old))
        d = data(investimentos=[{"id": "i", "fotos": [names["usada"], "../fora.jpg", 3]}])
        self.assertEqual(S.photos_used(d), {names["usada"]})
        S.clear_photos(d)
        stayed = set(os.listdir(S.PHOTOS))
        self.assertTrue({names["usada"], names["nova"], names["outra"]} <= stayed, "usada, recente e o que não é imagem ficam")
        self.assertNotIn(names["velha"], stayed, "sem uso há mais de 7 dias: sai")

    def test_a_imagem_de_um_investimento_apagado_hoje_espera_a_semana(self):
        os.makedirs(S.PHOTOS, exist_ok=True)
        name = "20260101-000000-dddddd.jpg"
        full_path, months_ago = os.path.join(S.PHOTOS, name), time.time() - 60 * 86400
        open(full_path, "wb").close()
        os.utime(full_path, (months_ago, months_ago))
        with_it, without_it = data(investimentos=[{"id": "i", "fotos": [name]}]), data(investimentos=[])
        S.clear_photos(with_it)
        S.clear_photos(without_it)
        self.assertTrue(os.path.exists(full_path), "a foto é velha, mas o investimento saiu agora: restaurar a versão de antes ainda a acha")
        left = time.time() - 8 * 86400
        os.utime(full_path, (left, left))
        S.clear_photos(without_it)
        self.assertFalse(os.path.exists(full_path), "uma semana depois, sai")

    def test_backups(self):
        os.makedirs(S.SHARE_DIR, exist_ok=True)
        for f in os.listdir(S.SHARE_DIR):
            os.remove(os.path.join(S.SHARE_DIR, f)) if f.endswith(".zip") else None
        S.save(data(investimentos=[{"id": "x", "nome": "Do backup", "valor": 1, "indexador": "parado"}]), version=False)
        for k in range(14):
            name = f"gerencia-2026-10-{k + 1:02d}-1000.zip"
            with open(os.path.join(S.SHARE_DIR, name), "wb") as f:
                f.write(S.generate_zip(S.load()))
            os.utime(os.path.join(S.SHARE_DIR, name), (time.time() - (20 - k) * 3600,) * 2)
        open(os.path.join(S.SHARE_DIR, "outro.zip"), "wb").close()
        item_list = S.list_backups()
        self.assertEqual(len(item_list), 14, "todos os que estão na pasta: quem tira os velhos é o Criar backup")
        self.assertEqual(item_list[0]["nome"], "gerencia-2026-10-14-1000.zip")
        self.assertNotIn("outro.zip", [b["nome"] for b in item_list])
        S.save(S.empty(), version=False)
        r = S.restore_backup(item_list[0]["nome"])
        self.assertEqual(r["investimentos"][0]["nome"], "Do backup")
        for bad in ("../x.zip", "outro.zip", "gerencia-nao-existe.zip", ""):
            with self.assertRaisesRegex(ValueError, "não existe mais"):
                S.restore_backup(bad)

    def share(self, **hour_list):
        """A pasta share só com estes backups: {o nome, com _ no lugar do -: há quantas horas}."""
        os.makedirs(S.SHARE_DIR, exist_ok=True)
        for f in os.listdir(S.SHARE_DIR):
            if f.endswith((".zip", ".tmp")):
                os.remove(os.path.join(S.SHARE_DIR, f))
        for name, h in hour_list.items():
            self.put(name.replace("_", "-") + ".zip", h)

    def put(self, name, hour_list):
        with open(os.path.join(S.SHARE_DIR, name), "wb") as f:
            f.write(b"x")
        os.utime(os.path.join(S.SHARE_DIR, name), (time.time() - hour_list * 3600,) * 2)

    def zips(self):
        return sorted(f for f in os.listdir(S.SHARE_DIR) if f.endswith((".zip", ".tmp")))

    def free_list(self, n):
        """Quantos bytes livres a pasta share diz ter (um número ou um erro): os testes não dependem do disco desta máquina."""
        p = mock.patch.object(S.shutil, "disk_usage", side_effect=n if isinstance(n, Exception) else None, return_value=mock.Mock(free=n))
        p.start()
        self.addCleanup(p.stop)

    def with_home(self, **aj):
        self.free_list(50_000_000_000)
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        d = data(investimentos=[{"id": "x", "nome": "CDB Sol", "valor": 1, "indexador": "parado"}])
        d["ajustes"].update(aj)
        S.save(d, version=False)
        self.addCleanup(self.share)

    def test_ficam_os_10_ultimos_do_app(self):
        """O Criar backup (o botão, o CorrerIA e o sozinho) deixa os 10 mais novos com o nome que o app dá; o renomeado e o de outro app não saem. O
        que ficou pela metade sai."""
        self.with_home()
        self.share(gerencia_antes_da_reforma=9000)
        for k in range(12):
            self.put(f"gerencia-2026-10-{k + 1:02d}-1000.zip", 24 * (20 - k))
        self.put("gerencia-2026-10-20-1000.zip.tmp", 3)
        self.put("resolvia-2026-01-01-1000.zip", 9000)
        new_item = S.make_backup()["arquivo"]
        self.assertEqual(self.zips(), sorted(["gerencia-antes-da-reforma.zip", "resolvia-2026-01-01-1000.zip", new_item]
                                             + [f"gerencia-2026-10-{k:02d}-1000.zip" for k in range(4, 13)]))
        with mock.patch.object(S.os, "remove", side_effect=OSError("presa")):
            self.assertTrue(S.make_backup()["arquivo"], "sem conseguir apagar os antigos, o novo vale")

    def test_o_que_nao_grava_nao_deixa_metade(self):
        self.with_home()
        self.share()
        with mock.patch.object(S.os, "replace", side_effect=OSError(28, "cheia")), self.assertRaisesRegex(ValueError, "não consegue gravar na pasta"):
            S.make_backup()
        self.assertEqual(self.zips(), [], "o arquivo pela metade sai")
        with mock.patch.object(S.os, "replace", side_effect=OSError(28, "cheia")), mock.patch.object(S.os, "remove", side_effect=OSError("presa")), \
                self.assertRaisesRegex(ValueError, "não consegue gravar na pasta"):
            S.make_backup()

    def test_backup_sozinho_um_por_semana(self):
        """Um por semana, só quando não há nenhum dos últimos 7 dias."""
        self.with_home()
        self.assertTrue(S.load()["ajustes"]["backup_auto"], "ligado de início")
        self.share()
        name = S.auto_backup()
        self.assertEqual(self.zips(), [name])
        self.assertIsNone(S.auto_backup(), "já tem o da semana")
        self.share(gerencia_2026_12_01_1000=6 * 24)
        self.assertIsNone(S.auto_backup(), "o do botão, há 6 dias, também conta")
        self.share(gerencia_2026_12_01_1000=8 * 24)
        self.assertTrue(S.auto_backup(), "há 8 dias: faz outro")
        self.assertEqual(len(self.zips()), 2, "e o de antes fica")
        self.assertIsNone(S.auto_backup(S.datetime.now() + timedelta(days=6)))
        self.assertTrue(S.missing_backup(S.datetime.now() + timedelta(days=8)))

    def test_o_backup_com_a_data_no_futuro(self):
        """O relógio estava adiantado quando ele foi feito: não segura o da semana, e quem sai é ele."""
        self.with_home(backup_guardar=1)
        self.share(gerencia_2099_01_01_1000=-400 * 24)
        self.assertTrue(S.missing_backup())
        name = S.auto_backup()
        self.assertEqual(self.zips(), [name])

    def test_backup_sozinho_quando_nao_faz(self):
        self.with_home(backup_auto=False)
        self.share()
        self.assertIsNone(S.auto_backup(), "desligado")
        self.with_home()
        for blank in (S.empty(), dict(data(investimentos=[{"id": "x", "nome": "Exemplo", "valor": 1}]), exemplo=True), data(categorias=[{"id": "c", "nome": "Casa"}])):
            S.save(blank, version=False)
            self.assertIsNone(S.auto_backup(), "a casa vazia (ou só com o exemplo) não tem o que guardar")
        self.with_home()
        with S.DOING_BACKUP:
            self.assertIsNone(S.auto_backup(), "outro andando")
        with mock.patch.object(S, "read_correctly", side_effect=S.DataError("x")):
            self.assertIsNone(S.auto_backup(), "os dados não abriram")
        for where in ("makedirs", "access"):
            with mock.patch.object(S.os, where, **({"side_effect": OSError("fora")} if where == "makedirs" else {"return_value": False})):
                self.assertIsNone(S.auto_backup(), "a pasta não deixa gravar")
        with mock.patch.object(S, "generate_zip", side_effect=RuntimeError("pane")):
            self.assertIsNone(S.auto_backup(), "um erro fica no registro e não para a rotina")
        self.assertEqual(self.zips(), [f for f in self.zips() if f.endswith(".tmp")])
        self.assertFalse(S.DOING_BACKUP.locked(), "a vez volta")

    def test_com_pouco_espaco_o_sozinho_espera(self):
        """Com menos de 2 GB livres na pasta share, o sozinho não cria nada e a tela diz; o do botão continua valendo. Sem como perguntar, vale como
        tem espaço."""
        self.with_home()
        self.share()
        self.free_list(1_999_999_999)
        with mock.patch.object(S, "log") as log:
            self.assertIsNone(S.auto_backup())
        self.assertEqual((self.zips(), log.call_args.args), ([], ("Backup sozinho: parado, falta espaço livre na pasta share",)))
        self.assertEqual(S.screen_backups(), {"disponivel": True, "backups": [], "sem_espaco": True})
        with mock.patch.object(S.threading, "Thread") as thread:
            self.assertEqual(S.enable_auto_backup(True), "Criar backup sozinho: ligado, mas parado: falta espaço livre no Home Assistant. Libere espaço.")
            self.assertNotIn(S.auto_backup, [c.kwargs.get("target") for c in thread.call_args_list])
        name = S.make_backup()["arquivo"]
        self.assertEqual(self.zips(), [name], "o Criar backup do botão continua")
        self.share()
        for has in (2_000_000_000, OSError("não sei")):
            self.free_list(has)
            self.assertEqual(S.screen_backups(), {"disponivel": True, "backups": []}, has)
            self.assertTrue(S.auto_backup(), has)
            self.share()
        with mock.patch.object(S.os, "access", return_value=False):
            self.assertEqual(S.screen_backups(), {"disponivel": False, "backups": []}, "a pasta que não deixa gravar")

    def test_ligar_pela_tela_e_pelo_correria(self):
        """Ligar a chave faz o da semana na hora, se ele falta."""
        self.with_home(backup_auto=False)
        with mock.patch.object(S.threading, "Thread") as thread:
            r = S.enable_auto_backup(True)
            self.assertEqual((r, S.load()["ajustes"]["backup_auto"]), ("Criar backup sozinho: ligado. Um por semana, na pasta share/gerencia.", True))
            self.assertIs(thread.call_args.kwargs["target"], S.auto_backup)
            thread.reset_mock()
            rev = S.load()["rev"]
            self.assertEqual(S.enable_auto_backup(False), "Criar backup sozinho: desligado.")
            self.assertEqual((S.load()["ajustes"]["backup_auto"], S.load()["rev"]), (False, rev + 1))
            self.assertNotIn(S.auto_backup, [c.kwargs.get("target") for c in thread.call_args_list], "desligar não faz nenhum")

    def test_a_rotina_do_backup(self):
        wait_list = []
        def sleeps(s):
            wait_list.append(s)
            if len(wait_list) == 3:
                raise SystemExit
        with mock.patch.object(S.time, "sleep", side_effect=sleeps), mock.patch.object(S, "auto_backup") as does, self.assertRaises(SystemExit):
            S.backup_loop()
        self.assertEqual((wait_list, does.call_count), ([60, 3600, 3600], 2), "1 minuto depois de abrir e de hora em hora")

    def test_nome_dos_arquivos(self):
        self.assertRegex(S.file_name("zip"), r"^gerencia-\d{4}-\d{2}-\d{2}-\d{4}\.zip$")

    def test_versoes_com_motivo_e_total(self):
        S.save(data(investimentos=[{"id": "x", "valor": 250, "indexador": "parado"}]), version=False)
        # uma pasta só deste teste: a dos outros testes daqui tem versões com outras datas (o relógio de mentira), e desde
        # a 1.153.15 as automáticas e as de antes contam à parte: a de agora podia vir depois de uma automática ou nem ficar
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(S, "VERSIONS", folder):
            name = S.store_version("antes-de-importar", force=True)
            with open(os.path.join(folder, "quebrada.json"), "w") as f:
                f.write("{")
            v = S.list_versions()
            self.assertEqual([x["nome"] for x in v], [name], "a quebrada fica de fora")
            self.assertEqual((v[0]["motivo"], v[0]["investimentos"], v[0]["total"]), ("antes-de-importar", 1, 250))

    def test_relatorio(self):
        d = data(bancos=[{"id": "b", "nome": "Banco Azul", "cor": "#123456"}], investimentos=[
            {"id": "1", "nome": "CDB <b>Azul</b>", "banco": "b", "valor": 1000, "indexador": "cdi_pct", "taxa": 100, "tipo": "cdb", "vencimento": "2028-01-01"},
            {"id": "2", "nome": "Da Carla", "valor": 500, "indexador": "parado", "titular": "terceiros", "terceiro": "Carla"}])
        d["ajustes"].update(cor="#ff0000;background:url(x)", cor_dia=False)
        h = S.generate_report(d)
        h = h.decode() if isinstance(h, bytes) else h
        self.assertIn("CDB &lt;b&gt;Azul&lt;/b&gt;", h, "o nome não vira HTML")
        self.assertIn("Carla", h)
        self.assertNotIn("url(x)", h, "a cor não injeta CSS")
        self.assertIn(":root{--a:#ff0000;", h, "com a Cor do dia desligada, a cor escolhida")

    # (era bug: com Corrigir valores pelo rendimento desligado, o rodapé dizia que os valores eram estimados pelos índices)
    def test_relatorio_sem_corrigir_valores(self):
        d = data(investimentos=[{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "cdi_pct", "taxa": 100, "tipo": "cdb"}])
        self.assertIn("Valores de hoje estimados a partir do último valor informado e dos índices: CDI ", S.generate_report(d).decode())
        d["ajustes"]["corrigir"] = False
        h = S.generate_report(d).decode()
        self.assertIn('<p>Valores de hoje: o último valor informado de cada investimento. Antes do imposto de renda.</p>', h)
        self.assertNotIn("dos índices", h)

    def test_relatorio_na_cor_do_dia(self):
        class Day(date):
            @classmethod
            def today(cls):
                return date(2026, 11, 11)
        d = data(investimentos=[{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "parado", "tipo": "cdb"}])
        d["ajustes"]["cor"] = "#8BD45F"  # escolhida antes: a Cor do dia vale mesmo assim
        with mock.patch.object(app_color, "date", Day):
            h = S.generate_report(d)
        h = h.decode() if isinstance(h, bytes) else h
        self.assertIn(":root{--a:#FF5A4F;", h, "11/11/2026: Vermelho")

    def test_relatorio_com_a_cor_cheia_e_a_da_letra(self):
        """Nas 12 cores, o fundo na cor cheia e os textos na da letra (no claro) ou na cheia (no escuro), como no app."""
        d = data(investimentos=[{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "parado", "tipo": "cdb"}])
        for name, full_screen, letter in S.calc.APP_COLORS:
            with self.subTest(cor=name):
                d["ajustes"].update(cor=full_screen, cor_dia=False)
                light, dark_tone = S.generate_report(d, "claro").decode(), S.generate_report(d, "escuro").decode()
                self.assertIn(f":root{{--a:{full_screen};", light)
                self.assertIn(f"--at:{letter};--bg:", light)
                self.assertIn("--at:var(--a);--bg:", dark_tone)
                r = S.report_data(d)
                self.assertEqual((r["cor"], r["cor_letra"]), (full_screen, letter), "o PDF usa as duas")

    def report(self, theme_name=None, setting="auto"):
        d = data(investimentos=[{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "parado"}])
        d["ajustes"]["tema"] = setting
        return S.generate_report(d, theme_name).decode()

    def test_relatorio_no_tema_que_o_app_manda(self):
        self.assertIn('<html lang="pt-BR" data-theme="dark">', self.report("escuro"))
        self.assertIn('<html lang="pt-BR" data-theme="light">', self.report("claro", setting="escuro"), "vale o que o app está usando")

    def test_relatorio_sem_o_app_usa_mais_aparencia(self):
        self.assertIn('data-theme="dark"', self.report(setting="escuro"))
        self.assertIn('data-theme="light"', self.report("qualquer", setting="claro"), "tema desconhecido: o de Mais › Aparência")

    def test_relatorio_automatico_segue_o_home_assistant_e_o_aparelho(self):
        h = self.report()
        self.assertIn('<html lang="pt-BR">', h)
        self.assertIn("parent.document.querySelector('home-assistant')", h, "o tema do Home Assistant, quando abre dentro dele")
        self.assertIn('@media (prefers-color-scheme:dark){:root:not([data-theme="light"])', h, "senão, o do aparelho")
        self.assertNotIn("home-assistant", self.report("escuro"), "com o tema do app, não precisa adivinhar")

    def test_relatorio_no_papel_e_sempre_claro(self):
        h = self.report("escuro")
        print_css = h[h.index("@media print"):]
        self.assertRegex(print_css, re.escape(':root,:root[data-theme],:root:not([data-theme="light"]){') + r"--at:#[0-9A-F]{6};"
                         + re.escape("--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);--fg:#141a22"), "com a cor da letra do tema claro (1.192.0)")
        self.assertIn(";--bg:#fff;color-scheme:light}", print_css, "no papel, fundo branco")

    def test_bens_quando_o_inventaria_quebra(self):
        Replacing(self, ASSETS=type("B", (), {"read": lambda self, force=False: (_ for _ in ()).throw(KeyError("x"))})())
        self.assertIn("Não consegui ler o InventarIA", S.assets_state(data())["motivo"])

    def test_falar_pelo_servidor(self):
        Replacing(self, IA_MOCK=True)
        self.assertTrue(S.spoken_status()["pronta"])
        self.assertIn("mercado", S.spoken_text(b"\0\1" * 8000)["texto"])
        with self.assertRaises(ValueError):
            S.spoken_text(b"\0" * 10)

    def test_falar_sem_fala_para_texto_e_o_backup_sem_a_pasta_share(self):
        """Sem um assistente de voz com fala para texto, o motivo diz o
        que a pessoa ganha e onde criar (o voice_input.py, igual ao do EconomIA, fica com o texto de antes); a pasta share que não
        grava diz o que fazer, não o erro do sistema."""
        how = ("Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para texto. Crie um no "
                "Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
        Replacing(self, IA_MOCK=True, VOICE_PT=S.voice_input.VoiceInput("http://127.0.0.1:9/api", "ws://127.0.0.1:9/ws", None, lambda *a: None))
        with mock.patch.object(S.VOICE_PT, "options", return_value=[]):
            self.assertEqual(S.spoken_status()["motivo"], how)
            with self.assertRaisesRegex(ValueError, "^Para falar em vez de digitar"):
                S.spoken_text(b"\0\1" * 8000)
        with mock.patch.object(S.os, "makedirs", side_effect=OSError(28, "No space left on device")):
            with self.assertRaisesRegex(ValueError, "^O GerencIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há "
                                                    "espaço livre e reinicie o GerencIA em Configurações › Aplicativos do Home Assistant.$"):
                S.make_backup()


# ---------------------------------------------------------------------------------------------------------------
def wallet(n_mine=2):
    """Ana com investimentos no Banco Azul e na Corretora Verde; a Carla e o Beto com um cada (tudo inventado)."""
    mine_list = [{"id": f"a{k}", "nome": f"CDB Azul {k + 1}", "banco": "az", "valor": 1000 + 100 * k, "indexador": "parado", "tipo": "cdb",
             "vencimento": "2028-03-10"} for k in range(n_mine)]
    return data(bancos=[{"id": "az", "nome": "Banco Azul"}, {"id": "vd", "nome": "Corretora Verde"}], investimentos=mine_list + [
        {"id": "t", "nome": "Tesouro Selic", "banco": "vd", "valor": 500, "indexador": "parado", "tipo": "tesouro", "liquidez": "diaria"},
        {"id": "m", "nome": "Poupança da Carla", "banco": "az", "valor": 2000, "indexador": "parado", "tipo": "poupanca",
         "titular": "terceiros", "terceiro": "Carla"},
        {"id": "b", "nome": "LCI do Beto", "valor": 300, "indexador": "parado", "tipo": "lci", "titular": "terceiros", "terceiro": "Beto"}])


def with_assets(d):
    """A carteira com um carro da Ana (perde 15% ao ano) e um terreno que valoriza 5%, cadastrados no GerencIA."""
    d["investimentos"] += [
        {"id": "c", "nome": "Carro da Ana", "valor": 40000, "indexador": "deprecia", "taxa": 15, "tipo": "bens", "categoria_bem": "veiculos",
         "data_valor": date.today().isoformat()},
        {"id": "r", "nome": "Terreno", "valor": 100000, "indexador": "deprecia", "taxa": -5, "tipo": "bens", "data_valor": date.today().isoformat(),
         "partes": [{"categoria": "imoveis", "valor": 100000, "taxa": -5}]}]
    return d


# os itens do InventarIA, como o assets_report entrega (a TV perde 20% ao ano; a geladeira, 10%)
HOME = {"itens": [
    {"nome": "Geladeira", "categoria": "cozinha", "categoria_nome": "Cozinha e bar", "comodo": "c1", "comodo_nome": "Cozinha",
     "valor": 4000, "valor_em": "2026-01-02", "taxa": 10, "hoje": 3700},
    {"nome": "TV da sala", "categoria": "eletronicos", "categoria_nome": "Eletrônicos", "comodo": "c2", "comodo_nome": "Sala",
     "valor": 5000, "valor_em": "2025-11-02", "taxa": 20, "hoje": 4000}], "categorias": {"veiculos": "Carros e motos"}, "aviso": ""}


def texts(pdf_bytes):
    return [t for page in read_pdf(pdf_bytes) for t in page]


def only_mine(d):
    """A mesma casa sem o dinheiro de outras pessoas."""
    d["investimentos"] = [i for i in d["investimentos"] if i.get("titular") != "terceiros"]
    return d


class TestWholeHomeReport(unittest.TestCase):
    """Relatório de patrimônio: a casa toda, no resumo, nas seções, no Por banco e no PDF."""

    def test_todos(self):
        r = S.report_data(wallet())
        self.assertNotIn("quem", r)
        self.assertEqual((r["quantidade"], r["n_bens"]), (5, 0))
        self.assertEqual(r["resumo"], [("Patrimônio", 2600), ("De terceiros", 2300)], "o patrimônio é o seu, como no Início")
        self.assertEqual([s["titulo"] for s in r["secoes"]], ["Seu dinheiro", "De Beto", "De Carla"], "o seu primeiro, depois cada pessoa")
        self.assertEqual([l["nome"] for l in r["secoes"][0]["linhas"]], ["CDB Azul 2", "CDB Azul 1", "Tesouro Selic"], "do maior para o menor")
        self.assertEqual(r["total"], 4900, "Por banco com todos os investimentos")

    def test_por_banco_com_o_dinheiro_de_todos(self):
        r = S.report_data(wallet())
        self.assertEqual(r["bancos"], [("Banco Azul", 4100, 4100 / 4900 * 100), ("Corretora Verde", 500, 500 / 4900 * 100), ("Sem banco", 300, 300 / 4900 * 100)])
        self.assertAlmostEqual(sum(b[2] for b in r["bancos"]), 100)

    def test_so_com_o_seu_dinheiro(self):
        r = S.report_data(only_mine(wallet()))
        self.assertEqual((r["quantidade"], r["total"]), (3, 2600))
        self.assertEqual(r["resumo"], [("Patrimônio", 2600)], "sem o De terceiros R$ 0,00")
        self.assertEqual([s["titulo"] for s in r["secoes"]], ["Seu dinheiro"])
        self.assertEqual(r["bancos"], [("Banco Azul", 2100, 2100 / 2600 * 100), ("Corretora Verde", 500, 500 / 2600 * 100)])

    def test_sem_nada_para_mostrar(self):
        self.assertEqual(S.report_data(data())["vazio"], "Nenhum investimento cadastrado.")
        self.assertEqual(S.report_data(data())["bancos"], [])

    def test_hora_de_quando_foi_gerado(self):
        from datetime import datetime
        self.assertEqual(S.report_data(wallet(), now=datetime(2026, 11, 2, 9, 5))["gerado"], "02/11/2026 às 09:05")

    def test_contagem(self):
        self.assertEqual(S._countdown(S.report_data(wallet())), "5 investimentos em 2 bancos")
        d = wallet()
        d["investimentos"] = [i for i in d["investimentos"] if i.get("titular") == "terceiros"]
        self.assertEqual(S._countdown(S.report_data(d)), "2 investimentos em 1 banco", "Sem banco não conta")
        self.assertEqual(S._countdown(S.report_data(with_assets(wallet()), inventaria=HOME)), "5 investimentos em 2 bancos · 4 bens")
        self.assertEqual(S._countdown(S.report_data(data(), inventaria=HOME)), "2 bens", "só bens: sem os investimentos")
        self.assertEqual(S._countdown(S.report_data(data())), "0 investimentos")

    def test_por_mes_em_1_e_5_anos(self):
        d = data(investimentos=[{"id": "1", "nome": "Pré", "valor": 1000, "indexador": "pre", "taxa": 10, "tipo": "cdb",
                                  "data_valor": date.today().isoformat()}])
        l = S.report_data(d)["secoes"][0]
        self.assertAlmostEqual(l["linhas"][0]["ano1"], 1100)
        self.assertAlmostEqual(l["linhas"][0]["ano5"], 1000 * 1.1 ** 5)
        self.assertAlmostEqual(l["linhas"][0]["mes"], 1000 * (1.1 ** (1 / 12) - 1))
        self.assertEqual((l["mes"], l["ano1"], l["ano5"]), (l["linhas"][0]["mes"], l["linhas"][0]["ano1"], l["linhas"][0]["ano5"]), "o total da seção")

    def test_nome_do_arquivo(self):
        today = date.today().isoformat()
        self.assertEqual(S.report_name(), f"patrimonio-{today}.pdf")

    def test_pagina_sem_o_de_quem(self):
        for theme_name in ("escuro", "claro", None):
            with self.subTest(tema=theme_name):
                h = S.generate_report(with_assets(wallet()), theme_name, HOME).decode()
                for nothing_val in ("De quem", "who=", "filtro", ">Meus<", "Só os seus"):
                    self.assertNotIn(nothing_val, h)
                for name in ("CDB Azul 1", "Tesouro Selic", "Poupança da Carla", "LCI do Beto"):
                    self.assertIn(name, h)
                self.assertIn(f"<h2><span><span class=hic>{S.svg_rel('user')}</span>De Carla</span><b>R$\u00a02.000,00</b></h2>", h)

    def test_pagina_sem_tema_nos_links(self):
        self.assertIn('href="relatorio?detalhar=1" onclick', S.generate_report(with_assets(wallet()), None, HOME).decode())
        self.assertIn('href="relatorio" onclick', S.generate_report(with_assets(wallet()), None, HOME, show_detail=True).decode())

    def test_cabecalho_como_o_dos_outros_apps(self):
        """O cabeçalho do ResolvIA: o ícone, Gerenc + IA na cor do app, "finanças", o título, a contagem e quando (a data
        só aqui); no pé, só quem faz o app."""
        h = S.generate_report(wallet(), "claro").decode()
        self.assertIn('<header class="header"><svg class="ic"', h)
        self.assertIn('<span class="wm">Gerenc<b>IA</b></span> · finanças</div><h1>Relatório</h1>', h)  # Só Relatório
        self.assertRegex(h, r"<p>5 investimentos em 2 bancos · \d\d/\d\d/\d{4} às \d\d:\d\d</p></div></header>")
        # No fim, a marca CorrerIA Code como no Mais › Sobre (a mesma do ResolvIA e do InventarIA)
        self.assertIn('<footer class="brand-mark"><span class="bolt" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M13 2L3 14L12 14L11 22L21 10L12 10Z"/></svg></span>'
                      '<span><b class="name">Correr<i>IA</i> Code</b><small>desenvolvimento de softwares</small></span></footer>\n</main>', h)
        self.assertEqual(h.count(" às "), 1, "a hora uma vez só")

    def test_voltar_volta_ao_app(self):
        h = S.generate_report(wallet()).decode()
        self.assertIn(f'<a href="./" onclick="if(history.length>1){{history.back();return false}}">{S.svg_rel("back")}<span>Voltar</span></a>', h)

    def test_baixar_pdf_em_vez_de_imprimir(self):
        """O app do Home Assistant no Android não imprime a página: o botão baixa o PDF feito pelo servidor."""
        h = S.generate_report(wallet(), "claro").decode()
        self.assertIn(f'<a class="pri" href="relatorio.pdf" download="patrimonio-{date.today().isoformat()}.pdf" onclick="{S.DOWNLOAD}">{S.svg_rel("download")}<span>Baixar PDF</span></a></div>', h)
        # Baixando… no lugar das palavras, o ícone fica
        self.assertIn("this.querySelector('span')||this", S.DOWNLOAD)
        # No app do Home Assistant no Android, o download vai pela página de cima (o do quadro não acontece)
        self.assertTrue(S.DOWNLOAD.startswith("try{var d=window.top.document") and '"' not in S.DOWNLOAD)
        self.assertNotIn("print()", h)
        self.assertIn(".meter-bar,.detail{display:none}", h, "no papel, sem botões")

    def test_pagina_vazia(self):
        h = S.generate_report(wallet(), None)
        self.assertNotIn(b'class="empty-text"', h)
        h = S.generate_report(data(), None).decode()
        self.assertIn('<p class="empty-text">Nenhum investimento cadastrado.</p>', h)
        self.assertNotIn("Por banco", h)


class TestAssetReport(unittest.TestCase):
    """Os bens no relatório: os cadastrados aqui (os seus) e, com Bens no InventarIA ligado, os itens de lá."""

    def test_bens_cadastrados_aqui(self):
        r = S.report_data(with_assets(wallet()), show_detail=True)
        self.assertEqual([s["titulo"] for s in r["secoes"]], ["Seu dinheiro", "Bens e imóveis", "De Beto", "De Carla"])
        assets_ = r["secoes"][1]
        self.assertEqual(assets_["colunas"], ["Bem", "Cômodo", "Por ano", "Informado em"])
        land, car = assets_["linhas"]
        self.assertEqual((land["nome"], land["tipo"], land["rendimento"]), ("Terreno", "Imóveis", "valoriza 5% a.a."))
        self.assertEqual((car["nome"], car["tipo"], car["rendimento"]), ("Carro da Ana", "Veículos", "perde 15% a.a."))
        self.assertEqual(car["vencimento"], date.today().strftime("%d/%m/%Y"), "a data do valor")
        self.assertAlmostEqual(car["ano1"], 40000 * 0.85)
        self.assertAlmostEqual(land["ano5"], 100000 * 1.05 ** 5)
        self.assertLess(car["mes"], 0, "o carro perde por mês")
        self.assertEqual(r["resumo"], [("Patrimônio", 142600), ("Investido", 2600), ("Bens", 140000), ("De terceiros", 2300)])
        self.assertEqual(r["total"], 4900, "Por banco sem os bens")
        self.assertNotIn("Sem banco", [b[0] for b in S.report_data(only_mine(with_assets(wallet())))["bancos"]])

    def test_itens_do_inventaria(self):
        r = S.report_data(with_assets(wallet()), inventaria=HOME, show_detail=True)
        rows = r["secoes"][1]["linhas"]
        self.assertEqual([l["nome"] for l in rows], ["Terreno", "Carro da Ana", "TV da sala", "Geladeira"], "do maior para o menor")
        tv = rows[2]
        self.assertEqual((tv["tipo"], tv["banco"], tv["rendimento"], tv["vencimento"]), ("Eletrônicos", "Sala", "perde 20% a.a.", "02/11/2025"))
        self.assertAlmostEqual(tv["ano1"], 3200)
        self.assertAlmostEqual(tv["ano5"], 4000 * 0.8 ** 5)
        self.assertEqual(r["resumo"][2], ("Bens", 147700))
        self.assertEqual(r["n_bens"], 4)

    def test_sem_detalhar_uma_linha_de_imoveis_e_outra_de_bens(self):
        r = S.report_data(with_assets(wallet()), inventaria=HOME)
        assets_ = r["secoes"][1]
        self.assertEqual(assets_["titulo"], "Bens e imóveis")
        self.assertEqual([(l["nome"], l["tipo"]) for l in assets_["linhas"]], [("Imóveis", "1 item"), ("Bens", "3 itens")])
        real_estate, other_items = assets_["linhas"]
        self.assertAlmostEqual(real_estate["valor"], 100000)
        self.assertAlmostEqual(real_estate["ano1"], 105000)
        self.assertEqual(real_estate["rendimento"], "valoriza 5% a.a.")
        self.assertAlmostEqual(other_items["valor"], 40000 + 3700 + 4000)
        self.assertAlmostEqual(other_items["ano1"], 40000 * 0.85 + 3700 * 0.9 + 4000 * 0.8)
        self.assertAlmostEqual(other_items["ano5"], 40000 * 0.85 ** 5 + 3700 * 0.9 ** 5 + 4000 * 0.8 ** 5)
        self.assertEqual(other_items["rendimento"], f"perde {S.calc.fmt_pct(round((1 - other_items['ano1'] / other_items['valor']) * 100, 1))}% a.a.")
        self.assertAlmostEqual(assets_["total"], 147700)
        self.assertEqual(r["n_bens"], 4, "a contagem continua item por item")
        d = S.report_data(with_assets(wallet()), inventaria=HOME, show_detail=True)
        for k in ("total", "mes", "ano1", "ano5"):
            self.assertAlmostEqual(assets_[k], d["secoes"][1][k], msg=f"o mesmo total detalhado ou não: {k}")

    def test_bem_em_partes_vai_para_as_duas_linhas(self):
        d = wallet()
        d["investimentos"].append({"id": "s", "nome": "Sítio", "valor": 300000, "indexador": "deprecia", "taxa": 0, "tipo": "bens",
                                   "data_valor": date.today().isoformat(),
                                   "partes": [{"categoria": "imoveis", "valor": 250000, "taxa": -3}, {"categoria": "veiculos", "valor": 50000, "taxa": 15}]})
        rows = S.report_data(d)["secoes"][1]["linhas"]
        self.assertEqual([(l["nome"], l["tipo"], round(l["valor"])) for l in rows], [("Imóveis", "1 item", 250000), ("Bens", "1 item", 50000)])

    def test_sem_imoveis_so_bens(self):
        r = S.report_data(data(), inventaria=HOME)
        self.assertEqual(r["secoes"][0]["titulo"], "Bens")
        self.assertEqual([l["nome"] for l in r["secoes"][0]["linhas"]], ["Bens"])
        self.assertFalse(r["tem_imoveis"])

    def test_interruptor_de_detalhar_na_pagina(self):
        h = S.generate_report(with_assets(wallet()), "escuro", HOME).decode()
        self.assertIn('<a class="detail" role="switch" aria-checked="false" href="relatorio?detalhar=1&tema=escuro" '
                      'onclick="location.replace(this.href);return false"><span>Detalhar bens e imóveis</span><i class="sw"></i></a>', h)
        self.assertIn('href="relatorio.pdf"', h)
        h = S.generate_report(with_assets(wallet()), "escuro", HOME, show_detail=True).decode()
        self.assertIn('aria-checked="true" href="relatorio?tema=escuro"', h, "ligado: tocar desliga")
        self.assertIn('href="relatorio.pdf?detalhar=1"', h, "o PDF vem detalhado também")
        self.assertIn("<span>Detalhar bens</span>", S.generate_report(data(), inventaria=HOME).decode(), "sem imóveis")
        self.assertNotIn('class="detail"', S.generate_report(wallet()).decode(), "sem bens, sem o interruptor")
        self.assertIn(".meter-bar,.detail{display:none}", h, "no papel, sem o interruptor")

    def test_pdf_resumido_ou_detalhado(self):
        marked = S.generate_report_pdf(with_assets(wallet()), HOME)
        self.assertEqual(problems(marked), [], "marcado para o leitor de tela")
        self.assertLessEqual({"H1", "H2", "Table", "TH", "TD"}, read(marked).roles)
        t = texts(S.generate_report_pdf(with_assets(wallet()), HOME))
        self.assertIn("3 itens", t)
        self.assertNotIn("TV da sala", t)
        t = texts(S.generate_report_pdf(with_assets(wallet()), HOME, show_detail=True))
        self.assertIn("TV da sala", t)
        self.assertNotIn("3 itens", t)

    def test_categoria_com_o_nome_do_inventaria(self):
        r = S.report_data(with_assets(wallet()), inventaria=HOME, show_detail=True)
        self.assertEqual(r["secoes"][1]["linhas"][1]["tipo"], "Carros e motos", "a categoria renomeada lá vale aqui")

    def test_bens_de_terceiros_ficam_com_a_pessoa(self):
        d = with_assets(wallet())
        d["investimentos"].append({"id": "x", "nome": "Moto do Beto", "valor": 9000, "indexador": "deprecia", "taxa": 15, "tipo": "bens",
                                   "titular": "terceiros", "terceiro": "Beto", "data_valor": "2026-01-01"})
        r = S.report_data(d, inventaria=HOME, show_detail=True)
        self.assertEqual([s["titulo"] for s in r["secoes"]], ["Seu dinheiro", "Bens e imóveis", "De Beto", "De Carla"])
        self.assertNotIn("Moto do Beto", [l["nome"] for l in r["secoes"][1]["linhas"]], "os Bens são os seus")
        motorcycle = next(l for l in r["secoes"][2]["linhas"] if l["nome"] == "Moto do Beto")
        self.assertEqual((motorcycle["rendimento"], motorcycle["vencimento"]), ("perde 15% a.a.", ""), "sem a data na coluna Vencimento")
        self.assertNotIn("Sem banco", [b[0] for b in r["bancos"] if b[1] == 9000])

    def test_sem_investimentos_sem_investido_zero(self):
        r = S.report_data(data(), inventaria=HOME)
        self.assertEqual([n for n, _ in r["resumo"]], ["Patrimônio", "Bens"], "sem o Investido R$ 0,00")

    def test_so_bens(self):
        r = S.report_data(data(), inventaria=HOME)
        self.assertEqual([s["titulo"] for s in r["secoes"]], ["Bens"])
        self.assertEqual(r["bancos"], [])
        h = S.generate_report(data(), inventaria=HOME).decode()
        self.assertNotIn("Por banco", h)
        self.assertNotIn('class="empty-text"', h)

    def test_inventaria_fora_do_ar(self):
        notice = {"itens": [], "categorias": {}, "aviso": "Não consegui ler o InventarIA: os bens da casa ficaram de fora."}
        self.assertIn('<p class="notice">Não consegui ler o InventarIA: os bens da casa ficaram de fora.</p>',
                      S.generate_report(wallet(), inventaria=notice).decode())
        self.assertIn("Não consegui ler o InventarIA: os bens da casa ficaram de fora.", texts(S.generate_report_pdf(wallet(), inventaria=notice)))

    def test_pagina_com_as_colunas_dos_bens(self):
        h = S.generate_report(with_assets(wallet()), inventaria=HOME, show_detail=True).decode()
        self.assertIn(f"<h2><span><span class=hic>{S.svg_rel('car')}</span>Bens e imóveis</span><b>R$\u00a0147.700,00</b></h2><div class=scroll><table class=invest><thead><tr><th>Bem</th><th>Cômodo</th>"
                      "<th>Por ano</th><th>Informado em</th><th class=n>Valor hoje</th>", h)
        self.assertIn("<td>TV da sala<small>Eletrônicos<span class=bm> · Sala</span></small></td><td>Sala</td><td>perde 20% a.a.</td>", h)
        self.assertIn("Bens: perdem ou ganham por ano a taxa da categoria", h)

    def test_bens_relatorio_com_o_inventaria(self):
        inv_data = {"itens": [{"nome": "Sofá", "categoria": "moveis", "comodo": "c1", "valor": 3000, "valor_em": date.today().isoformat()},
                               {"nome": "Sem valor", "categoria": "moveis", "valor": 0}],
                     "comodos": {"c1": "Sala"}, "categorias": {"moveis": "Móveis"}}
        fake = type("B", (), {"connection": lambda self: {"chave": "x", "url": "u"}, "read": lambda self, force=False: inv_data})()
        Replacing(self, ASSETS=fake)
        c = S.assets_report(data())
        self.assertEqual([(i["nome"], i["comodo_nome"], i["taxa"], round(i["hoje"], 2)) for i in c["itens"]], [("Sofá", "Sala", 10, 3000)])
        self.assertEqual(c["aviso"], "")
        d = data()
        d["ajustes"]["bens"] = False
        self.assertIsNone(S.assets_report(d), "Bens no InventarIA desligado: nada")

    def test_bens_relatorio_sem_o_inventaria_instalado(self):
        Replacing(self, ASSETS=type("B", (), {"connection": lambda self: None})())
        self.assertIsNone(S.assets_report(data()), "como no Início: sem aviso")

    def test_bens_relatorio_com_o_inventaria_fora_do_ar(self):
        def line_break(self, force=False):
            raise S.house_goods.AssetsError("O InventarIA não respondeu.")
        Replacing(self, ASSETS=type("B", (), {"connection": lambda self: {"chave": "x", "url": "u"}, "read": line_break})())
        self.assertEqual(S.assets_report(data()), {"itens": [], "categorias": {}, "aviso": "Não consegui ler o InventarIA: os bens da casa ficaram de fora."})
        # A IA também diz que ficaram de fora (o InventarIA está instalado); o erro do programa vai só para o registro
        self.assertEqual(S.assets_state(data()), {"ok": False, "motivo": "O InventarIA não respondeu.", "fora": True})
        Replacing(self, ASSETS=type("B", (), {"connection": lambda self: None, "read": line_break})())
        self.assertEqual(S.assets_state(data()), {"ok": False, "motivo": "O InventarIA não respondeu."}, "não instalado: nada a dizer")

        def error(self, force=False):
            raise KeyError("nome")
        Replacing(self, ASSETS=type("B", (), {"connection": lambda self: {"chave": "x", "url": "u"}, "read": error})())
        self.assertEqual(S.assets_state(data()), {"ok": False, "motivo": "Não consegui ler o InventarIA.", "fora": True})

    def test_bens_relatorio_com_a_ultima_leitura(self):
        """O InventarIA fechado: o relatório sai com os bens de antes e diz de que dia são."""
        stale_list = {"itens": [{"nome": "Sofá", "categoria": "moveis", "comodo": "", "valor": 3000, "valor_em": date.today().isoformat()}], "comodos": {},
                  "categorias": {"moveis": "Móveis"}, "lido_em": "2026-10-30T21:00:00", "aviso": "O InventarIA não respondeu."}
        Replacing(self, ASSETS=type("B", (), {"connection": lambda self: {"chave": "x", "url": "u"}, "read": lambda self, force=False: stale_list})())
        c = S.assets_report(data())
        self.assertEqual((len(c["itens"]), c["aviso"]), (1, "O InventarIA não respondeu: os bens da casa são os de 30/10/2026."))
        e = S.assets_state(data())
        self.assertEqual((e["ok"], e["n"], e["aviso"]), (True, 1, "O InventarIA não respondeu."))


class TestBillsReport(unittest.TestCase):
    """Num banco com conta de mais de uma pessoa, o relatório diz de quem é a conta (Banco Azul · Beto), na página e no PDF."""

    def wallet(self):
        d = wallet()
        d["bancos"][0]["contas"] = [{"id": "ka", "pessoa": "Ana"}, {"id": "kb", "pessoa": "Beto"}]
        d["investimentos"][0]["conta"] = "kb"
        return d

    def test_linha_com_a_pessoa_da_conta(self):
        rows = {l["nome"]: (l["banco"], l["pessoa"]) for sec in S.report_data(self.wallet(), user_id="Ana")["secoes"] for l in sec["linhas"]}
        self.assertEqual(rows["CDB Azul 1"], ("Banco Azul", "Beto"), "a conta escolhida")
        self.assertEqual(rows["CDB Azul 2"], ("Banco Azul", "Ana"), "um de antes: a de quem usa o app")
        self.assertEqual(rows["Tesouro Selic"], ("Corretora Verde", ""), "banco sem contas de várias pessoas: só o banco")
        self.assertEqual([b[0] for b in S.report_data(self.wallet())["bancos"]][:1], ["Banco Azul"], "o Por banco continua por banco")

    def test_na_pagina_e_no_pdf(self):
        html = S.generate_report(self.wallet(), user_id="Ana").decode()
        self.assertIn("<td>Banco Azul<small>Beto</small></td>", html, "embaixo do banco")
        self.assertIn("<span class=bm> · Banco Azul · Beto</span>", html, "no celular, junto do tipo")
        self.assertIn("<td>Corretora Verde</td>", html)
        t = texts(S.generate_report_pdf(self.wallet(), user_id="Ana"))
        self.assertEqual(t[t.index("CDB Azul 1"):t.index("CDB Azul 1") + 5], ["CDB Azul 1", "CDB", "Banco Azul", "Beto", "Sem rendimento"], "cada célula inteira, na ordem em que se lê")
        self.assertIn("Beto", t, "no PDF, embaixo do banco")


class TestPdfReport(unittest.TestCase):
    """O PDF do relatório: o cabeçalho do app, o resumo, as colunas de valor, os bens, o Por banco e o pé de cada página."""

    def test_cabecalho_como_o_dos_outros_apps(self):
        t = texts(S.generate_report_pdf(wallet()))
        self.assertEqual(t[:5], ["R", "$", "Gerenc", "IA", "· finanças"], "o ícone (R$) e o app")
        self.assertEqual(t[5], "Relatório")
        self.assertRegex(t[6], r"^5 investimentos em 2 bancos · \d{2}/\d{2}/\d{4} às \d{2}:\d{2}$")

    def test_resumo_secoes_e_por_banco(self):
        t = texts(S.generate_report_pdf(wallet()))
        for excerpt in ("Patrimônio", "R$ 2.600,00", "De terceiros", "R$ 2.300,00", "Seu dinheiro", "De Carla", "Poupança da Carla", "De Beto",
                       "LCI do Beto", "Tesouro Selic", "Diária", "10/03/2028", "Por banco", "R$ 4.900,00", "Corretora Verde", "Sem banco",
                       "Investimento", "Valor hoje", "Por mês", "Em 1 ano", "Em 5 anos", "Total"):
            self.assertIn(excerpt, t)
        self.assertIn("Por mês, em 1 ano e em 5 anos: com as taxas de hoje, sem novos aportes e reaplicando o que vence.", t)
        p = read_pdf(S.generate_report_pdf(wallet()))
        last = [x for x in p[-1] if not x.startswith("página ")]
        self.assertIn("Antes do imposto de renda.", last[-5], "o rodapé com os índices antes do pé da página")
        self.assertEqual(last[-4:], ["Correr", "IA", " Code", "DESENVOLVIMENTO DE SOFTWARES"], "no pé, a marca CorrerIA Code (como no Sobre)")

    def test_pagina_deitada(self):
        self.assertIn(b"/MediaBox [0 0 841.89 595.28]", S.generate_report_pdf(wallet()), "A4 deitada, para caberem as colunas")

    def test_valores_de_cada_linha(self):
        d = data(investimentos=[{"id": "1", "nome": "Pré", "valor": 1000, "indexador": "pre", "taxa": 10, "tipo": "cdb",
                                  "data_valor": date.today().isoformat()},
                                 {"id": "2", "nome": "Parado", "valor": 50, "indexador": "parado", "tipo": "dinheiro"}])
        t = texts(S.generate_report_pdf(d))
        i = t.index("Pré")
        self.assertEqual(t[i + 1:i + 7], ["CDB", "10% a.a. pré", "R$ 1.000,00", "R$ 7,97", "R$ 1.100,00", "R$ 1.610,51"],
                         "hoje, por mês, em 1 e em 5 anos (sem banco nem vencimento: nada escrito)")
        j = t.index("Parado")
        self.assertEqual(t[j + 3:j + 7], ["R$ 50,00", "—", "R$ 50,00", "R$ 50,00"], "parado: sem rendimento por mês")
        k = t.index("Total")
        self.assertEqual(t[k + 1:k + 5], ["R$ 1.050,00", "R$ 7,97", "R$ 1.150,00", "R$ 1.660,51"])

    def test_bens_perdem_com_sinal(self):
        t = texts(S.generate_report_pdf(with_assets(wallet()), inventaria=HOME, show_detail=True))
        self.assertIn("Bem", t)
        self.assertIn("Cômodo", t)
        self.assertIn("Informado em", t)
        i = t.index("TV da sala")
        self.assertEqual(t[i + 1:i + 5], ["Eletrônicos", "Sala", "perde 20% a.a.", "02/11/2025"])
        self.assertTrue(t[i + 6].startswith("–R$ "), f"perde por mês: {t[i + 6]}")
        self.assertIn("Bens: perdem ou ganham por ano a taxa da categoria (Configurações › Opções), contada desde a data informada.", t)
        self.assertEqual(t[t.index("Patrimônio") + 1:t.index("Patrimônio") + 2], ["R$ 150.300,00"])

    def test_1192_a_casa_toda(self):
        t = texts(S.generate_report_pdf(with_assets(wallet()), HOME, show_detail=True))
        self.assertRegex(t[6], r"^5 investimentos em 2 bancos · 4 bens · ", "sem dizer de quem")
        for name in ("Seu dinheiro", "CDB Azul 1", "TV da sala", "De terceiros", "De Carla", "Poupança da Carla", "De Beto", "LCI do Beto"):
            self.assertIn(name, t)

    def test_vazio(self):
        t = texts(S.generate_report_pdf(data()))
        self.assertIn("Nenhum investimento cadastrado.", t)
        self.assertRegex(t[6], r"^0 investimentos · ")
        self.assertNotIn("Por banco", t)
        self.assertFalse(any(x.startswith("Por mês, em 1 ano") for x in t), "sem a nota das colunas")

    def test_nome_comprido_cortado(self):
        d = wallet()
        d["investimentos"][0]["nome"] = "CDB do Banco Azul com um nome tão comprido que não cabe na coluna"
        t = texts(S.generate_report_pdf(d))
        clipped = next(x for x in t if x.startswith("CDB do Banco Azul"))
        self.assertTrue(clipped.endswith("…"))

    def test_varias_paginas(self):
        """Muitos investimentos: a tabela continua na página seguinte (com o título e o cabeçalho) e cada página tem o número."""
        p = read_pdf(S.generate_report_pdf(wallet(60)))
        self.assertGreaterEqual(len(p), 3)
        n = len(p)
        for k, page in enumerate(p, 1):
            self.assertEqual(page[-5:], ["Correr", "IA", " Code", "DESENVOLVIMENTO DE SOFTWARES", f"página {k} de {n}"])
        self.assertEqual(p[1][:3], ["Relatório · GerencIA", "Seu dinheiro (continuação)", "Investimento"])
        all_items = [t for pg in p for t in pg]
        self.assertEqual(sum(1 for t in all_items if t.startswith("CDB Azul ")), 60, "nenhum investimento perdido na troca de página")
        total = all_items.index("Total")
        self.assertEqual(all_items[total - 9], "Tesouro Selic", "o total nunca fica sozinho numa página: vai com a última linha")

    def test_1192_nem_o_nome_da_secao_nem_as_notas_sozinhos_na_folha(self):
        """«De Família» ficava sozinho no pé da folha, com a lista na outra, e a última folha saía só com as notas. Com qualquer número de
        investimentos, o nome da seção vai com o alto da tabela e a primeira linha, as notas com as últimas linhas, e nada passa do pé."""
        value = re.compile(r"^R\$ [\d.]+,\d\d$")
        for n in range(1, 48):
            for who in ("todos", "meus"):
                pgs = pdf_places(S.generate_report_pdf(only_mine(wallet(n)) if who == "meus" else wallet(n)))
                for k, pg in enumerate(pgs):
                    with self.subTest(n=n, quem=who, folha=k + 1):
                        body = [t for t in pg if t[1] < 595.28 - 50]
                        self.assertLessEqual(max(t[1] for t in body), 595.28 - 50)
                        title_list = [t for t in body if t[2] == 12.5 and t[0] < 80]
                        for i, (x, y, _, name) in enumerate(title_list):
                            end = title_list[i + 1][1] if i + 1 < len(title_list) else 1e9
                            self.assertTrue([1 for t in body if y + 20 < t[1] < end and t[2] <= 9.5 and value.match(t[3])], f"{name} sem nenhuma linha embaixo")
                        if any(t[3].startswith("Valores de hoje") for t in body):
                            self.assertTrue([1 for t in body if t[2] == 9.5 or t[2] == 9 and value.match(t[3])], "as notas com os últimos dados")
                self.assertEqual(sum(1 for pg in pgs for t in pg if t[3].startswith("CDB Azul ")), n)
                self.assertEqual(sum(1 for pg in pgs for t in pg if t[3] == "Total"), 1 if who == "meus" else 3)

    def test_1192_a_nota_das_colunas_so_no_pdf(self):
        h = S.generate_report(wallet()).decode()
        self.assertNotIn("Por mês, em 1 ano e em 5 anos", h, "a página não tem essas colunas")
        self.assertIn("Valores de hoje", h)
        self.assertNotIn("text-transform:uppercase;letter-spacing:.04em", h, "o alto da tabela em frase normal, como nos outros apps")

    def test_uma_pagina_sem_numero(self):
        p = read_pdf(S.generate_report_pdf(only_mine(wallet())))
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0][-1], "DESENVOLVIMENTO DE SOFTWARES", "uma página só: sem o número")

    def test_na_cor_do_app(self):
        d = wallet()
        d["ajustes"].update(cor="#ff0000", cor_dia=False)
        self.assertIn(b"1.000 0.000 0.000 rg", zlib_pages(S.generate_report_pdf(d)), "a faixa, o IA e o $ do ícone na cor escolhida")

    def test_sem_corrigir_valores(self):
        d = wallet()
        d["ajustes"]["corrigir"] = False
        self.assertIn("Valores de hoje: o último valor informado de cada investimento. Antes do imposto de renda.",
                      texts(S.generate_report_pdf(d)))


def zlib_pages(b):
    import zlib
    return b"".join(zlib.decompress(b[m.end():m.end() + int(m.group(1))])
                    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", b))


# ---------------------------------------------------------------------------------------------------------------
class TestCashSpreadsheet(unittest.TestCase):
    def test_linhas(self):
        import csv
        import io
        d = data(bancos=[{"id": "b", "nome": "Banco Azul", "contas": [{"id": "k", "pessoa": "Ana"}]}], categorias=[{"id": "c-mer", "nome": "Mercado"}],
                  recorrencias=[{"id": "r-ap", "tipo": "despesa", "descricao": "Reserva", "valor": 500, "dia": 5, "inicio": "2026-01", "aporte": True},
                                {"id": "r-seg", "tipo": "despesa", "descricao": "Seguro", "valor": 1200, "dia": 10, "inicio": "2026-03", "fim": "2027-12", "freq": "anual"}],
                  lancamentos=[{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": 5000, "data": "2026-11-01", "conta": "k", "pago": True,
                                "descontos": [{"descricao": "Plano de saúde", "valor": 400, "categoria": "c-mer"}]},
                               {"id": "m", "tipo": "despesa", "descricao": "Feira", "valor": 1234.5, "data": "2026-11-03", "categoria": "c-mer", "obs": "sábado"},
                               {"id": "a", "tipo": "despesa", "descricao": "Reserva", "valor": 500, "data": "2026-11-05", "recorrencia": "r-ap", "competencia": "2026-11"},
                               {"id": "j", "tipo": "despesa", "descricao": "Ajuste", "valor": 3, "data": "2026-11-04", "ajuste": True},
                               {"id": "p", "tipo": "despesa", "descricao": "Pulado", "valor": 9, "data": "2026-11-06", "pulado": True}])
        b = S.generate_entries_csv(S.normalize(d))
        self.assertTrue(b.startswith("\ufeff".encode()), "o Excel abre com acento")
        rows = list(csv.reader(io.StringIO(b.decode("utf-8-sig")), delimiter=";"))
        hdr, body = rows[0], rows[1:]
        col = lambda name: [r[hdr.index(name)] for r in body]
        self.assertEqual(col("Tipo"), ["Recebimento", "Desconto do recebimento", "Despesa", "Despesa", "Aporte", "Aporte mensal", "Despesa fixa"])
        self.assertNotIn("Pulado", col("Descrição"))
        self.assertEqual(col("Descrição")[1], "Plano de saúde (de Salário)")
        self.assertEqual(col("Valor")[2], "1.234,50", "como no Brasil")
        self.assertEqual(col("Situação")[:3], ["Recebido", "Pago", "A pagar"])
        self.assertEqual(col("Categoria")[3], "Ajuste de saldo")
        self.assertEqual(col("Conta")[:2], ["Banco Azul · Ana"] * 2, "o desconto sai da mesma conta")
        self.assertEqual(col("Data")[-2:], ["todo dia 5", "todo ano, dia 10/03"])
        self.assertEqual(col("Situação")[-1], "desde 2026-03 até 2027-12")
        self.assertEqual(col("Fixo")[-2:], ["Sim", "Anual"])


class TestAIRequests(unittest.TestCase):
    def test_instrucoes_por_modo(self):
        d = S.normalize(data(bancos=[{"id": "b", "nome": "Banco Azul"}], investimentos=[{"id": "i1", "nome": "CDB Azul", "banco": "b", "valor": 1500}]))
        h = S.ia_prompt(d, "holerite", False, "Salário bruto 5.000")
        self.assertIn("recibos de pagamento", h)
        self.assertIn("<<<\nSalário bruto 5.000\n>>>", h)
        self.assertIn("Leia o anexo.", S.ia_prompt(d, "holerite", True, ""))
        inv = S.ia_prompt(d, "invest", True, "")
        self.assertIn("i1 | CDB Azul | Banco Azul | 1500.00", inv, "a IA vê o que já existe para não duplicar")
        self.assertIn("Leia o texto colado", S.ia_prompt(d, "invest", False, "aplicação"))

    def test_ler_uma_imagem_guardada(self):
        import base64
        Replacing(self, IA_MOCK=True)
        S.save(S.empty(), version=False)
        f = S.save_photo({"jpg": base64.b64encode(JPG).decode()})["arquivo"]
        r = S.ai_read({"modo": "invest", "foto": f})
        self.assertEqual(r["entidade"], "ai_task.simulada")
        self.assertTrue(r["itens"])
        with self.assertRaisesRegex(ValueError, "A imagem não foi encontrada"):
            S.ai_read({"modo": "invest", "foto": "20990101-000000-ffffff.jpg"})

    def test_ia_dos_precos_no_home_assistant(self):
        resp = {"r": (200, {"service_response": {"data": {"planos": []}}})}
        ha = FakeServer({"/services/ai_task/generate_data": lambda h, c: resp["r"]})
        self.addCleanup(ha.close)
        Replacing(self, TOKEN="t", HA_API=ha.url, IA_MOCK=False)
        d = data()
        d["ajustes"]["ia_entidade"] = "ai_task.minha"
        self.assertEqual(S.ai_generate(d, "GerencIA: preços", "leia"), {"planos": []})
        sent = json.loads(ha.requests[-1][3])
        self.assertEqual((sent["entity_id"], sent["task_name"]), ("ai_task.minha", "GerencIA: preços"))
        resp["r"] = (200, {"service_response": {}})
        with self.assertRaisesRegex(ValueError, "não devolveu"):
            S.ai_generate(d, "x", "y")
        resp["r"] = (500, "pane")
        with self.assertRaisesRegex(S.HaError, "^A IA recusou o pedido. Resposta dela: «pane».$") as cm:
            S.ai_generate(d, "x", "y")
        self.assertIn("recusou o pedido: pane", cm.exception.technical)

    def test_pagina_de_verdade(self):
        html = "<html><body>Plano R$ 23,90 por mês</body></html>"
        srv = FakeServer({"/precos": (200, html)})
        self.addCleanup(srv.close)
        Replacing(self, SOURCES_MOCK=None)
        self.assertEqual(S.fetch_page({"id": "x", "url": srv.url + "/precos"}), html)
        hdr = srv.requests[-1][2]
        self.assertIn("GerencIA/", hdr["User-Agent"])
        self.assertTrue(hdr["Accept-Language"].startswith("pt-BR"))


class TestAIUsageSensor(unittest.TestCase):
    def setUp(self):
        self.ha = FakeServer({})
        self.ha.route_list = _Everything200()
        self.addCleanup(self.ha.close)
        Replacing(self, TOKEN="t", HA_API=self.ha.url, IA_MOCK=False)
        d = data()
        d["ajustes"]["sensores"] = True
        S.save(d, version=False)

    def test_publica_as_chamadas_de_hoje(self):
        S.record_usage("caixa", "ai_task.x", 100, 50, 1, 1.0, "ok")
        S.publish_usage_of_sensor()
        p = [x for x in self.ha.requests if x[1] == "/states/" + S.SENSOR_OF_USAGE]
        body = json.loads(p[-1][3])
        self.assertGreaterEqual(body["state"], 1)
        self.assertEqual(body["attributes"]["unit_of_measurement"], "chamadas")
        self.assertIn("caixa", body["attributes"]["por_tipo"])

    def test_sem_sensores_ou_sem_ia_nao_publica(self):
        d = S.load()
        d["ajustes"]["ia"] = False
        S.save(d, version=False)
        S.publish_usage_of_sensor()
        self.assertEqual([x for x in self.ha.requests if x[0] == "POST" and x[1] == "/states/" + S.SENSOR_OF_USAGE], [])

    def test_home_assistant_fora_nao_quebra(self):
        Replacing(self, HA_API=f"http://127.0.0.1:{closed_port()}")
        S._sensor_of_usage["dia"] = None
        S.publish_usage_of_sensor()
        self.assertEqual(S._sensor_of_usage["dia"], S.day_usage())


# ---------------------------------------------------------------------------------------------------------------
class TestRoutine(unittest.TestCase):
    def test_uma_volta(self):
        """A rotina de 15 em 15 minutos: índices (se precisa), o ponto do dia, a conexão com outros apps e as dicas."""
        srv = FakeServer({f"/serie/{s}/ultimos/1": (200, [{"data": "31/10/2026", "valor": "12"}]) for s in (432, 4389, 13522, 226)})
        self.addCleanup(srv.close)
        d = data(investimentos=[{"id": "x", "valor": 100, "indexador": "parado"}])
        d["indices"]["fonte"] = "padrao"
        S.save(d, version=False)
        S.DATABASE.write("dados", dict(S.load(), historico=[]))

        class To(Exception):
            pass

        def snooze(_):
            raise To()

        Replacing(self, BCB=srv.url + "/serie/{s}", SOURCES_MOCK=SOURCES, IA_MOCK=True)
        # os sensores em segundo plano ficariam rodando depois daqui e chegariam no Home Assistant de mentira do próximo teste
        Replacing(self, publish_sensors_async=lambda d: None)
        Replacing(self, time=type("T", (), {"sleep": staticmethod(snooze), "time": staticmethod(time.time)}))
        with self.assertRaises(To):
            S.routine()
        d = S.load()
        self.assertEqual((d["indices"]["fonte"], d["indices"]["cdi"]), ("bcb", 12.0))
        self.assertEqual([h["d"] for h in d["historico"]], [date.today().isoformat()], "o ponto de hoje")
        self.assertTrue(os.path.exists(os.path.join(S.SHARE_DIR, "integracao.json")), "a conexão com outros apps publicada")


class TestRoutineWithCorruptData(unittest.TestCase):
    def test_1_192_as_fotos_nao_somem(self):
        """Com os dados que não abriram, a casa parece vazia, e a limpeza das fotos que ninguém usa apagaria todas."""
        for f in os.listdir(S.VERSIONS) if os.path.isdir(S.VERSIONS) else []:
            os.remove(os.path.join(S.VERSIONS, f))
        self.addCleanup(lambda: S.save(data(), version=False, on_top=True))
        os.makedirs(S.PHOTOS, exist_ok=True)
        photo = os.path.join(S.PHOTOS, "20260101-101010-abcdef.jpg")
        with open(photo, "wb") as f:
            f.write(b"\xff\xd8" + b"0" * 300)
        os.utime(photo, (time.time() - 90 * 86400,) * 2)
        self.addCleanup(lambda: os.path.exists(photo) and os.remove(photo))
        empty_out(S.DATA_DIR)  # nem a cópia do dia
        safe_files.write(S.DATABASE.file, "o cartão com defeito")

        class To(Exception):
            pass

        def snooze(_):
            raise To()

        Replacing(self, time=type("T", (), {"sleep": staticmethod(snooze), "time": staticmethod(time.time)}))
        for loop in (S.routine, S.oport_routine):
            with self.assertRaises(To):
                loop()
        self.assertTrue(os.path.exists(photo))
        self.assertEqual(S.notice_data(), {"nao_abriu": True})


if __name__ == "__main__":
    unittest.main()
