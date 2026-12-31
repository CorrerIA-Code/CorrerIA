"""oauth.py: o login do Claude e do Gemini (OAuth 2.1 com PKCE e registro dinâmico), com a aprovação no painel, o
token, a renovação, desconectar e os erros. Com um relógio de mentira para os prazos."""
import base64
import hashlib
import json
import os
import secrets
import unittest
import urllib.parse
import unittest.mock as mock

from tests.base import temp_folder
from ai import oauth as O

BASE = "https://casa-exemplo.duckdns.org:8443"
RETURN = "https://claude.ai/api/mcp/auth_callback"
ANA = {"id": "person.ana", "nome": "Ana"}


def write(full_path, text):
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(text)


def pkce():
    v = secrets.token_urlsafe(48)
    return v, base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


class TestOAuth(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "mcp.json")
        self.notices = []
        self.rel = Clock()
        self.a = O.Authorization(self.file, write, lambda *x: None, on_ask=self.notices.append, clock=self.rel)

    def client(self, **extra):
        return self.a.record({"client_name": "Claude", "redirect_uris": [RETURN], "token_endpoint_auth_method": "none", **extra})

    def ask_for(self, cid, challenge, ip="", **extra):
        q = {"response_type": "code", "client_id": cid, "redirect_uri": RETURN, "code_challenge": challenge, "code_challenge_method": "S256",
             "state": "xyz", "scope": "casa", "resource": BASE + "/mcp", **extra}
        return self.a.ask_for({k: [v] for k, v in q.items()}, BASE, ip=ip)

    def connect(self):
        c = self.client()
        v, d = pkce()
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        return c, self.a.replace({"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN, "client_id": c["client_id"], "code_verifier": v})

    def test_metadados(self):
        self.assertEqual(O.Authorization.feature(BASE)["resource"], BASE + "/mcp")
        self.assertEqual(O.Authorization.feature(BASE)["authorization_servers"], [BASE])
        s = O.Authorization.server(BASE)
        self.assertEqual((s["issuer"], s["authorization_endpoint"], s["token_endpoint"], s["registration_endpoint"]),
                         (BASE, BASE + "/autorizar", BASE + "/token", BASE + "/registrar"))
        self.assertEqual(s["code_challenge_methods_supported"], ["S256"])
        self.assertIn("none", s["token_endpoint_auth_methods_supported"])
        self.assertTrue(s["authorization_response_iss_parameter_supported"])

    def test_caminho_todo(self):
        c = self.client()
        self.assertTrue(c["client_id"].startswith("c-"))
        self.assertNotIn("client_secret", c, "cliente público")
        v, d = pkce()
        p = self.ask_for(c["client_id"], d)
        self.assertRegex(p["codigo"], r"^\d{4}$")
        self.assertEqual(self.notices, [p], "avisa no Home Assistant")
        self.assertEqual([(x["nome"], x["host"], x["codigo"]) for x in self.a.open_items()], [("Claude", "claude.ai", p["codigo"])])
        self.assertEqual(self.a.situation(p["id"]), {"estado": "esperando"})
        self.a.decide(p["id"], True, ANA)
        self.assertEqual(self.a.open_items(), [])
        s = self.a.situation(p["id"])
        u = urllib.parse.urlparse(s["ir"])
        q = urllib.parse.parse_qs(u.query)
        self.assertEqual((s["estado"], f"{u.scheme}://{u.netloc}{u.path}", q["state"], q["iss"]), ("aprovado", RETURN, ["xyz"], [BASE]), "o iss diz quem aprovou: a IA confere")
        tok = self.a.replace({"grant_type": "authorization_code", "code": q["code"][0], "redirect_uri": RETURN, "client_id": c["client_id"], "code_verifier": v})
        self.assertEqual((tok["token_type"], tok["expires_in"], tok["scope"]), ("Bearer", 3600, "casa"))
        con = self.a.connection(tok["access_token"])
        self.assertEqual((con["nome"], con["pessoa"]), ("Claude", ANA))
        self.assertEqual((self.a.origins(con), self.a.origins({"cliente": "outro"})), ({"https://claude.ai"}, set()))
        self.assertEqual([(x["nome"], x["pessoa"]) for x in self.a.connections()], [("Claude", "Ana")])
        with open(self.file) as f:
            self.assertNotIn(tok["access_token"], f.read(), "os tokens ficam só como hash")
        with self.assertRaisesRegex(O.OAuthError, "inválido ou vencido"):
            self.a.replace({"grant_type": "authorization_code", "code": q["code"][0], "redirect_uri": RETURN, "client_id": c["client_id"], "code_verifier": v})

    def test_renovar_e_desconectar(self):
        c, tok = self.connect()
        new_item = self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_id": c["client_id"]})
        self.assertIsNone(self.a.connection(tok["access_token"]), "o de antes não vale mais")
        self.assertTrue(self.a.connection(new_item["access_token"]))
        with self.assertRaises(O.OAuthError) as e:
            self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
        self.assertEqual(e.exception.error, "invalid_grant", "o de renovar também gira")
        self.rel.t += 3601
        self.assertIsNone(self.a.connection(new_item["access_token"]), "o de acesso vence em 1 hora")
        more = self.a.replace({"grant_type": "refresh_token", "refresh_token": new_item["refresh_token"]})
        self.assertTrue(self.a.connection(more["access_token"]))
        self.a.disconnect(self.a.connections()[0]["id"])
        self.assertIsNone(self.a.connection(more["access_token"]))
        self.assertEqual(self.a.connections(), [])
        with self.assertRaises(LookupError):
            self.a.disconnect("x")

    def test_quem_saiu_da_casa_nao_entra_mais(self):
        # A conexão seguia valendo depois que a pessoa saía do Home Assistant
        outside = []
        self.a.has_left = lambda p: bool(p) and p["id"] in outside
        c, tok = self.connect()
        self.assertTrue(self.a.connection(tok["access_token"]))
        self.assertNotIn("saiu", self.a.connections()[0])
        outside.append(ANA["id"])
        self.assertIsNone(self.a.connection(tok["access_token"]), "a chave não entra")
        with self.assertRaises(O.OAuthError) as e:
            self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_id": c["client_id"]})
        self.assertEqual((e.exception.error, str(e.exception)), ("invalid_grant", "Quem aprovou esta conexão não está mais no Home Assistant. Conecte de novo."))
        self.assertTrue(self.a.connections()[0]["saiu"], "a tela mostra, com o Desconectar")
        outside.clear()
        self.assertTrue(self.a.connection(tok["access_token"]), "voltou para a casa: a mesma conexão vale")
        self.assertTrue(self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})["access_token"])
        # desconectada enquanto a casa respondia
        c, tok = self.connect()
        self.a.has_left = lambda p: [self.a.disconnect(x) for x in list(self.a._read()["conexoes"])] and False
        self.assertIsNone(self.a.connection(tok["access_token"]))

    def test_recusar_e_vencer(self):
        c = self.client()
        _, d = pkce()
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], False, ANA)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)
        self.assertEqual((q["error"], q["state"], q["iss"]), (["access_denied"], ["xyz"], [BASE]))
        p = self.ask_for(c["client_id"], d)
        self.rel.t += 601
        self.assertEqual(self.a.situation(p["id"]), {"estado": "vencido"})
        self.assertEqual(self.a.open_items(), [])
        with self.assertRaises(LookupError):
            self.a.decide(p["id"], True, ANA)

    def test_erros_do_pedido(self):
        c = self.client()
        _, d = pkce()
        with self.assertRaises(O.OAuthError) as e:
            self.ask_for("c-nao-existe", d)
        self.assertIsNone(e.exception.go_to, "cliente desconhecido: mostra o erro, sem voltar")
        with self.assertRaises(O.OAuthError) as e:
            self.ask_for(c["client_id"], d, redirect_uri="https://outro.exemplo/volta")
        self.assertIsNone(e.exception.go_to, "endereço de retorno diferente: não volta para ele")
        for extra, error in (({"code_challenge_method": "plain"}, "invalid_request"), ({"code_challenge": ""}, "invalid_request"),
                            ({"response_type": "token"}, "unsupported_response_type"), ({"resource": BASE + "/outro"}, "invalid_target")):
            with self.assertRaises(O.OAuthError) as e:
                self.ask_for(c["client_id"], d, **extra)
            self.assertEqual(e.exception.error, error)
            self.assertTrue(e.exception.go_to.startswith(RETURN + "?error=" + error), "volta para o Claude com o erro")
        # a revisão: no máximo 2 esperando de um mesmo endereço; os outros endereços continuam pedindo
        for _ in range(2):
            self.ask_for(c["client_id"], d, ip="203.0.113.9")
        with self.assertRaises(O.OAuthError) as e:
            self.ask_for(c["client_id"], d, ip="203.0.113.9")
        self.assertEqual(e.exception.error, "temporarily_unavailable", "no máximo 2 do mesmo endereço")
        self.assertEqual(self.ask_for(c["client_id"], d, ip="198.51.100.4")["ip"], "198.51.100.4")
        for _ in range(O.MAX_REQUESTS - 3):
            self.ask_for(c["client_id"], d)
        with self.assertRaises(O.OAuthError) as e:
            self.ask_for(c["client_id"], d, ip="198.51.100.77")
        self.assertEqual(e.exception.error, "temporarily_unavailable", f"no máximo {O.MAX_REQUESTS} esperando")

    def test_erros_do_token(self):
        c = self.client()
        v, d = pkce()
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        base = {"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN, "client_id": c["client_id"], "code_verifier": v}
        with self.assertRaisesRegex(O.OAuthError, "code_verifier"):
            self.a.replace(dict(base, code_verifier=pkce()[0]))
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        other = self.client()
        with self.assertRaisesRegex(O.OAuthError, "não é deste cliente"):
            self.a.replace(dict(base, code=code, client_id=other["client_id"]))
        with self.assertRaises(O.OAuthError) as e:
            self.a.replace({"grant_type": "password"})
        self.assertEqual(e.exception.error, "unsupported_grant_type")
        with self.assertRaises(O.OAuthError) as e:
            self.a.replace({"grant_type": "authorization_code", "client_id": "c-x"})
        self.assertEqual((e.exception.error, e.exception.status), ("invalid_client", 401))
        p = self.ask_for(c["client_id"], d)
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        self.rel.t += 301
        with self.assertRaisesRegex(O.OAuthError, "vencido"):
            self.a.replace(dict(base, code=code))

    def test_cliente_com_segredo_e_localhost(self):
        c = self.a.record({"client_name": "Gemini", "redirect_uris": ["http://localhost:7777/callback"], "token_endpoint_auth_method": "client_secret_basic"})
        self.assertTrue(c["client_secret"])
        v, d = pkce()
        p = self.a.ask_for({"response_type": ["code"], "client_id": [c["client_id"]], "redirect_uri": ["http://localhost:51234/callback"],
                          "code_challenge": [d], "code_challenge_method": ["S256"]}, BASE)
        self.assertEqual(p["host"], "localhost", "no localhost, a porta pode mudar")
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        basic = "Basic " + base64.b64encode(f"{c['client_id']}:errado".encode()).decode()
        with self.assertRaises(O.OAuthError) as e:
            self.a.replace({"grant_type": "authorization_code", "code": code, "code_verifier": v}, basic)
        self.assertEqual(e.exception.status, 401)
        basic = "Basic " + base64.b64encode(f"{c['client_id']}:{c['client_secret']}".encode()).decode()
        p = self.a.ask_for({"response_type": ["code"], "client_id": [c["client_id"]], "code_challenge": [d], "code_challenge_method": ["S256"]}, BASE)
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        tok = self.a.replace({"grant_type": "authorization_code", "code": code, "code_verifier": v}, basic)
        self.assertEqual(self.a.connection(tok["access_token"])["nome"], "Gemini")
        # a revisão: sem o segredo (ou sem o client_id), o código e a renovação do cliente confidencial não valem
        for without in ({"client_id": c["client_id"]}, {}):
            with self.assertRaises(O.OAuthError) as e:
                self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], **without})
            self.assertEqual((e.exception.error, e.exception.status), ("invalid_client", 401), without)
            p = self.a.ask_for({"response_type": ["code"], "client_id": [c["client_id"]], "code_challenge": [d], "code_challenge_method": ["S256"]}, BASE)
            self.a.decide(p["id"], True, ANA)
            code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
            with self.assertRaises(O.OAuthError) as e:
                self.a.replace({"grant_type": "authorization_code", "code": code, "code_verifier": v, **without})
            self.assertEqual(e.exception.status, 401, without)
        tok = self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_secret": c["client_secret"]})
        self.assertEqual(self.a.connection(tok["access_token"])["nome"], "Gemini", "com o segredo, a renovação vale")

    def test_registro_valida_e_tem_limite(self):
        for body in ({}, {"redirect_uris": []}, {"redirect_uris": ["http://claude.ai/volta"]}, {"redirect_uris": ["https://x/#y"]},
                      {"redirect_uris": [RETURN], "token_endpoint_auth_method": "private_key_jwt"}, {"redirect_uris": [RETURN], "grant_types": ["implicit"]}):
            with self.assertRaises(O.OAuthError):
                self.a.record(body)
        self.assertEqual(self.a.record({"redirect_uris": [RETURN], "client_name": "<b>X</b>"})["client_name"], "bX/b")
        self.assertEqual(self.a.record({"redirect_uris": [RETURN]})["client_name"], "claude.ai", "sem nome: o endereço de volta")
        self.connect()
        for _ in range(60):
            self.client()
        with open(self.file) as f:
            d = json.load(f)
        self.assertEqual(len(d["clientes"]), O.MAX_CLIENTS + 1, "o que já entrou não conta")
        self.assertEqual(len(self.a.connections()), 1, "o cliente com conexão fica")

    def test_1_158_dez_registros_por_minuto_de_cada_endereco(self):
        """CO-F10: para se registrar não precisa de login: até 10 por minuto de cada endereço, e o dos outros não conta."""
        body = {"client_name": "Claude", "redirect_uris": [RETURN]}
        for _ in range(10):
            self.a.record(body, ip="203.0.113.7")
        with self.assertRaises(O.OAuthError) as e:
            self.a.record(body, ip="203.0.113.7")
        self.assertEqual((e.exception.status, e.exception.error), (429, "temporarily_unavailable"))
        self.assertIn("Espere um minuto", e.exception.description)
        with self.assertRaises(O.OAuthError) as e:
            self.a.record({}, ip="203.0.113.7")
        self.assertEqual(e.exception.error, "invalid_redirect_uri", "o pedido errado continua com a frase dele")
        self.a.record(body, ip="198.51.100.9")
        self.rel.t += 61
        self.a.record(body, ip="203.0.113.7")
        self.assertEqual(list(self.a.records), ["203.0.113.7"], "o endereço parado sai da memória")

    def test_1_158_o_pedido_a_espera_nao_cai_com_os_registros_dos_outros(self):
        """CO-F10: 60 registros seguidos tiravam da lista o cliente de quem esperava a aprovação, e a conexão não terminava."""
        many = lambda: [self.client(redirect_uris=["https://mal.exemplo.net/volta"]) for _ in range(60)]  # noqa: E731
        c = self.client()
        v, d = pkce()
        p = self.ask_for(c["client_id"], d)
        many()
        self.assertEqual([x["nome"] for x in self.a.open_items()], ["Claude"])
        self.a.decide(p["id"], True, ANA)
        many()  # aprovado, com o código por trocar
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        tok = self.a.replace({"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN, "client_id": c["client_id"], "code_verifier": v})
        self.assertEqual(self.a.connection(tok["access_token"])["nome"], "Claude")
        # o recusado não segura o lugar
        r = self.client()
        self.a.decide(self.ask_for(r["client_id"], d)["id"], False, ANA)
        many()
        with open(self.file, encoding="utf-8") as f:
            clients = json.load(f)["clientes"]
        self.assertEqual((len(clients), c["client_id"] in clients, r["client_id"] in clients), (O.MAX_CLIENTS + 1, True, False), "o conectado não ocupa o lugar de um registro")

    def test_1_158_o_endereco_de_quem_pede_em_letras_comuns(self):
        """CO-F10: o endereço é o que a pessoa confere: um claude.ai com o «a» de outro alfabeto não pode parecer o de verdade."""
        fake = "https://cl\u0430ude.ai/volta"
        c = self.client(redirect_uris=[fake])
        self.assertEqual(self.ask_for(c["client_id"], pkce()[1], redirect_uri=fake)["host"], "xn--clude-5ve.ai")
        self.assertEqual([x["host"] for x in self.a.open_items()], ["xn--clude-5ve.ai"], "e na tela também")
        for u, host in ((RETURN, "claude.ai"), ("http://localhost:7777/x", "localhost"), ("http://[::1]:7777/x", "::1"),
                        ("https://a..b/x", "a..b"), ("https://\u0430..b/x", "\\u0430..b")):
            self.assertEqual(O._host(u), host, u)

    def test_limites_e_casos_raros(self):
        with self.assertRaises(O.OAuthError) as e:
            self.a.record(["não é um objeto"])
        self.assertEqual(e.exception.error, "invalid_client_metadata")
        with self.assertRaises(O.OAuthError) as e:
            self.a.record({"redirect_uris": ["https://[::1/volta"]})
        self.assertEqual(e.exception.error, "invalid_redirect_uri", "endereço que nem se lê")
        self.assertEqual(self.a.situation("nao-existe"), {"estado": "vencido"})
        # localhost: a porta pode mudar, o caminho não
        c = self.a.record({"client_name": "Local", "redirect_uris": ["http://localhost:7777/callback"]})
        _, d = pkce()
        with self.assertRaises(O.OAuthError) as e:
            self.a.ask_for({"response_type": ["code"], "client_id": [c["client_id"]], "redirect_uri": ["http://localhost:7777/outro"],
                          "code_challenge": [d], "code_challenge_method": ["S256"]}, BASE)
        self.assertIsNone(e.exception.go_to)
        # Basic quebrado: base64 sem o fim ou que não é texto
        for basic in ("Basic YQ", "Basic //4="):
            with self.assertRaises(O.OAuthError) as e:
                self.a.replace({"grant_type": "authorization_code"}, basic)
            self.assertEqual((e.exception.error, e.exception.status), ("invalid_client", 401), basic)
        # o aviso no Home Assistant que falha não impede o pedido
        log = []
        a = O.Authorization(os.path.join(temp_folder(self), "mcp.json"), write, lambda *x: log.append(x), on_ask=lambda p: 1 / 0, clock=self.rel)
        cli = a.record({"redirect_uris": [RETURN]})
        p = a.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "redirect_uri": [RETURN], "code_challenge": [d],
                     "code_challenge_method": ["S256"]}, BASE)
        self.assertEqual(a.situation(p["id"]), {"estado": "esperando"})
        self.assertTrue(any("Não consegui avisar" in x[0] for x in log))

    def test_limpa_pedidos_e_codigos_velhos(self):
        c = self.client()
        _, d = pkce()
        stale = self.ask_for(c["client_id"], d)
        approved = self.ask_for(c["client_id"], d)
        self.a.decide(approved["id"], True, ANA)
        self.assertEqual(len(self.a.codes), 1)
        self.rel.t += O.REQUEST_VALID + 121
        self.assertEqual(self.a.open_items(), [])
        self.assertNotIn(stale["id"], self.a.requests, "o pedido velho sai da memória")
        self.assertEqual(self.a.codes, {}, "e o código vencido também")

    def test_limite_de_clientes_e_de_conexoes(self):
        import unittest.mock as mock
        tokens = []
        with mock.patch.object(O, "MAX_CLIENTS", 2):  # só os registrados que ninguém aprovou contam
            for _ in range(40):
                self.rel.t += 61
                tokens.append(self.connect()[1]["access_token"])
            self.assertEqual(len(self.a.connections()), 40, "a casa conecta quantas IAs quiser, e nenhuma sai")
            self.assertTrue(all(self.a.connection(t) for t in tokens[-5:]))
            d = pkce()[1]
            for _ in range(2):  # dois pedidos à espera da aprovação
                self.ask_for(self.client()["client_id"], d)
            with self.assertRaises(O.OAuthError) as e:
                self.client()
            self.assertEqual((e.exception.error, e.exception.status), ("temporarily_unavailable", 503), "o que está no meio de uma conexão não sai")

    def test_esquecer_tudo(self):
        _, tok = self.connect()
        self.a.forget_all()
        self.assertIsNone(self.a.connection(tok["access_token"]))

    def test_pagina(self):
        h = O.page("Conectar", "<h1>Oi</h1>")
        self.assertIn("<title>Conectar · CorrerIA</title>", h)
        self.assertIn('lang="pt-BR"', h)


DOC = "https://ia-exemplo.com/oauth/cliente.json"


class TestCIMD(unittest.TestCase):
    """O client_id que é um endereço (Client ID Metadata Document): o CorrerIA lê o documento do cliente nele, sem registro; o resto (o código, a
    aprovação, o token) é igual."""

    def setUp(self):
        self.file = os.path.join(temp_folder(self), "mcp.json")
        self.rel = Clock()
        self.read_set, self.log = [], []
        self.doc = {"client_id": DOC, "client_name": "IA de exemplo", "redirect_uris": [RETURN], "token_endpoint_auth_method": "none"}
        self.a = O.Authorization(self.file, write, lambda *x: self.log.append(x), clock=self.rel, fetch=self.fetch)

    def fetch(self, url):
        self.read_set.append(url)
        if isinstance(self.doc, Exception):
            raise self.doc
        return self.doc if isinstance(self.doc, bytes) else json.dumps(self.doc).encode()

    def ask_for(self, cid=DOC, **extra):
        v, d = pkce()
        q = {"response_type": "code", "client_id": cid, "redirect_uri": RETURN, "code_challenge": d, "code_challenge_method": "S256",
             "state": "s1", **extra}
        return v, self.a.ask_for({k: [x] for k, x in q.items()}, BASE)

    def test_o_servidor_diz_que_aceita(self):
        self.assertIs(O.Authorization.server(BASE)["client_id_metadata_document_supported"], True)

    def test_caminho_todo_sem_registro(self):
        v, p = self.ask_for()
        self.assertEqual((p["nome"], p["host"]), ("IA de exemplo", "claude.ai"))
        self.assertEqual(self.read_set, [DOC])
        self.a.decide(p["id"], True, ANA)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        tok = self.a.replace({"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN, "client_id": DOC, "code_verifier": v})
        self.assertEqual(self.a.connection(tok["access_token"])["nome"], "IA de exemplo")
        ren = self.a.replace({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_id": DOC})
        self.assertIsNotNone(self.a.connection(ren["access_token"]), "renova pelo mesmo endereço")

    def test_1_158_o_documento_novo_conta_como_um_registro(self):
        """CO-F10: cada endereço novo é um cliente novo, e o CorrerIA sai para a internet para ler: conta no limite."""
        def read(n):
            cid = f"https://ia.exemplo.com/{n}.json"
            self.doc = {**self.doc, "client_id": cid}
            _, d = pkce()
            q = {"response_type": "code", "client_id": cid, "redirect_uri": RETURN, "code_challenge": d, "code_challenge_method": "S256"}
            return self.a.ask_for(q, BASE, ip="203.0.113.7")
        for n in range(10):
            p = read(n)
            self.a.decide(p["id"], False, ANA)
        with self.assertRaises(O.OAuthError) as e:
            read("mais")
        self.assertEqual((e.exception.status, len(self.read_set)), (429, 10), "e nem lê o documento")
        self.assertEqual(read(0)["nome"], "IA de exemplo", "o que já foi lido não conta")

    def test_le_de_novo_depois_de_um_dia(self):
        self.ask_for()
        self.ask_for()
        self.assertEqual(len(self.read_set), 1, "no mesmo dia, o que já foi lido")
        self.rel.t += O.CIMD_VALID + 1
        self.doc["client_name"] = "IA de exemplo 2"
        _, p = self.ask_for()
        self.assertEqual((len(self.read_set), p["nome"]), (2, "IA de exemplo 2"))
        self.rel.t += O.CIMD_VALID + 1
        self.doc = O.OAuthError("invalid_client", "Não consegui ler o documento do cliente.")
        _, p = self.ask_for()
        self.assertEqual(p["nome"], "IA de exemplo 2", "sem conseguir ler de novo, vale o que já foi lido")
        self.assertTrue(any("não consegui ler de novo" in " ".join(map(str, x)) for x in self.log))

    def test_documentos_que_nao_valem(self):
        cases = [
            ({**self.doc, "client_id": "https://outro.com/x.json"}, "não é deste endereço"),
            ({**self.doc, "token_endpoint_auth_method": "client_secret_post"}, "só cliente público"),
            ({**self.doc, "client_secret": "abc"}, "só cliente público"),
            ({**self.doc, "redirect_uris": ["http://golpe.com/volta"]}, "redirect_uris"),
            ({**self.doc, "redirect_uris": []}, "redirect_uris"),
            ([DOC], "não é deste endereço"),
            (b"<html>", "não é um JSON"),
            (O.OAuthError("invalid_client", "Não consegui ler o documento do cliente."), "Não consegui ler"),
        ]
        for doc, error in cases:
            with self.subTest(erro=error):
                self.doc = doc
                with self.assertRaisesRegex(O.OAuthError, error):
                    self.ask_for()
        self.doc = {**self.doc_bom(), "redirect_uris": ["https://claude.ai/outra"]}
        with self.assertRaisesRegex(O.OAuthError, "diferente do registrado"):
            self.ask_for()

    def doc_bom(self):
        return {"client_id": DOC, "client_name": "", "redirect_uris": [RETURN]}

    def test_so_endereco_de_verdade_vira_documento(self):
        for cid in ("http://ia-exemplo.com/c.json", "https://ia-exemplo.com", "https://ia-exemplo.com/", "https://ia-exemplo.com/a/../b",
                    "https://ia-exemplo.com/c.json#x", "https://eu:senha@ia-exemplo.com/c.json", "c-qualquer"):
            with self.subTest(cid=cid), self.assertRaisesRegex(O.OAuthError, "não está registrado"):
                self.ask_for(cid)
        self.assertEqual(self.read_set, [], "nada foi baixado")
        self.doc = self.doc_bom()
        _, p = self.ask_for()
        self.assertEqual(p["nome"], "ia-exemplo.com", "sem nome, o do endereço")


class Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n):
        return self.body[:n]


class TestFetchCIMD(unittest.TestCase):
    """fetch_cimd: só um endereço da internet (nada da rede da casa), até 5 KB, sem redirecionar."""

    def setUp(self):
        p = mock.patch.dict(os.environ)  # o proxy de quem roda os testes não entra na conta
        p.start()
        self.addCleanup(p.stop)
        for k in [k for k in os.environ if k.lower().endswith("_proxy")]:
            del os.environ[k]

    def ips(self, *ips):
        return mock.patch.object(O.socket, "getaddrinfo", return_value=[(2, 1, 6, "", (ip, 443)) for ip in ips])

    def test_le_o_documento(self):
        with self.ips("93.184.216.34"), mock.patch.object(O.urllib.request.OpenerDirector, "open", return_value=Response(b'{"a": 1}')) as ab:
            self.assertEqual(O.fetch_cimd(DOC), b'{"a": 1}')
        self.assertEqual(ab.call_args.kwargs["timeout"], 5)

    def test_nada_da_rede_da_casa(self):
        for ip in ("127.0.0.1", "192.168.0.10", "10.0.0.2", "169.254.169.254", "::1", "fe80::1%eth0"):
            with self.subTest(ip=ip), self.ips("93.184.216.34", ip), self.assertRaisesRegex(O.OAuthError, "não é da internet"):
                O.fetch_cimd(DOC)

    def test_erros(self):
        with mock.patch.object(O.socket, "getaddrinfo", side_effect=OSError("sem nome")), self.assertRaisesRegex(O.OAuthError, "Não achei"):
            O.fetch_cimd(DOC)
        with self.ips("93.184.216.34"), mock.patch.object(O.urllib.request.OpenerDirector, "open", side_effect=OSError("recusou")), \
                self.assertRaisesRegex(O.OAuthError, "Não consegui ler"):
            O.fetch_cimd(DOC)
        with self.ips("93.184.216.34"), mock.patch.object(O.urllib.request.OpenerDirector, "open", return_value=Response(b"x" * (O.CIMD_MAX + 9))), \
                self.assertRaisesRegex(O.OAuthError, "grande demais"):
            O.fetch_cimd(DOC)

    def test_conecta_no_ip_conferido_e_so_na_443(self):
        """A revisão: o pedido vai ao IP que foi conferido, sem perguntar o nome de novo (DNS rebinding); outra porta, não."""
        with self.ips("93.184.216.34"), mock.patch.object(O.socket, "create_connection", side_effect=OSError("recusou")) as cc, \
                self.assertRaisesRegex(O.OAuthError, "Não consegui ler"):
            O.fetch_cimd(DOC)
        self.assertEqual(cc.call_args.args[0], ("93.184.216.34", 443))
        with self.assertRaisesRegex(O.OAuthError, "porta 443"):
            O.fetch_cimd("https://cliente.exemplo:8443/cimd.json")

    def test_tenta_cada_endereco_conferido(self):
        """Numa casa sem IPv6, o primeiro endereço não liga; o segundo, sim (antes, só o primeiro)."""
        turned_on = []

        def turns_on(end, *r):
            turned_on.append(end)
            raise OSError("sem rota")
        with self.ips("2606:2800:220:1::1", "93.184.216.34"), mock.patch.object(O.socket, "create_connection", side_effect=turns_on), \
                self.assertRaisesRegex(O.OAuthError, "Não consegui ler"):
            O.fetch_cimd(DOC)
        self.assertEqual(turned_on, [("2606:2800:220:1::1", 443), ("93.184.216.34", 443)])
        with mock.patch.object(O.socket, "create_connection", side_effect=[OSError("sem rota"), "ligado"]) as cc:
            self.assertEqual(O.internet._enable(["2606:2800:220:1::1", "93.184.216.34"], 443, 5), "ligado")
        self.assertEqual(cc.call_args.args, (("93.184.216.34", 443), 5))

    def test_numa_casa_que_sai_por_um_proxy(self):
        """O pedido ia ao IP do cliente na porta do proxy, e nenhuma IA se conectava assim."""
        os.environ["HTTPS_PROXY"] = "http://192.168.0.5:3128"
        with self.ips("93.184.216.34"), mock.patch.object(O.socket, "create_connection", side_effect=OSError("recusou")) as cc, \
                self.assertRaisesRegex(O.OAuthError, "Não consegui ler"):
            O.fetch_cimd(DOC)
        self.assertEqual(cc.call_args.args[0], ("192.168.0.5", 3128))
        with self.ips("192.168.0.10"), self.assertRaisesRegex(O.OAuthError, "não é da internet"):
            O.fetch_cimd(DOC)

    def test_nao_redireciona(self):
        self.assertIsNone(O.internet.NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://outro.com"))


if __name__ == "__main__":
    unittest.main()
