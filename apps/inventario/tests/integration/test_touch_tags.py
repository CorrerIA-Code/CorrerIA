"""Pelo HTTP com o servidor de verdade: ligar a etiqueta de encostar a um lugar, perguntar que lugar é, quem pode, a cópia, o Restaurar e o Começar do
zero. A casa de teste (inventada)."""
import unittest

from _boot import AppServer, FakeHA, ServerCase

TAG = "etiqueta-de-teste-000a"
ENV = {"INV_HOST": "correria-inventario"}


class TouchTags(ServerCase):
    def setUp(self):
        self.app = AppServer(env=ENV)
        self.addCleanup(self.app.stop)

    def touch(self, code=TAG):
        return self.app.ok("POST", "api/etiqueta/toque", {"codigo": code})

    def test_links_and_says_which_place_it_is(self):
        self.assertEqual(self.touch(), {"conhece": False})
        rev = self.app.ok("GET", "api/rev")["rev"]
        r = self.app.ok("PUT", "api/rooms/sala/etiqueta", {"codigo": TAG, "zona": ""})
        self.assertEqual((r["room"]["id"], r["room"]["etiquetas"], r["de"]), ("sala", [{"codigo": TAG, "zona": ""}], ""))
        self.assertGreater(r["rev"], rev, "as outras telas abertas ficam sabendo")
        self.assertEqual(self.touch(), {"conhece": True, "lugar": "/app/correria_inventario/comodo/sala", "nome": "Sala de estar"}, "o endereço do QR Code")
        self.assertEqual(self.app.ok("PUT", "api/rooms/sala/etiqueta", {"codigo": TAG, "zona": "Sofá"})["de"], "Sala de estar")
        self.assertEqual(self.touch(), {"conhece": True, "lugar": "/app/correria_inventario/comodo/sala/zona/Sof%C3%A1", "nome": "Sofá"})
        self.app.ok("PUT", "api/rooms/sala/etiqueta", {"codigo": "", "zona": "Sofá"})
        self.assertEqual(self.touch(), {"conhece": False})

    def test_refuses_what_is_wrong(self):
        for method, path, body, status in (("PUT", "api/rooms/sala/etiqueta", {"codigo": "x"}, 400), ("PUT", "api/rooms/sala/etiqueta", {}, 400), ("PUT", "api/rooms/sala/etiqueta", {"codigo": TAG, "zona": 3}, 400),
                                           ("PUT", "api/rooms/sala/etiqueta", {"codigo": TAG, "zona": "Garagem"}, 404), ("PUT", "api/rooms/nao-ha/etiqueta", {"codigo": TAG}, 404),
                                           ("POST", "api/etiqueta/toque", {"codigo": TAG + "<img>"}, 400), ("POST", "api/etiqueta/toque", {"codigo": [TAG]}, 400), ("POST", "api/etiqueta/toque", {}, 400)):
            with self.subTest(path=path, body=body):
                self.assertEqual(self.app.request(method, path, body)[0], status)

    def test_the_backup_the_restore_and_the_fresh_start(self):
        self.app.ok("PUT", "api/rooms/sala/etiqueta", {"codigo": TAG, "zona": ""})
        saved = self.app.ok("GET", "api/export.json")
        self.assertEqual(next(r for r in saved["rooms"] if r["id"] == "sala")["etiquetas"], [{"codigo": TAG, "zona": ""}])
        name = self.app.ok("POST", "api/backups")["backup"]["name"]
        self.app.ok("POST", "api/erase", {"confirm": True})
        self.assertEqual(self.touch(), {"conhece": False})
        self.app.ok("POST", "api/backups/restore", {"name": name})
        self.assertTrue(self.touch()["conhece"])


class WhoCan(unittest.TestCase):
    def test_who_does_not_open_the_app_learns_nothing(self):
        ha = FakeHA()
        self.addCleanup(ha.stop)
        app = AppServer(ha=ha, env=ENV)
        self.addCleanup(app.stop)
        as_user = lambda user, method, path, body: app.request(method, path, body, headers={"X-Remote-User-Id": user})[0]  # noqa: E731
        self.assertEqual(as_user("u-ana", "PUT", "api/rooms/sala/etiqueta", {"codigo": TAG}), 200)
        self.assertEqual(as_user("u-ana", "POST", "api/acesso", {"todos": False, "quem": []}), 200)
        for method, path in (("POST", "api/etiqueta/toque"), ("PUT", "api/rooms/sala/etiqueta")):
            self.assertEqual(as_user("u-beto", method, path, {"codigo": TAG}), 403, path)


if __name__ == "__main__":
    unittest.main()
