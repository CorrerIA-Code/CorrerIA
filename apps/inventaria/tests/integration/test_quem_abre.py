"""Com o servidor de verdade e o Home Assistant de mentira: quem não pode abrir não recebe nenhum dado, e a escolha é de quem administra. Dados
inventados."""
import json
import os
import unittest

from _boot import AppServer, FakeHA


class QuemAbre(unittest.TestCase):
    def setUp(self):
        self.ha = FakeHA()
        self.addCleanup(self.ha.stop)
        self.app = AppServer(ha=self.ha)
        self.addCleanup(lambda: self.app.stop())

    def como(self, quem, metodo, rota, corpo=None):
        return self.app.request(metodo, rota, corpo, headers={"X-Remote-User-Id": quem})

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        st, _, d = self.como("u-ana", "GET", "api/acesso")
        self.assertEqual((st, d["administra"]), (200, True))
        fora = [u["id"] for u in d["logins"] if not u["admin"]]
        self.assertIn("u-beto", fora)
        st, _, d = self.como("u-ana", "POST", "api/acesso", {"todos": False, "quem": []})
        self.assertEqual((st, [u["id"] for u in d["logins"] if u["pode"]]), (200, [u["id"] for u in d["logins"] if u["admin"]]))
        for metodo, rota, corpo in (("GET", "api/data", None), ("GET", "api/export.zip", None), ("PUT", "api/items/sal-001", {"name": "x"}), ("POST", "api/acesso", {"todos": True}), ("GET", "photos/a.jpg", None)):
            st, _, r = self.como("u-beto", metodo, rota, corpo)
            self.assertEqual((st, r), (403, {"error": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}), rota)
        st, _, pag = self.como("u-beto", "GET", "")
        self.assertEqual((st, "Este módulo não está liberado para você." in pag.decode(), "app.js" in pag.decode()), (403, True, False))
        self.assertEqual(self.como("u-ana", "GET", "api/data")[0], 200)
        self.como("u-ana", "POST", "api/acesso", {"quem": ["u-beto"]})
        self.assertEqual([self.como("u-beto", "GET", "api/data")[0], self.como("u-beto", "GET", "api/acesso")[2]], [200, {"administra": False}])
        self.assertEqual(self.como("u-beto", "POST", "api/acesso", {"todos": True})[::2], (403, {"error": "Só quem administra escolhe quem abre o módulo."}))
        self.assertEqual(self.como("u-ana", "POST", "api/acesso", {"quem": ["u-que-saiu"]})[0], 400)

    def test_o_caminho_para_outro_app_so_para_quem_abre(self):
        with open(self.app.path("share", "acesso.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"versao": 1, "todos": True, "quem": []}, "o que os outros módulos leem")
        self.assertFalse(os.path.exists(self.app.path("data", "acesso.json")), "ninguém escolheu")


if __name__ == "__main__":
    unittest.main()
