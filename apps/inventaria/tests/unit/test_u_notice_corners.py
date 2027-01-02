"""Os avisos no celular e os sensores, no limite de quantos cabem e de quando saem. Casa de teste, hoje 04/11/2026."""
import io
import unittest
import unittest.mock as mock
import urllib.error
from datetime import date, datetime

from _boot import UnitBase

from data import files
from integrations import home_assistant as H
from services import pending_notices as N, warranty as W
import settings

TODAY = date(2026, 11, 4)
TV, SOUND = "sal-007", "sal-009"


class Warranties(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, garantia_aviso=True, devolver_aviso=True)

    def test_six_names_fit(self):
        """Seis nomes cabem no aviso; o sétimo vira «mais 1»."""
        items = [{"id": str(n), "name": f"Item {n}", "warranty": "2026-11-05", "devolver": "2026-11-05"} for n in range(1, 8)]
        self.assertEqual(W.warranty_notice(items[:6], TODAY)["message"], "6 garantias acabam amanhã: Item 1, Item 2, Item 3, Item 4, Item 5 e Item 6.")
        self.assertEqual(W.warranty_notice(items, TODAY)["message"], "7 garantias acabam amanhã: Item 1, Item 2, Item 3, Item 4, Item 5, Item 6 e mais 1.")
        self.assertTrue(W.return_notice(items[:6], TODAY)["message"].endswith("Item 5 até amanhã e Item 6 até amanhã."))
        self.assertTrue(W.return_notice(items, TODAY)["message"].endswith("Item 6 até amanhã e mais 1."))

    def test_the_order_of_the_same_day(self):
        """Os que acabam no mesmo dia vão por ordem alfabética."""
        self.item(TV).update(arrived="2026-10-29", name="Zebra")
        self.item(SOUND).update(arrived="2026-10-29", name="Abajur")
        self.assertEqual([(n, it["name"]) for n, it in W.return_logo(TODAY, 1)], [(1, "Abajur"), (1, "Zebra")])

    def test_what_was_already_said(self):
        """A garantia que acaba hoje continua anotada como avisada; a de ontem sai da lista."""
        files.write_json_atomic(W.WARRANTIES_FILE, {"dia": "2026-11-03", "avisadas": {TV: "2026-11-04", SOUND: "2026-11-03"}})
        self.item(TV)["warranty"] = "2026-11-04"
        with mock.patch.object(W, "warranty_for", lambda: ["person.ana"]), mock.patch.object(W, "send_warranty_notice") as sent:
            self.assertEqual(W.warranties_tick(datetime(2026, 11, 4, 23, 59)), 0)
        self.assertFalse(sent.called)
        self.assertEqual(files.read_json(W.WARRANTIES_FILE), {"dia": "2026-11-04", "avisadas": {TV: "2026-11-04"}})


class Waiting(UnitBase):
    def tick(self, now, kind="novidades", args=(2, 0, [])):
        files.write_json_atomic(N.WAITING_FILE, [{"desde": "2026-11-01T10:00:00", "kind": kind, "args": list(args)}])
        with mock.patch.object(N.notify, "send_news_notice"), mock.patch.object(N.recall_alerts, "send_recall_notice"):
            return N.waiting_tick(now)

    def test_three_days(self):
        """O aviso que ninguém recebeu espera até três dias."""
        with mock.patch.object(N.news_settings, "news_notice_text", lambda: True), mock.patch.object(N.news_settings, "news_for", lambda: ["person.ana"]):
            self.assertEqual([self.tick(datetime(2026, 11, 4, *at)) for at in ((9, 59, 59), (10, 0, 0))], [1, 0])

    def test_only_what_is_on(self):
        """Com o aviso desligado, ou sem ninguém para receber, o que esperava não vai."""
        now = datetime(2026, 11, 1, 11)
        for module, text, people, kind, args in ((N.news_settings, "news_notice_text", "news_for", "novidades", (2, 0, [])), (N.manual_recall, "recall_notice_text", "recall_for", "recall", ("TV", "Recall", [TV]))):
            for on, who, sent in ((True, ["person.ana"], 1), (False, ["person.ana"], 0), (True, [], 0)):
                with mock.patch.object(module, text, lambda on=on: on), mock.patch.object(module, people, lambda who=who: who):
                    self.assertEqual(self.tick(now, kind, args), sent, (kind, on, who))


class HomeAssistant(UnitBase):
    def test_the_address_of_the_commands(self):
        self.assertEqual(H.HA_WS, "ws://supervisor/core/websocket")

    def refused(self, method, error):
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "t"), mock.patch.object(H.urllib.request, "urlopen", side_effect=error), mock.patch.object(settings.log, "info") as log:
            with self.assertRaises(settings.ApiError) as e:
                H.ha_request(method, "/states/sensor.x?a=1")
        return e.exception, log.call_args

    def test_what_goes_to_the_log(self):
        """O sensor que ainda não existe é perguntado à toa e não enche o Registro; o resto fica lá."""
        http = lambda code: urllib.error.HTTPError("x", code, "x", {}, io.BytesIO(b'{"message": "nada"}'))  # noqa: E731
        for method, code, logged in (("GET", 404, False), ("GET", 500, True), ("POST", 404, True), ("POST", 500, True)):
            e, log = self.refused(method, http(code))
            self.assertEqual((bool(log), e.status, e.said), (logged, 502, "nada"), (method, code))

    def test_when_it_took_long(self):
        """O tempo que acabou, dito de um jeito ou de outro, é diferente de não abrir."""
        for error, long in ((TimeoutError(), True), (urllib.error.URLError("timed out"), True), (urllib.error.URLError("refused"), False)):
            e, _log = self.refused("GET", error)
            self.assertEqual((e.status, e.took_long), (504, long), error)


if __name__ == "__main__":
    unittest.main()
