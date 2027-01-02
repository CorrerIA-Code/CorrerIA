"""Os limites da porta pública, do OpenRouter e da procura da nota que falta: a virada do dia, a última tentativa, o pedido do tamanho exato e quantos
pontos cada e-mail soma. Endereços, chaves e e-mails inventados."""
import base64
import io
import json
import os
import runpy
import socket
import unittest
import unittest.mock as mock
from datetime import date
from email.message import Message
from types import SimpleNamespace

from tests.base import import_server, temp_folder
import_server()
from ai import openrouter as O  # noqa: E402
from services import missing_receipt as M  # noqa: E402
from services import public_door as D  # noqa: E402

DAY = 86_400
FREE = "ana/conversa-1:free"


class TestOpenRouter(unittest.TestCase):
    def setUp(self):
        self.t, self.naps = [20_000 * DAY], []
        self.day = O.DayUsage(now=lambda: self.t[0])
        for where, name, new in ((O, "DAY", self.day), (O.P, "snooze", self.naps.append), (O.time, "time", lambda: self.t[0])):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_the_address(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CORRERIA_OPENROUTER_API", None)
            self.assertEqual(runpy.run_module("ai.openrouter")["API"], "https://openrouter.ai/api/{v}")
            os.environ["CORRERIA_OPENROUTER_API"] = "http://127.0.0.1:1"
            self.assertEqual(runpy.run_module("ai.openrouter")["API"], "http://127.0.0.1:1")

    def test_when_the_day_turns(self):
        for now, turn in ((20_000 * DAY - 1, 20_000), (20_000 * DAY, 20_001), (20_001 * DAY - 1, 20_001)):
            self.assertEqual(O.next_utc_day(now), turn * DAY)
        self.t[0] -= 1
        self.day.add()
        self.assertEqual(self.day._used_today(), 1)
        self.t[0] += 1
        self.assertEqual(self.day._used_today(), 0, "à meia-noite de Londres, a conta recomeça")

    def test_the_limit_of_the_day_and_of_the_minute(self):
        self.day.limit = 50
        self.day.add(full=False, cap=20)
        self.assertEqual((self.day.used, self.day.limit), (1, 50), "o 20 era do minuto")
        self.day.add(full=True, cap=40)
        self.assertEqual((self.day.used, self.day.limit), (40, 40))
        self.assertEqual(self.day.show()["minuto"], O.LIMITS["por_minuto"])
        self.day.per_minute = 7
        self.assertEqual(self.day.show()["minuto"], 7)

    def busy(self, model=FREE, message="Rate limit exceeded", **headers):
        return O.error_from(429, json.dumps({"error": {"message": message}}).encode(), {k.replace("_", "-"): str(v) for k, v in headers.items()}, model)

    def test_two_minutes_is_still_the_minute(self):
        for seconds, kind in ((120, "minute"), (121, "day")):
            e = self.busy(x_ratelimit_reset=(self.t[0] + seconds) * 1000)
            self.assertEqual((e.limit, e.waits), (kind, seconds))
        self.assertEqual(self.busy(message="free-models-per-min").waits, 60, "sem a hora da volta, um minuto")

    def test_the_minute_of_a_paid_model_is_not_of_the_free_ones(self):
        for model, limit in (("ana/paga-1", 0), (FREE, 9)):
            self.busy(model, x_ratelimit_reset=(self.t[0] + 5) * 1000, x_ratelimit_limit=9)
            self.assertEqual(self.day.per_minute, limit)

    def test_whose_fault_it_is(self):
        for code, says in ((499, "não aceitou o pedido"), (500, "fora do ar"), (408, "fora do ar"), (409, "não aceitou o pedido")):
            self.assertIn(says, str(O.error_from(code, b"{}")), code)

    def asks(self, *answers, model=FREE):
        """O chat com estas respostas (um erro é levantado): (quantos pedidos saíram, o erro)."""
        got = list(answers)

        def request(*a, **k):
            asked.append(a)
            r = got.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        asked, error = [], None
        with mock.patch.object(O, "request", request):
            try:
                O.chat("chave-inventada", model, [])
            except O.OpenRouterError as e:
                error = e
        return len(asked), error

    def test_one_more_try(self):
        full = lambda waits: O.OpenRouterError(429, "cheio", "model", waits=waits, code=429)  # noqa: E731
        for waits, nap in ((59, 30), (60, 2), (1, 2)):
            self.naps.clear()
            how_many, error = self.asks(full(waits), full(waits), {})
            self.assertEqual((how_many, str(error), self.naps), (2, "cheio", [nap]), waits)

    def test_which_requests_count(self):
        for model, error, used in ((FREE, O.OpenRouterError(503, "sem resposta"), 0), ("ana/paga-1", O.OpenRouterError(402, "sem crédito", code=402), 0),
                                   (FREE, O.OpenRouterError(402, "sem crédito", code=402), 1)):
            self.day.clear()
            self.asks(error, model=model)
            self.assertEqual(self.day.used, used, (model, error))

    def test_an_error_inside_a_good_answer(self):
        for v in ({"error": {"code": 402, "message": "x"}}, {"choices": [{"error": {"code": 402, "message": "x"}}]}):
            r = io.BytesIO(json.dumps(v).encode())
            with mock.patch.object(O.key_domains, "open_with_key", lambda *a, r=r, **k: r), self.assertRaises(O.OpenRouterError) as e:
                O.request("chave-inventada", "POST", "/chat/completions", {})
            self.assertEqual(e.exception.limit, "credit")

    def test_the_cost_of_two_answers(self):
        counted = {"entrada": 10, "saida": 2, "cache_lida": 0}
        for a, b in (({"usd": 0.5}, {}), ({}, {"usd": 0.5})):
            self.assertEqual(O._sum({**counted, **a}, {**counted, **b}), {"entrada": 20, "saida": 4, "cache_lida": 0, "usd": 0.5})
        self.assertNotIn("usd", O._sum(counted, counted))

    def test_the_price_of_a_million(self):
        self.assertEqual(O._price_per_million({"pricing": {"prompt": "0.000002", "completion": "0.00001"}}), [2, 10])

    def test_a_model_leaves_on_its_last_day(self):
        raw = [{"id": f"ana/m{d}:free", "name": d, "supported_parameters": ["tools"], "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                "expiration_date": d and f"2026-12-{d}"} for d in ("25", "26", "27", "")]
        r = json.dumps(O.read_models(raw, today=date(2026, 12, 26))[0])
        self.assertEqual([d for d in ("m25", "m26", "m27", "m:") if f"ana/{d}" in r], ["m27", "m:"])


class TestMissingReceipt(unittest.TestCase):
    def test_the_words_to_search(self):
        self.assertEqual(M.words("Fogão Aurora Inox Mesa Vidro Gás AB12"), ["fogao", "aurora", "inox", "mesa", "ab12"], "o modelo entra no lugar da quinta")
        self.assertEqual(M.words("Fogão Aurora Inox Mesa Vidro Gás X5"), ["fogao", "aurora", "inox", "mesa", "vidro"])

    def test_which_searches(self):
        def asked(*a):
            return [q.replace(f" {M.OUT_MARK}", "").replace(f" {M.NOTE_SPEECH}", "") for q in M.queries(*a)]
        pdf, when = " has:attachment {filename:pdf filename:xml}", "after:2026/11/30 before:2027/01/24"
        self.assertEqual(asked("Fogão Aurora"), ["fogao aurora" + pdf, "fogao aurora"])
        self.assertEqual(asked("Fogão Aurora Inox"), ["fogao aurora" + pdf, "fogao aurora", "fogao {aurora inox}"])
        self.assertEqual(asked("Fogão", "Lojalume"), ["fogao" + pdf, "fogao", "lojalume {fogao}"], "sem o dia, nada com a loja sozinha")
        self.assertEqual(asked("Fogão", "", "2026-12-10"), ["fogao" + pdf, "fogao", "{fogao} " + when], "nem com o dia sozinho")

    def mail(self, depth=0, **part):
        for _ in range(depth):
            part = {"parts": [part]}
        return [(x["nome"], x["tipo"], x["dado"]) for x in M.files({"payload": part})]

    def test_which_files_of_an_email(self):
        ten = 10 * 1024 * 1024
        for size, goes in ((ten, True), (ten + 1, False)):
            self.assertEqual(bool(self.mail(filename="nota.pdf", body={"attachmentId": "a1", "size": size})), goes, size)
        for depth, goes in ((12, True), (13, False)):
            self.assertEqual(bool(self.mail(depth, filename="nota.pdf", body={"attachmentId": "a1"})), goes, depth)
        self.assertEqual(self.mail(filename="sem ponto", mimeType="application/PDF", body={"data": "JVBERi0"}), [("sem ponto", "pdf", "JVBERi0")])
        self.assertEqual(self.mail(filename="nota.xml", body={"attachmentId": "a1"}), [("nota.xml", "xml", "")])

    def test_a_file_of_any_size_opens(self):
        for n in range(1, 21):
            self.assertEqual(M.opens(base64.urlsafe_b64encode(b"x" * n).decode().rstrip("=")), b"x" * n)

    def test_how_much_an_email_looks_like_the_receipt(self):
        pdf, note, xml = ([{"tipo": "pdf", "nome": "boleto.pdf"}], [{"tipo": "pdf", "nome": "danfe.pdf"}], [{"tipo": "xml", "nome": "35.xml"}])
        for why, subject, text, files, points in (
                ("as duas palavras (6), uma no assunto (2)", "Fogão", "aurora", [], 8), ("uma palavra (3) e a loja (2)", "Olá", "fogão da Lojalume", [], 5),
                ("uma palavra (3) e um arquivo (4)", "Olá", "fogão", pdf, 7), ("o arquivo tem nome de nota (3)", "Olá", "fogão", note, 10), ("ou é um XML", "Olá", "fogão", xml, 10),
                ("nota no assunto (3)", "Nota fiscal", "fogão", [], 6), ("pedido no assunto (1)", "Seu pedido", "fogão", [], 4), ("os dois", "Nota fiscal do pedido", "fogão", [], 7),
                ("só a loja (2) e um arquivo (4)", "Olá", "Lojalume", pdf, 6), ("só a loja (2) e a nota (3): pouco", "Nota fiscal", "Lojalume", [], 0)):
            self.assertEqual(M.point_list(subject, text, files, ["fogao", "aurora"], ["lojalume"]), points, why)
        self.assertEqual(M.point_list("Nota fiscal", "outra", xml, ["fogao"], []), 0)


class TestPublicDoor(unittest.TestCase):
    def handler(self, kind=D.Webhook, body=b"", size=None, **headers):
        h = kind.__new__(kind)
        h.headers, h.rfile, h.said, h.client_address = Message(), io.BytesIO(body), [], ("192.168.0.10", 1)
        for k, v in {"Content-Length": str(len(body) if size is None else size), **headers}.items():
            h.headers[k.replace("_", "-")] = v
        h.answer = lambda status, *a: h.said.append(status)
        return h

    def test_the_certificate_needs_its_key(self):
        folder = temp_folder(self)
        make = lambda name: open(os.path.join(folder, name), "w").close()  # noqa: E731
        with mock.patch.object(D.settings, "SSL_DIR", folder):
            make("fullchain.pem")
            self.assertIsNone(D.certificate())
            make("key.pem")
            self.assertIsNone(D.certificate(), "a chave é do outro par")
            make("cert.pem")
            self.assertEqual([os.path.basename(x) for x in D.certificate()], ["cert.pem", "key.pem"])

    def test_who_comes_from_outside(self):
        for ip, outside in (("1.1.1.1", True), ("::ffff:1.1.1.1", True), ("192.168.0.10", False), ("::ffff:192.168.0.10", False), ("fe80::1%eth0", False), ("casa", False)):
            self.assertEqual(D.from_outside(ip), outside, ip)

    def test_why_https_did_not_close(self):
        inside = OSError("não fechou")
        inside.reason = "TLSV1_ALERT_UNKNOWN_CA"
        for e, says in ((inside, "o aparelho recusou o certificado"), (OSError("http_request"), "chegou sem https"), (OSError("the read timed out"), "demorou demais"),
                        (socket.timeout(), "demorou demais"), (OSError("x"), "o https não fechou")):
            self.assertEqual(D.tls_reason(e), says)

    def test_the_hour_of_the_tunnel_is_kept_once_a_minute(self):
        kept, now = [], [1000.0]
        with mock.patch.object(D, "_TUNNEL_DISK", {"lido": True, "gravado": 1000.0}), mock.patch.object(D, "TUNNEL", {"em": None}), mock.patch.object(D, "OUT_MARK", {}), \
                mock.patch.object(D.time, "monotonic", lambda: now[0]), mock.patch.object(D.store, "write_file", lambda *a: kept.append(now[0])):
            for now[0] in (1059.0, 1060.0, 1061.0):
                D.note_outside("1.1.1.1", True, via="tunel")
        self.assertEqual(kept, [1060.0])

    def test_too_many_connections_are_noted_once_an_hour(self):
        s, now, notes = D.WithCeiling.__new__(D.WithCeiling), [1000.0], []
        s._open_ones, s._door, s._notified, s.CEILING = {}, D.threading.Lock(), None, 0
        with mock.patch.object(s, "shutdown_request"), mock.patch.object(D.time, "monotonic", lambda: now[0]), mock.patch.object(D.settings, "log", lambda *a: notes.append(now[0])):
            for now[0] in (1000.0, 4600.0, 4601.0):
                s.process_request(None, ("192.168.0.10", 1))
        self.assertEqual(notes, [1000.0, 4601.0])

    def test_the_connections_still_open(self):
        s = D.WithCeiling.__new__(D.WithCeiling)
        s._door, s._open_ones = D.threading.Lock(), {"192.168.0.10": 2}
        for left in ({"192.168.0.10": 1}, {}):
            s._left("192.168.0.10")
            self.assertEqual(s._open_ones, left)

    def test_each_request_is_noted_only_for_who_programs(self):
        for dev, http, lines in ((True, True, 1), (True, False, 0), (False, True, 0)):
            notes = []
            with mock.patch.object(D.settings, "DEV", dev), mock.patch.object(D.settings, "LOG_HTTP", http), mock.patch.object(D.settings, "log", lambda *a: notes.append(a)):
                self.handler().log_message("%s", "GET /")
            self.assertEqual(len(notes), lines, (dev, http))

    def test_a_request_of_exactly_the_limit(self):
        self.assertEqual(self.handler(body=b"x" * 10).read_body(10), b"x" * 10)
        with self.assertRaises(OverflowError):
            self.handler(body=b"x" * 11).read_body(10)
        with mock.patch.object(D.settings, "MAX_BODY", 10), mock.patch.object(D.whatsapp, "signature_ok", lambda *a: False):
            for size, status in ((0, 400), (1, 401), (10, 401), (11, 413)):  # 401: passou do tamanho, e a assinatura não é da Meta
                h = self.handler(body=b"x" * size)
                h.post_webhook()
                self.assertEqual(h.said, [status], size)

    def test_the_token_by_form_or_json(self):
        for kind, body, form in (("application/json; charset=utf-8", b'{"code": "c1"}', {"code": "c1"}), ("application/json", b"", {}), ("", b"code=c1", {"code": "c1"})):
            h, asked = self.handler(body=body, **({"Content_Type": kind} if kind else {})), []
            with mock.patch.object(h, "full_path", lambda: "/token", create=True), mock.patch.object(h, "mcp_enabled", lambda: True, create=True), \
                    mock.patch.object(D.mcp_server, "AUT", SimpleNamespace(replace=lambda form, *a: asked.append(form) or {})):
                h.do_POST()
            self.assertEqual((asked, h.said), ([form], [200]), kind)

    def test_who_was_refused(self):
        for name, says in (("IA da Ana", "IA da Ana"), (None, "MCP")):
            h, notes = self.handler(), []
            with mock.patch.object(D.mcp_server, "AUT", SimpleNamespace(connection=lambda token, name=name: {"id": "c1", "nome": name})), \
                    mock.patch.object(D.mcp_protocol, "is_modern", lambda v: True), mock.patch.object(h, "known_origin", lambda con: False), \
                    mock.patch.object(D.settings, "log", lambda *a: notes.append(a[1])):
                h.post_mcp(b"{}")
            self.assertEqual((notes, h.said), ([says], [403]))

    def test_what_the_supervisor_says(self):
        for answer, data in (({"data": {"a": 1}}, {"a": 1}), ({"data": [1]}, {}), ([1], {}), ({}, {})):
            with mock.patch.object(D.urllib.request, "urlopen", lambda *a, answer=answer, **k: io.BytesIO(json.dumps(answer).encode())):
                self.assertEqual(D.supervisor_get("/network/info"), data)

    def test_when_the_address_of_the_house_is_read_again(self):
        now = [1000.0]
        with mock.patch.object(D, "_ip_ha", {"v": "192.168.0.2", "ate": 1001.0}), mock.patch.object(D.settings, "TOKEN", "token-inventado"), mock.patch.object(D.time, "time", lambda: now[0]), \
                mock.patch.object(D, "supervisor_get", lambda p: {"interfaces": [{"primary": True, "ipv4": {"address": ["192.168.0.3/24"]}}]}):
            self.assertEqual(D.ip_ha(), "192.168.0.2")
            now[0] += 1
            self.assertEqual(D.ip_ha(), "192.168.0.3")

    def test_when_the_address_is_checked_again(self):
        now, started = [10_000.0], []
        thread = lambda target, args, daemon: SimpleNamespace(start=lambda: started.append(now[0]))  # noqa: E731
        kept = {"casa.exemplo": {"em": 10_000.0, "v": {"ok": True}, "indo": False}}
        with mock.patch.object(D, "_health", kept), mock.patch.object(D.time, "time", lambda: now[0]), mock.patch.object(D.threading, "Thread", thread):
            with mock.patch.object(D.settings, "TOKEN", ""):
                self.assertIsNone(D.address_health("casa.exemplo"), "fora do Home Assistant")
            with mock.patch.object(D.settings, "TOKEN", "token-inventado"):
                self.assertIsNone(D.address_health(""))
                for now[0] in (10_599.0, 10_600.0):
                    self.assertEqual(D.address_health("casa.exemplo"), {"ok": True})
        self.assertEqual(started, [10_600.0], "dez minutos depois")

    def test_the_address_of_the_tunnel_has_no_check(self):
        c = {"endereco": "https://casa.exemplo", "endereco_mcp": "https://ia.exemplo", "mcp": True, "tunel": True}
        with mock.patch.object(D, "address_health", lambda host: {"ok": True}), mock.patch.object(D.outside_mcp, "admin_request", lambda: True), \
                mock.patch.object(D.config, "wa_enabled", lambda c: c.get("wa", True)):
            for more, hosts in (({}, ["casa.exemplo"]), ({"tunel": False}, ["casa.exemplo", "ia.exemplo"]), ({"wa": False}, []), ({"wa": False, "tunel": False}, ["ia.exemplo"])):
                self.assertEqual(list(D.healths({**c, **more})), hosts, more)

    def test_the_name_by_which_the_tunnel_was_called(self):
        with mock.patch.object(D.config, "load_config", lambda: {"endereco_mcp": "https://ia.exemplo"}):
            for host, base in (("casa.exemplo", "https://casa.exemplo"), ("casa.exemplo:8443", "https://casa.exemplo:8443"), ("192.168.0.10:8444", "https://ia.exemplo"),
                               ("", "https://ia.exemplo")):
                self.assertEqual(self.handler(D.WebhookTunnel, **({"Host": host} if host else {})).base(), base)


if __name__ == "__main__":
    unittest.main()
