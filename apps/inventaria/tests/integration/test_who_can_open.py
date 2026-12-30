"""Com o servidor de verdade e o Home Assistant de mentira: quem não pode abrir não recebe nenhum dado, e a escolha é de quem administra. Dados
inventados."""
import json
import os
import unittest

from _boot import AppServer, FakeHA


class WhoOpens(unittest.TestCase):
    def setUp(self):
        self.ha = FakeHA()
        self.addCleanup(self.ha.stop)
        self.app = AppServer(ha=self.ha)
        self.addCleanup(lambda: self.app.stop())

    def how(self, who, method, route, body=None):
        return self.app.request(method, route, body, headers={"X-Remote-User-Id": who})

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        st, _, d = self.how("u-ana", "GET", "api/acesso")
        self.assertEqual((st, d["administra"]), (200, True))
        outside = [u["id"] for u in d["logins"] if not u["admin"]]
        self.assertIn("u-beto", outside)
        st, _, d = self.how("u-ana", "POST", "api/acesso", {"todos": False, "quem": []})
        self.assertEqual((st, [u["id"] for u in d["logins"] if u["pode"]]), (200, [u["id"] for u in d["logins"] if u["admin"]]))
        for method, route, body in (("GET", "api/data", None), ("GET", "api/export.zip", None), ("PUT", "api/items/sal-001", {"name": "x"}), ("POST", "api/acesso", {"todos": True}), ("GET", "photos/a.jpg", None)):
            st, _, r = self.how("u-beto", method, route, body)
            self.assertEqual((st, r), (403, {"error": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}), route)
        st, _, page_no = self.how("u-beto", "GET", "")
        self.assertEqual((st, "Este módulo não está liberado para você." in page_no.decode(), "app.js" in page_no.decode()), (403, True, False))
        self.assertEqual(self.how("u-ana", "GET", "api/data")[0], 200)
        self.how("u-ana", "POST", "api/acesso", {"quem": ["u-beto"]})
        self.assertEqual([self.how("u-beto", "GET", "api/data")[0], self.how("u-beto", "GET", "api/acesso")[2]], [200, {"administra": False}])
        self.assertEqual(self.how("u-beto", "POST", "api/acesso", {"todos": True})[::2], (403, {"error": "Só quem administra escolhe quem abre o módulo."}))
        self.assertEqual(self.how("u-ana", "POST", "api/acesso", {"quem": ["u-que-saiu"]})[0], 400)

    def test_o_caminho_para_outro_app_so_para_quem_abre(self):
        with open(self.app.path("share", "acesso.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"versao": 1, "todos": True, "quem": []}, "o que os outros módulos leem")
        self.assertFalse(os.path.exists(self.app.path("data", "acesso.json")), "ninguém escolheu")


if __name__ == "__main__":
    unittest.main()
