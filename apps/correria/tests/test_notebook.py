"""CorrerIA: o notebook.py contra um Google de mentira (o login OAuth, criar e listar notebooks, mandar texto e arquivo, o 429, as frases do 403 e do
404, o mesmo conteúdo que não vai duas vezes, o limite de fontes, a pasta de entrada dos apps no formato do MemorIA 1.106.0 e a conferência dos
métodos novos). Nenhum token de verdade: tudo inventado."""
import json
import os
import re
import unittest
import urllib.parse
from datetime import datetime

from tests.base import FakeServer, says_who_manages, temp_folder
from integrations import notebook as N

CID = "123456789012-abcdefghijklmnopqrstuvwxyz012345.apps.googleusercontent.com"
SECRET = "GOCSPX-segredo_de_teste_inventado"
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")


class FakeGoogle(FakeServer):
    """O OAuth (/token), a API (/v1/notebooks…), o envio de arquivo (/upload/v1/…) e a descoberta, de mentira."""

    def __init__(self):
        super().__init__()
        self.notebooks = {"nb1": "Casa"}
        self.sources = {}       # id -> {nb, nome, tipo, conteudo, estado}
        self.errors = []        # (status, corpo) a devolver antes do próximo pedido da API
        self.methods = sorted(N.KNOWN)
        self.refresh = "rt-inventado-1"
        owner = self

        class RouteList(dict):
            def get(self, full_path, default_value=None):
                return owner.answer
        self.route_list = RouteList()

    def answer(self, h, body):
        full_path, _, search = h.path.partition("?")
        q = urllib.parse.parse_qs(search)
        if full_path == "/token":
            f = urllib.parse.parse_qs(body.decode() if isinstance(body, bytes) else "")
            if f.get("grant_type") == ["authorization_code"]:
                if f.get("code") != ["codigo-bom"]:
                    return 400, {"error": "invalid_grant"}
                return 200, {"access_token": "at-1", "expires_in": 3600, "refresh_token": self.refresh}
            if f.get("refresh_token") == [self.refresh]:
                return 200, {"access_token": "at-2", "expires_in": 3600}
            return 400, {"error": "invalid_grant"}
        if full_path == "/discovery":
            return 200, {"resources": {"notebooks": {"methods": {m.split(".")[-1]: {"id": m} for m in self.methods if m.count(".") == 1},
                                                     "resources": {"sources": {"methods": {m.split(".")[-1]: {"id": m} for m in self.methods if m.count(".") == 2}}}}}}
        if not str(h.headers.get("Authorization") or "").startswith("Bearer at-"):
            return 401, {"error": {"message": "sem token"}}
        if self.errors:
            return self.errors.pop(0)
        if full_path == "/v1/notebooks" and h.command == "GET":
            return 200, {"notebooks": [{"name": f"notebooks/{k}", "displayName": v} for k, v in self.notebooks.items()]}
        if full_path == "/v1/notebooks" and h.command == "POST":
            k = f"nb{len(self.notebooks) + 1}"
            self.notebooks[k] = body["display_name"]
            return 200, {"name": f"notebooks/{k}", "displayName": body["display_name"]}
        m = re.fullmatch(r"/v1/notebooks/(\w+)/sources", full_path)
        if m and h.command == "GET":
            return 200, {"sources": [{"name": f"notebooks/{m[1]}/sources/{k}", "state": f["estado"]} for k, f in self.sources.items() if f["nb"] == m[1]]}
        if m and h.command == "POST":
            return 200, self._source(m[1], body["display_name"], body["mime_type"], body["text_content"]["content"])
        m = re.fullmatch(r"/upload/v1/notebooks/(\w+)/sources:upload", full_path)
        if m:
            assert q.get("uploadType") == ["media"]
            return 200, self._source(m[1], q["source.displayName"][0], h.headers.get("Content-Type"), body)
        m = re.fullmatch(r"/v1/notebooks/(\w+)/sources/(\w+)", full_path)
        if m:
            f = self.sources[m[2]]
            st, f["estado"] = f["estado"], ("ACTIVE" if f["estado"] == "PROCESSING" and not f["nome"].startswith("Falha") else
                                            "FAILED" if f["nome"].startswith("Falha") else f["estado"])
            return 200, {"name": f"notebooks/{m[1]}/sources/{m[2]}", "state": st}
        return 404, {"error": {"message": "não achei"}}

    def _source(self, nb, name, kind, content):
        k = f"s{len(self.sources) + 1}"
        self.sources[k] = {"nb": nb, "nome": name, "tipo": kind, "conteudo": content, "estado": "PROCESSING"}
        return {"name": f"notebooks/{nb}/sources/{k}", "state": "PROCESSING"}


class Base(unittest.TestCase):
    def setUp(self):
        self.g = FakeGoogle()
        self.addCleanup(self.g.close)
        self.dir, self.share = temp_folder(self), temp_folder(self)
        self.t = [1_800_000_000.0]
        self.naps = []
        self.nb = N.Notebook(os.path.join(self.dir, "notebook.json"), self.share, log=lambda *a: None, now=lambda: self.t[0],
                             snooze=self.naps.append, api=self.g.url + "/v1", upload=self.g.url + "/upload/v1",
                             token=self.g.url + "/token", discovery=self.g.url + "/discovery")

    def connect(self, choose=True):
        self.nb.save_client(CID, SECRET)
        state = urllib.parse.parse_qs(urllib.parse.urlparse(self.nb.login_address()).query)["state"][0]
        self.nb.complete_login(f"http://127.0.0.1:8765/?state={state}&code=codigo-bom&scope=x")
        if choose:
            self.nb.choose("nb1")

    def api_requests(self, method, excerpt):
        return [p for p in self.g.requests if p[0] == method and excerpt in p[1]]


class TestLogin(Base):
    def test_o_login_e_os_segredos(self):
        with self.assertRaises(N.NotebookError):
            self.nb.save_client("nao-e-um-id", SECRET)
        with self.assertRaises(N.NotebookError):
            self.nb.save_client(CID, "curto")
        with self.assertRaises(N.NotebookError):
            self.nb.login_address()
        self.nb.save_client(CID, SECRET)
        url = self.nb.login_address()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertTrue(url.startswith("https://accounts.google.com/o/oauth2/v2/auth?"))
        self.assertEqual((q["access_type"], q["prompt"], q["redirect_uri"], q["scope"]), (["offline"], ["consent"], [N.RETURN_URL], [N.SCOPE]))
        with self.assertRaises(N.NotebookError) as e:
            self.nb.complete_login("http://127.0.0.1:8765/?state=outro&code=codigo-bom")
        self.assertIn("login antigo", str(e.exception))
        with self.assertRaises(N.NotebookError) as e:
            self.nb.complete_login("http://127.0.0.1:8765/?error=access_denied")
        self.assertIn("não deu a permissão", str(e.exception))
        with self.assertRaises(N.NotebookError):
            self.nb.complete_login("um texto qualquer")
        with self.assertRaises(N.NotebookError) as e:
            self.nb.complete_login(f"http://127.0.0.1:8765/?state={q['state'][0]}&code=codigo-ruim")
        self.assertIn("venceu ou foi tirado", str(e.exception))
        self.nb.complete_login("codigo-bom")  # só o código, como no Mercado Livre do EconomIA
        self.assertEqual(self.nb.read()["refresh_token"], "rt-inventado-1")
        with self.assertRaises(N.NotebookError):
            self.nb.complete_login(f"http://127.0.0.1:8765/?state={q['state'][0]}&code=codigo-bom")  # o login já foi
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.nb.login_address()).query)
        self.nb.complete_login(f"http://127.0.0.1:8765/?state={q['state'][0]}&code=codigo-bom")
        d = self.nb.read()
        self.assertEqual(d["refresh_token"], "rt-inventado-1")
        if os.name != "nt":
            self.assertEqual(os.stat(self.nb.file).st_mode & 0o777, 0o600)
        p = self.nb.public_item()
        self.assertEqual((p["conectado"], p["cliente"], p["tem_segredo"]), (True, "••••.com", True))
        text = json.dumps(p)
        for secret in (SECRET, "rt-inventado-1", "at-1", CID):
            self.assertNotIn(secret, text, "nenhum segredo volta para a tela")
        # o token de acesso vencido é trocado pelo refresh
        self.t[0] += 4000
        self.assertEqual(self.nb.notebooks(), [{"id": "nb1", "nome": "Casa"}])
        self.assertEqual(self.nb.read()["access_token"], "at-2")
        self.nb.disconnect()
        self.assertFalse(self.nb.public_item()["conectado"])
        self.assertEqual(self.nb.read()["client_id"], CID, "o cliente fica para entrar de novo")
        self.nb.forget_client()
        self.assertEqual(self.nb.public_item()["cliente"], "")


class TestSend(Base):
    def test_criar_escolher_e_mandar_texto(self):
        self.connect(choose=False)
        nb = self.nb.create_notebook("  Casa   2 ")
        self.assertEqual(nb, {"id": "nb2", "nome": "Casa 2"})
        self.nb.choose("nb1")
        with self.assertRaises(N.NotebookError):
            self.nb.choose("nb9")
        r = self.nb.do_send("Ideias", "# Ideias\n\nParque com a Ana.\nIMEI 123456789012345\nTelefone: (11) 98888-7777")
        self.assertEqual(r["estado"], "enviado")
        self.assertTrue(ISO_RE.match(r["em"]), r["em"])
        f = self.g.sources["s1"]
        self.assertEqual((f["nome"], f["tipo"]), ("Ideias", "text/markdown"))
        self.assertIn("Parque com a Ana.", f["conteudo"])
        self.assertNotIn("123456789012345", f["conteudo"], "nunca o IMEI")
        self.assertNotIn("98888", f["conteudo"], "nem o telefone")
        self.assertTrue(self.api_requests("GET", "/sources/s1"), "espera a fonte ficar pronta")
        # o mesmo conteúdo com o mesmo título não vai de novo
        before = len(self.api_requests("POST", "/sources"))
        self.assertEqual(self.nb.do_send("Ideias", "# Ideias\n\nParque com a Ana.\nIMEI 123456789012345\nTelefone: (11) 98888-7777")["estado"], "repetido")
        self.assertEqual(len(self.api_requests("POST", "/sources")), before)
        self.assertEqual(self.nb.do_send("Ideias", "Outro texto")["estado"], "enviado")
        self.assertEqual(self.nb.do_send("Falha de leitura", "x")["estado"], "erro", "o Google não leu (FAILED)")
        self.assertEqual(self.nb.public_item()["fontes"], 3)
        sent = len(self.api_requests("POST", "/sources"))
        self.assertEqual(self.nb.do_send("Falha de leitura", "x")["estado"], "erro", "de novo: vai outra vez, e não diz que já estava lá")
        self.assertEqual(len(self.api_requests("POST", "/sources")), sent + 1)
        self.g.sources.popitem()
        self.assertEqual(self.nb.count_sources(), 3)
        with self.assertRaises(N.NotebookError):
            self.nb.do_send("Vazio", "   ")

    def test_so_o_numero_sai_do_texto(self):
        """O telefone sem o DDD entre parênteses e a metade de um emoji, que o corte de um app deixa no fim de um título."""
        self.connect()
        self.assertEqual(self.nb.do_send("Ana 98888-7777", "- Dentista 11 98888-7777.\n- Encanador 3333-4444, às 9 h\n- Geladeira, série ABC12345\n- Festa da Ana \ud83c")["estado"], "enviado")
        f = self.g.sources["s1"]
        self.assertEqual((f["nome"], f["conteudo"]), ("Ana •••", "- Dentista •••.\n- Encanador •••, às 9 h\n- Geladeira, série •••\n- Festa da Ana"))

    def test_mandar_arquivo_pelo_upload(self):
        self.connect()
        pdf = b"%PDF-1.4 inventado"
        self.assertEqual(self.nb.do_send("Nota", pdf, "application/pdf")["estado"], "enviado")
        self.assertEqual(self.nb.do_send("Foto", b"\x89PNG inventado", "image/png")["estado"], "enviado")
        ped = self.api_requests("POST", "/upload/v1/notebooks/nb1/sources:upload")
        self.assertEqual(len(ped), 2)
        self.assertIn("source.displayName=Nota", ped[0][1])
        self.assertEqual((ped[0][2]["Content-Type"], ped[1][2]["Content-Type"]), ("application/pdf", "image/png"))
        self.assertEqual(self.g.sources["s1"]["conteudo"], pdf)
        with self.assertRaises(N.NotebookError):
            self.nb.do_send("Vazio", b"")

    def test_429_frases_e_limite(self):
        self.connect()
        self.g.errors = [(429, {"error": {"status": "RESOURCE_EXHAUSTED"}})] * 2
        self.assertEqual(self.nb.do_send("A", "a")["estado"], "enviado")
        self.assertEqual(self.naps[:2], [5, 10], "espera mais a cada 429")
        self.g.errors = [(429, {"error": {"status": "RESOURCE_EXHAUSTED"}})] * 3
        with self.assertRaises(N.RetryError):
            self.nb.do_send("B", "b")
        self.g.errors = [(403, {"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "WORKSPACE_ACCOUNT_NOT_SUPPORTED"}]}})]
        with self.assertRaises(N.NotebookError) as e:
            self.nb.notebooks()
        self.assertIn("conta pessoal", str(e.exception))
        self.g.errors = [(404, {"error": {"message": "Account not found"}})]
        with self.assertRaises(N.NotebookError) as e:
            self.nb.create_notebook()
        self.assertIn("Abra o notebook.google.com uma vez", str(e.exception))
        self.g.errors = [(403, {"error": {"message": "API not enabled"}})]
        with self.assertRaises(N.NotebookError) as e:
            self.nb.notebooks()
        self.assertIn("API do Gemini Notebook está ativada", str(e.exception))
        self.g.errors = [(500, {})]
        with self.assertRaises(N.RetryError):
            self.nb.notebooks()
        self.g.errors = [(400, {"error": {"message": "Pedido ruim"}})]
        with self.assertRaises(N.NotebookError) as e:
            self.nb.notebooks()
        self.assertIn("Pedido ruim", str(e.exception))
        self.g.errors = [(401, {})]
        with self.assertRaises(N.NotebookError):
            self.nb.notebooks()

    def test_cheio_quem_diz_e_o_google(self):
        # Sem o plano; quem diz que está cheio é o Google, e o cartão guarda com quantas fontes foi
        self.connect()
        before = dict(self.nb.read(), plano="plus")  # o arquivo de antes, com o plano
        with open(self.nb.file, "w", encoding="utf-8") as f:
            json.dump(before, f)
        p = self.nb.public_item()
        for k in ("plano", "planos", "limite", "aviso"):
            self.assertNotIn(k, p)
        self.nb.do_change(fontes=50)
        self.assertNotIn("plano", self.nb.read(), "o plano de antes some na próxima gravação")
        p = self.nb.public_item()
        self.assertEqual((p["cheio"], p["cheio_em"], p["fontes"]), (False, 0, 50))
        self.g.errors = [(400, {"error": {"code": 400, "status": "FAILED_PRECONDITION", "message": "The notebook has reached the maximum number of sources."}})]
        with self.assertRaises(N.FullError) as e:
            self.nb.do_send("C", "c")
        self.assertEqual(str(e.exception), N.FULL)
        self.assertEqual((self.nb.public_item()["cheio"], self.nb.public_item()["cheio_em"]), (True, 50))
        self.g.errors = [(400, {"error": {"status": "INVALID_ARGUMENT", "message": "Invalid source display name."}})]
        with self.assertRaises(N.NotebookError) as e:
            self.nb.do_send("D", "d")
        self.assertNotIsInstance(e.exception, N.FullError, "outro 400 sobre a fonte não é o cheio")
        for status, message in ((400, "Source text_content exceeds the maximum size of 500000 bytes."), (413, "")):
            self.g.errors = [(status, {"error": {"status": "INVALID_ARGUMENT", "message": message}})]
            with self.assertRaisesRegex(N.NotebookError, "O Google não aceitou: o conteúdo é grande demais. Mande um menor.") as e:
                self.nb.do_send("G", "g")
            self.assertNotIsInstance(e.exception, N.FullError, "grande demais não é cheio")
        self.g.errors = [(429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Too many sources created per minute."}})] * 3
        with self.assertRaises(N.RetryError):
            self.nb.do_send("E", "e")
        self.assertEqual(self.nb.do_send("F", "f")["estado"], "enviado", "o Google aceitou (apagaram fontes)")
        self.assertEqual((self.nb.public_item()["cheio"], self.nb.public_item()["fontes"]), (False, 51), "deu certo: não está mais cheio")

    def test_20_por_minuto(self):
        self.connect()
        self.nb._created = [self.t[0] - 1] * 20
        self.t[0] += 0  # cheio agora: espera a vez
        self.naps.clear()

        def snooze(s):
            self.naps.append(s)
            self.t[0] += s
        self.nb.snooze = snooze
        self.nb.do_send("D", "d")
        self.assertGreaterEqual(self.naps[0], 59)


class TestInboxFolder(Base):
    def input_data(self, app):
        p = os.path.join(self.share, app, "notebook", "entrada")
        os.makedirs(p, exist_ok=True)
        return p

    def test_o_arquivo_do_memoria(self):
        """O formato do MemorIA 1.106.0: <bloco-id>-<aaaammdd>.md e o .json com {titulo, app, pedido_em}."""
        self.assertEqual(self.nb.scan(["memoria"]), 0, "sem conectar, nada")
        self.connect()
        p = self.input_data("memoria")
        with open(os.path.join(p, "b-7f3a-20261213.md"), "w", encoding="utf-8") as f:
            f.write("# Ideias para o fim de semana\n\nParque com o Rex.")
        with open(os.path.join(p, "b-7f3a-20261213.json"), "w", encoding="utf-8") as f:
            json.dump({"titulo": "Ideias para o fim de semana", "app": "memoria", "pedido_em": "2026-12-13T21:40:00-03:00"}, f)
        with open(os.path.join(self.input_data("inventario"), "nota.pdf"), "wb") as f:
            f.write(b"%PDF-1.4 nota inventada")
        with open(os.path.join(p, "foto.png"), "wb") as f:
            f.write(b"\x89PNG inventado")
        with open(os.path.join(p, "ignorado.exe"), "wb") as f:
            f.write(b"MZ")
        self.assertEqual(self.nb.scan(["memoria"]), 2, "o InventarIA não está na lista dos ligados")
        self.assertEqual(sorted(os.listdir(p)), ["ignorado.exe"], "o mandado sai da pasta (o app guarda a cópia dele)")
        self.assertTrue(os.path.exists(os.path.join(self.share, "inventario", "notebook", "entrada", "nota.pdf")))
        self.assertEqual(self.g.sources["s1"]["nome"], "Ideias para o fim de semana")
        self.assertEqual(self.g.sources["s2"]["tipo"], "image/png")
        with open(os.path.join(self.share, "correria", "notebook", "estado.json"), encoding="utf-8") as f:
            est = json.load(f)
        self.assertEqual((est["conectado"], est["notebook"], est["fontes_usadas"], est["cheio"]), (True, "Casa", 2, False))
        self.assertNotIn("limite", est)
        u = est["ultimo"]["memoria/b-7f3a-20261213"]
        self.assertEqual((u["estado"], u["fonte_id"], u["motivo"]), ("enviado", "s1", ""))
        self.assertTrue(ISO_RE.match(u["em"]), u["em"])
        # o mesmo de novo: repetido, e sai da pasta
        with open(os.path.join(p, "b-7f3a-20261213.md"), "w", encoding="utf-8") as f:
            f.write("# Ideias para o fim de semana\n\nParque com o Rex.")
        with open(os.path.join(p, "b-7f3a-20261213.json"), "w", encoding="utf-8") as f:
            json.dump({"titulo": "Ideias para o fim de semana", "app": "memoria", "pedido_em": "2026-12-13T21:41:00-03:00"}, f)
        self.assertEqual(self.nb.scan(["memoria"]), 0)
        self.assertFalse(os.path.exists(os.path.join(p, "b-7f3a-20261213.md")))
        with open(os.path.join(self.share, "correria", "notebook", "estado.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["ultimo"]["memoria/b-7f3a-20261213"]["estado"], "repetido")
        # o Google fora: fica para a próxima
        with open(os.path.join(p, "outro.md"), "w", encoding="utf-8") as f:
            f.write("Outro bloco.")
        self.g.errors = [(503, {})]
        self.assertEqual(self.nb.scan(["memoria"]), 0)
        self.assertTrue(os.path.exists(os.path.join(p, "outro.md")), "fica na pasta")
        self.assertEqual(self.nb.scan(["memoria"]), 1)
        # a Pasta dos apps desligada no cartão: nada
        with open(os.path.join(p, "mais.md"), "w", encoding="utf-8") as f:
            f.write("Mais um.")
        self.nb.enable("pasta", False)
        self.assertEqual(self.nb.scan(["memoria"]), 0)
        self.assertTrue(os.path.exists(os.path.join(p, "mais.md")))
        with self.assertRaises(N.NotebookError):
            self.nb.enable("outra", True)

    def test_cheio_fica_na_pasta(self):
        self.connect()
        p = self.input_data("memoria")
        with open(os.path.join(p, "a.md"), "w", encoding="utf-8") as f:
            f.write("A.")
        self.nb.do_change(fontes=50)
        self.g.errors = [(400, {"error": {"code": 400, "status": "FAILED_PRECONDITION", "message": "The notebook has reached the maximum number of sources."}})]
        self.assertEqual(self.nb.scan(["memoria"]), 0)
        self.assertTrue(os.path.exists(os.path.join(p, "a.md")))
        with open(os.path.join(self.share, "correria", "notebook", "estado.json"), encoding="utf-8") as f:
            est = json.load(f)
        self.assertEqual((est["ultimo"]["memoria/a"]["motivo"], est["cheio"]), (N.FULL, True))
        # Cheio, a pasta espera meia hora; depois tenta, e o que deu certo tira o cheio
        self.t[0] += 60
        self.assertEqual((self.nb.scan(["memoria"]), len(self.g.sources)), (0, 0), "dentro da meia hora, nem pergunta")
        self.t[0] += N.FULL_AGAIN
        self.assertEqual(self.nb.scan(["memoria"]), 1)
        self.assertFalse(os.path.exists(os.path.join(p, "a.md")))
        self.assertEqual((self.nb.public_item()["cheio"], self.nb.public_item()["cheio_em"]), (False, 0))


class TestSummaryAndDiscovery(Base):
    def test_o_resumo_do_mes_na_hora(self):
        self.assertIsNone(self.nb.summary_right_away(datetime(2026, 12, 1, 6, 0)), "sem conectar")
        self.connect()
        self.assertEqual(self.nb.summary_right_away(datetime(2026, 12, 1, 6, 0)), "Casa — novembro de 2026")
        self.assertEqual(self.nb.summary_right_away(datetime(2027, 1, 1, 7, 0)), "Casa — dezembro de 2026")
        self.assertIsNone(self.nb.summary_right_away(datetime(2026, 12, 1, 5, 59)))
        self.assertIsNone(self.nb.summary_right_away(datetime(2026, 12, 2, 6, 0)))
        self.nb.done_summary(datetime(2026, 12, 1, 6, 0))
        self.assertIsNone(self.nb.summary_right_away(datetime(2026, 12, 1, 9, 0)), "uma vez por mês")
        self.nb.enable("resumo", False)
        self.assertIsNone(self.nb.summary_right_away(datetime(2027, 1, 1, 6, 0)))

    def test_o_google_liberou_coisas_novas(self):
        self.assertEqual(self.nb.discover(), [])
        self.assertNotIn("aviso_novidade", self.nb.public_item(), "1.137.0: o recado para quem programa saiu da tela")
        self.g.methods = sorted(N.KNOWN | {"notebooks.query", "notebooks.sources.delete"})
        self.assertEqual(self.nb.discover(), [], "uma vez por dia")
        self.t[0] += 86401
        self.assertEqual(self.nb.discover(), ["notebooks.query", "notebooks.sources.delete"])
        self.assertEqual(self.nb.public_item()["novidades"], ["notebooks.query", "notebooks.sources.delete"], "os métodos novos ficam no estado e no registro")

    def test_o_guardar_da_conversa(self):
        self.connect()
        self.assertIn("Guardado no notebook «Casa» como «Lista do mercado»", self.nb.stash("Lista do mercado", "Café, ração."))
        self.assertIn("já está no notebook", self.nb.stash("Lista do mercado", "Café, ração."))
        self.nb.enable("guardar", False)
        with self.assertRaises(N.NotebookError):
            self.nb.stash("X", "y")

    def test_json_para_md_e_o_sensivel(self):
        md = N.json_to_md({"renda": {"comprometida": 41, "sinal": "ruim"}, "meses": [1, 2]})
        self.assertIn("- renda:\n  - comprometida: 41", md)
        self.assertIn("- meses:\n  - 1", md)
        self.assertEqual(N.without_sensitive("Geladeira\nNúmero de série: X1\nSala"), "Geladeira\nSala")
        self.assertEqual(N.end("abcd"), "••••")
        self.assertEqual(N.end(""), "")


# ---------------------------------------------------------------- no servidor (o cartão, a ferramenta, o Resumo do mês, a pasta)
import unittest.mock as mock  # noqa: E402

from tests.test_rounds import Base as RBase, S, tool_def  # noqa: E402
from services import rounds  # noqa: E402


class TestOnServer(RBase):
    def setUp(self):
        super().setUp()
        says_who_manages(self, S)  # A conta da casa é de quem administra (a Ana)
        self.g = FakeGoogle()
        self.addCleanup(self.g.close)
        self.dir = temp_folder(self)
        self.nb = N.Notebook(os.path.join(self.dir, "notebook.json"), S.SHARE_DIR, log=lambda *a: None, snooze=lambda s: None,
                             api=self.g.url + "/v1", upload=self.g.url + "/upload/v1", token=self.g.url + "/token", discovery=self.g.url + "/discovery",
                             is_enabled=lambda: S.load_config()["notebook_on"])
        p = mock.patch.object(S, "NB", self.nb)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(S.APPS._tool_def.clear)

    def is_enabled(self):
        st, e = self.j("/api/config", {"notebook_on": True})
        self.assertEqual(st, 200)
        return e

    def connect(self):
        self.is_enabled()
        self.assertEqual(self.j("/api/notebook/cliente", {"client_id": CID, "client_secret": SECRET})[0], 200)
        st, r = self.j("/api/notebook/login", {})
        state = urllib.parse.parse_qs(urllib.parse.urlparse(r["url"]).query)["state"][0]
        st, e = self.j("/api/notebook/concluir", {"endereco": f"http://127.0.0.1:8765/?state={state}&code=codigo-bom"})
        self.assertEqual(st, 200)
        return e

    def test_o_cartao_pela_tela(self):
        st, e = self.j("/api/estado")
        self.assertEqual((e["notebook"]["ligado"], e["notebook"]["conectado"], e["notebook"]["cliente"]), (False, False, ""))
        st, r = self.j("/api/notebook/cliente", {"client_id": CID, "client_secret": SECRET})
        self.assertEqual((st, r["erro"]), (400, "O Gemini Notebook está desligado."))
        self.assertEqual(self.j("/api/notebook/notebooks")[0], 400)
        self.is_enabled()
        st, r = self.j("/api/notebook/cliente", {"client_id": "x", "client_secret": SECRET})
        self.assertEqual(st, 400)
        self.assertIn(".apps.googleusercontent.com", r["erro"])
        e = self.connect()
        n = e["notebook"]
        self.assertEqual((n["conectado"], n["notebook"]["nome"], n["fontes"], n["cheio"], n["cliente"]), (True, "Casa", 0, False, "••••.com"),
                         "o único notebook da conta já fica escolhido")
        self.assertFalse({"plano", "planos", "limite", "aviso"} & set(n), "1.130.0: sem o Plano do Google")
        for secret in (SECRET, "rt-inventado-1", "at-1", CID):
            self.assertNotIn(secret, json.dumps(e), "nenhum segredo volta para a tela")
        self.assertEqual(self.j("/api/notebook/notebooks")[1], {"notebooks": [{"id": "nb1", "nome": "Casa"}]})
        n = self.j("/api/notebook/criar", {"nome": "Casa 2"})[1]["notebook"]
        self.assertEqual(n["notebook"], {"id": "nb2", "nome": "Casa 2"})
        self.assertEqual(self.j("/api/notebook/escolher", {"id": "nb1"})[1]["notebook"]["notebook"]["nome"], "Casa")
        self.assertEqual(self.j("/api/notebook/plano", {"plano": "pro"})[0], 400, "1.130.0: a rota do plano saiu")
        self.assertEqual(self.j("/api/notebook/enviar", {"item": "resumo", "on": "sim"})[0], 400)
        self.assertFalse(self.j("/api/notebook/enviar", {"item": "resumo", "on": False})[1]["notebook"]["enviar"]["resumo"])
        self.assertEqual(self.j("/api/notebook/contar", {})[1]["notebook"]["fontes"], 0)
        self.assertEqual(self.j("/api/notebook/outra", {})[0], 400)
        self.assertEqual(self.j("/api/notebook/outra")[0], 400)
        self.g.errors = [(403, {"error": {"details": [{"reason": "WORKSPACE_ACCOUNT_NOT_SUPPORTED"}]}})]
        st, r = self.j("/api/notebook/notebooks")
        self.assertEqual(st, 400)
        self.assertIn("conta pessoal", r["erro"])
        self.assertFalse(self.j("/api/notebook/desconectar", {})[1]["notebook"]["conectado"])
        self.assertEqual(self.j("/api/notebook/esquecer", {})[1]["notebook"]["cliente"], "")

    def test_o_login_sem_notebook_na_conta(self):
        self.g.notebooks = {}
        n = self.connect()["notebook"]
        self.assertEqual((n["conectado"], n["notebook"]["id"]), (True, ""), "sem notebook: o cartão oferece o Criar")

    def test_a_ferramenta_da_conversa(self):
        self.enable("gerencia", "GerencIA", [tool_def("agora")], {"agora": {"linhas": []}})
        S.APPS.item_list(force=True)
        names = lambda: [f["id"] for f in S.TOOL_DEF.every_one()]  # noqa: E731
        self.assertNotIn("correria_notebook_guardar", names(), "desconectado: a IA nem vê")
        self.connect()
        self.assertIn("correria_notebook_guardar", names())
        f = next(f for f in S.TOOL_DEF.every_one() if f["id"] == "correria_notebook_guardar")
        self.assertEqual(S.TOOL_DEF.use(f, {"titulo": "Lista do mercado", "texto": "Café, ração."}, {"nome": "Ana"}, "tela"),
                         ("Guardado no notebook «Casa» como «Lista do mercado».", False))
        self.assertEqual(self.nb.read()["ultimos"][0]["origem"], "conversa Ana")
        self.j("/api/notebook/enviar", {"item": "guardar", "on": False})
        self.assertNotIn("correria_notebook_guardar", names(), "o Guardar pela Conversa desligado no cartão")
        self.j("/api/config", {"notebook_on": False})
        self.assertNotIn("correria_notebook_guardar", names())

    def test_o_resumo_do_mes(self):
        self.enable("gerencia", "GerencIA", [tool_def("indicadores"), tool_def("agora")],
                   {"indicadores": {"itens": [{"id": "renda_comprometida_pct", "titulo": "Renda comprometida", "valor": 41, "unidade": "%", "sinal": "ruim",
                                               "detalhe": "Telefone: (11) 98888-7777"}], "mensal": [{"mes": "2026-12", "parcial": True, "mercado": 5}]},
                    "agora": {"linhas": []}})
        self.enable("odisseia", "OdisseIA", [tool_def("agora")], {"agora": {"linhas": [{"nome": "Série de Exemplo", "valor": "ep. 3"}, {"nome": "Festa da Ana \ud83c", "valor": "11 98888-7777."}]}})
        self.enable("memoria", "MemorIA", [tool_def("buscar")], {"buscar": "nada"})
        S.APPS.item_list(force=True)
        rid = next(iter(rounds.ROUNDS))
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": [{"ronda": rid, "onde": "", "em": "2026-11-20T10:00:00-03:00", "pessoa": "Ana", "perguntas": 3},
                                                                 {"ronda": rid, "onde": "", "em": "2026-10-20T10:00:00-03:00", "pessoa": "Beto", "perguntas": 1}]}))
        S.notebook_iteration(datetime(2026, 12, 1, 6, 0))
        self.assertEqual(self.g.sources, {}, "desligado: nada")
        self.connect()
        self.g.errors = [(503, {})]
        S.notebook_iteration(datetime(2026, 12, 1, 6, 0))
        self.assertEqual(self.g.sources, {}, "o Google fora: fica para o próximo minuto")
        S.notebook_iteration(datetime(2026, 12, 1, 6, 1))
        f = self.g.sources["s1"]
        self.assertEqual(f["nome"], "Casa — novembro de 2026")
        md = f["conteudo"]
        self.assertIn("## GerencIA", md)
        self.assertIn("## GerencIA\n\n### No dia 01/12/2026\n\n- Renda comprometida: 41%\n\n", md, "1.170.1: em frase, com o dia; o detalhe com o telefone sai sozinho")
        self.assertIn("## OdisseIA\n\n### No dia 01/12/2026\n\n- linhas:", md, "o app de antes, sem o indicadores: o agora dele")
        self.assertNotIn("## MemorIA", md, "sem indicadores, resumo nem agora")
        self.assertNotIn("98888", md, "nunca o telefone")
        self.assertIn(f"Rondas feitas: {rounds.ROUNDS[rid]['nome']} (1)", md)
        self.assertIn("Uso da IA:", md)
        self.assertIn("Módulos ligados: GerencIA, MemorIA, OdisseIA", md)
        S.notebook_iteration(datetime(2026, 12, 1, 9, 0))
        self.assertEqual(len(self.g.sources), 1, "uma vez por mês")
        # cheio no dia 1 de janeiro (o Google recusa): fica dito no cartão e não tenta de novo
        self.nb.do_change(fontes=50)
        self.g.errors = [(400, {"error": {"code": 400, "status": "FAILED_PRECONDITION", "message": "The notebook has reached the maximum number of sources."}})]
        S.notebook_iteration(datetime(2027, 1, 1, 6, 0))
        u = self.j("/api/estado")[1]["notebook"]["ultimos"][0]
        self.assertEqual((u["titulo"], u["estado"], u["motivo"], u["origem"]), ("Casa — dezembro de 2026", "erro", N.FULL, "resumo"))
        self.assertIsNone(self.nb.summary_right_away(datetime(2027, 1, 1, 7, 0)))
        # sem as Rondas e sem a IA, o resumo não fala delas
        S.save_config({"rondas_on": False, "ia_on": False})
        md = S.month_summary(datetime(2027, 2, 1, 6, 0))
        self.assertNotIn("Rondas feitas", md)
        self.assertNotIn("Uso da IA", md)

    def test_a_pasta_dos_apps(self):
        self.enable("memoria", "MemorIA", [tool_def("agora")], {"agora": {"linhas": []}})
        inv = self.enable("inventario", "InventarIA", [tool_def("agora")], {"agora": {"linhas": []}})
        inv.publish(S.SHARE_DIR, "inventario", features={"notebook": False})
        S.APPS.item_list(force=True)
        self.assertEqual(S.notebook_apps(), ["memoria"], "o InventarIA desligou o notebook nele")
        for app in ("memoria", "inventario", "economia"):  # o EconomIA não está ligado ao CorrerIA
            p = os.path.join(S.SHARE_DIR, app, "notebook", "entrada")
            os.makedirs(p)
            with open(os.path.join(p, "b-7f3a-20261213.md"), "w", encoding="utf-8") as f:
                f.write(f"# Do {app}\n\nUm bloco de exemplo.")
        with open(os.path.join(S.SHARE_DIR, "memoria", "notebook", "entrada", "b-7f3a-20261213.json"), "w", encoding="utf-8") as f:
            json.dump({"titulo": "Ideias para o fim de semana", "app": "memoria", "pedido_em": "2026-12-13T21:40:00-03:00"}, f)
        self.connect()
        S.notebook_iteration(datetime(2026, 12, 13, 21, 41))
        self.assertEqual([f["nome"] for f in self.g.sources.values()], ["Ideias para o fim de semana"])
        for app in ("inventario", "economia"):
            self.assertTrue(os.path.exists(os.path.join(S.SHARE_DIR, app, "notebook", "entrada", "b-7f3a-20261213.md")), app)
        with open(os.path.join(S.SHARE_DIR, "correria", "notebook", "estado.json"), encoding="utf-8") as f:
            est = json.load(f)
        self.assertEqual(est["ultimo"]["memoria/b-7f3a-20261213"]["estado"], "enviado")
        self.assertTrue(ISO_RE.match(est["ultimo"]["memoria/b-7f3a-20261213"]["em"]))
        # desligado no cartão: nada mais vai, e o estado diz que não está conectado
        self.j("/api/config", {"notebook_on": False})
        S.notebook_iteration(datetime(2026, 12, 13, 21, 42))
        self.assertEqual(len(self.g.sources), 1)
        with open(os.path.join(S.SHARE_DIR, "correria", "notebook", "estado.json"), encoding="utf-8") as f:
            self.assertFalse(json.load(f)["conectado"], "os apps tiram o Mandar ao Gemini Notebook")

    def test_a_ferramenta_do_memoria_segue_o_notebook_dele(self):
        """O mandar_ao_notebook do MemorIA tem o recurso notebook (sem o so_com, pela tabela)."""
        self.enable("memoria", "MemorIA", [tool_def("buscar"), tool_def("mandar_ao_notebook", writes=True)], {"buscar": "nada"})
        S.APPS.item_list(force=True)
        self.assertIn("memoria_mandar_ao_notebook", [f["id"] for f in S.TOOL_DEF.every_one()])
        a = self.enable("memoria", "MemorIA", [tool_def("buscar"), tool_def("mandar_ao_notebook", writes=True)], {"buscar": "nada"})
        a.publish(S.SHARE_DIR, "memoria", features={"notebook": False})
        S.APPS.item_list(force=True)
        S.APPS._tool_def.clear()
        ids = [f["id"] for f in S.TOOL_DEF.every_one()]
        self.assertNotIn("memoria_mandar_ao_notebook", ids)
        self.assertIn("memoria_buscar", ids)

    def test_o_laco(self):
        laps = []
        with mock.patch.object(S, "notebook_iteration", side_effect=[None, RuntimeError("caiu")]), \
                mock.patch.object(S.time, "sleep", side_effect=lambda s: laps.append(s) if len(laps) < 1 else (_ for _ in ()).throw(StopIteration)):
            with self.assertRaises(StopIteration):
                S.notebook_loop()
        self.assertEqual(laps, [60])
