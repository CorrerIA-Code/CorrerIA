"""No servidor, só quem foi liberado recebe a página e os dados."""
import json
import os
import tempfile

import test_api_routes as route_list

HOME = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]},
        {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


class WhoOpens(route_list.RouteList):
    def setUp(self):
        super().setUp()
        S, folder = self.S, tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        before, home = S.ACCESS, S.SHARE_HOME
        self.addCleanup(lambda: (setattr(S, "ACCESS", before), setattr(S, "SHARE_HOME", home)))
        self.share = S.SHARE_HOME = folder.name

        def ws(command):
            if command["type"] == "config/auth/list":
                return HOME
            raise OSError("caiu")
        S.ACCESS = S.access_control.Access(folder.name, folder.name, "economia", ws, all_items=False)

    def with_(self, login, method, full_path, body=None):
        return self.asks(method, full_path, body, hdr={"X-Remote-User-Id": login} if login else None)

    def test_nasce_so_para_quem_administra(self):
        self.assertEqual(self.with_("u-ana", "GET", "/api/estado")[0], 200)
        st, d = self.with_("u-beto", "GET", "/api/estado")
        self.assertEqual((st, d["codigo"], d["erro"]), (403, "sem_acesso", "Este módulo não está liberado para você."))
        st, page = self.with_("u-beto", "GET", "/")
        self.assertEqual(st, 403)
        self.assertIn("Este módulo não está liberado para você.", page.decode("utf-8"))
        self.assertIn("text/html", self.hdr["Content-Type"])
        self.assertNotIn(b"Leite integral", page)

    def test_quem_nao_abre_tambem_nao_grava(self):
        before = self.S.load_config()["lista"]
        for method, full_path in (("PUT", "/api/config"), ("POST", "/api/chat"), ("POST", "/api/acesso")):
            st, d = self.with_("u-beto", method, full_path, {"lista": [], "todos": True, "x": "a" * 5000})
            self.assertEqual((st, d["codigo"]), (403, "sem_acesso"), full_path)
        self.assertEqual(self.S.load_config()["lista"], before)

    def test_quem_administra_libera_e_tira(self):
        st, d = self.with_("u-ana", "GET", "/api/acesso")
        self.assertEqual((st, d["todos"], d["administra"]), (200, False, True))
        self.assertEqual([(u["nome"], u["admin"], u["pode"]) for u in d["logins"]], [("Ana", True, True), ("Beto", False, False)])
        self.assertEqual(self.with_("u-ana", "POST", "/api/acesso", {"quem": ["u-beto"]})[0], 200)
        self.assertEqual(self.with_("u-beto", "GET", "/api/estado")[0], 200)
        self.assertEqual(self.with_("u-beto", "POST", "/api/acesso", {"todos": True})[0], 403)
        self.assertFalse(self.S.ACCESS.all_items)
        self.assertEqual(self.with_("u-ana", "POST", "/api/acesso", {"quem": []})[0], 200)
        self.assertEqual(self.with_("u-beto", "GET", "/api/estado")[0], 403)

    def test_corpo_que_nao_e_json(self):
        st, d = self.asks("POST", "/api/acesso", raw=b"{", hdr={"X-Remote-User-Id": "u-ana"})
        self.assertEqual(st, 400)
        self.assertIn("erro", d)

    def test_a_ficha_do_inventaria_so_para_quem_o_abre(self):
        self.with_("u-ana", "POST", "/api/acesso", {"quem": ["u-beto"]})
        sources = {"cronologia": {"tem": False}, "inventario": {"tem": True, "painel": "/app/a1b2c3d4_inventario"}}
        before, self.S.restock_sources = self.S.restock_sources, lambda: json.loads(json.dumps(sources))
        self.addCleanup(setattr, self.S, "restock_sources", before)
        self.assertIn("painel", self.with_("u-beto", "GET", "/api/reposicao/fontes")[1]["inventario"], "sem o arquivo do InventarIA, como antes")
        os.makedirs(os.path.join(self.share, "inventario"))
        with open(os.path.join(self.share, "inventario", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": [self.S.access_control.brand("u-ana")]}, f)
        self.assertNotIn("painel", self.with_("u-beto", "GET", "/api/reposicao/fontes")[1]["inventario"])
        self.assertIn("painel", self.with_("u-ana", "GET", "/api/reposicao/fontes")[1]["inventario"])


