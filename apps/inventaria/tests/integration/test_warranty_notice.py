"""Com o servidor de verdade e o Home Assistant de mentira: o laço que avisa a garantia que vence, a mesma nunca duas vezes, também depois de
reiniciar o app, e o Testar no meu celular. Dados inventados."""
import json
import time
import unittest

from _boot import AppServer, FakeHA

PHONE_NUM = "mobile_app_celular_da_ana"  # o celular ligado à Ana no Home Assistant de mentira
NOTIFY = "/core/api/services/notify/"


class Warranty(unittest.TestCase):
    def setUp(self):
        self.ha = FakeHA()
        self.addCleanup(self.ha.stop)
        self.app = AppServer(ha=self.ha, env={"INV_NEWS_TICK": "1"})
        self.addCleanup(lambda: self.app.stop())

    def notices(self):
        return self.ha.calls("POST", NOTIFY)

    def wait(self, cond, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.2)
        return False

    def checked(self):
        try:
            with open(self.app.path("data", "garantias.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def test_avisa_uma_vez_tambem_depois_de_reiniciar(self):
        for iid, day in (("sal-001", "2026-12-04"), ("coz-001", "2026-11-20"), ("sal-002", "2026-12-05")):  # hoje: 04/11/2026
            self.app.ok("PUT", f"api/items/{iid}", {"warranty": day})
        time.sleep(2.5)
        self.assertEqual(self.notices(), [], "a chave vem desligada")
        self.app.ok("PUT", "api/settings", {"garantia_hora": "00:00", "garantia_para": ["person.ana"], "garantia_aviso": True})
        self.assertTrue(self.wait(self.notices), "avisou sozinho")
        names = {i["id"]: i["name"] for i in self.app.data()["items"]}
        c = self.notices()[0]
        self.assertEqual((c["path"], c["body"]["title"], c["body"]["message"]),
                         ("/core/api/services/notify/" + PHONE_NUM, "InventarIA · 📅 Garantia",
                          f"2 garantias acabam logo: {names['coz-001']} em 20/11/2026 e {names['sal-001']} em 04/12/2026."))
        self.assertTrue(self.wait(lambda: self.checked().get("dia")))
        self.assertEqual(self.checked(), {"dia": "2026-11-04", "avisadas": {"coz-001": "2026-11-20", "sal-001": "2026-12-04"}})
        # o app reiniciado no dia seguinte: só a que entrou agora
        root, port = self.app.root, self.app.port
        self.app.stop(clean=False)
        self.app = AppServer(ha=self.ha, env={"INV_NEWS_TICK": "1", "INV_HOJE": "2026-11-05"}, root=root, port=port)
        self.assertTrue(self.wait(lambda: len(self.notices()) == 2))
        self.assertEqual(self.notices()[1]["body"]["message"], f"{names['sal-002']}: a garantia acaba em 05/12/2026.")
        time.sleep(2.5)
        self.assertEqual(len(self.notices()), 2, "e nenhuma outra vez")

    def test_testar_no_meu_celular(self):
        out = self.app.ok("POST", "api/garantias/notify-test", {"who": "eu"}, headers={"X-Remote-User-Id": "u-ana"})
        self.assertEqual(out, {"ok": True, "sent": 1})
        c = self.notices()
        self.assertEqual([(x["path"], x["body"]["title"], x["body"]["message"]) for x in c],
                         [(NOTIFY + PHONE_NUM, "InventarIA · 📅 Garantia (teste)", "Geladeira de exemplo: a garantia acaba em 04/12/2026.")])
        st, _, out = self.app.request("POST", "api/garantias/notify-test", {"who": "eu"}, headers={"X-Remote-User-Id": "u-beto"})
        self.assertEqual((st, out["error"]), (400, "Beto não tem celular ligado."))


if __name__ == "__main__":
    unittest.main()
