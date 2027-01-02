"""Os sensores do Home Assistant no limite: o empate no nome, o que acaba hoje, os 15 minutos justos, o sensor sumido e a casa sem Home Assistant.
Casa de teste, hoje 04/11/2026."""
import unittest
from datetime import date
from unittest import mock

from _boot import UnitBase, server as S

from integrations import sensors
import settings

NOW = 1_793_800_000.0


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ha_sensors=True, garantia=True, consumiveis=True)
        self.area = self.store.create_room({"kind": "consumiveis"})["id"]

    def consumable(self, name, until):
        it = self.store.create_items([{"room": self.area, "name": name, "validade": "2027-12-31"}], "Ana")[0]
        self.store.item(it["id"])["validade"] = until


class States(Base):
    def test_a_tie_goes_by_the_name(self):
        """Os que acabaram ou acabam no mesmo dia vêm pela ordem do nome."""
        for name in ("Vela", "Arroz"):
            self.consumable(name, "2026-10-01")
        for iid, name in (("sal-007", "TV da sala"), ("sal-009", "Caixa de som")):
            self.store.item(iid).update(name=name, warranty="2026-11-20")
        self.assertEqual([x["nome"] for x in sensors.consumables_state()["attributes"]["itens"]], ["Arroz", "Vela"])
        self.assertEqual([x["nome"] for x in sensors.warranties_state()["attributes"]["itens"]], ["Caixa de som", "TV da sala"])

    def test_the_recalls_by_the_name(self):
        """Os recalls, pela ordem do nome do item."""
        recall = {"news": {"novidades": [{"tipo": "recall", "titulo": "Troca da peça", "data": "2026-10-01"}]}}
        with mock.patch.object(sensors.news_mod, "news_read", lambda: {"itens": {i["id"]: recall for i in self.items_in("sala")}}):
            names = [x["item"] for x in sensors.recall_state()["attributes"]["itens"]]
        self.assertGreater(len(names), 2)
        self.assertEqual(names, sorted(names, key=S.fold))

    def test_what_ends_today_is_the_next(self):
        """O que acaba hoje ainda é o próximo a acabar."""
        for name, until in (("Café", "2026-11-04"), ("Arroz", "2026-11-05")):
            self.consumable(name, until)
        about = sensors.consumables_state()["attributes"]
        self.assertEqual((about["proximo"], about["proximo_em"]), ("Café", "2026-11-04"))

    def test_only_the_assets(self):
        """Com só os bens ligados, o sensor das garantias existe; no dia pedido, a conta é a daquele dia."""
        self.store.item("sal-007")["warranty"] = "2027-03-10"
        self.assertEqual([sensors.warranties_state(d)["state"] for d in (None, date(2027, 3, 1))], [0, 1])
        self.store.settings.update(itens=False, bens=True)
        self.assertEqual(sensors.warranties_state()["state"], 0)


class Publish(Base):
    def setUp(self):
        super().setUp()
        self.sent, self.fails = [], None
        for p in (mock.patch.object(sensors.home_assistant, "ha_request", self.request), mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"),
                  mock.patch.object(sensors.requests, "ai_enabled", lambda: True), mock.patch.object(sensors.news_settings, "news_enabled", lambda: True)):
            p.start()
            self.addCleanup(p.stop)

    def request(self, method, path, *a, **k):
        self.sent.append((method, path.rsplit("/", 1)[-1]))
        if self.fails:
            raise self.fails

    def at(self, when, fn):
        self.sent.clear()
        with mock.patch.object(sensors.time, "time", lambda: when):
            fn()
        return len(self.sent)

    def test_fifteen_minutes(self):
        """Sem mudança, o sensor vai de novo aos 15 minutos justos, e não um segundo antes."""
        for fn, n in ((sensors.publish_recall_sensor, 1), (sensors.publish_more_sensors, 2)):
            self.assertEqual([self.at(NOW + s, fn) for s in (0, 899, 900)], [n, 0, n], fn.__name__)

    def test_five_minutes(self):
        """A conferência de quem sumiu é aos 5 minutos justos."""
        sensors._restore_sensors["visto"] = NOW
        with mock.patch.object(sensors, "sent_sensors", lambda: ["sensor.x"]), mock.patch.object(sensors, "gone_from_home_assistant") as gone:
            gone.return_value = False
            self.at(NOW + 299, lambda: sensors.sensors_back(NOW + 299))
            self.assertEqual(gone.call_count, 0)
            self.at(NOW + 300, lambda: sensors.sensors_back(NOW + 300))
            self.assertEqual(gone.call_count, 1)

    def test_what_means_gone(self):
        """Sumiu: o 502 com 404 ou «not found». Um 503 com 404 no texto, ou um 502 de outro erro, não."""
        said = []
        for status, technical in ((502, "HTTP 404"), (502, "Entity Not Found"), (502, "timeout"), (503, "HTTP 404")):
            self.fails = settings.technical_error(status, "não deu", technical)
            said.append(sensors.gone_from_home_assistant("sensor.x"))
        self.assertEqual(said, [True, True, False, False])

    def test_without_home_assistant(self):
        """Sem o Home Assistant, ou na demonstração, nenhum pedido sai."""
        for token, mocked in ((None, False), ("x", True)):
            with mock.patch.object(settings, "SUPERVISOR_TOKEN", token), mock.patch.object(settings, "AI_MOCK", mocked):
                self.assertEqual([self.at(NOW, fn) for fn in (sensors.remove_recall_sensor, lambda: sensors.sensors_back(NOW))], [0, 0], (token, mocked))


if __name__ == "__main__":
    unittest.main()
