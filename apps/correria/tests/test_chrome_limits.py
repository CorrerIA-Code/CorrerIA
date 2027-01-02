"""O Chrome virtual por dentro, no limite: a mensagem do DevTools letra por letra, a aba certa da nota, a tela que o neko não tem e o que passa enquanto ele ainda não está pronto. Nada de rede."""
import base64
import hashlib
import io
import json
import os
import struct
import subprocess
import unittest
import unittest.mock as mock

from integrations import chrome as C
from tests.base import temp_folder

NOTE = "https://sefaz.exemplo.gov.br/nfce?p=1"


def frame(data, op=1, end=True, mask=None):
    """Uma mensagem do WebSocket, montada à mão (RFC 6455)."""
    n = len(data)
    size = bytes([n]) if n < 126 else bytes([126]) + struct.pack("!H", n) if n < 65536 else bytes([127]) + struct.pack("!Q", n)
    size = bytes([size[0] | (0x80 if mask else 0)]) + size[1:]
    return bytes([(0x80 if end else 0) | op]) + size + (mask or b"") + (bytes(b ^ mask[i % 4] for i, b in enumerate(data)) if mask else data)


def opened(raw):
    """A mensagem que saiu daqui, desmontada à mão: (o primeiro byte, o campo do tamanho, o texto)."""
    n, at = raw[1] & 0x7F, 2
    if n == 126:
        n, at = struct.unpack("!H", raw[2:4])[0], 4
    elif n == 127:
        n, at = struct.unpack("!Q", raw[2:10])[0], 10
    return raw[0], raw[1], bytes(b ^ raw[at + i % 4] for i, b in enumerate(raw[at + 4:at + 4 + n]))


class Wire:
    """A ponta de lá do DevTools: aceita a ligação e responde o que foi combinado."""

    def __init__(self, answers=b"", status="101 Switching Protocols", accept=None):
        self.answers, self.status, self.accept, self.sent, self.left = answers, status, accept, [], b""

    def sendall(self, data):
        self.sent.append(data)
        if data.startswith(b"GET "):
            key = data.split(b"Sec-WebSocket-Key: ")[1].split(b"\r\n")[0]
            accept = self.accept or base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()).decode()
            self.left = f"HTTP/1.1 {self.status}\r\nSec-WebSocket-Accept: {accept}\r\n\r\n".encode() + self.answers

    def recv(self, n):
        out, self.left = self.left[:n], self.left[n:]
        return out

    def __enter__(self):
        return self

    settimeout = close = __exit__ = lambda self, *a: None


class TheMessages(unittest.TestCase):
    def read(self, raw, maximum=None):
        w = Wire()
        w.left = raw
        return bytes(C._ws_read_message(w, bytearray(), maximum)), w

    def test_what_goes_out(self):
        for size, field in ((125, 0x80 | 125), (126, 0x80 | 126), (65535, 0x80 | 126), (65536, 0x80 | 127)):
            w = Wire()
            C._ws_send(w, 1, b"a" * size)
            self.assertEqual(opened(b"".join(w.sent)), (0x81, field, b"a" * size))

    def test_what_comes_in(self):
        """Inteira, em pedaços, com um «está aí?» no meio, e comprida."""
        self.assertEqual(self.read(frame(b"oi"))[0], b"oi")
        self.assertEqual(self.read(frame(b"oi", mask=b"\1\2\3\4"))[0], b"oi")
        self.assertEqual(self.read(frame(b"ab", end=False) + frame(b"cd", op=0))[0], b"abcd")
        for size in (126, 65536):
            self.assertEqual(self.read(frame(b"z" * size))[0], b"z" * size)
        text, wire = self.read(frame(b"alo", op=9) + frame(b"", op=10) + frame(b"fim"))
        self.assertEqual((text, [opened(s) for s in wire.sent]), (b"fim", [(0x8A, 0x83, b"alo")]))
        with self.assertRaisesRegex(OSError, "fechada pelo navegador"):
            self.read(frame(b"", op=8) + frame(b"x"))

    def test_the_biggest_message(self):
        self.assertEqual(self.read(frame(b"x" * 10), 10)[0], b"x" * 10)
        with self.assertRaisesRegex(OSError, "grande demais"):
            self.read(frame(b"x" * 11), 10)

    def command(self, *messages, **k):
        self.wire = Wire(b"".join(frame(json.dumps(m).encode()) for m in messages), **k)
        with mock.patch.object(C.socket, "create_connection", lambda *a, **k: self.wire):
            return C._cdp_command("ws://127.0.0.1:9222/devtools/x", "Page.navigate", {"url": "u"})

    def test_a_command(self):
        """Os avisos no meio não são a resposta; o erro dele vem com o motivo."""
        self.assertEqual(self.command({"method": "Page.loaded"}, [1], {"id": 2, "result": 5}, {"id": 1, "result": {"ok": True}}), {"ok": True})
        self.assertEqual(json.loads(opened(self.wire.sent[1])[2]), {"id": 1, "method": "Page.navigate", "params": {"url": "u"}})
        for error, says in (({"message": "não achei"}, "não achei"), ({}, "erro no comando"), (None, "erro no comando")):
            with self.assertRaisesRegex(ValueError, says):
                self.command({"id": 1, "error": error})

    def test_who_is_not_the_browser(self):
        for k in ({"status": "200 OK"}, {"accept": "outro"}):
            with self.assertRaisesRegex(ValueError, "recusado"):
                self.command({"id": 1, "result": {}}, **k)


class TheNote(unittest.TestCase):
    def test_which_tab(self):
        """A do mesmo site do endereço pedido; senão, a que parece uma nota; senão, a última que não é do YouTube. O detalhe da nota vem antes."""
        tab = lambda u: {"url": u}  # noqa: E731
        tv, shop, note, detail = tab("https://www.youtube.com/"), tab("https://loja.exemplo.com/"), tab(NOTE), tab("https://sefaz.exemplo.gov.br/NFe_Detalhe?p=1")
        is_note = lambda u: "sefaz" in u  # noqa: E731
        pick = C._choose_tab
        self.assertIs(pick([shop, note, tv], "https://loja.exemplo.com/outra", is_note), shop)
        self.assertIs(pick([note, shop], "", is_note), note)
        self.assertIs(pick([note, shop], "https://sumiu.exemplo.com/", is_note), note)
        self.assertIs(pick([detail, note, shop], "", is_note), detail)
        self.assertIs(pick([note, shop, tv], "https://sumiu.exemplo.com/"), shop)
        self.assertIs(pick([note, shop, tv]), shop)
        self.assertIs(pick([tv]), tv)
        empty = tab(None)
        self.assertIs(pick([empty, tv]), empty)

    def test_the_page_of_the_note(self):
        self.assertEqual([C._has_detailed_prod(h) for h in ('<div id="Prod">', "<div id='Prod'>", "fixo-prod-serv-descricao", "<p>")], [True, True, True, False])
        has = C._has_nfce_detail_button
        self.assertEqual([has("tabResult " + b) for b in ("btnVerDetalhe", "Ver NFC-e detalhada", "ver NFCe detalhada", "")], [True, True, True, False])
        self.assertEqual([has("btnVerDetalhe"), has('tabResult btnVerDetalhe id="Prod"')], [False, False])


class TheComputer(unittest.TestCase):
    def setUp(self):
        self.folder, self.log = temp_folder(), []
        self.c = self.create()

    def create(self, **k):
        return C.Chrome(self.folder, lambda *a: self.log.append(" ".join(map(str, a))), **{"is_available": True, "is_enabled": lambda: True, **k})

    def ready(self, tabs=(), running=True, is_ready=True):
        self.calls, self.commands = [], []
        self.c.is_running, self.c.is_ready = lambda: running, is_ready
        self.c._cdp_http = lambda method, path, *a: self.calls.append((method, path)) or (list(tabs) if path == "/json/list" else {"webSocketDebuggerUrl": "ws://b"} if path == "/json/version" else self.new)
        p = mock.patch.object(C, "_cdp_command", lambda ws, name, params=None, **k: self.commands.append((ws, name, params)) or self.says.get(ws, {"windowId": 7}))
        p.start()
        self.addCleanup(p.stop)
        self.new, self.says = None, {}

    def test_the_size_of_the_screen(self):
        self.assertEqual(C.screen_size(1280, 720), (1280, 720))
        for good in ((100, 100), (20000, 100), (100, 20000)):
            C.screen_size(*good)
        for bad in ((99, 500), (500, 99), (99.5, 500), (20001, 500), (500, 20001), (float("nan"), 500)):
            with self.assertRaises(ValueError):
                C.screen_size(*bad)

    def test_the_address_and_the_card(self):
        self.assertEqual([C.valid_ip(t) for t in ("192.168.1.255", "192.168.1.256", "", None)], [True, False, False, False])
        line = "VAProfileH264Main : VAEntrypointEncSlice"
        ran = lambda **k: C.has_vaapi(lambda *a, **_: subprocess.CompletedProcess(a, 0, **k), lambda p: ["/dev/dri/renderD128"])  # noqa: E731
        self.assertEqual([ran(stdout=line, stderr=None), ran(stdout=None, stderr=line), ran(stdout="", stderr="")], ["/dev/dri/renderD128"] * 2 + [""])

    def test_a_profile_that_did_not_close(self):
        file = os.path.join(self.folder, "Default", "Preferences")
        os.makedirs(os.path.dirname(file))
        for kind, clean, changed in (("Normal", True, False), ("Normal", False, True), ("Crashed", True, True)):
            with open(file, "w", encoding="utf-8") as f:
                json.dump({"profile": {"exit_type": kind, "exited_cleanly": clean}}, f)
            self.assertIs(C.clean_profile(self.folder), changed)

    def test_the_two_programs(self):
        """Só com o neko e o supervisord na imagem."""
        for here, both in (((C.NEKO_BIN, C.SUPERVISORD), True), ((C.NEKO_BIN,), False), ((C.SUPERVISORD,), False)):
            with mock.patch.object(C.os.path, "exists", lambda p, here=here: p in here):
                self.assertIs(self.create(is_available=None).is_available(), both)

    def test_the_password_that_was_kept(self):
        for size, stays in ((24, True), (23, False)):
            with open(os.path.join(self.folder, "neko-admin"), "w", encoding="utf-8") as f:
                f.write("x" * size)
            self.assertEqual(self.c.password("admin") == "x" * size, stays)

    def test_the_supervisor_that_answers_something_else(self):
        for body, data in ((b'{"data": {"a": 1}}', {"a": 1}), (b'{"data": [1]}', {}), (b'[1]', {}), (b"", {})):
            with mock.patch.object(C.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body)):
                self.assertEqual(self.c._supervisor("/x"), data)

    def test_before_it_is_ready(self):
        """Ligando, ou caído depois de pronto, ninguém fala com ele."""
        for running, is_ready in ((True, False), (False, True)):
            self.ready([{"type": "page", "webSocketDebuggerUrl": "ws://a", "url": "u"}], running, is_ready)
            self.c._request_screen = lambda target: self.fail("pediu a tela")
            self.assertIs(self.c.state()["pronto"], False)
            self.assertEqual((self.c.screen(1280, 720), self.c.set_full_screen(), self.c.restore_window(lambda u: True)), ({"ok": False}, False, {"ok": True, "fechadas": 0}))
            with self.assertRaisesRegex(ValueError, "não está pronto"):
                self.c.tabs()
            self.assertEqual((self.calls, self.commands), ([], []))

    def test_a_screen_it_does_not_have(self):
        """O modo de formato mais parecido e, entre os iguais, o de largura mais perto."""
        modes = [{"width": 0, "height": 9}, {"width": 9, "height": 0}, 5, {"width": 640, "height": 360, "rate": 60}, {"width": 1920, "height": 1080, "rate": 60}, {"width": 1024, "height": 768}]
        asked = []

        def admin(method, path, body=None):
            asked.append(body)
            return (200, json.dumps(modes).encode()) if method == "GET" else (422 if body in refused else 200, b"")
        self.c._as_admin = admin
        for target, got, rate in (((1808, 1016), (1920, 1080), 60), ((800, 448), (640, 360), 60), ((1000, 752), (1024, 768), 30)):
            refused = [{"width": target[0], "height": target[1], "rate": 30}]
            self.assertEqual((self.c._request_screen(target), asked[-1]), (got, {"width": got[0], "height": got[1], "rate": rate}))

    def test_the_tabs(self):
        good = {"type": "page", "webSocketDebuggerUrl": "ws://a", "url": "u"}
        self.ready([5, good, {"type": "iframe", "webSocketDebuggerUrl": "ws://b"}, {"type": "page"}])
        self.assertEqual(self.c.tabs(), [good])

    def test_the_whole_screen(self):
        self.ready()
        state = lambda: [p["bounds"]["windowState"] for _, n, p in self.commands if n == "Browser.setWindowBounds"]  # noqa: E731
        self.assertEqual((self.c.set_full_screen(True, "t1"), state(), self.commands[0][2]), (True, ["fullscreen"], {"targetId": "t1"}))
        self.commands.clear()
        self.assertEqual((self.c.set_full_screen(False), state()), (True, ["normal", "maximized"]))

    def test_to_open_an_address(self):
        """A aba que já está nele vem para a frente; senão, uma nova; senão, a primeira muda de endereço."""
        tab = {"type": "page", "webSocketDebuggerUrl": "ws://a", "url": NOTE, "id": "t1"}
        self.ready([{**tab, "url": "https://loja.exemplo.com/", "webSocketDebuggerUrl": "ws://z", "id": "t0"}, tab])
        with mock.patch.object(self.c, "play"), mock.patch.object(self.c, "set_full_screen") as whole:
            self.assertEqual((self.c.open_url(NOTE, True)["aba"], self.commands), ("t1", [("ws://a", "Page.bringToFront", None)]))
            whole.assert_called_once_with(True, target_id="t1")
            self.new = {"webSocketDebuggerUrl": "ws://n", "id": "t9"}
            other = "https://sefaz.exemplo.gov.br/outra"
            self.assertEqual((self.c.open_url(other, True)["aba"], self.commands[1:]), ("t9", [("ws://n", "Page.bringToFront", None)]))
            whole.assert_called_with(True, target_id="t9")
            for self.new in (None, {"id": "t9"}):
                self.commands.clear()
                self.assertEqual((self.c.open_url(other, True)["aba"], self.commands), ("t0", [("ws://z", "Page.navigate", {"url": other}), ("ws://z", "Page.bringToFront", None)]))
                whole.assert_called_with(True, target_id="t0")
            self.ready([])
            with self.assertRaisesRegex(ValueError, "Nenhuma aba"):
                self.c.open_url(other)

    def test_what_a_tab_says(self):
        self.ready()
        for value, got in (({"url": "u2", "title": "Nota", "html": "h"}, ("u2", "Nota", "h")), ({}, ("u1", "Aba", ""))):
            self.says["ws://a"] = {"result": {"value": value}}
            r = self.c._read_tab({"webSocketDebuggerUrl": "ws://a", "url": "u1", "title": "Aba"})
            self.assertEqual((r["url"], r["titulo"], r["html"]), got)

    def test_the_detail_of_the_note(self):
        """O botão abre o detalhe noutra aba: a que tem o nome dele ou uma nova do mesmo site; a de outro site não serve."""
        page = {"url": NOTE, "html": "tabResult btnVerDetalhe"}
        before = {"webSocketDebuggerUrl": "ws://a", "url": NOTE, "id": "t1"}
        new = lambda url, i="t2": {"webSocketDebuggerUrl": f"ws://{i}", "url": url, "id": i}  # noqa: E731
        detailed = {"result": {"value": {"url": "d", "html": 'id="Prod"'}}}
        for tabs, got in (([before, new("https://sefaz.exemplo.gov.br/x")], "d"), ([before, new("https://loja.exemplo.com/x")], NOTE), ([before], NOTE), ([before, new("https://outro.exemplo.com/NFe_Detalhe")], "d"),
                          ([new("https://sefaz.exemplo.gov.br/consultaCompleta", "t1")], "d"), ([before, {**new("x"), "url": None}], NOTE)):
            self.ready()
            self.says = {"ws://a": {"result": {"value": True}}, "ws://t1": detailed, "ws://t2": detailed}
            self.c.tabs = lambda tabs=tabs: tabs
            clock = iter(range(0, 1000, 2))
            with mock.patch.object(C, "time", mock.Mock(monotonic=lambda: next(clock), sleep=lambda s: None)):
                self.assertEqual(self.c._open_nfce_detail(before, page, [before])["url"], got)


class ThePage(unittest.TestCase):
    """O pedido da tela para o neko."""

    def forward(self, method, path, body=b"", **headers):
        c = C.Chrome(temp_folder(), lambda *a: None, is_available=True, is_enabled=lambda: True)
        c.play, c.is_running = mock.Mock(), lambda: True
        sent, h = [], mock.Mock(path="/chrome" + path, command=method, rfile=io.BytesIO(body), headers={k.replace("_", "-"): v for k, v in headers.items()})
        with mock.patch.object(C.socket, "create_connection", lambda *a, **k: mock.Mock(sendall=lambda d: sent.append((d, c.actives)))), mock.patch.object(C, "_pipes"):
            c.forward(h)
        self.assertEqual(c.actives, 0)
        return sent[0]

    def test_the_body_goes_with_it(self):
        for body in (b"", b"x", b'{"a": 1}'):
            self.assertEqual(self.forward("POST", "/api/login", body, Content_Length=str(len(body)))[0].split(b"\r\n\r\n", 1)[1], body)

    def test_who_is_watching(self):
        """Só o WebSocket da tela conta como alguém vendo."""
        self.assertEqual([self.forward("GET", p, **u)[1] for p, u in (("/api/ws", {"Upgrade": "websocket"}), ("/api/outro", {"Upgrade": "websocket"}), ("/api/ws", {}))], [1, 0, 0])
