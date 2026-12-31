"""A IA conectada em Só ver, que lê e não muda nada por nenhum caminho (a lista, a chamada, a lista de pedidos, o vídeo na TV, a pergunta à IA de um
app, o token renovado), e o Desconectar todas. Os apps, o Home Assistant e as pessoas são de mentira (Ana administra, Beto não)."""
import json
import os
import unittest
import urllib.parse
import unittest.mock as mock

from tests import test_oauth as TO, test_server as TS
from tests.base import FakeApp, FakeServer, FAKE_TOOLS, says_who_manages, temp_folder, via_panel
from tests.test_mcp import rpc
from integrations import apps as A
from ai import tools_correria as F
from ai import mcp as M

S = TS.S
VIEW = {"pessoa": {"id": "person.ana", "nome": "Ana"}, "cliente": "Claude", "so_ver": True}
CHANGE = {**VIEW, "so_ver": False}
NO_SAYING = {"nome": "arrumar", "titulo": "Arrumar", "descricao": "Arruma a casa.", "entrada": {"type": "object", "properties": {}}}


class InProtocol(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.app = FakeApp("GerencIA", FAKE_TOOLS + [NO_SAYING])
        self.addCleanup(self.app.close)
        self.app.publish(self.share, "gerencia")
        self.old = FakeServer({"/api/integracao/conversa": (200, {"resposta": "Anotado."})})  # um app que só conversa
        self.addCleanup(self.old.close)
        self.publish_old()
        self.written = []
        self.s = M.Server(F.Tools(A.Apps(self.share, print, cache=0), print), "1.166.0", "Base.", on_write=lambda *a: self.written.append(a))

    def publish_old(self):
        os.makedirs(os.path.join(self.share, "memoria"))
        with open(os.path.join(self.share, "memoria", "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "memoria", "nome": "MemorIA", "assunto": "as notas", "url": self.old.url, "chave": "chave-" + "x" * 30, "versao": "1.0.0",
                       "rota": "/api/integracao/conversa"}, f)

    def names(self, who):
        return [t["name"] for t in self.s.handle(rpc("tools/list"), who)["result"]["tools"]]

    def call_fn(self, who, name, **args):
        return self.s.handle(rpc("tools/call", {"name": name, "arguments": args}), who)["result"]

    def test_a_lista_so_com_as_que_leem(self):
        self.assertEqual(self.names(CHANGE), ["gerencia_resumo", "gerencia_lancar", "gerencia_apagar", "gerencia_arrumar", "memoria_perguntar"])
        self.assertEqual(self.names(VIEW), ["gerencia_resumo"], "sem a que não diz se grava e sem a pergunta à IA do app, que pode gravar lá")
        self.assertEqual(self.names({**VIEW, "so_ver": "sim"}), self.names(CHANGE), "só o verdadeiro liga o Só ver")

    def test_a_chamada_direta_para_aqui(self):
        """A IA guardou a lista de antes da troca e chama do mesmo jeito: nada chega ao app, e ela sabe o que dizer."""
        for name, args in (("gerencia_lancar", {"descricao": "Feira", "valor": 12}), ("gerencia_apagar", {"id": "l1"}), ("gerencia_arrumar", {}),
                           ("memoria_perguntar", {"pergunta": "Anota o leite"})):
            r = self.call_fn(VIEW, name, **args)
            self.assertEqual(r, {"content": [{"type": "text", "text": M.VIEW_ONLY}], "isError": True}, name)
        self.assertEqual((self.app.done, self.old.requests), ([], []), "nada chegou aos apps")
        self.assertEqual([g[1]["id"] for g in self.written], ["gerencia_lancar", "gerencia_apagar", "gerencia_arrumar", "memoria_perguntar"], "o registro guarda o que ela tentou")
        for says in ("lê e não muda nada", "na Conversa do CorrerIA", "Configurações › MCP"):
            self.assertIn(says, M.VIEW_ONLY)
        self.assertEqual(self.call_fn(VIEW, "gerencia_resumo")["isError"], False)
        self.assertEqual(self.call_fn(CHANGE, "gerencia_lancar", descricao="Feira", valor=12)["isError"], False)

    def test_uma_lista_de_pedidos(self):
        requests = [rpc("tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}}, 1),
                   rpc("tools/call", {"name": "gerencia_resumo"}, 2), rpc("tools/list", mid=3),
                   rpc("tools/call", {"name": "gerencia_apagar", "arguments": {"id": "l1"}}, None)]
        st, r = self.s.http(json.dumps(requests).encode(), VIEW)
        self.assertEqual((st, [x["id"] for x in r]), (200, [1, 2, 3]))
        self.assertEqual((r[0]["result"]["isError"], r[1]["result"]["isError"], [t["name"] for t in r[2]["result"]["tools"]]), (True, False, ["gerencia_resumo"]))
        self.assertEqual([c["nome"] for c in self.app.done], ["resumo"], "nem a que veio sem id, que não tem resposta")

    def test_o_inicio_diz_que_e_so_ver(self):
        start = lambda who: self.s.handle(rpc("initialize"), who)["result"]["instructions"]
        self.assertTrue(start(VIEW).startswith("Esta conexão é de Só ver"))
        self.assertIn("Base.", start(VIEW))
        self.assertNotIn("Só ver", start(CHANGE))


class InAuthorization(unittest.TestCase):
    """No mcp.json: a escolha vai do pedido ao token e fica na conexão, também quando o token renova."""
    setUp, client, ask_for = TO.TestOAuth.setUp, TO.TestOAuth.client, TO.TestOAuth.ask_for

    def connect_with(self, **choice):
        c = self.client()
        v, d = TO.pkce()
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], True, TO.ANA, **choice)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        return self.a.replace({"grant_type": "authorization_code", "code": code, "redirect_uri": TO.RETURN, "client_id": c["client_id"], "code_verifier": v})

    def view_only(self, tok):
        return self.a.connection(tok["access_token"]).get("so_ver") is True

    def test_do_pedido_ao_token_renovado(self):
        view, do_change = self.connect_with(view_only=True), self.connect_with()
        self.assertEqual((self.view_only(view), self.view_only(do_change)), (True, False), "sem escolher, Ver e mudar")
        self.rel.t += 3601
        new_item = self.a.replace({"grant_type": "refresh_token", "refresh_token": view["refresh_token"]})
        self.assertTrue(self.view_only(new_item), "o token renovado continua em Só ver")
        self.assertEqual(sorted(c.get("so_ver", False) for c in self.a.connections()), [False, True])

    def test_trocar_a_escolha_de_uma_conectada(self):
        tok = self.connect_with()
        cid = self.a.connections()[0]["id"]
        self.a.choose(cid, True)
        self.assertTrue(self.view_only(tok), "vale no pedido seguinte, com o mesmo token")
        with mock.patch.object(self.a, "_save") as save:
            self.a.choose(cid, True)
            self.assertFalse(save.called, "a mesma escolha não grava de novo")
        self.a.choose(cid, False)
        self.assertFalse(self.view_only(tok))
        with open(self.file, encoding="utf-8") as f:
            self.assertNotIn("so_ver", f.read(), "Ver e mudar é a conexão de sempre, sem o campo")
        with self.assertRaisesRegex(LookupError, "não existe mais"):
            self.a.choose("x-nada", True)

    def test_esquecer_tudo_diz_quantas_eram(self):
        a, b = self.connect_with(), self.connect_with(view_only=True)
        p = self.ask_for(self.client()["client_id"], TO.pkce()[1])
        self.assertEqual(self.a.forget_all(), 2)
        self.assertEqual((self.a.connections(), self.a.open_items(), self.a.connection(a["access_token"]), self.a.connection(b["access_token"])), ([], [], None, None))
        self.assertNotEqual(self.a.situation(p["id"]).get("estado"), "esperando", "o pedido em aberto sai junto")
        self.assertEqual(self.a.forget_all(), 0)


class ViaDoor(TS.Base):
    """Pelo caminho inteiro: o pedido, a aprovação na tela, o token e o /mcp, com todas as ferramentas ligadas."""
    j, connect, mcp = TS.TestMcpHttp.j, TS.TestMcpHttp.connect, TS.TestMcpHttp.mcp

    def setUp(self):
        super().setUp()
        S._cached_people.update(t=0, v=None)  # as pessoas da casa valem 60 s: as deste teste não passam para o seguinte
        self.addCleanup(S._cached_people.update, t=0, v=None)
        for class_name, name in ((S.Webhook, "url"), (S.Screen, "screen_url")):
            srv = S.WebhookServer(("127.0.0.1", 0), class_name)
            TS.threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)
            setattr(self, name, f"http://127.0.0.1:{srv.server_address[1]}")
        self.app = FakeApp("GerencIA")
        self.addCleanup(self.app.close)
        self.app.publish(S.SHARE_DIR, "gerencia")
        S.save_config({"mcp": True, "rondas_on": True, "quadros_on": True})
        ana = {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana", "user_id": "u-ana"}}
        self.ha = FakeServer({"/api/states": (200, [ana]), "/api/conversation/process": (200, {"response": {"response_type": "action_done"}})})
        self.addCleanup(self.ha.close)
        # a casa (o Home Assistant), o YouTube e o Gemini Notebook ligados: as ferramentas deles também entram
        for target, name, value in ((S, "TOKEN", "t"), (S, "HA_API", self.ha.url + "/api"), (S, "youtube_enabled", lambda *a: True), (S, "is_notebook_enabled", lambda *a: True),
                                  (S.NB, "send_on", lambda *a: True)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        says_who_manages(self, S)

    def post(self, route, body, who="u-ana"):
        return self.j(self.screen_url + route, "POST", body, {"X-Remote-User-Id": who})

    def names(self, tok):
        st, r = self.mcp(tok, "tools/list")
        self.assertEqual(st, 200, r)
        return [t["name"] for t in r["result"]["tools"]]

    def test_todas_as_que_mudam_ficam_de_fora(self):
        """A lista do Só ver é a inteira sem as que mudam, e cada uma dessas, chamada direto, nem começa."""
        tok = self.connect(so_ver=True)
        every_one = S.TOOL_DEF.every_one()
        they_change = [f for f in every_one if M.change(f)]
        self.assertEqual({f["id"] for f in they_change}, {"gerencia_lancar", "gerencia_apagar", "casa_comando", "casa_avisar", "youtube_tocar", "correria_esquecer", "correria_mudar_quadro",
                                                   "correria_mudar_opcoes", "correria_editar_ronda", "correria_fazer_backup", "correria_notebook_guardar"},
                         "uma ferramenta nova que muda algo entra aqui (o grava, o apaga ou o age dela)")
        names = self.names(tok)
        self.assertEqual(names, [f["id"] for f in every_one if f not in they_change])
        self.assertGreaterEqual(set(names), {"gerencia_resumo", "casa_estado", "correria_rondas", "correria_quadro", "correria_opcoes"})
        with mock.patch.object(S.TOOL_DEF, "use", side_effect=AssertionError("não devia chegar aqui")):
            for f in they_change:
                st, r = self.mcp(tok, "tools/call", {"name": f["id"], "arguments": {}})
                self.assertEqual((st, r["result"]["isError"], r["result"]["content"][0]["text"]), (200, True, M.VIEW_ONLY), f["id"])
        self.assertEqual(self.app.done, [])
        reg = [x for x in self.log() if x[2].endswith("Não fiz: está em Só ver")]
        self.assertEqual(len(reg), len(they_change), "as Últimas mudanças guardam cada tentativa")
        self.assertIn(("erro", "Claude · Ana", "Lançar gasto · Não fiz: está em Só ver"), reg)
        self.assertEqual(self.mcp(tok, "tools/call", {"name": "gerencia_resumo", "arguments": {}})[1]["result"]["isError"], False, "ler continua")

    def test_a_escolha_na_tela_vale_na_hora(self):
        tok = self.connect()
        con = S.app_state()["mcp"]["conexoes"][0]
        self.assertNotIn("so_ver", con, "aprovada sem escolher: Ver e mudar, como sempre foi")
        self.assertIn("gerencia_lancar", self.names(tok))
        st, e = self.post("/api/mcp/escolher", {"id": con["id"], "so_ver": True})
        self.assertEqual((st, e["mcp"]["conexoes"][0]["so_ver"]), (200, True))
        self.assertNotIn("gerencia_lancar", self.names(tok))
        self.assertTrue(self.mcp(tok, "tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}})[1]["result"]["isError"])
        body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]}).encode()
        st, new_item = self.j(self.url + "/token", "POST", body, {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual((st, "gerencia_lancar" in self.names(new_item)), (200, False), "o token renovado continua em Só ver")
        self.assertEqual(self.post("/api/mcp/escolher", {"id": con["id"], "so_ver": False})[0], 200, "1.169.0: só quem administra (o de quem não administra está no teste de baixo)")
        self.assertIn("gerencia_lancar", self.names(new_item))
        self.assertEqual(self.post("/api/mcp/escolher", {"id": con["id"], "so_ver": "sim"}), (400, {"erro": "Escolha Ver e mudar ou Só ver."}))
        self.assertEqual(self.post("/api/mcp/escolher", {"id": "x-nada", "so_ver": True}), (400, {"erro": "Essa conexão não existe mais."}))

    def test_a_conexao_de_antes_continua_em_ver_e_mudar(self):
        """O mcp.json da 1.165.1 não tem o campo."""
        tok = self.connect()
        with open(S.MCP_FILE, encoding="utf-8") as f:
            self.assertNotIn("so_ver", f.read())
        self.assertIn("gerencia_lancar", self.names(tok))

    def test_so_quem_administra_deixa_uma_ia_entrar(self):
        """Quem não administra não aprova pelo endereço do app, nem passa de Só ver para Ver e mudar uma IA que já entrou."""
        self.connect(so_ver=True)
        con = S.AUT.connections()[0]
        cli = S.AUT.record({"client_name": "ChatGPT", "redirect_uris": ["https://chatgpt.com/volta"], "token_endpoint_auth_method": "none"})
        p = S.AUT.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "code_challenge": [TO.pkce()[1]], "code_challenge_method": ["S256"]}, "https://x")
        self.assertEqual(self.post("/api/mcp/decidir", {"id": p["id"], "aprovar": True}, "u-beto"), (403, {"erro": "Só quem administra deixa uma IA se conectar."}))
        self.assertEqual(self.post("/api/mcp/escolher", {"id": con["id"], "so_ver": False}, "u-beto"), (403, {"erro": "Só quem administra muda o que uma IA conectada pode fazer."}))
        self.assertTrue(S.AUT.connections()[0]["so_ver"])
        self.assertEqual([x["id"] for x in S.app_state()["mcp"]["pedidos"]], [p["id"]], "o pedido continua esperando")
        self.assertEqual(self.post("/api/mcp/decidir", {"id": p["id"], "aprovar": True})[0], 200, "quem administra aprova")

    def test_as_opcoes_de_quem_administra(self):
        """O conector, o túnel, quem aprova e os números do WhatsApp são de quem administra, como o manual diz; o resto, de todos."""
        before = S.load_config()
        for body, sentence in (({"mcp": not before["mcp"]}, "muda o conector MCP."), ({"endereco_mcp": "https://outra.casa-exemplo.com.br"}, "muda o conector MCP."),
                               ({"tunel": not before["tunel"], "ia_on": False}, "muda o túnel."), ({"aprovar": True}, "escolhe quem aprova no celular."),
                               ({"aprovar_para": ["person.beto"]}, "escolhe quem aprova no celular.")):
            self.assertEqual(self.post("/api/config", body, "u-beto"), (403, {"erro": f"Só quem administra {sentence}"}))
        self.assertEqual(self.post("/api/pessoa", {"id": "person.beto", "numero": "55 11 99999-0000"}, "u-beto"), (403, {"erro": "Só quem administra escolhe quem conversa pelo WhatsApp."}))
        self.assertEqual(S.load_config(), before, "nada mudou, nem pela metade")
        self.assertEqual(self.post("/api/config", {"mcp": before["mcp"], "capricho": before["capricho"]}, "u-beto")[0], 200, "o mesmo valor não é uma mudança")
        self.assertEqual(self.post("/api/config", {"aprovar": True})[0], 200)
        self.assertTrue(S.load_config()["aprovar"])

    def test_desconectar_todas(self):
        """CO-R42: só quem administra; as IAs, o pedido em aberto e o aviso dele saem, e cada uma pede para conectar de novo."""
        a, b = self.connect(), self.connect(so_ver=True)
        cli = S.AUT.record({"client_name": "ChatGPT", "redirect_uris": ["https://chatgpt.com/volta"], "token_endpoint_auth_method": "none"})
        S.AUT.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "code_challenge": [TO.pkce()[1]], "code_challenge_method": ["S256"]}, "https://x")
        self.assertEqual(self.post("/api/mcp/desconectar-todas", {}, "u-beto"), (403, {"erro": "Só quem administra desconecta todas as IAs."}))
        with via_panel(S):
            self.assertEqual(self.post("/api/mcp/desconectar-todas", {}, "")[0], 403, "sem o login do Home Assistant")
        with mock.patch.object(S.ws_ha, "ask", side_effect=OSError("fora do ar")):
            st, r = self.post("/api/mcp/desconectar-todas", {})
            self.assertEqual((st, r["erro"]), (503, S.admin_only.DONT_KNOW))
        self.assertEqual(len(S.AUT.connections()), 2, "nenhuma saiu")
        with mock.patch.object(S, "ha_post") as dismisses:
            st, e = self.post("/api/mcp/desconectar-todas", {})
            self.assertEqual((st, e["mcp"]["conexoes"], e["mcp"]["pedidos"]), (200, [], []))
            for _ in range(100):
                if dismisses.called:
                    break
                TS.time.sleep(0.02)
        self.assertEqual(dismisses.call_args.args, ("/services/persistent_notification/dismiss", {"notification_id": "correria_conectar"}), "o aviso do sino sai com o pedido")
        self.assertEqual((self.mcp(a, "tools/list")[0], self.mcp(b, "tools/list")[0]), (401, 401))
        self.assertIn("gerencia_lancar", self.names(self.connect()), "conectar de novo funciona")


if __name__ == "__main__":
    unittest.main()
