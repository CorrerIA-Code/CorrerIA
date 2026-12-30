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

TODAY = date(2026, 11, 4)


class Accounts(unittest.TestCase):
    def test_o_prazo_que_vale(self):
        p = lambda arrived, war="", today=TODAY: return_period.due_date(arrived, war, today)  # noqa: E731
        self.assertEqual(p("2026-12-26", today=date(2026, 12, 26)), ("devolver", "2027-01-02", 7), "o dia da chegada não conta")
        self.assertEqual(p("2026-10-28"), ("devolver", "2026-11-04", 0), "o último dia ainda vale")
        self.assertEqual(p("2026-10-27"), ("defeito", "2027-01-25", 82), "passou: os 90 dias da chegada")
        self.assertEqual(p("2026-10-27", "2027-10-27"), ("defeito", "2028-01-25", 447), "com a garantia, os 90 contam do fim dela")
        self.assertEqual(p("2026-10-27", "2026-01-01"), p("2026-10-27"), "uma garantia de antes da chegada não encurta")
        self.assertEqual(p("2026-08-06"), ("defeito", "2026-11-04", 0))
        for nothing_val in ("2026-08-05", "", None, "torto", "2026-13-01"):
            self.assertIsNone(p(nothing_val), nothing_val)
        self.assertEqual(p("2026-10-27", "torta"), p("2026-10-27"))


class Today(Base):
    def setUp(self):
        super().setUp()
        q = mock.patch.object(S, "news_today", lambda: TODAY)
        q.start()
        self.addCleanup(q.stop)


class NoItem(Today):
    def test_o_que_o_item_guarda(self):
        r = self.store.data["rooms"][0]["id"]
        it = self.store.create_items([{"name": "Fone", "room": r, "arrived": "01/11/2026"}], "Ana")[0]
        self.assertEqual(it["arrived"], "2026-11-01")
        self.assertNotIn("arrived", self.store.create_items([{"name": "Fone", "room": r}], "Ana")[0])
        self.assertEqual(self.store.update_item(it["id"], {"name": "Fone novo"}, "Ana")["arrived"], "2026-11-01")
        self.assertEqual(self.store.update_item(it["id"], {"arrived": "2026-11-05"}, "Ana")["arrived"], "2026-11-05", "um dia de folga")
        for bad in ("2026-13-40", "ontem", "1999-01-01", "2099-01-01"):
            self.assertApiError(400, S.clean_arrived, bad)
        self.store.settings["garantia"] = False
        self.assertEqual(self.store.update_item(it["id"], {"arrived": ""}, "Ana")["arrived"], "2026-11-05", "desligada, o dia gravado fica")
        self.assertIsNone(S.return_due_date(it, TODAY))
        self.store.settings["garantia"] = True
        self.assertNotIn("arrived", self.store.update_item(it["id"], {"arrived": ""}, "Ana"))
        self.assertIsNone(S.return_due_date(None))

    def test_importar_liga_a_garantia(self):
        self.assertIn("garantia", S.parts_of({"rooms": [{"id": "r"}], "items": [{"room": "r", "arrived": "2026-11-01"}]}))


class Notice(Base):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia_aviso=False, devolver_aviso=True)
        self.addCleanup(lambda: os.path.exists(S.RETURN_FILE) and os.remove(S.RETURN_FILE))

    def arrived(self, iid, day):
        self.item(iid)["arrived"] = day
        return self.item(iid)["name"]

    def test_dois_dias_antes_uma_vez_so(self):
        a, b, c = self.arrived("sal-001", "2026-10-30"), self.arrived("coz-001", "2026-10-28"), self.arrived("sal-002", "2026-10-29")
        self.arrived("sal-003", "2026-10-31"), self.arrived("sal-004", "2026-10-27")  # faltam 3 dias; o prazo passou
        self.assertEqual(S.return_tick(datetime(2026, 11, 4, 9, 59)), 0, "antes do horário")
        self.assertEqual(S.return_tick(datetime(2026, 11, 4, 10, 0)), 3)
        self.assertEqual(self.msgs(), [f"Dá para devolver: {b} até hoje, {c} até amanhã e {a} até 06/11/2026."])
        self.assertEqual((self.sent[0][0], self.sent[0][1]["title"], self.sent[0][1]["data"]["url"]), ("mobile_app_cel_ana", "InventarIA · 📦 Devolução", "/app/a1b2_inventario/agora"))
        self.assertEqual(S.return_tick(datetime(2026, 11, 4, 18, 0)), 0)
        self.assertEqual(S.return_tick(datetime(2026, 11, 5, 10, 0)), 1, "no dia seguinte, só o que entrou")
        self.assertEqual((self.msgs()[1], self.sent[-1][1]["data"]["url"]), (f"{self.item('sal-003')['name']}: dá para devolver até 07/11/2026.", "/app/a1b2_inventario/i/sal-003"))
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 10, 0)), 0, "o da garantia está desligado")
        self.assertFalse(os.path.exists(S.WARRANTIES_FILE))

    def test_desligado_e_muitos(self):
        for i in ("sal-001", "sal-002"):
            self.arrived(i, "2026-10-28")
        self.store.settings["devolver_aviso"] = False
        self.assertEqual(S.return_tick(datetime(2026, 11, 4, 10, 0)), 0)
        n = S.return_notice([{"id": str(i), "name": f"Item {i}", "devolver": "2026-11-06"} for i in range(8)], TODAY)
        self.assertTrue(n["message"].endswith("Item 5 até 06/11/2026 e mais 2."), n["message"])

    def test_testar_e_a_volta(self):
        with mock.patch.object(S, "screen_person", lambda h: {"id": "person.ana"}), mock.patch.object(S, "news_today", lambda: TODAY):
            h = H()
            S.r_warranties_notify_test(h, {})
            self.assertEqual((h.out, self.sent[-1][1]["title"], self.msgs()), ({"ok": True, "sent": 1}, "InventarIA · 📦 Devolução (teste)", ["Fone de exemplo: dá para devolver até 06/11/2026."]))
            self.store.settings["garantia_aviso"] = True
            S.r_warranties_notify_test(h, {})
            self.assertEqual(self.sent[-1][1]["title"], "InventarIA · 📅 Garantia (teste)")

        class End(BaseException):
            pass
        done = []
        with mock.patch.object(S.time, "sleep", side_effect=[None, None, End]), mock.patch.object(S, "warranties_tick", side_effect=[S.ApiError(502, "fora"), ValueError("x")]), \
                mock.patch.object(S, "return_tick", side_effect=lambda: done.append(1)), self.assertLogs(S.log, "INFO") as logs, self.assertRaises(End):
            S.warranties_loop()
        self.assertEqual(len(done), 2, "um aviso que falhou não segura o outro")
        self.assertEqual([r.getMessage() for r in logs.records][:2], ["aviso de garantia: fora", "aviso de garantia"])


class InCorrerIA(Today):
    def test_ler_e_gravar(self):
        it = self.item("sal-001")
        it.pop("warranty", None)
        items._edit({"id": it["id"], "chegou_em": "2026-11-01"}, "Ana")
        self.assertEqual(self.item("sal-001")["arrived"], "2026-11-01")
        self.assertEqual(values._due_date(self.item("sal-001")), {"chegou_em": "2026-11-01", "devolver_ate": "2026-11-08"})
        self.assertEqual(json.loads(items._view({"id": "sal-001"}))["devolver_ate"], "2026-11-08")
        rows = [x for x in json.loads(overview._now())["linhas"] if x["texto"] == it["name"]]
        self.assertEqual(rows, [{"texto": it["name"], "detalhe": "dá para devolver até 08/11/2026", "tipo": "garantia"}])
        self.item("sal-001")["arrived"] = "2026-10-28"
        self.assertEqual([(x["detalhe"], x["tom"]) for x in json.loads(overview._now())["linhas"] if x["texto"] == it["name"]], [("dá para devolver até hoje", "hoje")])
        self.item("sal-001")["arrived"] = "2026-10-01"
        self.assertEqual(values._due_date(self.item("sal-001")), {"chegou_em": "2026-10-01", "reclamar_defeito_ate": "2026-12-30"})
        self.item("sal-001")["arrived"] = "2025-10-01"
        self.assertEqual(values._due_date(self.item("sal-001")), {"chegou_em": "2025-10-01"})
        items._edit({"id": it["id"], "chegou_em": ""}, "Ana")
        self.assertNotIn("arrived", self.item("sal-001"))
        with self.assertRaisesRegex(values.ToolError, "AAAA-MM-DD"):
            values._arrived("ontem")
        with self.assertRaisesRegex(values.ToolError, "num item da casa ou num bem"):
            values._arrived("2026-11-01", cons=True)
        self.store.settings["garantia"] = False
        with self.assertRaises(values.ToolError):
            values._arrived("2026-11-01")


if __name__ == "__main__":
    unittest.main()
