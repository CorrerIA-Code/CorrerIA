"""Só quem administra o Home Assistant importa, restaura e apaga tudo. O servidor confere antes de olhar o que veio; exportar, criar backup e gravar
continuam para todos. A casa inventada: a Ana administra, o Beto não. A tela está no test_screen_system.py (TestSoQuemAdministra1193)."""
import http.client
import json
import os
import unittest

from tests.base import Servidor, ServidorFalso
from tests.fakes import WSFalso

CASA = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]
SO = "Só quem administra "


class SoQuemAdministra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fora, cls.perguntas = False, []

        def responder(cmd):
            cls.perguntas.append(cmd["type"])
            return [("cortar",)] if cls.fora else [{"id": cmd["id"], "type": "result", "success": True, "result": CASA}]
        cls.ws = WSFalso(responder, token=None)
        cls.s = Servidor(env={"GERENCIA_HA_WS": cls.ws.url})

    @classmethod
    def tearDownClass(cls):
        cls.s.parar()
        cls.ws.fechar()

    def como(self, quem, metodo, rota, corpo=None):
        return self.s.pedir(metodo, rota, corpo, {"X-Remote-User-Id": quem, "X-Nome-Arquivo": "dados.json"})[::2]

    def casa(self):
        d = self.s.get("/api/state")[2]
        return [i["nome"] for i in d["investimentos"]], d["rev"], sorted(v["nome"] for v in self.s.get("/api/versoes")[2])

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        inv = lambda nome: [{"id": "i1", "nome": nome, "valor": 10, "indexador": "parado"}]  # noqa: E731
        self.perguntas.clear()
        d = self.s.get("/api/state")[2]
        self.assertEqual(self.como("u-beto", "PUT", "/api/state", {**d, "investimentos": inv("Reserva")})[0], 200, "gravar é de todos")
        st, r = self.como("u-beto", "POST", "/api/backup", {})
        self.assertEqual(st, 200, "criar o backup é de todos")
        st, z = self.como("u-beto", "GET", "/api/export/zip")
        self.assertEqual((st, z[:2]), (200, b"PK"), "e exportar também")
        self.assertEqual(self.perguntas, [], "sem perguntar nada ao Home Assistant")
        d = self.s.get("/api/state")[2]
        self.assertEqual(self.como("u-ana", "PUT", "/api/state", {**d, "investimentos": [], "zerar": True})[0], 200, "a Ana administra")
        versao = next(v["nome"] for v in self.s.get("/api/versoes")[2] if v["motivo"] == "antes-de-apagar")
        d = self.s.put("/api/state", {**self.s.get("/api/state")[2], "investimentos": inv("Depois")})[2]
        antes, bom = self.casa(), json.dumps({"investimentos": inv("De fora")}).encode()
        pedidos = (("POST", "/api/importar", bom, "importa dados."), ("POST", "/api/importar", b"lixo", "importa dados."), ("POST", "/api/importar", b"A" * (5 << 20), "importa dados."),
                   ("POST", "/api/versoes/restaurar", {"nome": versao}, "restaura uma cópia."), ("POST", "/api/versoes/restaurar", {}, "restaura uma cópia."),
                   ("POST", "/api/backups/restaurar", {"nome": r["arquivo"]}, "restaura uma cópia."), ("PUT", "/api/state", {**d, "investimentos": [], "zerar": True}, "apaga tudo."))
        for quem in ("u-beto", "u-que-saiu"):
            for metodo, rota, corpo, fim in pedidos:
                with self.subTest(quem=quem, rota=rota, corpo=str(corpo)[:40]):
                    self.assertEqual((self.como(quem, metodo, rota, corpo), self.casa()), ((403, {"erro": SO + fim, "codigo": "so_adm"}), antes))
        self.assertEqual(set(self.perguntas), {"config/auth/list"})
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        type(self).fora = True
        self.addCleanup(setattr, type(self), "fora", False)
        nao_sei = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
        for metodo, rota, corpo, _ in pedidos:
            self.assertEqual(self.como("u-ana", metodo, rota, corpo), (503, {"erro": nao_sei, "codigo": "so_adm"}), rota)
        self.assertEqual(self.casa(), antes)
        type(self).fora = False
        for metodo, rota, corpo, nome in ((*pedidos[0][:3], ["De fora"]), (*pedidos[3][:3], ["Reserva"]), (*pedidos[5][:3], ["Reserva"])):
            st, d = self.como("u-ana", metodo, rota, corpo)
            self.assertEqual((st, [i["nome"] for i in d["investimentos"]]), (200, nome), rota)

    def test_o_tamanho_do_pedido_que_nao_e_numero(self):
        """A recusa não depende do que veio: com um Content-Length quebrado, a pessoa recebe a mesma frase."""
        c = http.client.HTTPConnection("127.0.0.1", self.s.porta, timeout=10)
        self.addCleanup(c.close)
        c.putrequest("POST", "/api/importar")
        c.putheader("Content-Length", "muito")
        c.putheader("X-Remote-User-Id", "u-beto")
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())["erro"]), (403, SO + "importa dados."))


class ChavesDaCasa(unittest.TestCase):
    """A conta de e-mail das faturas, o Open Finance e a chave da brapi, só quem administra grava, troca e apaga. Usar o que está guardado, escolher
    as contas do extrato e as senhas dos PDFs continuam de todos. Chaves, contas e códigos inventados."""
    ID, SEGREDO, CHAVE = "11111111-1111-4111-8111-111111111111", "segredo-inventado-1234", "chave-inventada-9876"
    LUA, SOL, CONTA = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002", "cccccccc-0000-4000-8000-000000000001"

    def setUp(self):
        self.fora = False
        self.ws = WSFalso(lambda cmd: [("cortar",)] if self.fora else [{"id": cmd["id"], "type": "result", "success": True, "result": CASA}], token=None)
        self.addCleanup(self.ws.fechar)
        cota = {"results": [{"symbol": "BBAS3", "regularMarketPrice": 20, "regularMarketTime": "2026-11-13T20:07:00.000Z"}]}
        self.net = ServidorFalso({"/quote/BBAS3": (200, cota), "/auth": (200, {"apiKey": "k"})})
        self.addCleanup(self.net.fechar)
        self.s = Servidor(env={"GERENCIA_HA_WS": self.ws.url, "GERENCIA_BRAPI": self.net.url, "GERENCIA_PLUGGY": self.net.url})
        self.addCleanup(self.s.parar)
        conta = {"id": self.CONTA, "nome": "Conta Lua", "final": "3210", "cartao": False, "on": True, "desde": "2026-11-01"}
        self.guardar("bancos.json", {"id": self.ID, "segredo": self.SEGREDO, "itens": [{"item": self.LUA, "nome": "Banco Lua", "situacao": "ok", "contas": [conta]}]})
        self.guardar("brapi.json", {"token": self.CHAVE})
        self.guardar("caixa_email.json", {"contas": [{"id": "caixa-1", "email": "casa@exemplo.com", "senha": "abcdefghijklmnop", "servidor": "imap.exemplo.invalid"}]})

    def guardar(self, nome, dado):
        with open(os.path.join(self.s.dirs["data"], nome), "w", encoding="utf-8") as f:
            json.dump(dado, f)

    def lido(self, nome):
        with open(os.path.join(self.s.dirs["data"], nome), encoding="utf-8") as f:
            return json.load(f)

    def chaves(self):
        """O que é chave ou conta em cada arquivo (a hora e o erro da última leitura mudam sozinhos)."""
        b = self.lido("bancos.json")
        return (b.get("id"), b.get("segredo"), [i["item"] for i in b.get("itens") or []], self.lido("brapi.json").get("token"),
                [(c["email"], c["senha"]) for c in self.lido("caixa_email.json")["contas"]])

    def como(self, quem, rota, corpo):
        return self.s.pedir("POST", rota, corpo, {"X-Remote-User-Id": quem})[::2]

    def test_so_quem_administra_mexe_nas_chaves(self):
        nova = {"email": "beto@exemplo.com", "senha": "outra", "servidor": "imap.exemplo.invalid"}
        pedidos = (("/api/emails/conta", nova), ("/api/emails/conta", {"tirar": "caixa-1"}), ("/api/emails/conta", {}),
                   ("/api/cotacoes", {"token": "chave-do-beto-1234"}), ("/api/cotacoes", {"apagar": True}), ("/api/cotacoes", {"atualizar": True, "apagar": True}),
                   ("/api/bancos", {"id": self.ID, "segredo": "outro-segredo-1234"}), ("/api/bancos", {"segredo": "outro-segredo-1234"}), ("/api/bancos", {"item": self.SOL}),
                   ("/api/bancos", {"tirar": self.LUA}), ("/api/bancos", {"apagar": True}), ("/api/bancos", {"conta": self.CONTA, "on": False, "apagar": True}),
                   ("/api/bancos", {"atualizar": True, "segredo": "outro-segredo-1234"}))
        antes = self.chaves()
        for quem in ("u-beto", "u-que-saiu"):
            for rota, corpo in pedidos:
                with self.subTest(quem=quem, rota=rota, corpo=corpo):
                    self.assertEqual(self.como(quem, rota, corpo), (403, {"erro": SO + "muda as chaves e as contas da casa.", "codigo": "so_adm"}))
                    self.assertEqual(self.chaves(), antes)
        self.fora = True  # sem a resposta do Home Assistant, ninguém mexe na dúvida
        for rota, corpo in pedidos:
            with self.subTest(fora=rota, corpo=corpo):
                self.assertEqual(self.como("u-ana", rota, corpo), (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo.", "codigo": "so_adm"}))
        self.assertEqual((self.chaves(), self.net.pedidos), (antes, []), "nem a chave de fora foi testada")
        self.assertIs(self.lido("bancos.json")["itens"][0]["contas"][0]["on"], True, "o que veio junto da chave também não entrou")
        self.fora = False
        st, r = self.como("u-ana", "/api/cotacoes", {"token": "chave-da-ana-4321"})
        self.assertEqual((st, r["fim"]), (200, "••••4321"))
        self.assertEqual(self.como("u-ana", "/api/cotacoes", {"apagar": True})[0], 200)
        self.assertEqual(self.como("u-ana", "/api/bancos", {"segredo": "segredo-da-ana-5555"})[0], 200)
        self.assertEqual(self.como("u-ana", "/api/emails/conta", {"tirar": "caixa-1"})[0], 200)
        self.assertEqual(self.chaves(), (self.ID, "segredo-da-ana-5555", [self.LUA], None, []))
        self.assertEqual(self.como("u-ana", "/api/bancos", {"apagar": True})[0], 200)
        self.assertEqual(self.lido("bancos.json"), {})

    def test_usar_e_as_senhas_dos_pdfs_sao_de_todos(self):
        self.fora = True  # nem é preciso perguntar ao Home Assistant
        antes = self.chaves()
        self.assertEqual(self.como("u-beto", "/api/cotacoes", {"atualizar": True})[0], 200)
        self.assertEqual(self.como("u-beto", "/api/bancos", {"atualizar": True})[0], 200)
        self.assertEqual(self.como("u-beto", "/api/bancos", {"conta": self.CONTA, "on": False})[0], 200)
        self.assertIs(self.lido("bancos.json")["itens"][0]["contas"][0]["on"], False)
        st, r = self.como("u-beto", "/api/senhas", {"nome": "Banco Lua", "senha": "12345"})
        self.assertEqual((st, [x["nome"] for x in r["senhas"]]), (200, ["Banco Lua"]))
        self.assertEqual(self.como("u-beto", "/api/senhas/apagar", {"id": r["senhas"][0]["id"]}), (200, {"senhas": []}))
        self.assertEqual(self.chaves(), antes)


class QuemAbre(unittest.TestCase):
    """O servidor confere quem é em cada pedido da tela. A Ana administra; o Beto e o tablet, não."""
    CASA = [*({**u, "is_active": True, "name": u["id"][2:].capitalize()} for u in CASA), {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]}]

    def setUp(self):
        self.fora = False

        def responder(cmd):
            r = {"config/auth/list": self.CASA, "person/list": {"storage": [], "config": []}, "get_panels": {}}.get(cmd["type"])
            return [("cortar",)] if self.fora else [{"id": cmd["id"], "type": "result", "success": True, "result": r}]
        self.ws = WSFalso(responder, token=None)
        self.addCleanup(self.ws.fechar)
        self.s = Servidor(env={"GERENCIA_HA_WS": self.ws.url})
        self.addCleanup(self.s.parar)

    def como(self, quem, metodo, rota, corpo=None):
        return self.s.pedir(metodo, rota, corpo, {"X-Remote-User-Id": quem})

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        st, _, d = self.como("u-ana", "POST", "/api/acesso", {"todos": False, "quem": ["u-beto"]})
        self.assertEqual((st, d["todos"], [(u["nome"], u["pode"]) for u in d["logins"]]), (200, False, [("Ana", True), ("Beto", True), ("Tablet da sala", False)]))
        frase = {"erro": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}
        for metodo, rota, corpo in (("GET", "/api/state", None), ("GET", "/api/export/zip", None), ("PUT", "/api/state", {}), ("POST", "/api/acesso", {"todos": True}), ("GET", "/api/acesso", None)):
            self.assertEqual(self.como("u-tablet", metodo, rota, corpo)[::2], (403, frase), rota)
            self.assertEqual(self.como("u-que-saiu", metodo, rota, corpo)[0], 403, rota)
        st, _, pag = self.como("u-tablet", "GET", "/")
        pag = pag.decode() if isinstance(pag, bytes) else str(pag)
        self.assertEqual((st, "Este módulo não está liberado para você." in pag, "app.js" in pag), (403, True, False))
        self.assertEqual([self.como(q, "GET", "/api/state")[0] for q in ("u-ana", "u-beto")], [200, 200])
        self.assertEqual(self.como("u-beto", "GET", "/api/acesso")[::2], (200, {"administra": False}))
        self.assertEqual(self.como("u-beto", "POST", "/api/acesso", {"todos": True})[::2], (403, {"erro": "Só quem administra escolhe quem abre o módulo."}))
        self.fora = True
        self.assertEqual([self.como(q, "GET", "/api/state")[0] for q in ("u-ana", "u-beto")], [200, 200], "com o Home Assistant fora do ar, quem já podia segue entrando")
        self.fora = False
        self.assertEqual(self.como("u-ana", "POST", "/api/acesso", {"todos": True})[2]["todos"], True)
        self.assertEqual(self.como("u-tablet", "GET", "/api/state")[0], 200)


if __name__ == "__main__":
    unittest.main()
