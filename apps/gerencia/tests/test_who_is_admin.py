"""Só quem administra o Home Assistant importa, restaura e apaga tudo. O servidor confere antes de olhar o que veio; exportar, criar backup e gravar
continuam para todos. A casa inventada: a Ana administra, o Beto não. A tela está no test_screen_system.py (TestAdminsOnly1193)."""
import http.client
import json
import os
import unittest

from tests.base import Server, FakeServer
from tests.fakes import FakeWS

HOME = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]
SO = "Só quem administra "


class AdminsOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outside, cls.questions = False, []

        def answer(cmd):
            cls.questions.append(cmd["type"])
            return [("cortar",)] if cls.outside else [{"id": cmd["id"], "type": "result", "success": True, "result": HOME}]
        cls.ws = FakeWS(answer, token=None)
        cls.s = Server(env={"GERENCIA_HA_WS": cls.ws.url})

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        cls.ws.close()

    def how(self, who, method, route, body=None):
        return self.s.ask_for(method, route, body, {"X-Remote-User-Id": who, "X-Nome-Arquivo": "dados.json"})[::2]

    def home(self):
        d = self.s.get("/api/state")[2]
        return [i["nome"] for i in d["investimentos"]], d["rev"], sorted(v["nome"] for v in self.s.get("/api/versoes")[2])

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        inv = lambda name: [{"id": "i1", "nome": name, "valor": 10, "indexador": "parado"}]  # noqa: E731
        self.questions.clear()
        d = self.s.get("/api/state")[2]
        self.assertEqual(self.how("u-beto", "PUT", "/api/state", {**d, "investimentos": inv("Reserva")})[0], 200, "gravar é de todos")
        st, r = self.how("u-beto", "POST", "/api/backup", {})
        self.assertEqual(st, 200, "criar o backup é de todos")
        st, z = self.how("u-beto", "GET", "/api/export/zip")
        self.assertEqual((st, z[:2]), (200, b"PK"), "e exportar também")
        self.assertEqual(self.questions, [], "sem perguntar nada ao Home Assistant")
        d = self.s.get("/api/state")[2]
        self.assertEqual(self.how("u-ana", "PUT", "/api/state", {**d, "investimentos": [], "zerar": True})[0], 200, "a Ana administra")
        version = next(v["nome"] for v in self.s.get("/api/versoes")[2] if v["motivo"] == "antes-de-apagar")
        d = self.s.put("/api/state", {**self.s.get("/api/state")[2], "investimentos": inv("Depois")})[2]
        before, bom = self.home(), json.dumps({"investimentos": inv("De fora")}).encode()
        requests = (("POST", "/api/importar", bom, "importa dados."), ("POST", "/api/importar", b"lixo", "importa dados."), ("POST", "/api/importar", b"A" * (5 << 20), "importa dados."),
                   ("POST", "/api/versoes/restaurar", {"nome": version}, "restaura uma cópia."), ("POST", "/api/versoes/restaurar", {}, "restaura uma cópia."),
                   ("POST", "/api/backups/restaurar", {"nome": r["arquivo"]}, "restaura uma cópia."), ("PUT", "/api/state", {**d, "investimentos": [], "zerar": True}, "apaga tudo."))
        for who in ("u-beto", "u-que-saiu"):
            for method, route, body, end in requests:
                with self.subTest(quem=who, rota=route, corpo=str(body)[:40]):
                    self.assertEqual((self.how(who, method, route, body), self.home()), ((403, {"erro": SO + end, "codigo": "so_adm"}), before))
        self.assertEqual(set(self.questions), {"config/auth/list"})
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        type(self).outside = True
        self.addCleanup(setattr, type(self), "outside", False)
        dont_know = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
        for method, route, body, _ in requests:
            self.assertEqual(self.how("u-ana", method, route, body), (503, {"erro": dont_know, "codigo": "so_adm"}), route)
        self.assertEqual(self.home(), before)
        type(self).outside = False
        for method, route, body, name in ((*requests[0][:3], ["De fora"]), (*requests[3][:3], ["Reserva"]), (*requests[5][:3], ["Reserva"])):
            st, d = self.how("u-ana", method, route, body)
            self.assertEqual((st, [i["nome"] for i in d["investimentos"]]), (200, name), route)

    def test_o_tamanho_do_pedido_que_nao_e_numero(self):
        """A recusa não depende do que veio: com um Content-Length quebrado, a pessoa recebe a mesma frase."""
        c = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=10)
        self.addCleanup(c.close)
        c.putrequest("POST", "/api/importar")
        c.putheader("Content-Length", "muito")
        c.putheader("X-Remote-User-Id", "u-beto")
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())["erro"]), (403, SO + "importa dados."))


class HomeKeys(unittest.TestCase):
    """A conta de e-mail das faturas, o Open Finance e a chave da brapi, só quem administra grava, troca e apaga. Usar o que está guardado, escolher
    as contas do extrato e as senhas dos PDFs continuam de todos. Chaves, contas e códigos inventados."""
    ID, SECRET, KEY = "11111111-1111-4111-8111-111111111111", "segredo-inventado-1234", "chave-inventada-9876"
    MOON, SUN, ACCOUNT = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002", "cccccccc-0000-4000-8000-000000000001"

    def setUp(self):
        self.outside = False
        self.ws = FakeWS(lambda cmd: [("cortar",)] if self.outside else [{"id": cmd["id"], "type": "result", "success": True, "result": HOME}], token=None)
        self.addCleanup(self.ws.close)
        quota = {"results": [{"symbol": "BBAS3", "regularMarketPrice": 20, "regularMarketTime": "2026-11-13T20:07:00.000Z"}]}
        self.net = FakeServer({"/quote/BBAS3": (200, quota), "/auth": (200, {"apiKey": "k"})})
        self.addCleanup(self.net.close)
        self.s = Server(env={"GERENCIA_HA_WS": self.ws.url, "GERENCIA_BRAPI": self.net.url, "GERENCIA_PLUGGY": self.net.url})
        self.addCleanup(self.s.stop)
        account = {"id": self.ACCOUNT, "nome": "Conta Lua", "final": "3210", "cartao": False, "on": True, "desde": "2026-11-01"}
        self.stash("bancos.json", {"id": self.ID, "segredo": self.SECRET, "itens": [{"item": self.MOON, "nome": "Banco Lua", "situacao": "ok", "contas": [account]}]})
        self.stash("brapi.json", {"token": self.KEY})
        self.stash("caixa_email.json", {"contas": [{"id": "caixa-1", "email": "casa@exemplo.com", "senha": "abcdefghijklmnop", "servidor": "imap.exemplo.invalid"}]})

    def stash(self, name, datum):
        with open(os.path.join(self.s.dirs["data"], name), "w", encoding="utf-8") as f:
            json.dump(datum, f)

    def read_data(self, name):
        with open(os.path.join(self.s.dirs["data"], name), encoding="utf-8") as f:
            return json.load(f)

    def keys(self):
        """O que é chave ou conta em cada arquivo (a hora e o erro da última leitura mudam sozinhos)."""
        b = self.read_data("bancos.json")
        return (b.get("id"), b.get("segredo"), [i["item"] for i in b.get("itens") or []], self.read_data("brapi.json").get("token"),
                [(c["email"], c["senha"]) for c in self.read_data("caixa_email.json")["contas"]])

    def how(self, who, route, body):
        return self.s.ask_for("POST", route, body, {"X-Remote-User-Id": who})[::2]

    def test_so_quem_administra_mexe_nas_chaves(self):
        new_one = {"email": "beto@exemplo.com", "senha": "outra", "servidor": "imap.exemplo.invalid"}
        requests = (("/api/emails/conta", new_one), ("/api/emails/conta", {"tirar": "caixa-1"}), ("/api/emails/conta", {}),
                   ("/api/cotacoes", {"token": "chave-do-beto-1234"}), ("/api/cotacoes", {"apagar": True}), ("/api/cotacoes", {"atualizar": True, "apagar": True}),
                   ("/api/bancos", {"id": self.ID, "segredo": "outro-segredo-1234"}), ("/api/bancos", {"segredo": "outro-segredo-1234"}), ("/api/bancos", {"item": self.SUN}),
                   ("/api/bancos", {"tirar": self.MOON}), ("/api/bancos", {"apagar": True}), ("/api/bancos", {"conta": self.ACCOUNT, "on": False, "apagar": True}),
                   ("/api/bancos", {"atualizar": True, "segredo": "outro-segredo-1234"}))
        before = self.keys()
        for who in ("u-beto", "u-que-saiu"):
            for route, body in requests:
                with self.subTest(quem=who, rota=route, corpo=body):
                    self.assertEqual(self.how(who, route, body), (403, {"erro": SO + "muda as chaves e as contas da casa.", "codigo": "so_adm"}))
                    self.assertEqual(self.keys(), before)
        self.outside = True  # sem a resposta do Home Assistant, ninguém mexe na dúvida
        for route, body in requests:
            with self.subTest(fora=route, corpo=body):
                self.assertEqual(self.how("u-ana", route, body), (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo.", "codigo": "so_adm"}))
        self.assertEqual((self.keys(), self.net.requests), (before, []), "nem a chave de fora foi testada")
        self.assertIs(self.read_data("bancos.json")["itens"][0]["contas"][0]["on"], True, "o que veio junto da chave também não entrou")
        self.outside = False
        st, r = self.how("u-ana", "/api/cotacoes", {"token": "chave-da-ana-4321"})
        self.assertEqual((st, r["fim"]), (200, "••••4321"))
        self.assertEqual(self.how("u-ana", "/api/cotacoes", {"apagar": True})[0], 200)
        self.assertEqual(self.how("u-ana", "/api/bancos", {"segredo": "segredo-da-ana-5555"})[0], 200)
        self.assertEqual(self.how("u-ana", "/api/emails/conta", {"tirar": "caixa-1"})[0], 200)
        self.assertEqual(self.keys(), (self.ID, "segredo-da-ana-5555", [self.MOON], None, []))
        self.assertEqual(self.how("u-ana", "/api/bancos", {"apagar": True})[0], 200)
        self.assertEqual(self.read_data("bancos.json"), {})

    def test_usar_e_as_senhas_dos_pdfs_sao_de_todos(self):
        self.outside = True  # nem é preciso perguntar ao Home Assistant
        before = self.keys()
        self.assertEqual(self.how("u-beto", "/api/cotacoes", {"atualizar": True})[0], 200)
        self.assertEqual(self.how("u-beto", "/api/bancos", {"atualizar": True})[0], 200)
        self.assertEqual(self.how("u-beto", "/api/bancos", {"conta": self.ACCOUNT, "on": False})[0], 200)
        self.assertIs(self.read_data("bancos.json")["itens"][0]["contas"][0]["on"], False)
        st, r = self.how("u-beto", "/api/senhas", {"nome": "Banco Lua", "senha": "12345"})
        self.assertEqual((st, [x["nome"] for x in r["senhas"]]), (200, ["Banco Lua"]))
        self.assertEqual(self.how("u-beto", "/api/senhas/apagar", {"id": r["senhas"][0]["id"]}), (200, {"senhas": []}))
        self.assertEqual(self.keys(), before)


class WhoOpens(unittest.TestCase):
    """O servidor confere quem é em cada pedido da tela. A Ana administra; o Beto e o tablet, não."""
    HOME = [*({**u, "is_active": True, "name": u["id"][2:].capitalize()} for u in HOME), {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]}]

    def setUp(self):
        self.outside = False

        def answer(cmd):
            r = {"config/auth/list": self.HOME, "person/list": {"storage": [], "config": []}, "get_panels": {}}.get(cmd["type"])
            return [("cortar",)] if self.outside else [{"id": cmd["id"], "type": "result", "success": True, "result": r}]
        self.ws = FakeWS(answer, token=None)
        self.addCleanup(self.ws.close)
        self.s = Server(env={"GERENCIA_HA_WS": self.ws.url})
        self.addCleanup(self.s.stop)

    def how(self, who, method, route, body=None):
        return self.s.ask_for(method, route, body, {"X-Remote-User-Id": who})

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        st, _, d = self.how("u-ana", "POST", "/api/acesso", {"todos": False, "quem": ["u-beto"]})
        self.assertEqual((st, d["todos"], [(u["nome"], u["pode"]) for u in d["logins"]]), (200, False, [("Ana", True), ("Beto", True), ("Tablet da sala", False)]))
        sentence = {"erro": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}
        for method, route, body in (("GET", "/api/state", None), ("GET", "/api/export/zip", None), ("PUT", "/api/state", {}), ("POST", "/api/acesso", {"todos": True}), ("GET", "/api/acesso", None)):
            self.assertEqual(self.how("u-tablet", method, route, body)[::2], (403, sentence), route)
            self.assertEqual(self.how("u-que-saiu", method, route, body)[0], 403, route)
        st, _, page_no = self.how("u-tablet", "GET", "/")
        page_no = page_no.decode() if isinstance(page_no, bytes) else str(page_no)
        self.assertEqual((st, "Este módulo não está liberado para você." in page_no, "app.js" in page_no), (403, True, False))
        self.assertEqual([self.how(q, "GET", "/api/state")[0] for q in ("u-ana", "u-beto")], [200, 200])
        self.assertEqual(self.how("u-beto", "GET", "/api/acesso")[::2], (200, {"administra": False}))
        self.assertEqual(self.how("u-beto", "POST", "/api/acesso", {"todos": True})[::2], (403, {"erro": "Só quem administra escolhe quem abre o módulo."}))
        self.outside = True
        self.assertEqual([self.how(q, "GET", "/api/state")[0] for q in ("u-ana", "u-beto")], [200, 200], "com o Home Assistant fora do ar, quem já podia segue entrando")
        self.outside = False
        self.assertEqual(self.how("u-ana", "POST", "/api/acesso", {"todos": True})[2]["todos"], True)
        self.assertEqual(self.how("u-tablet", "GET", "/api/state")[0], 200)


if __name__ == "__main__":
    unittest.main()
