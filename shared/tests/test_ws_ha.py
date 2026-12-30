"""O ws_ha.py: a pergunta à API WebSocket do Home Assistant, contra o de mentira (testing/python/ws_falso.py)."""
import json
import socket
import time
import unittest
import unittest.mock as mock

from fakes import FakeWS, closed_port
from shared import ws_ha

PIPES = {"pipelines": [{"id": "p1", "name": "Home Assistant"}], "preferred_pipeline": "p1"}


def result(cmd, res=PIPES):
    return [{"id": cmd["id"], "type": "result", "success": True, "result": res}]


class TestWebSocket(unittest.TestCase):
    def setUp(self):
        self.srvs = []

    def tearDown(self):
        for s in self.srvs:
            s.close()

    def ws(self, answer, **kw):
        s = FakeWS(answer, **kw)
        self.srvs.append(s)
        return s

    def test_pergunta_e_resposta(self):
        s = self.ws(result)
        self.assertEqual(ws_ha.ask(s.url, "token-teste", {"type": "assist_pipeline/pipeline/list"}), PIPES)
        texts = [json.loads(d) for op, _, d in s.received if op == 1]
        self.assertEqual(texts, [{"type": "auth", "access_token": "token-teste"}, {"id": 1, "type": "assist_pipeline/pipeline/list"}])
        self.assertTrue(all(masked for _, masked, _ in s.received), "o cliente mascara tudo")
        for _ in range(50):  # o servidor lê o fechamento logo depois
            if s.received[-1][0] == 8:
                break
            time.sleep(0.02)
        self.assertEqual(s.received[-1][0], 8, "e fecha no fim")

    def test_mensagens_grandes_nos_dois_sentidos(self):
        big = {"x": "a" * 70000}
        s = self.ws(lambda cmd: result(cmd, {"eco": cmd.get("dados"), "media": "b" * 300}))
        r = ws_ha.ask(s.url, "token-teste", {"type": "eco", "dados": big})
        self.assertEqual(r["eco"], big)
        self.assertEqual(len(r["media"]), 300)
        s2 = self.ws(lambda cmd: result(cmd, cmd.get("dados")))
        self.assertEqual(ws_ha.ask(s2.url, "token-teste", {"type": "eco", "dados": "c" * 200}), "c" * 200)

    def test_ignora_outras_mensagens_responde_ping_e_junta_pedacos(self):
        s = self.ws(lambda cmd: [{"type": "event", "id": 7}, ("ping", b"oi"), ("partes", {"id": 1, "type": "result", "success": True, "result": [1, 2]})])
        self.assertEqual(ws_ha.ask(s.url, "token-teste", {"type": "x"}), [1, 2])
        pong = next(d for op, _, d in s.received if op == 10)
        self.assertEqual(pong, b"oi")

    def test_erros(self):
        cases = [
            (dict(answer=result, token="outro"), "recusou o acesso"),
            (dict(answer=lambda c: [{"id": 1, "type": "result", "success": False, "error": {"message": "Comando desconhecido"}}]), "Comando desconhecido"),
            (dict(answer=lambda c: [{"id": 1, "type": "result", "success": False}]), "recusou o pedido"),
            (dict(answer=lambda c: [("fechar",)]), "fechou a conexão"),
            (dict(answer=lambda c: [("cortar",)]), "fechou a conexão"),
            (dict(answer=result, http101=False), "não aceitou a conexão"),
        ]
        for kw, msg in cases:
            with self.subTest(msg=msg):
                s = self.ws(**kw)
                with self.assertRaisesRegex(ws_ha.WsError, msg):
                    ws_ha.ask(s.url, "token-teste", {"type": "x"}, timeout=3)

    def test_ninguem_escutando(self):
        with self.assertRaises(OSError):
            ws_ha.ask(f"ws://127.0.0.1:{closed_port()}/api/websocket", "t", {"type": "x"}, timeout=2)

    def test_wss_usa_a_conexao_segura(self):
        s, seen = self.ws(result), []

        class Safe:
            def wrap_socket(self, outlet, server_hostname=None):
                seen.append(server_hostname)
                return outlet
        with mock.patch.object(ws_ha.ssl, "create_default_context", Safe):
            self.assertEqual(ws_ha.ask(s.url.replace("ws://", "wss://"), "token-teste", {"type": "x"}), PIPES)
        self.assertEqual(seen, ["127.0.0.1"])

    def test_ler_sem_nada_e_fechar_com_erro(self):
        a, b = socket.socketpair()
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        c = ws_ha.WsConnection.__new__(ws_ha.WsConnection)
        c.s, c.buf = a, bytearray()
        self.assertIsNone(c.read(waits=0.05))
        c.s = mock.Mock(sendall=mock.Mock(side_effect=OSError("caiu")), close=mock.Mock(side_effect=OSError("caiu")))
        c.close()  # nada sobe
