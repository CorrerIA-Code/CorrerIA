"""O server.py pedido por pedido, sem abrir porta: de que site veio, quem está na tela, o gasto que vai para o GerencIA, a voz do Home Assistant e o tamanho de cada envio. Casa inventada (Ana, Beto)."""
import io
import json
import unittest
import unittest.mock as mock

from tests.base import import_server
S = import_server()
import server as V  # noqa: E402

MB = 1048576


class Handler(V.Screen):
    """Um pedido da tela montado à mão: o que foi respondido fica no answers."""

    def __init__(self, command="GET", path="/", body=b"", headers=None):  # o de verdade lê de um soquete
        self.command, self.path, self.rfile, self.client_address = command, path, io.BytesIO(body if isinstance(body, bytes) else json.dumps(body).encode()), ("172.30.32.2", 1)
        self.headers = {"Content-Length": str(len(self.rfile.getvalue())), **(headers or {})}
        self.answers, self.thrown = [], 0

    def submit(self, status, body, kind="json", extra=None):
        self.answers.append((status, body, kind, extra))

    def send_error(self, status, text=""):
        self.answers.append((status, text, "", None))

    def discard(self, n=None, ceiling=0):
        self.thrown += 1

    def is_allowed(self):
        return True


class Base(unittest.TestCase):
    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new

    def post(self, path, body=None, **headers):
        h = Handler("POST", path, body if body is not None else {}, {k.replace("_", "-"): v for k, v in headers.items()})
        h.do_POST()
        self.assertEqual(len(h.answers), 1)
        return h.answers[0]

    def get(self, path, **headers):
        h = Handler("GET", path, headers={k.replace("_", "-"): v for k, v in headers.items()})
        h.do_GET()
        self.assertEqual(len(h.answers), 1)
        return h.answers[0]


class WhoAsks(Base):
    def test_a_request_from_another_site(self):
        """O clique que vem de outro site abre a tela; o que muda alguma coisa, não."""
        self.swap(V.Screen, "is_released", lambda h: True)
        allowed = lambda method, site: V.Screen.is_allowed(Handler(method, "/api/estado", headers={"Sec-Fetch-Site": site} if site else {}))  # noqa: E731
        self.assertEqual([allowed(m, s) for m, s in (("POST", "cross-site"), ("POST", "Same-Site "), ("POST", "same-origin"), ("POST", None), ("GET", "cross-site"))], [False, False, True, True, True])

    def test_who_is_not_the_panel(self):
        """O que alguém de fora ainda está mandando é lido antes do não; num GET não há o que ler."""
        self.swap(V.settings, "DEV", False)
        self.swap(V.settings, "ALLOWED", ("172.30.32.2",))
        for method, thrown in (("POST", 1), ("GET", 0)):
            h = Handler(method, "/api/estado")
            h.client_address = ("10.0.0.9", 1)
            self.assertFalse(V.Screen.is_allowed(h))
            self.assertEqual((h.answers[0][0], h.thrown), (403, thrown))

    def test_what_this_login_opens(self):
        """Só o pedido de um login do Home Assistant esconde os módulos que ele não abre; sem login, ninguém é escondido."""
        closed = []
        self.swap(V.access_control, "opens", lambda folder, app, login: app == "gerencia")
        self.swap(V.apps, "without_opening", lambda names: closed.append(list(names)))
        self.swap(V.apps, "who_asks", lambda login: None)
        self.swap(V.Request, "is_released", lambda h: True)
        for path, login in (("/api/estado", "u-ana"), ("/api/estado", ""), ("/", "u-ana")):
            self.assertTrue(V.Screen.is_released(Handler("GET", path, headers={"X-Remote-User-Id": login})))
        self.assertEqual(len(closed), 1)
        self.assertNotIn("gerencia", closed[0])
        self.assertIn("memoria", closed[0])

    def test_the_login_goes_with_it(self):
        """Programar e os MCPs de fora são de quem administra: quem responde recebe o login de quem pediu; sem ele, vazio, e não «None»."""
        asked = []
        self.swap(V.access, "refuse_data", lambda p, user: asked.append((p, user)) or (403, "não"))
        for path in ("/api/programar", "/api/mcps"):
            self.assertEqual([self.get(path, X_Remote_User_Id="u-beto")[0], self.get(path)[0]], [403, 403])
        self.assertEqual(asked, [("/api/programar", "u-beto"), ("/api/programar", ""), ("/api/mcps/salvar", "u-beto"), ("/api/mcps/salvar", "")])

    def test_the_login_in_each_answer(self):
        self.swap(V.access, "refuse_data", lambda p, user: None)
        self.swap(V.screen_chat, "screen_person", lambda headers: ({"nome": "Ana"}, "u"))
        for where, path in ((V.parcel_tracking, "/api/rastreio/x"), (V.page_watch, "/api/paginas/x"), (V.topic_follow, "/api/assuntos/x")):
            self.swap(where, "answer", lambda p, c, person, login: {"login": login})
            self.assertEqual([self.post(path, X_Remote_User_Id="u-ana")[1], self.post(path)[1]], [{"login": "u-ana"}, {"login": ""}], path)

    def test_the_log_of_each_request(self):
        logs = []
        self.swap(V.settings, "log", lambda *a: logs.append(a))
        for dev, on in ((True, True), (True, False), (False, True)):
            with mock.patch.object(V.settings, "DEV", dev), mock.patch.object(V.settings, "LOG_HTTP", on):
                Handler().log_message("%s", "oi")
        self.assertEqual(len(logs), 1)

    def test_an_error_in_the_middle(self):
        """Num pedido da tela, o erro vira uma resposta; ela não fica esperando."""
        self.swap(V.settings, "log", lambda *a: None)
        self.swap(V.Screen, "read", lambda h, p: 1 / 0)
        self.assertEqual(self.get("/api/estado")[:2], (500, {"erro": V.settings.ERROR_TXT}))
        with self.assertRaises(ZeroDivisionError):
            self.get("/outra")


class TheHub(Base):
    """O que os outros módulos pedem ao CorrerIA."""

    def setUp(self):
        self.logs, self.used = [], []
        self.swap(V.settings, "log", lambda *a: self.logs.append(" ".join(map(str, a))))
        self.swap(V.context.CENTRAL, "_who", lambda headers: "inventario")
        self.answer, self.linked = "{}", [{"app": "resolvia", "ferramentas": ["x"]}, {"app": "gerencia", "ferramentas": ["lancar"]}]
        self.swap(V.context, "APPS", mock.Mock(item_list=lambda: self.linked, use=lambda app, name, args, *a, **k: self.used.append((app["app"], name, args)) or self.answer))

    def test_the_central_that_refuses(self):
        for status, resp, wait, logged in ((200, {"espera": 9}, None, 0), (429, {"espera": 9}, {"Retry-After": "9"}, 0), (429, {}, None, 0), (499, {}, None, 0), (500, {"erro": "caiu"}, None, 1), (502, {"erro": "caiu"}, None, 1)):
            self.logs.clear()
            self.swap(V.context.CENTRAL, "serve", lambda *a, status=status, resp=resp: (status, resp))
            self.assertEqual(self.post(sorted(V.central.ROUTE_LIST)[0], X_App="memoria")[3], wait)
            self.assertEqual([t.split()[1] for t in self.logs], ["memoria"] * logged)

    def test_the_receipt_in_the_virtual_chrome(self):
        asked = []
        self.swap(V.context, "CHROME", mock.Mock(read_html=lambda preferred_url, choose: asked.append(preferred_url) or {}))
        self.post("/api/central/chrome/ler", {"url": " https://nota.exemplo.com "})
        self.post("/api/central/chrome/ler", {})
        self.assertEqual(asked, ["https://nota.exemplo.com", ""])

    def test_the_accounts_of_gerencia(self):
        """Só o que tem id; o campo vazio vem vazio, e não «None». Sem as ferramentas do GerencIA, está desligado."""
        self.answer = json.dumps({"contas": [5, {"nome": "sem id"}, {"id": "c1", "nome": "Conta da Ana", "banco": "Banco Lua"}, {"id": "c2"}], "categorias": [7, {"id": "k1", "nome": "Casa"}, {"id": "k2"}, {"id": "k3", "tipo": "receita"}]})
        r = self.post("/api/central/gerencia/opcoes")[1]
        self.assertEqual([(c["id"], c["nome"], c["banco"]) for c in r["contas"]], [("c1", "Conta da Ana", "Banco Lua"), ("c2", "", "")])
        self.assertEqual([(c["id"], c["nome"]) for c in r["categorias"]], [("k1", "Casa"), ("k2", "")])
        self.linked = [{"app": "resolvia", "ferramentas": ["x"]}, {"app": "gerencia", "ferramentas": []}]
        self.assertFalse(self.post("/api/central/gerencia/opcoes")[1]["ligado"])

    def spend(self, **body):
        self.used.clear()
        status, r, _, _ = self.post("/api/central/gerencia/lancar", body)
        return self.used[0][2] if status == 200 else status

    def test_an_expense_of_the_receipt(self):
        """O gasto da nota vai com a data, a conta, a categoria e as parcelas; sem a descrição ou sem valor, não vai."""
        self.swap(V.now, "tool_accepted", lambda *a: True)
        base = {"tipo": "despesa", "descricao": "Mesa", "valor": .5}
        self.assertEqual(self.spend(descricao="Mesa", valor=.5), base)
        self.assertEqual([self.spend(descricao="", valor=5), self.spend(descricao="Mesa", valor=0), self.spend(descricao="Mesa"), self.spend(descricao="Mesa", valor=-1)], [400] * 4)
        self.assertEqual(self.spend(descricao="Mesa", valor=.5, data=" 2026-11-08 ", conta="c1", categoria="k1", obs="da nota"), {**base, "data": "2026-11-08", "conta": "c1", "categoria": "k1", "obs": "da nota"})
        card = lambda n, **more: {k: v for k, v in self.spend(descricao="Mesa", valor=.5, cartao=True, parcelas=n, **more).items() if k not in base}  # noqa: E731
        self.assertEqual([card(n) for n in (1, 2, 120, 121)], [{"cartao": True}, {"cartao": True, "parcelas": 2, "parcela_atual": 1}, {"cartao": True, "parcelas": 120, "parcela_atual": 1}, {"cartao": True}])
        self.assertEqual(card(2, valor_total=.99)["valor_total"], .99)
        self.answer = None
        self.assertEqual(self.post("/api/central/gerencia/lancar", {"descricao": "Mesa", "valor": 5})[1], {"ok": True, "texto": ""})
        self.answer = "Lançado"
        self.assertEqual(self.post("/api/central/gerencia/lancar", {"descricao": "Mesa", "valor": 5})[1], {"ok": True, "texto": "Lançado"})

    def test_the_receipt_in_the_email(self):
        asked = []
        self.swap(V.browser_bridge, "who_searches_invoice", lambda who: "person.ana")
        self.swap(V.context, "EMAILS", mock.Mock(search_invoice=lambda who, name, store, day: asked.append((name, store)) or []))
        self.post("/api/central/nota/procurar", {"nome": "Mesa", "loja": "Loja Lume"})
        self.post("/api/central/nota/procurar", {})
        self.assertEqual(asked, [("Mesa", "Loja Lume"), ("", "")])


class TheVoice(Base):
    """A pergunta por voz que o Home Assistant traz."""

    def setUp(self):
        self.config, self.asked = {"voz_on": True, "voz_muda": False}, []
        self.swap(V.config, "load_config", lambda: self.config)
        self.swap(V.context, "VOICE_PT", mock.Mock(checks=lambda key: key == "certa"))
        self.swap(V.house_voice, "request", lambda body: ("oi", "u-ana"))
        self.swap(V.mcp_server, "voice_person", lambda user: {"id": "person.ana"})
        self.swap(V.context, "VOICE_MCP", mock.Mock(http=lambda body, who: self.asked.append((body, who["so_ver"])) or (200, None)))

    def ask(self, body=b"{}", key="certa", length=None):
        return self.post(V.house_voice.PATH, body, Authorization=key, **({"Content_Length": str(length)} if length is not None else {}))[0]

    def test_only_with_the_key_and_turned_on(self):
        self.assertEqual([self.ask(), self.ask(key="errada")], [200, 401])
        self.config["voz_on"] = False
        self.assertEqual([self.ask(), self.ask(key="errada")], [404, 404])
        self.assertEqual(len(self.asked), 1)

    def test_what_it_may_change(self):
        """Só lê, até a pessoa deixar a voz mudar."""
        self.ask()
        self.config["voz_muda"] = True
        self.ask()
        self.assertEqual([only for _, only in self.asked], [True, False])

    def test_the_size_of_a_question(self):
        self.swap(V.settings, "MAX_MCP", 3)
        self.assertEqual([self.ask(b"x"), self.ask(b"xxx"), self.ask(b"xxxx"), self.ask(b""), self.ask(b"x", length="torto")], [200, 200, 413, 400, 400])
        self.assertEqual([b for b, _ in self.asked], [b"x", b"xxx"])


class TheSizes(Base):
    def test_how_big_each_request_may_be(self):
        """1 MB na maioria; a foto para a IA, o áudio e o backup, mais. O dos módulos em base64 cresce com o que cabe no Gemini: 37 MB viram 55."""
        self.swap(V.Request, "json_body", lambda h, limit, big: limit)
        sizes = {"/api/config": 1, "/api/nfce/ler": 4, "/api/dados/importar": 42, "/api/conversa": 80, "/api/central/gerar": 55, "/api/central/transcrever": 55}
        self.assertEqual({p: V.Screen.json_body(Handler("POST", p)) for p in sizes}, {p: n * MB for p, n in sizes.items()})

    def speech(self, body=b"", length=None):
        h = Handler("POST", "/api/fala", body, {"Content-Length": length} if length else None)
        h.speech()
        return h.answers[0][:2]

    def test_the_microphone(self):
        """Até 5 minutos; o pedido torto recusa; o vazio chega à fala, que diz que não ouviu nada."""
        heard = []
        self.swap(V.config, "load_config", lambda: {"fala": "gemini"})
        self.swap(V.context, "SPEECH", mock.Mock(text=lambda audio, *a: heard.append(audio) or "oi"))
        self.swap(V.speech_text, "PCM_MAX", 4)
        self.assertEqual([self.speech(b)[0] for b in (b"", b"x", b"xxxx", b"xxxxx")], [200, 200, 200, 413])
        self.assertEqual((self.speech(b"x", "torto")[0], heard), (400, [b"", b"x", b"xxxx"]))


class TheRoutes(Base):
    def setUp(self):
        self.swap(V.access, "refuse_data", lambda p, user: None)
        self.swap(V.screen_chat, "screen_person", lambda headers: ({"nome": "Ana"}, "u-ana"))

    def test_the_virtual_chrome(self):
        self.swap(V.Screen, "chrome", lambda h: h.submit(200, "neko"))
        self.assertEqual([self.post(p)[1] for p in ("/chrome", "/chrome/api/login")], ["neko"] * 2)

    def test_the_memories(self):
        done = []
        for name in ("forget_memory", "remember"):
            self.swap(V.memory, name, lambda *a, name=name: done.append((name, a[0])))
        for body in ({"acao": "apagar", "id": "m1"}, {"acao": "apagar"}, {"acao": "nova", "texto": "Gosto de chá"}):
            self.post("/api/lembrancas", body)
        self.assertEqual(done, [("forget_memory", "m1"), ("forget_memory", ""), ("remember", "Gosto de chá")])

    def test_to_undo_a_conversation(self):
        self.swap(V.screen_chat, "undo_delete", lambda login, i, n: {"id": i, "n": n})
        self.assertEqual([self.post("/api/conversa/desfazer-apagar", b)[1] for b in ({"id": "c1", "quantas": "3"}, {})], [{"id": "c1", "n": 3}, {"id": "", "n": 0}])

    def test_the_year(self):
        """O ano e o dinheiro que a tela pediu, e o PDF na cor escolhida."""
        self.swap(V.round_steps, "home_year", lambda y, money: {"ano": y, "dinheiro": money})
        self.swap(V.year, "generate_pdf", lambda data, color, with_ai: f"pdf {color}".encode())
        self.assertEqual([self.get("/api/ano" + q)[1] for q in ("?ano=2026&dinheiro=1", "?dinheiro=0", "")], [{"ano": "2026", "dinheiro": True}, {"ano": "", "dinheiro": False}, {"ano": "", "dinheiro": False}])
        status, body, kind, extra = self.get("/api/ano.pdf?ano=2026&cor=%23112233")
        self.assertEqual((status, body, kind, extra["Content-Disposition"]), (200, b"pdf #112233", "application/pdf", 'attachment; filename="correria-ano-2026.pdf"'))
        self.assertEqual(self.get("/api/ano.pdf?ano=2026")[1], b"pdf #FF5A4F")
