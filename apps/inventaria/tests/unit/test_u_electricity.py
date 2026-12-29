"""IN-S02: quanto cada item com medidor gasta de luz por mês (item_energy.py), o preço do kWh do GerencIA, o medidor escolhido no item e as ferramentas do
CorrerIA. A casa é a de teste e os aparelhos são inventados; o Home Assistant é o de mentira."""
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from services import merge_rules
from services import item_energy as L
from assistant import consumables  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
AGORA = datetime(2026, 12, 27, 9, 30, tzinfo=timezone(timedelta(hours=-3)))
AREAS = [{"area_id": "a-coz", "name": "Cozinha"}]
DEVS = [{"id": "d-tom", "name": "Tomada 1", "name_by_user": "Tomada da geladeira", "area_id": "a-coz"}, {"id": "d-reg", "name": "Régua"}, {"id": "d-sol", "name": "Inversor"}]


def med(eid, nome="Energia", **k):
    return {"entity_id": eid, "state": "1", "attributes": {"device_class": "energy", "state_class": "total_increasing", "unit_of_measurement": "kWh", "friendly_name": nome, **k}}


ENTS = [{"entity_id": e, "device_id": d} for e, d in (("sensor.tomada_total", "d-tom"), ("sensor.tomada_hoje", "d-tom"), ("sensor.regua_1", "d-reg"), ("sensor.regua_2", "d-reg"),
                                                       ("sensor.solar_total", "d-sol"))]
ESTADOS = [med("sensor.tomada_total", "Consumo total"), med("sensor.tomada_hoje", "Consumo de hoje"), med("sensor.regua_1", "Régua"), med("sensor.regua_2", "Régua"), med("sensor.solar_total", "Solar"),
           med("sensor.casa", "Casa toda"), med("sensor.potencia", device_class="power"), med("sensor.sem_soma", state_class="measurement"), {"entity_id": "light.x", "state": "on", "attributes": {}}, "torto"]


def dias(ns, ate=1, agora=AGORA):
    """As linhas das estatísticas: ns[-1] é o consumo de «ate» dias atrás."""
    hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    return [{"start": int((hoje - timedelta(days=len(ns) - 1 - i + ate)).timestamp() * 1000), "change": n} for i, n in enumerate(ns)]


class AsContas(UnitBase):
    def test_os_medidores(self):
        v = L.medidores(DEVS, ENTS, AREAS, ESTADOS)
        self.assertEqual([(x["id"], x["nome"], x["aparelho"], x["produz"]) for x in v], [
            ("sensor.casa", "Casa toda", "", False), ("sensor.tomada_hoje", "Consumo de hoje · Tomada da geladeira · Cozinha", "d-tom", False),
            ("sensor.tomada_total", "Consumo total · Tomada da geladeira · Cozinha", "d-tom", False), ("sensor.regua_1", "Régua (regua_1)", "d-reg", False),
            ("sensor.regua_2", "Régua (regua_2)", "d-reg", False), ("sensor.solar_total", "Solar · Inversor", "d-sol", True)], "só os que somam energia; o nome igual leva o id")
        self.assertEqual(L.medidores(None, "x", [3], {}), [])

    def test_o_medidor_de_cada_item(self):
        lidos = L.medidores(DEVS, ENTS, AREAS, ESTADOS)
        gel, tom, tv, sol, sumiu = ({"id": i, **k} for i, k in (("gel", {"medidor": "sensor.tomada_total"}), ("tom", {"ha": ["d-tom"]}), ("tv", {}), ("sol", {"ha": ["d-sol"]}), ("sumiu", {"medidor": "sensor.antigo"})))
        self.assertEqual(L.dos_itens([gel, tom, tv, sol, sumiu], lidos), {"gel": ["sensor.tomada_total"], "tom": ["sensor.tomada_hoje"]},
                         "o escolhido sai do aparelho associado a outro item; a placa solar não é um gasto")
        self.assertEqual(L.dos_itens([tom], lidos), {"tom": ["sensor.tomada_hoje", "sensor.tomada_total"]})

    def test_o_medidor_escrito(self):
        self.assertEqual([L.clean_medidor(x) for x in (" sensor.a_1 ", "switch.a", "sensor.A", "", None, 3)], ["sensor.a_1", "", "", "", "", ""])

    def test_o_pedido_sao_30_dias_inteiros(self):
        p = L.pedido({"sensor.b", "sensor.a"}, AGORA)
        self.assertEqual((p["start_time"], p["end_time"], p["statistic_ids"]), ("2026-11-27T00:00:00-03:00", "2026-12-27T00:00:00-03:00", ["sensor.a", "sensor.b"]))
        self.assertEqual((p["type"], p["period"], p["types"], p["units"]), ("recorder/statistics_during_period", "day", ["change"], {"energy": "kWh"}))

    def test_o_consumo_por_mes(self):
        c = lambda linhas: L.consumo({"m": linhas}, "m", AGORA)  # noqa: E731
        self.assertEqual(c(dias([2.0] * 30)), {"kwh": 60.0, "dias": 30})
        self.assertEqual(c(dias([1.0] * 10)), {"kwh": 30.0, "dias": 10}, "a média dos dias que há, em 30 dias")
        self.assertEqual(c(dias([3.0, 0, 0, 0, 0, 0, 0], ate=1)), {"kwh": 12.86, "dias": 7}, "os dias parados contam")
        self.assertEqual(c(dias([3.0], ate=15)), {"kwh": 6.0, "dias": 15}, "os dias sem linha também")
        self.assertEqual(c(dias([2.0] * 3)), {"kwh": None, "dias": 3}, "três dias não dão um mês")
        self.assertEqual(c([*dias([2.0] * 30), {"start": AGORA.timestamp() * 1000, "change": 50}]), {"kwh": 60.0, "dias": 30}, "o dia de hoje, pela metade, não conta")
        self.assertEqual(c([{"start": "2026-12-17T03:00:00+00:00", "change": 10}, {"start": "x", "change": 5}, {"start": 1e30, "change": 5}, {"change": True}, {"change": None}, 3, *dias([-4.0])]),
                         {"kwh": 30.0, "dias": 10}, "o que veio torto, ou para trás, não conta")
        self.assertIsNone(c([]))
        self.assertIsNone(L.consumo(None, "m", AGORA))

    def test_os_gastos_do_maior_para_o_menor(self):
        r = {"a": dias([2.0] * 30), "b": dias([1.9] * 30), "c": dias([0.01] * 30), "d": dias([5.0] * 2)}
        g = L.gastos({"tv": ["c"], "gel": ["b", "a"], "novo": ["d"], "nada": ["z"]}, r, 1.07, AGORA)
        self.assertEqual(g, [{"id": "gel", "kwh": 60.0, "reais": 64.2, "dias": 30}, {"id": "tv", "kwh": 0.3, "reais": 0.32, "dias": 30}, {"id": "novo", "kwh": None, "reais": None, "dias": 2}],
                         "dois medidores da mesma tomada contam o maior, nunca a soma")
        self.assertEqual([L.txt(x).replace("\u00a0", " ") for x in g], ["R$ 64 por mês", "R$ 0,32 por mês", "medindo há 2 dias"])
        self.assertEqual([L.txt(x).replace("\u00a0", " ") for x in L.gastos({"tv": ["c"], "gel": ["a"]}, r, None, AGORA)], ["60 kWh por mês", "0,3 kWh por mês"])
        self.assertEqual(L.reais(1234.5).replace("\u00a0", " "), "R$ 1.234")


class NaCasa(UnitBase):
    def setUp(self):
        super().setUp()
        self.ha = self.fake_ha()
        self.ha.areas, self.ha.devices, self.ha.registry = AREAS, json.loads(json.dumps(DEVS)), ENTS
        self.ha.states = [*self.ha.states, *[x for x in ESTADOS if isinstance(x, dict)]]
        self.ha.consumo = {"sensor.tomada_total": [2.0] * 30, "sensor.tomada_hoje": [2.0] * 30, "sensor.regua_1": [0.5] * 30}
        zera = lambda: (S._aparelhos.update(em=None, v=[], luz=[]), S._luz.update(em=None, de=None, r={}))  # noqa: E731
        zera()
        self.addCleanup(zera)
        self.pasta = tempfile.mkdtemp(prefix="inv-luz-")
        p = mock.patch.object(S, "GERENCIA_ARQ", os.path.join(self.pasta, "integracao.json"))
        p.start()
        self.addCleanup(p.stop)
        self.preco(1.07)
        self.store.settings.update(aparelhos=True, luz=True)
        self.it, self.outro = self.items_in("sala")[:2]

    def preco(self, v, arq="integracao.json"):
        with open(os.path.join(self.pasta, arq), "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", "kwh_preco": v}, f)

    def poe(self, muda, it=None):
        return self.store.update_item((it or self.it)["id"], muda, "Ana")

    def rota(self):
        h = mock.Mock()
        S.r_luz(h, {})
        return h.send_json.call_args[0][0]

    def test_a_rota(self):
        self.poe({"ha": ["d-tom"]})
        self.poe({"medidor": "sensor.regua_1"}, self.outro)
        r = self.rota()
        self.assertEqual(r["gastos"], [{"id": self.it["id"], "kwh": 60.0, "reais": 64.2, "dias": 30}, {"id": self.outro["id"], "kwh": 15.0, "reais": 16.05, "dias": 30}])
        self.assertEqual((r["preco"], len(r["medidores"])), (1.07, 6))
        with mock.patch.object(S, "ha_ws", side_effect=AssertionError("de novo")):
            self.assertEqual(self.rota()["gastos"][0]["kwh"], 60.0, "as estatísticas valem uma hora")
        self.poe({"medidor": ""}, self.outro)
        self.assertEqual([g["id"] for g in self.rota()["gastos"]], [self.it["id"]])
        self.store.settings["luz"] = False
        self.assertEqual(self.rota(), {"gastos": [], "preco": None, "medidores": []})
        self.store.settings.update(luz=True, aparelhos=False)
        self.assertFalse(S.luz_on(), "sem os aparelhos, nada")

    def test_sem_o_home_assistant(self):
        self.poe({"ha": ["d-tom"]})
        self.ha.ws_fail = True
        r = self.rota()
        self.assertEqual((r["gastos"], r["erro"]), ([], "O Home Assistant não respondeu. Tente de novo em instantes."))
        with self.assertRaises(values.ErroFerramenta):
            consumables._gasto_de_luz({})

    def test_o_preco_do_kwh(self):
        self.assertEqual(S.gerencia_kwh(), 1.07)
        for ruim in (0, -1, True, "1", None, 99):
            self.preco(ruim)
            self.assertIsNone(S.gerencia_kwh(), ruim)
        self.preco(0.95, "correria.json")
        self.assertEqual(S.gerencia_kwh(), 0.95, "um GerencIA de antes do 1.217.0")
        with open(os.path.join(self.pasta, "integracao.json"), "w", encoding="utf-8") as f:
            f.write("[")
        self.assertEqual(S.gerencia_kwh(), 0.95)

    def test_o_medidor_e_de_um_item_so(self):
        it = self.store.create_items([{"name": "Ferro", "room": "sala", "medidor": "sensor.regua_2"}], "Ana")[0]
        self.assertEqual(it["medidor"], "sensor.regua_2")
        with self.assertRaises(S.ApiError) as e:
            self.poe({"medidor": "sensor.regua_2"})
        self.assertEqual((e.exception.status, e.exception.msg), (409, "Este medidor já é de Ferro."))
        self.poe({"medidor": "sensor.regua_1"})
        self.assertEqual(self.store.item(self.it["id"])["medidor"], "sensor.regua_1")
        self.poe({"name": "Outro nome"})
        self.assertEqual(self.store.item(self.it["id"])["medidor"], "sensor.regua_1", "sem o campo, fica")
        self.poe({"medidor": "torto"})
        self.assertNotIn("medidor", self.store.item(self.it["id"]))

    def test_juntar_leva_o_medidor(self):
        novo, veio = merge_rules.junta({"id": "a", "name": "A", "room": "sala"}, [{"id": "b", "name": "B", "room": "sala", "medidor": "sensor.x"}])
        self.assertEqual((novo["medidor"], veio["campos"]), ("sensor.x", ["o medidor de luz"]))

    def test_o_arquivo_feito_a_mao(self):
        lig = set()
        a, b = {"medidor": "sensor.x"}, {"medidor": "sensor.x"}
        S._aparelho_do_arquivo(a, lig), S._aparelho_do_arquivo(b, lig)
        self.assertEqual((a, b), ({"medidor": "sensor.x"}, {}), "cada medidor num item só")

    def test_as_ferramentas(self):
        usa = lambda nome, **a: F.chamar(nome, a, ANA)  # noqa: E731
        self.assertIn("medidor de luz", usa("editar_item", id=self.it["id"], medidor_de_luz="sensor.tomada_total"))
        self.assertIn("Não achei esse medidor", str(self.recusa(usa, "editar_item", id=self.it["id"], medidor_de_luz="sensor.nada")))
        r = json.loads(usa("gasto_de_luz", medidores=True))
        self.assertEqual((r["itens"][0]["id"], r["itens"][0]["por_mes"], r["itens"][0]["kwh_por_mes"], r["total_por_mes"], r["preco_do_kwh"]), (self.it["id"], "R$ 64 por mês", 60.0, "R$ 64", 1.07))
        self.assertIn({"id": "sensor.casa", "nome": "Casa toda"}, r["medidores"])
        self.assertEqual(json.loads(usa("ver_item", id=self.it["id"]))["luz"], "R$ 64 por mês")
        self.preco(None)
        r = json.loads(usa("gasto_de_luz"))
        self.assertIn("Conta de luz", r["aviso"])
        self.assertNotIn("medidores", r)
        self.assertNotIn("total_por_mes", r)
        usa("mudar_opcoes", gasto_de_luz=False)
        self.assertFalse(S.luz_on())
        self.assertIn('"gasto_de_luz": false', usa("opcoes"))
        self.assertIn("desligado", str(self.recusa(usa, "gasto_de_luz")))

    def recusa(self, usa, nome, **a):
        with self.assertRaises(values.ErroFerramenta) as e:
            usa(nome, **a)
        return e.exception
