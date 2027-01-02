"""O .zip do backup do tamanho exato, a conversa com o Chrome que lê as páginas, e os MCPs e os blocos que a tela muda. Nada de rede."""
import contextlib
import io
import json
import unittest
import unittest.mock as mock
import zipfile

from tests.base import import_server
import_server()
from helpers import html_documents as H  # noqa: E402
from integrations import devtools, outside_mcp, page_gate  # noqa: E402
from services import data_panel as D  # noqa: E402
from tests.test_chrome_limits import Wire, frame, opened  # noqa: E402

MB = 1048576


class TheZip(unittest.TestCase):
    def zip(self, **files):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for name, text in {D.MANIFESTO: json.dumps({"app": "correria", "versao": "1.0"}), "config.json": "{}", **files}.items():
                z.writestr(name, text)
        return out.getvalue()

    def refusal(self, data, **k):
        try:
            D.read_zip(data, **k)
            return ""
        except D.DataError as e:
            return str(e)

    def test_in_numbers(self):
        self.assertEqual((D.MAX_ZIP, D.MAX_OPEN, D.FAST_ZIP), (30 * MB, 300 * MB, 5 * MB))

    def test_the_file_that_arrives(self):
        """Do tamanho certo, entra; maior, a frase diz o máximo; o que o próprio CorrerIA gravou pode ser maior."""
        data = self.zip()
        with mock.patch.object(D, "MAX_ZIP", len(data)):
            self.assertEqual(self.refusal(data), "")
        with mock.patch.object(D, "MAX_ZIP", len(data) - 1):
            self.assertNotEqual(self.refusal(data), "")
            self.assertEqual(self.refusal(data, ours=True), "")
        self.assertIn("30 MB", self.refusal(b"x" * (30 * MB + 1)))
        self.assertEqual(self.refusal(b""), "Escolha o arquivo do backup.")

    def test_what_is_inside(self):
        """O que os arquivos dão abertos: o .zip de poucos KB que abre em GB não passa; num backup daqui, dez vezes mais."""
        data = self.zip()
        size = sum(x.file_size for x in zipfile.ZipFile(io.BytesIO(data)).infolist())
        for most, ours, good in ((size, False, True), (size - 1, False, False), (size - 1, True, True), (size // 10, True, size % 10 == 0), (size // 10 + 1, True, True), (2, True, False)):
            with mock.patch.object(D, "MAX_OPEN", most):
                self.assertEqual(self.refusal(data, ours=ours) == "", good, (most, ours))

    def test_a_big_file_is_packed_faster(self):
        """Acima de 5 MB, o arquivo é apertado menos."""
        levels = {}
        real = zipfile.ZipFile.writestr
        with mock.patch.object(D, "FILES", ("config.json", "conversas.json")), mock.patch.object(D, "FAST_ZIP", 10), mock.patch.object(zipfile.ZipFile, "writestr", lambda z, name, content, *a, compresslevel=None, **k: levels.update({name: compresslevel}) or real(z, name, content)):
            D.build_zip("/x", "1.0", "agora", read=lambda path: "x" * (10 if path.endswith("config.json") else 11))
        self.assertEqual((levels["config.json"], levels["conversas.json"]), (None, 1))


class ThePages(unittest.TestCase):
    """O Chrome que lê uma página de fora."""

    def tools(self, *messages, until=110.0):
        self.time, self.wire = [100.0], Wire(b"".join(frame(json.dumps(m).encode()) for m in messages))
        self.waits = []
        self.wire.settimeout = self.waits.append
        opens = lambda url, timeout: self.waits.append(("abrir", timeout)) or self.wire  # noqa: E731
        for where, name, new in ((devtools, "time", mock.Mock(monotonic=lambda: self.time[0])), (devtools.chrome, "_cdp_ligar", lambda url, timeout: (opens(url, timeout), bytearray()))):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.wire.left = self.wire.answers
        return devtools.DevTools(9222, "/devtools/x", until)

    def test_in_numbers(self):
        self.assertEqual((devtools.MAX_MESSAGE, page_gate.MAX_BYTES), (40 * MB, 80 * MB))

    def test_until_when_it_waits(self):
        d = self.tools({"id": 1, "result": {"a": 1}})
        self.assertEqual((d.call("Page.navigate"), self.waits), ({"a": 1}, [("abrir", 10.0), 10.0]))
        d = self.tools({"id": 1}, until=100.5)
        self.assertEqual((d.call("x"), self.waits), ({}, [("abrir", 1), .5]), "ao menos um segundo para abrir")
        d = self.tools({"id": 1}, until=100.0)
        with self.assertRaises(TimeoutError):
            d.call("x")

    def test_what_the_browser_refuses(self):
        for error, says in (({"message": "não achei"}, "não achei"), ({}, "erro no comando"), (None, "erro no comando")):
            with self.assertRaisesRegex(ValueError, says):
                self.tools({"id": 1, "error": error}).call("x")

    def test_the_notices_in_the_middle(self):
        """O alert() de uma página é fechado; a página está parada quando um quadro dela fica sem pedidos, e não quando outro aviso diz o mesmo nome."""
        d = self.tools()
        for message, idle in (({"method": "Page.lifecycleEvent", "params": {"name": "networkIdle", "frameId": "a"}}, {"a"}), ({"method": "Outro.aviso", "params": {"name": "networkIdle", "frameId": "b"}}, {"a"}),
                              ({"method": "Page.lifecycleEvent", "params": {"name": "load", "frameId": "b"}}, {"a"}), ({"method": "Outro.aviso", "params": {"name": "init", "frameId": "a"}}, {"a"}),
                              ({"method": "Page.lifecycleEvent", "params": {"name": "load", "frameId": "a"}}, {"a"}), ({"id": 9}, {"a"}), ({"method": "Page.lifecycleEvent", "params": {"name": "init", "frameId": "a"}}, set())):
            d._notice(message)
            self.assertEqual(d.idle, idle, message)
        self.assertEqual(self.wire.sent, [])
        d._notice({"method": "Page.javascriptDialogOpening", "params": {"message": "oi"}, "sessionId": "s1"})
        self.assertEqual(json.loads(opened(b"".join(self.wire.sent))[2]), {"id": 1, "method": "Page.handleJavaScriptDialog", "params": {"accept": False}, "sessionId": "s1"})

    def test_how_much_a_page_downloads(self):
        gate = mock.Mock(bytes=0, lock=contextlib.nullcontext())
        with mock.patch.object(page_gate, "MAX_BYTES", 10):
            self.assertEqual([page_gate.Gate.spend(gate, n) for n in (6, 4, 1)], [True, True, False])
        read = lambda n: len(page_gate.Gate.Handler.read_headers(mock.Mock(rfile=io.BytesIO(b"a: b\r\n" * n + b"\r\n"))))  # noqa: E731
        self.assertEqual(read(200), 200)
        with self.assertRaisesRegex(ValueError, "grande demais"):
            read(201)


class TheScreen(unittest.TestCase):
    def test_an_mcp_that_changes(self):
        """O que a pessoa editou fica no lugar dele, sem levar o vizinho; o Ler de novo é só do que ela tocou."""
        rows = [{"id": i, "nome": i, "url": "https://mcp.exemplo.com/" + i, "token": ""} for i in "abc"]
        saved, read = [], []
        with mock.patch.object(outside_mcp.config, "load_config", lambda: {"mcps": [dict(r) for r in rows]}), mock.patch.object(outside_mcp.config, "write_config", lambda c: saved.append(c["mcps"])), \
                mock.patch.object(outside_mcp, "MCPS", mock.Mock(read=lambda x: read.append(x["id"]) or ["f"])), mock.patch.object(outside_mcp, "screen", lambda: {}), \
                mock.patch.object(outside_mcp.mcp_client, "build", lambda c, xs: {"id": c["id"], "nome": "novo", "url": "https://mcp.exemplo.com/outro", "token": ""}):
            outside_mcp.mcps_post("/api/mcps/salvar", {"id": "b"})
            outside_mcp.mcps_post("/api/mcps/ler", {"id": "b"})
        self.assertEqual(([(x["id"], x["nome"]) for x in saved[0]], read), ([("a", "a"), ("b", "novo"), ("c", "c")], ["b", "b"]))

    def test_the_documents(self):
        """O item mais para dentro do que a lista começa como o primeiro; o bloco de um milhão de letras cabe."""
        self.assertIn("<ul><li>fundo</li></ul><p>fim</p>", H.md_html("Resumo", "      - fundo\nfim"))
        self.assertIn("<ul><li>a<ul><li>b</li></ul></li></ul>", H.md_html("Resumo", "- a\n      - b"))

        def use(name, args):
            return {"id": "b1", "nome": "Diário", "folhas_no_bloco": 1, "folhas": [{"n": 1, "id": "f1", "texto": "x" * size}]}
        with mock.patch.object(H, "object_", lambda use, name, args: use(name, args)), mock.patch.object(H, "MAX_LETTERS", 10):
            size = 10
            self.assertEqual(H.read_blocks(use, "b1"), ("Diário", [(1, "x" * 10)]))
            size = 11
            with self.assertRaisesRegex(H.ListError, "grande demais"):
                H.read_blocks(use, "b1")
