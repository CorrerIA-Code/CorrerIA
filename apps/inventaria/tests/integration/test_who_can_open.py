"""Com o servidor de verdade e o Home Assistant de mentira: quem não pode abrir não recebe nenhum dado, e a escolha é de quem administra. Dados
inventados."""
import hashlib
import json
import os
import unittest
from datetime import date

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

    def test_o_que_e_do_gerencia_so_para_quem_abre_o_gerencia(self):
        today = date.today().isoformat()
        folder = os.path.join(os.path.dirname(self.app.path("share")), "gerencia")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "todos": False, "quem": [hashlib.sha256(b"u-ana").hexdigest()[:16]]}, f)
        no = (403, {"error": "Só quem abre o GerencIA lança nele."})
        items = lambda: [i["id"] for i in self.how("u-ana", "GET", "api/data")[2]["items"]]  # noqa: E731
        self.assertIn("sal-001", items())
        expense = {"ativo": True, "valor": 10, "conta": "", "categoria": ""}
        for route, body in (("api/items/sal-001/sell", {"value": 10, "date": today, "receber": True}), ("api/items/sal-001/sell", {"value": 10, "date": today, "parar": ["gerencia|fixo|r-1"]}),
                            ("api/nfce/gasto", {"chave": "x", "gerencia": expense}), ("api/nfce/salvar", {"itens": [{"nome": "Arroz"}], "gerencia": expense})):
            self.assertEqual(self.how("u-beto", "POST", route, body)[::2], no, route)
        self.assertNotEqual(self.how("u-ana", "POST", "api/nfce/gasto", {"chave": "x", "gerencia": expense})[0], 403)
        self.assertIn("sal-001", items(), "nada foi vendido pela metade")
        self.assertEqual(self.how("u-beto", "POST", "api/items/sal-001/sell", {"value": 10, "date": today})[0], 200, "vender, sem lançar lá, é de quem abre o InventarIA")
        self.assertEqual(self.how("u-beto", "POST", "api/sold/sal-001/receber", {})[::2], no)
        # pela IA, a mesma regra: vale quem pede
        self.how("u-ana", "PUT", "api/settings", {"correria": True})
        with open(self.app.path("share", "correria.json"), encoding="utf-8") as f:
            key = json.load(f)["chave"]
        ask = lambda who, name, **a: self.app.request("POST", "api/integracao/ferramentas", {"nome": name, "argumentos": a, "pessoa": {"id": who}}, headers={"Authorization": "Bearer " + key})[::2]  # noqa: E731
        for name, a in (("receber_venda", {"id": "sal-001"}), ("marcar_vendido", {"id": "sal-002", "valor": 10, "receber_no_gerencia": True})):
            self.assertEqual(ask("person.beto", name, **a), (400, {"erro": "Só quem abre o GerencIA lança nele."}))
        self.assertIn("sal-002", items())
        self.assertNotIn("Só quem abre", str(ask("person.ana", "receber_venda", id="sal-001")))


if __name__ == "__main__":
    unittest.main()
