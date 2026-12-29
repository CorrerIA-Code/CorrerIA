"""No servidor, só quem foi liberado recebe a página e os dados."""
import json
import os
import tempfile

import test_api_routes as rotas

CASA = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]},
        {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


class QuemAbre(rotas.Rotas):
    def setUp(self):
        super().setUp()
        S, pasta = self.S, tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        antes, casa = S.ACESSO, S.SHARE_CASA
        self.addCleanup(lambda: (setattr(S, "ACESSO", antes), setattr(S, "SHARE_CASA", casa)))
        self.share = S.SHARE_CASA = pasta.name

        def ws(comando):
            if comando["type"] == "config/auth/list":
                return CASA
            raise OSError("caiu")
        S.ACESSO = S.access_control.Acesso(pasta.name, pasta.name, "economia", ws, todos=False)

    def com(self, login, metodo, caminho, corpo=None):
        return self.pede(metodo, caminho, corpo, cab={"X-Remote-User-Id": login} if login else None)

    def test_nasce_so_para_quem_administra(self):
        self.assertEqual(self.com("u-ana", "GET", "/api/estado")[0], 200)
        st, d = self.com("u-beto", "GET", "/api/estado")
        self.assertEqual((st, d["codigo"], d["erro"]), (403, "sem_acesso", "Este módulo não está liberado para você."))
        st, pagina = self.com("u-beto", "GET", "/")
        self.assertEqual(st, 403)
        self.assertIn("Este módulo não está liberado para você.", pagina.decode("utf-8"))
        self.assertIn("text/html", self.cab["Content-Type"])
        self.assertNotIn(b"Leite integral", pagina)

    def test_quem_nao_abre_tambem_nao_grava(self):
        antes = self.S.ler_config()["lista"]
        for metodo, caminho in (("PUT", "/api/config"), ("POST", "/api/chat"), ("POST", "/api/acesso")):
            st, d = self.com("u-beto", metodo, caminho, {"lista": [], "todos": True, "x": "a" * 5000})
            self.assertEqual((st, d["codigo"]), (403, "sem_acesso"), caminho)
        self.assertEqual(self.S.ler_config()["lista"], antes)

    def test_quem_administra_libera_e_tira(self):
        st, d = self.com("u-ana", "GET", "/api/acesso")
        self.assertEqual((st, d["todos"], d["administra"]), (200, False, True))
        self.assertEqual([(u["nome"], u["admin"], u["pode"]) for u in d["logins"]], [("Ana", True, True), ("Beto", False, False)])
        self.assertEqual(self.com("u-ana", "POST", "/api/acesso", {"quem": ["u-beto"]})[0], 200)
        self.assertEqual(self.com("u-beto", "GET", "/api/estado")[0], 200)
        self.assertEqual(self.com("u-beto", "POST", "/api/acesso", {"todos": True})[0], 403)
        self.assertFalse(self.S.ACESSO.todos)
        self.assertEqual(self.com("u-ana", "POST", "/api/acesso", {"quem": []})[0], 200)
        self.assertEqual(self.com("u-beto", "GET", "/api/estado")[0], 403)

    def test_corpo_que_nao_e_json(self):
        st, d = self.pede("POST", "/api/acesso", bruto=b"{", cab={"X-Remote-User-Id": "u-ana"})
        self.assertEqual(st, 400)
        self.assertIn("erro", d)

    def test_a_ficha_do_inventaria_so_para_quem_o_abre(self):
        self.com("u-ana", "POST", "/api/acesso", {"quem": ["u-beto"]})
        fontes = {"cronologia": {"tem": False}, "inventario": {"tem": True, "painel": "/app/a1b2c3d4_inventario"}}
        antes, self.S.reposicao_fontes = self.S.reposicao_fontes, lambda: json.loads(json.dumps(fontes))
        self.addCleanup(setattr, self.S, "reposicao_fontes", antes)
        self.assertIn("painel", self.com("u-beto", "GET", "/api/reposicao/fontes")[1]["inventario"], "sem o arquivo do InventarIA, como antes")
        os.makedirs(os.path.join(self.share, "inventario"))
        with open(os.path.join(self.share, "inventario", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": [self.S.access_control.marca("u-ana")]}, f)
        self.assertNotIn("painel", self.com("u-beto", "GET", "/api/reposicao/fontes")[1]["inventario"])
        self.assertIn("painel", self.com("u-ana", "GET", "/api/reposicao/fontes")[1]["inventario"])


