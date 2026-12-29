"""IN-S01: até que dia dá para devolver o que veio pela internet: as contas, o que o item guarda, o aviso no celular (o mesmo horário e as mesmas
pessoas da garantia) e o CorrerIA."""
import json
import os
import unittest
from datetime import date, datetime
import unittest.mock as mock

from _boot import server as S
from test_u_warranty_notice import Base, H

from services import return_period
from assistant import items  # noqa: E402
from assistant import overview  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

HOJE = date(2026, 11, 4)


class Contas(unittest.TestCase):
    def test_o_prazo_que_vale(self):
        p = lambda chegou, gar="", hoje=HOJE: return_period.prazo(chegou, gar, hoje)  # noqa: E731
        self.assertEqual(p("2026-12-26", hoje=date(2026, 12, 26)), ("devolver", "2027-01-02", 7), "o dia da chegada não conta")
        self.assertEqual(p("2026-10-28"), ("devolver", "2026-11-04", 0), "o último dia ainda vale")
        self.assertEqual(p("2026-10-27"), ("defeito", "2027-01-25", 82), "passou: os 90 dias da chegada")
        self.assertEqual(p("2026-10-27", "2027-10-27"), ("defeito", "2028-01-25", 447), "com a garantia, os 90 contam do fim dela")
        self.assertEqual(p("2026-10-27", "2026-01-01"), p("2026-10-27"), "uma garantia de antes da chegada não encurta")
        self.assertEqual(p("2026-08-06"), ("defeito", "2026-11-04", 0))
        for nada in ("2026-08-05", "", None, "torto", "2026-13-01"):
            self.assertIsNone(p(nada), nada)
        self.assertEqual(p("2026-10-27", "torta"), p("2026-10-27"))


class Hoje(Base):
    def setUp(self):
        super().setUp()
        q = mock.patch.object(S, "news_today", lambda: HOJE)
        q.start()
        self.addCleanup(q.stop)


class NoItem(Hoje):
    def test_o_que_o_item_guarda(self):
        r = self.store.data["rooms"][0]["id"]
        it = self.store.create_items([{"name": "Fone", "room": r, "arrived": "01/11/2026"}], "Ana")[0]
        self.assertEqual(it["arrived"], "2026-11-01")
        self.assertNotIn("arrived", self.store.create_items([{"name": "Fone", "room": r}], "Ana")[0])
        self.assertEqual(self.store.update_item(it["id"], {"name": "Fone novo"}, "Ana")["arrived"], "2026-11-01")
        self.assertEqual(self.store.update_item(it["id"], {"arrived": "2026-11-05"}, "Ana")["arrived"], "2026-11-05", "um dia de folga")
        for ruim in ("2026-13-40", "ontem", "1999-01-01", "2099-01-01"):
            self.assertApiError(400, S.clean_arrived, ruim)
        self.store.settings["garantia"] = False
        self.assertEqual(self.store.update_item(it["id"], {"arrived": ""}, "Ana")["arrived"], "2026-11-05", "desligada, o dia gravado fica")
        self.assertIsNone(S.prazo_devolver(it, HOJE))
        self.store.settings["garantia"] = True
        self.assertNotIn("arrived", self.store.update_item(it["id"], {"arrived": ""}, "Ana"))
        self.assertIsNone(S.prazo_devolver(None))

    def test_importar_liga_a_garantia(self):
        self.assertIn("garantia", S.partes_de({"rooms": [{"id": "r"}], "items": [{"room": "r", "arrived": "2026-11-01"}]}))


class Aviso(Base):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia_aviso=False, devolver_aviso=True)
        self.addCleanup(lambda: os.path.exists(S.DEVOLVER_ARQ) and os.remove(S.DEVOLVER_ARQ))

    def chegou(self, iid, dia):
        self.item(iid)["arrived"] = dia
        return self.item(iid)["name"]

    def test_dois_dias_antes_uma_vez_so(self):
        a, b, c = self.chegou("sal-001", "2026-10-30"), self.chegou("coz-001", "2026-10-28"), self.chegou("sal-002", "2026-10-29")
        self.chegou("sal-003", "2026-10-31"), self.chegou("sal-004", "2026-10-27")  # faltam 3 dias; o prazo passou
        self.assertEqual(S.devolver_tick(datetime(2026, 11, 4, 9, 59)), 0, "antes do horário")
        self.assertEqual(S.devolver_tick(datetime(2026, 11, 4, 10, 0)), 3)
        self.assertEqual(self.msgs(), [f"Dá para devolver: {b} até hoje, {c} até amanhã e {a} até 06/11/2026."])
        self.assertEqual((self.enviados[0][0], self.enviados[0][1]["title"], self.enviados[0][1]["data"]["url"]), ("mobile_app_cel_ana", "InventarIA · 📦 Devolução", "/app/a1b2_inventario/agora"))
        self.assertEqual(S.devolver_tick(datetime(2026, 11, 4, 18, 0)), 0)
        self.assertEqual(S.devolver_tick(datetime(2026, 11, 5, 10, 0)), 1, "no dia seguinte, só o que entrou")
        self.assertEqual((self.msgs()[1], self.enviados[-1][1]["data"]["url"]), (f"{self.item('sal-003')['name']}: dá para devolver até 07/11/2026.", "/app/a1b2_inventario/i/sal-003"))
        self.assertEqual(S.garantias_tick(datetime(2026, 11, 4, 10, 0)), 0, "o da garantia está desligado")
        self.assertFalse(os.path.exists(S.GARANTIAS_ARQ))

    def test_desligado_e_muitos(self):
        for i in ("sal-001", "sal-002"):
            self.chegou(i, "2026-10-28")
        self.store.settings["devolver_aviso"] = False
        self.assertEqual(S.devolver_tick(datetime(2026, 11, 4, 10, 0)), 0)
        n = S.devolver_notice([{"id": str(i), "name": f"Item {i}", "devolver": "2026-11-06"} for i in range(8)], HOJE)
        self.assertTrue(n["message"].endswith("Item 5 até 06/11/2026 e mais 2."), n["message"])

    def test_testar_e_a_volta(self):
        with mock.patch.object(S, "pessoa_da_tela", lambda h: {"id": "person.ana"}), mock.patch.object(S, "news_today", lambda: HOJE):
            h = H()
            S.r_garantias_notify_test(h, {})
            self.assertEqual((h.out, self.enviados[-1][1]["title"], self.msgs()), ({"ok": True, "sent": 1}, "InventarIA · 📦 Devolução (teste)", ["Fone de exemplo: dá para devolver até 06/11/2026."]))
            self.store.settings["garantia_aviso"] = True
            S.r_garantias_notify_test(h, {})
            self.assertEqual(self.enviados[-1][1]["title"], "InventarIA · 📅 Garantia (teste)")

        class Fim(BaseException):
            pass
        feitos = []
        with mock.patch.object(S.time, "sleep", side_effect=[None, None, Fim]), mock.patch.object(S, "garantias_tick", side_effect=[S.ApiError(502, "fora"), ValueError("x")]), \
                mock.patch.object(S, "devolver_tick", side_effect=lambda: feitos.append(1)), self.assertLogs(S.log, "INFO") as logs, self.assertRaises(Fim):
            S.garantias_loop()
        self.assertEqual(len(feitos), 2, "um aviso que falhou não segura o outro")
        self.assertEqual([r.getMessage() for r in logs.records][:2], ["aviso de garantia: fora", "aviso de garantia"])


class NoCorrerIA(Hoje):
    def test_ler_e_gravar(self):
        it = self.item("sal-001")
        it.pop("warranty", None)
        items._editar({"id": it["id"], "chegou_em": "2026-11-01"}, "Ana")
        self.assertEqual(self.item("sal-001")["arrived"], "2026-11-01")
        self.assertEqual(values._prazo(self.item("sal-001")), {"chegou_em": "2026-11-01", "devolver_ate": "2026-11-08"})
        self.assertEqual(json.loads(items._ver({"id": "sal-001"}))["devolver_ate"], "2026-11-08")
        linhas = [x for x in json.loads(overview._agora())["linhas"] if x["texto"] == it["name"]]
        self.assertEqual(linhas, [{"texto": it["name"], "detalhe": "dá para devolver até 08/11/2026", "tipo": "garantia"}])
        self.item("sal-001")["arrived"] = "2026-10-28"
        self.assertEqual([(x["detalhe"], x["tom"]) for x in json.loads(overview._agora())["linhas"] if x["texto"] == it["name"]], [("dá para devolver até hoje", "hoje")])
        self.item("sal-001")["arrived"] = "2026-10-01"
        self.assertEqual(values._prazo(self.item("sal-001")), {"chegou_em": "2026-10-01", "reclamar_defeito_ate": "2026-12-30"})
        self.item("sal-001")["arrived"] = "2025-10-01"
        self.assertEqual(values._prazo(self.item("sal-001")), {"chegou_em": "2025-10-01"})
        items._editar({"id": it["id"], "chegou_em": ""}, "Ana")
        self.assertNotIn("arrived", self.item("sal-001"))
        with self.assertRaisesRegex(values.ErroFerramenta, "AAAA-MM-DD"):
            values._chegou("ontem")
        with self.assertRaisesRegex(values.ErroFerramenta, "num item da casa ou num bem"):
            values._chegou("2026-11-01", cons=True)
        self.store.settings["garantia"] = False
        with self.assertRaises(values.ErroFerramenta):
            values._chegou("2026-11-01")


if __name__ == "__main__":
    unittest.main()
