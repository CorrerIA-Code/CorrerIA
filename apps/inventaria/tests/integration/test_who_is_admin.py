"""Só quem administra o Home Assistant importa, restaura e apaga tudo. O servidor confere antes de olhar o que veio, e no Importar já no começo do
envio; cadastrar, exportar e criar backup continuam para todos. A casa inventada: a Ana administra, o Beto não (fake_ha.DEFAULT_USERS). A tela
está no e2e/e2e_who_is_admin.py."""
import http.client
import json
import os
import unittest

from _boot import AppServer, FakeHA, helpers
from test_data_panel import send_in_parts

SO = "Só quem administra "
NAO_SEI = "Não consegui conferir quem administra. Espere um pouco e tente de novo."


class SoQuemAdministra(unittest.TestCase):
    def setUp(self):
        self.ha = FakeHA()
        self.addCleanup(self.ha.stop)

    def sobe(self, **kw):
        self.app = AppServer(ha=self.ha, **kw)
        self.addCleanup(self.app.stop)
        return self.app

    def como(self, quem, metodo, caminho, corpo=None, **kw):
        st, _, out = self.app.request(metodo, caminho, corpo, headers={"X-Remote-User-Id": quem} if quem else {}, **kw)
        return st, out

    def casa(self):
        d = self.app.data()
        return len(d["items"]), len(d["rooms"]), d["rev"], len(self.app.ok("GET", "api/history")["history"]), len(self.app.ok("GET", "api/backups")["backups"])

    def perguntas(self):
        return [c for c in self.ha.calls("WS", "command") if c["body"]["type"] == "config/auth/list"]

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        app = self.sobe()
        self.assertEqual(self.como("u-beto", "POST", "api/items", {"room": "sala", "name": "Luminária"})[0], 201, "cadastrar é de todos")
        st, d = self.como("u-beto", "POST", "api/backups", {})
        self.assertEqual(st, 201, "criar o backup é de todos")
        backup = d["backup"]["name"]
        self.assertEqual(self.como("u-beto", "GET", "api/export.json")[0], 200, "e exportar também")
        versao = app.ok("GET", "api/history")["history"][0]["name"]
        self.assertEqual(self.perguntas(), [], "sem perguntar nada ao Home Assistant")
        so_um = {"rooms": [{"id": "r", "name": "Só um"}], "items": [{"id": "i", "room": "r", "name": "Item"}]}
        uid = send_in_parts(app, json.dumps(so_um).encode(), "casa.json")  # o envio que a Ana começou
        antes = self.casa()
        self.assertEqual(antes[:2], (39, 6))
        pedidos = (("api/import", {"data": so_um}, "importa dados."), ("api/import", {"data": "estragado"}, "importa dados."), ("api/import", {"data": "A" * (5 << 20)}, "importa dados."),
                   ("api/upload", {"name": "casa.zip", "size": 1000}, "importa dados."), ("api/upload", {}, "importa dados."), (f"api/upload/{uid}/restore", None, "importa dados."),
                   ("api/backups/restore", {"name": backup}, "restaura uma cópia."), ("api/backups/restore", {}, "restaura uma cópia."), ("api/history/restore", {"name": versao}, "restaura uma cópia."),
                   ("api/erase", {"confirm": True}, "apaga tudo."), ("api/erase", None, "apaga tudo."))
        for quem in ("u-beto", "u-que-saiu"):
            for caminho, corpo, fim in pedidos:
                with self.subTest(quem=quem, caminho=caminho, corpo=str(corpo)[:40]):
                    self.assertEqual((self.como(quem, "POST", caminho, corpo), self.casa()), ((403, {"error": SO + fim, "codigo": "so_adm"}), antes))
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        self.ha.ws_fail = True
        for caminho, corpo, _ in pedidos:
            self.assertEqual(self.como("u-ana", "POST", caminho, corpo), (503, {"error": NAO_SEI, "codigo": "so_adm"}), caminho)
        self.assertEqual(self.casa(), antes)
        self.ha.ws_fail = False
        st, d = self.como("u-ana", "POST", f"api/upload/{uid}/restore")
        self.assertEqual((st, d["replaced"], self.casa()[:2]), (200, True, (1, 1)), "o envio continua lá, e quem administra importa")
        self.assertEqual((self.como("u-ana", "POST", "api/history/restore", {"name": versao})[0], self.casa()[:2]), (200, (38, 6)))
        self.assertEqual((self.como("u-ana", "POST", "api/backups/restore", {"name": backup})[0], self.casa()[:2]), (200, (39, 6)))
        self.assertEqual((self.como("u-ana", "POST", "api/import", {"data": so_um})[0], self.casa()[:2]), (200, (1, 1)))
        self.assertEqual((self.como("u-ana", "POST", "api/erase", {"confirm": True})[0], self.casa()[:2]), (200, (0, 0)))
        self.assertEqual(self.como("u-ana", "POST", "api/upload", {"name": "casa.zip", "size": 1000})[0], 201)

    def test_sem_ninguem_identificado(self):
        """Sem a pessoa no pedido, só no computador de quem programa (o INV_DEV dos testes)."""
        self.sobe(dev=False, env={"INV_ALLOW": "127.0.0.1"})
        self.assertEqual(self.como("", "POST", "api/erase", {"confirm": True}), (403, {"error": SO + "apaga tudo.", "codigo": "so_adm"}))
        self.assertEqual(self.casa()[:2], (38, 6))
        self.assertEqual(self.como("u-ana", "POST", "api/erase", {"confirm": True})[0], 200)
        self.app.stop()
        self.sobe()
        self.assertEqual((self.como("", "POST", "api/erase", {"confirm": True})[0], self.casa()[:2]), (200, (0, 0)))

    def test_as_chaves_da_casa(self):
        """Gravar, trocar e apagar uma chave, só quem administra; ver, testar e ligar o uso do SerpApi, todos."""
        app = self.sobe()
        arq = app.path("data", "segredos.json")

        def guardado():
            if not os.path.exists(arq):
                return None
            with open(arq, encoding="utf-8") as f:
                return json.load(f)

        self.assertEqual(self.como("u-beto", "PUT", "api/integracoes", {"vision": {"key": "a-do-beto"}})[0], 403)
        self.assertIsNone(guardado())
        st, d = self.como("u-ana", "PUT", "api/integracoes", {"vision": {"key": "vision-1"}, "serpapi": {"key": "serp-1"}, "si5": {"key": "si5-1"}})
        self.assertEqual((st, d["vision"]["tem_chave"], d["serpapi"]["tem_chave"], d["si5"]["tem_chave"]), (200, True, True, True))
        antes = guardado()
        self.assertEqual((antes["vision"], antes["serpapi"]["key"], antes["si5"]), ({"key": "vision-1"}, "serp-1", {"key": "si5-1"}))
        pedidos = ({"vision": {"key": "outra"}}, {"vision": None}, {"serpapi": {"key": "outra"}}, {"serpapi": None}, {"serpapi": "outra"}, {"si5": {"key": "outra"}}, {"si5": None},
                   {"serpapi": {"fotos": False, "key": "outra"}}, {"serpapi": {"fotos": False}, "vision": None})  # os mistos: nem a parte que é de todos
        for quem in ("u-beto", "u-que-saiu"):
            for corpo in pedidos:
                with self.subTest(quem=quem, corpo=corpo):
                    self.assertEqual((self.como(quem, "PUT", "api/integracoes", corpo), guardado()),
                                     ((403, {"error": SO + "muda as chaves e as contas da casa.", "codigo": "so_adm"}), antes))
        n = len(self.perguntas())
        self.assertEqual(self.como("u-beto", "GET", "api/integracoes")[1]["vision"]["tem_chave"], True, "ver o estado é de todos")
        st, d = self.como("u-beto", "PUT", "api/integracoes", {"serpapi": {"fotos": False}})
        self.assertEqual((st, d["serpapi"]["fotos"], guardado()["serpapi"]), (200, False, {"key": "serp-1", "fotos": False, "mercado": True}), "onde usar o SerpApi é de todos")
        self.assertEqual(self.como("u-beto", "POST", "api/integracoes/testar", {"servico": "nenhum"})[0], 400, "o Testar passa da conferência")
        self.assertEqual(len(self.perguntas()), n, "sem perguntar nada ao Home Assistant")
        antes = guardado()
        self.ha.ws_fail = True
        for corpo in pedidos:
            self.assertEqual((self.como("u-ana", "PUT", "api/integracoes", corpo), guardado()), ((503, {"error": NAO_SEI, "codigo": "so_adm"}), antes))
        self.ha.ws_fail = False
        st, d = self.como("u-ana", "PUT", "api/integracoes", {"vision": {"limite": 2000}})
        self.assertEqual((st, d["vision"]["cota"]["limite"], guardado()["vision"]), (200, 2000, {"key": "vision-1", "limite": 2000}), "o limite dela, com a mesma chave")
        self.assertEqual(self.como("u-ana", "PUT", "api/integracoes", {"vision": {"limite": 0}})[0], 400)
        self.assertEqual(self.como("u-beto", "PUT", "api/integracoes", {"vision": {"limite": 5}})[0], 403)
        self.assertEqual(self.como("u-ana", "PUT", "api/integracoes", {"vision": {"limite": None}})[1]["vision"]["cota"]["limite"], 900, "vazio, o da tabela")
        self.assertEqual((self.como("u-ana", "PUT", "api/integracoes", {"vision": None})[0], "vision" in guardado()), (200, False))

    def test_o_tamanho_do_pedido_que_nao_e_numero(self):
        """A recusa não depende do que veio: com um Content-Length quebrado, a pessoa recebe a mesma frase."""
        self.sobe()
        c = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=10)
        self.addCleanup(c.close)
        c.putrequest("POST", "/api/import")
        c.putheader("Content-Length", "muito")
        c.putheader("X-Remote-User-Id", "u-beto")
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())["error"]), (403, SO + "importa dados."))
        self.assertEqual(len(helpers.fixture_data()["items"]), len(self.app.data()["items"]))


if __name__ == "__main__":
    unittest.main()
