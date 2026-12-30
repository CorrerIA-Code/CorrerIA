"""whatsapp.py: a assinatura do webhook, as mensagens no que a Meta manda, o texto no jeito do WhatsApp, os números do
Brasil (com e sem o 9) e o cliente da Graph API (contra uma Meta de mentira)."""
import hashlib
import hmac
import threading
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.base import FakeGoal, free_port, ANA, ANA_WA
from integrations import whatsapp as W


def delivery(*messages, number_id=FakeGoal.NUMBER_ID, contacts=None, statuses=None):
    v = {"messaging_product": "whatsapp", "metadata": {"display_phone_number": "554140000000", "phone_number_id": number_id},
         "contacts": contacts if contacts is not None else [{"profile": {"name": "Ana Exemplo"}, "wa_id": ANA_WA}], "messages": list(messages)}
    if statuses:
        v = {"messaging_product": "whatsapp", "metadata": v["metadata"], "statuses": statuses}
    return {"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": v}]}]}


def text(body, src=ANA_WA, mid="wamid.1"):
    return {"from": src, "id": mid, "timestamp": "1762600000", "type": "text", "text": {"body": body}}


class TestSubscription(unittest.TestCase):
    def test_hmac_sha256_com_a_chave_secreta(self):
        body = b'{"object":"whatsapp_business_account"}'
        sig = "sha256=" + hmac.new(b"segredo-do-app", body, hashlib.sha256).hexdigest()
        self.assertTrue(W.signature_ok("segredo-do-app", body, sig))
        self.assertTrue(W.signature_ok("segredo-do-app", body, sig.upper().replace("SHA256=", "sha256=")))
        self.assertFalse(W.signature_ok("outro", body, sig))
        self.assertFalse(W.signature_ok("segredo-do-app", body, "sha256=é" + sig[8:]), "a revisão: fora do ASCII é recusada, sem TypeError")
        self.assertFalse(W.signature_ok("segredo-do-app", body + b" ", sig), "o corpo exato")
        for bad in ("", None, "md5=abc", sig[7:]):
            self.assertFalse(W.signature_ok("segredo-do-app", body, bad))
        self.assertFalse(W.signature_ok("", body, sig), "sem a chave secreta, nada passa")


class TestMessages(unittest.TestCase):
    def test_tira_as_mensagens_e_o_nome(self):
        e = delivery(text("Quanto gastei?"), text("e ontem?", mid="wamid.2"))
        item_list = list(W.messages(e))
        self.assertEqual([(n, m["id"], name) for n, m, name in item_list], [(FakeGoal.NUMBER_ID, "wamid.1", "Ana Exemplo"), (FakeGoal.NUMBER_ID, "wamid.2", "Ana Exemplo")])

    def test_ignora_o_que_nao_e_mensagem(self):
        self.assertEqual(list(W.messages({"object": "page"})), [])
        self.assertEqual(list(W.messages(None)), [])
        e = delivery(text("oi"))
        e["entry"][0]["changes"][0]["field"] = "account_update"
        self.assertEqual(list(W.messages(e)), [])
        self.assertEqual(list(W.messages(delivery({"id": "x"}, "lixo", contacts=[]))), [], "sem quem mandou")
        self.assertEqual(list(W.messages({"object": "whatsapp_business_account", "entry": [None, {"changes": [None]}]})), [])

    def test_falhas_de_entrega(self):
        e = delivery(statuses=[{"id": "wamid.r", "status": "failed", "recipient_id": ANA_WA, "errors": [{"code": 131047, "title": "Re-engagement message"}]},
                              {"id": "wamid.s", "status": "delivered", "recipient_id": ANA_WA},
                              {"status": "failed", "recipient_id": "1", "errors": [{"code": 999, "title": "Outro erro"}]}])
        self.assertEqual(list(W.failures(e)), [(ANA_WA, W.ERRORS[131047]), ("1", "O WhatsApp recusou. Resposta dele: «Outro erro» (erro 999).")])
        self.assertEqual(list(W.failures([])), [])

    def test_texto_da_mensagem(self):
        self.assertEqual(W.message_text(text("oi")), "oi")
        self.assertEqual(W.message_text({"type": "button", "button": {"text": "Sim"}}), "Sim")
        self.assertEqual(W.message_text({"type": "interactive", "interactive": {"list_reply": {"title": "Opção A"}}}), "Opção A")
        for t in ("audio", "image", "document", "sticker", "location", "reaction"):
            self.assertIsNone(W.message_text({"type": t}), t)


class TestText(unittest.TestCase):
    def test_markdown_para_o_whatsapp(self):
        self.assertEqual(W.to_whatsapp("Você gastou **R$ 1.234,56** em __novembro__."), "Você gastou *R$ 1.234,56* em _novembro_.")
        self.assertEqual(W.to_whatsapp("## Resumo\n\n\n\nVeja [o app](https://exemplo.com/a)."), "*Resumo*\n\nVeja o app (https://exemplo.com/a).")
        self.assertEqual(W.to_whatsapp(None), "")

    def test_partes(self):
        self.assertEqual(W.parts("curto", 1000), ["curto"])
        long_text = "\n\n".join(["parágrafo " * 30] * 20)
        p = W.parts(long_text, 1000)
        self.assertTrue(all(len(x) <= 1000 for x in p))
        self.assertEqual(" ".join(p).split(), long_text.split(), "nada se perde")
        self.assertEqual(W.parts("x" * 2500, 1000), ["x" * 1000, "x" * 1000, "x" * 500], "sem espaço: corta no limite")
        self.assertEqual(W.parts("", 1000), [])


class TestNumbers(unittest.TestCase):
    def test_com_e_sem_o_9(self):
        self.assertTrue(W.same_number(ANA, ANA_WA))
        self.assertTrue(W.same_number("+55 (11) 98765-0001", ANA_WA))
        self.assertFalse(W.same_number(ANA, "5511987650002"))
        self.assertFalse(W.same_number("", ""))
        self.assertEqual(W.canonical("14155550100"), "14155550100", "de fora do Brasil, como está")
        self.assertEqual(W.canonical("551134560000"), "551134560000", "fixo")


class TestClient(unittest.TestCase):
    def setUp(self):
        self.meta = FakeGoal()
        self.addCleanup(self.meta.close)
        self.wa = W.WhatsApp(FakeGoal.NUMBER_ID, "token-teste-123", self.meta.url)

    def test_texto(self):
        ids = self.wa.text(ANA_WA, "Você gastou **R$ 10**.")
        self.assertEqual(ids, ["wamid.resp"])
        m, p, h, c = self.meta.requests[0]
        self.assertEqual((m, p, h["Authorization"]), ("POST", f"/{FakeGoal.NUMBER_ID}/messages", "Bearer token-teste-123"))
        self.assertEqual(c, {"messaging_product": "whatsapp", "recipient_type": "individual", "to": ANA_WA, "type": "text",
                             "text": {"preview_url": False, "body": "Você gastou *R$ 10*."}})

    def test_texto_longo_vai_em_partes(self):
        self.wa.text(ANA_WA, "\n\n".join(["palavra " * 100] * 12))
        self.assertGreater(len(self.meta.texts()), 1)
        self.assertTrue(all(len(t) <= 4000 for _, t in self.meta.texts()))

    def test_botoes(self):
        """O Sim e o Não em botões de resposta; um texto maior que o corpo dos botões (1024) vai antes, em texto."""
        ids = self.wa.buttons(ANA_WA, "Vou fazer isto:\n- Lançar **R$ 10**", (("sim", "Sim"), ("nao", "Não")))
        self.assertEqual(ids, ["wamid.resp"])
        c = self.meta.requests[0][3]
        self.assertEqual(c, {"messaging_product": "whatsapp", "recipient_type": "individual", "to": ANA_WA, "type": "interactive",
                             "interactive": {"type": "button", "body": {"text": "Vou fazer isto:\n- Lançar *R$ 10*"},
                                             "action": {"buttons": [{"type": "reply", "reply": {"id": "sim", "title": "Sim"}},
                                                                    {"type": "reply", "reply": {"id": "nao", "title": "Não"}}]}}})
        self.meta.requests.clear()
        self.wa.buttons(ANA_WA, "\n\n".join(["palavra " * 60] * 6), (("sim", "Sim"), ("nao", "Não")))
        kinds = [c["type"] for m, p, h, c in self.meta.requests]
        self.assertEqual(kinds[-1], "interactive")
        self.assertIn("text", kinds)
        self.assertTrue(all(len(t) <= 1024 for _, t in self.meta.texts()[-1:]))
        # o toque num botão chega como uma resposta: vale o título
        self.assertEqual(W.message_text({"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "sim", "title": "Sim"}}}), "Sim")
        # O Sim e o Não levam o código da mudança; os outros botões e os textos, não
        for bid, code_id in (("sim:1a2b3c4d", "1a2b3c4d"), ("nao:1a2b3c4d", "1a2b3c4d"), ("proxima", "")):
            self.assertEqual(W.button_change({"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": bid}}}), code_id)
        self.assertEqual(W.button_change({"type": "text", "text": {"body": "sim:1"}}), "")

    def refuse(self, most, said):
        """A Meta passa a recusar o que tem mais de most letras."""
        def answer(h, c):
            text = c["text"]["body"] if c["type"] == "text" else c["interactive"]["body"]["text"]
            return (400, {"error": {"code": 100, "message": said}}) if len(text) > most else (200, {"messages": [{"id": f"wamid.{len(text)}"}]})
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = answer

    def test_the_size_that_meta_lowered(self):
        """A mensagem parte de novo, no tamanho que a Meta disser, e chega inteira."""
        text = "\n\n".join(["palavra " * 100] * 10)
        for said, most in (("(#100) Param text['body'] must be at most 1500 characters long.", 1500), ("Message body is too long", 1000)):
            self.meta.requests.clear()
            self.refuse(most, said)
            ids = W.WhatsApp(FakeGoal.NUMBER_ID, "token-teste-123", self.meta.url).text(ANA_WA, text)
            accepted = [t for _, t in self.meta.texts() if len(t) <= most]
            self.assertEqual((" ".join(accepted).split(), len(ids)), (text.split(), len(accepted)), said)

    def test_the_buttons_that_meta_lowered(self):
        self.refuse(500, "Param interactive['body']['text'] exceeds the maximum length")
        text = "\n\n".join(["palavra " * 40] * 5)
        self.wa.buttons(ANA_WA, text, (("sim", "Sim"),))
        accepted = [t for _, t in self.meta.texts() if len(t) <= 500]
        self.assertEqual(" ".join(accepted).split(), text.split())
        self.assertEqual(self.meta.requests[-1][3]["type"], "interactive", "os botões vão no último pedaço")

    def test_another_error_does_not_cut(self):
        self.refuse(-1, "Invalid parameter")
        with self.assertRaises(W.WhatsAppError):
            self.wa.text(ANA_WA, "palavra " * 300)
        self.assertEqual(len(self.meta.requests), 1)
        self.refuse(-1, "Message body is too long")
        with self.assertRaisesRegex(W.WhatsAppError, W.DIMENSION):
            self.wa.text(ANA_WA, "palavra " * 300)
        self.assertLess(len(self.meta.requests), 10, "nem um pedaço curto passa: desiste e diz")

    def test_lida_e_digitando(self):
        self.wa.read("wamid.1")
        self.wa.read("wamid.2", typing=False)
        self.assertEqual(self.meta.read_items(), [{"messaging_product": "whatsapp", "status": "read", "message_id": "wamid.1", "typing_indicator": {"type": "text"}},
                                             {"messaging_product": "whatsapp", "status": "read", "message_id": "wamid.2"}])

    def test_conferir(self):
        self.assertEqual(self.wa.check(), {"numero": "+55 11 4000-0000", "nome": "CorrerIA Code"})
        self.assertEqual(self.meta.requests[0][1], f"/{FakeGoal.NUMBER_ID}?fields=display_phone_number,verified_name")

    def test_1_139_conferir_tambem_a_chave_secreta(self):
        """Com a chave secreta, o Conferir manda o appsecret_proof (HMAC-SHA256 do token com a chave); a Meta recusa quando a chave não é a do app do
        token, e o erro diz onde copiar a certa."""
        proof = hmac.new(b"segredo-do-app", self.wa.token.encode(), hashlib.sha256).hexdigest()
        self.wa.check("segredo-do-app")
        self.assertEqual(self.meta.requests[-1][1], f"/{FakeGoal.NUMBER_ID}?fields=display_phone_number,verified_name&appsecret_proof={proof}")
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}"] = (400, {"error": {"message": "Invalid appsecret_proof provided in the API argument", "code": 100}})
        with self.assertRaises(W.WhatsAppError) as e:
            self.wa.check("outra-chave")
        self.assertEqual((str(e.exception), e.exception.code), (W.WRONG_SECRET, 100))

    def test_1_139_conta_travada_em_portugues(self):
        """O 131031 (a Meta travou a conta), no envio e no aviso de mensagem que não chegou."""
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = (400, {"error": {"message": "Business Account locked", "code": 131031}})
        with self.assertRaisesRegex(W.WhatsAppError, "^A Meta travou a conta do WhatsApp Business. No WhatsApp Manager, faça o que o aviso da conta pede"):
            self.wa.text(ANA_WA, "oi")
        st = [{"status": "failed", "recipient_id": ANA_WA, "errors": [{"code": 131031, "title": "Business Account locked"}]}]
        self.assertEqual(list(W.failures(delivery(statuses=st))), [(ANA_WA, W.ERRORS[131031])])

    def test_erros_da_meta_em_portugues(self):
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = (401, {"error": {"message": "Error validating access token", "code": 190}})
        with self.assertRaises(W.WhatsAppError) as e:
            self.wa.text(ANA_WA, "oi")
        self.assertEqual((str(e.exception), e.exception.code), (W.ERRORS[190], 190))
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = (400, {"error": {"message": "Algo novo", "code": 4242}})
        with self.assertRaisesRegex(W.WhatsAppError, "^O WhatsApp recusou. Resposta dele: «Algo novo» \\(erro 4242\\).$"):
            self.wa.text(ANA_WA, "oi")
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = (500, "não é json")
        with self.assertRaisesRegex(W.WhatsAppError, "^A Meta não respondeu. Espere um pouco e tente de novo.$") as e:
            self.wa.text(ANA_WA, "oi")
        self.assertIn("A Meta respondeu 500", e.exception.technical, "1.158.0: o código, só no registro")

    def test_midia(self):
        self.meta.route_list["/MIDIA1"] = (200, {"url": self.meta.url + "/arquivo/MIDIA1", "mime_type": "audio/ogg; codecs=opus", "file_size": 4})
        self.meta.route_list["/arquivo/MIDIA1"] = (200, b"OggS")
        self.assertEqual(self.wa.media("MIDIA1"), (b"OggS", "audio/ogg"))
        self.assertEqual(self.meta.requests[1][2]["Authorization"], "Bearer token-teste-123", "o arquivo só abre com o token")
        self.meta.route_list["/MIDIA2"] = (200, {"url": self.meta.url + "/x", "file_size": W.accepted("arquivo_mb") * 1024 * 1024 + 1})
        with self.assertRaisesRegex(W.WhatsAppError, "passa de 100 MB"):
            self.wa.media("MIDIA2")
        self.meta.route_list["/MIDIA3"] = (200, {"mime_type": "image/jpeg"})
        with self.assertRaisesRegex(W.WhatsAppError, "A Meta não deu o arquivo."):
            self.wa.media("MIDIA3")
        self.meta.route_list["/MIDIA4"] = (200, {"url": f"http://127.0.0.1:{free_port()}/x"})
        with self.assertRaisesRegex(W.WhatsAppError, "^A Meta não deu o arquivo. Mande de novo, por favor.$") as e:
            self.wa.media("MIDIA4")
        self.assertIn("Não consegui baixar o arquivo", e.exception.technical)
        with unittest.mock.patch.object(W, "accepted", lambda field: 0):  # o servidor não diz o tamanho antes: conta no que chegou
            self.meta.route_list["/MIDIA5"] = (200, {"url": self.meta.url + "/arquivo/MIDIA1"})
            with self.assertRaisesRegex(W.WhatsAppError, "passa de 0 MB"):
                self.wa.media("MIDIA5")

    def test_o_arquivo_que_chega_pela_metade(self):
        """A internet cai no meio do arquivo: a foto cortada não é guardada como se fosse a inteira."""
        class Half(BaseHTTPRequestHandler):
            log_message = lambda *a: None

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "200002")
                self.end_headers()
                self.wfile.write(b"x" * 70_000)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Half)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.meta.route_list["/MIDIA6"] = (200, {"url": f"http://127.0.0.1:{srv.server_address[1]}/x", "mime_type": "image/jpeg"})
        with self.assertRaisesRegex(W.WhatsAppError, "^A Meta não deu o arquivo. Mande de novo, por favor.$"):
            self.wa.media("MIDIA6")

    def test_sem_configurar_e_sem_rede(self):
        with self.assertRaisesRegex(W.WhatsAppError, "Falta configurar"):
            W.WhatsApp("", "", self.meta.url).text(ANA_WA, "oi")
        with self.assertRaisesRegex(W.WhatsAppError, "^A Meta não respondeu. Espere um pouco e tente de novo.$") as e:
            W.WhatsApp("1", "token-teste", f"http://127.0.0.1:{free_port()}", timeout=2).check()
        self.assertIn("Não consegui falar com a Meta (", e.exception.technical, "1.158.0: o erro da rede, em inglês, só no registro")


if __name__ == "__main__":
    unittest.main()
