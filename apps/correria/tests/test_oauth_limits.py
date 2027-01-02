"""O login das IAs no conector, no segundo exato: o pedido de dez minutos, o código de cinco, o acesso de uma hora e a renovação de noventa dias; o segredo errado, e quem aparece no registro. Casa inventada (Ana)."""
import base64
import io
import unittest
import unittest.mock as mock
import urllib.parse

from ai import oauth as O
from tests import test_oauth as T

DAY = 86400
DOC = "https://ia.exemplo.com/cliente.json"


class Base(unittest.TestCase):
    client, ask_for = T.TestOAuth.client, T.TestOAuth.ask_for

    def setUp(self):
        T.TestOAuth.setUp(self)
        self.logs, self.saves = [], []
        self.a.log = lambda *x: self.logs.append(" ".join(map(str, x)))
        real = self.a.write
        self.a.write = lambda path, text: self.saves.append(1) or real(path, text)

    def refusal(self, f, *a, **k):
        with self.assertRaises(O.OAuthError) as e:
            f(*a, **k)
        return e.exception

    def approved(self, person=T.ANA, view_only=False, **client):
        """Um pedido aprovado agora: o cliente, o que falta para trocar o código pelo acesso."""
        c = self.client(**client)
        verifier, challenge = T.pkce()
        p = self.ask_for(c["client_id"], challenge)
        self.a.decide(p["id"], True, person, view_only)
        code = urllib.parse.parse_qs(urllib.parse.urlparse(self.a.situation(p["id"])["ir"]).query)["code"][0]
        return c, {"grant_type": "authorization_code", "code": code, "redirect_uri": T.RETURN, "client_id": c["client_id"], "code_verifier": verifier}

    def trade(self, form, authorization=""):
        return self.a.replace(form, authorization)


class TheClock(Base):
    def test_ten_minutes_to_approve(self):
        for after, waiting in ((600, True), (601, False)):
            p = self.ask_for(self.client()["client_id"], T.pkce()[1])
            self.rel.t += after
            self.assertEqual([x["id"] for x in self.a.open_items()], [p["id"]] if waiting else [])
            self.assertEqual(self.a.situation(p["id"])["estado"], "esperando" if waiting else "vencido")
            if waiting:
                self.a.decide(p["id"], True, T.ANA)
            else:
                with self.assertRaises(LookupError):
                    self.a.decide(p["id"], True, T.ANA)

    def test_five_minutes_for_the_code(self):
        for after, good in ((300, True), (301, False)):
            _, form = self.approved()
            self.rel.t += after
            self.a.open_items()  # a limpeza dos vencidos não leva o que ainda vale
            self.assertTrue(self.trade(form)["access_token"]) if good else self.assertEqual(self.refusal(self.trade, form).error, "invalid_grant")

    def test_one_hour_and_ninety_days(self):
        _, form = self.approved()
        tokens = self.trade(form)
        self.assertEqual(tokens["expires_in"], 3600)
        start = self.rel.t
        for after, opens in ((3600, True), (3601, False)):
            self.rel.t = start + after
            self.assertEqual(self.a.connection(tokens["access_token"]) is not None, opens)
        renew = lambda: {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]}  # noqa: E731
        self.rel.t = start + 90 * DAY
        self.assertEqual(len(self.a.connections()), 1)
        tokens, start = self.trade(renew()), self.rel.t
        self.rel.t = start + 90 * DAY + 1
        self.assertEqual((self.a.connections(), self.refusal(self.trade, renew()).error), ([], "invalid_grant"))

    def test_when_the_use_is_written(self):
        """«Usou há pouco» vai para o disco no máximo uma vez por minuto."""
        _, form = self.approved()
        token = self.trade(form)["access_token"]
        self.saves.clear()
        for after, times in ((0, 1), (59, 1), (60, 2), (119, 2), (120, 3)):
            self.rel.t = 1_800_000_000.0 + after
            self.a.connection(token)
            self.assertEqual(len(self.saves), times, after)

    def test_the_last_one_used_first(self):
        for name, used in (("Um", 5), ("Dois", 9), ("Nunca", None)):
            conid = self.trade(self.approved(client_name=name)[1]) and max(self.a._read()["conexoes"], key=lambda k: self.a._read()["conexoes"][k]["nome"] == name)
            d = self.a._read()
            d["conexoes"][conid]["usado"] = used and 1_800_000_000 + used
            self.a._save(d)
        self.assertEqual([(c["nome"], bool(c["usado"])) for c in self.a.connections()], [("Dois", True), ("Um", True), ("Nunca", False)])

    def test_registrations_in_a_minute(self):
        with mock.patch.object(O, "MAX_REGISTRATIONS", 2):
            body = {"client_name": "X", "redirect_uris": [T.RETURN]}
            self.a.record(body, "1.2.3.4")
            self.a.record(body, "1.2.3.4")
            self.rel.t += 59
            self.assertEqual(self.refusal(self.a.record, body, "1.2.3.4").status, 429)
            self.rel.t += 1
            self.a.record(body, "1.2.3.4")


class TheClients(Base):
    def test_the_size_of_an_address(self):
        """Até 500 letras, e de um a cinco endereços de volta."""
        long = lambda n: "https://ia.exemplo.com/" + "x" * (n - 23)  # noqa: E731
        self.assertEqual([(O._uri_ok(long(n)), O._cimd_url(long(n))) for n in (500, 501)], [(True, True), (False, False)])
        self.assertTrue(self.client(redirect_uris=[T.RETURN] * 5))
        for bad in ([T.RETURN] * 6, []):
            self.assertEqual(self.refusal(self.client, redirect_uris=bad).error, "invalid_redirect_uri")

    def test_the_way_back_to_the_computer(self):
        """No próprio computador a porta muda a cada vez; o https não é o mesmo endereço do http."""
        registered = ["http://localhost:1234/volta"]
        self.assertEqual([O._same_redirect(registered, u) for u in ("http://localhost:9999/volta", "https://localhost:9999/volta", "http://localhost:9999/outra", "http://127.0.0.1:1234/volta", "http://exemplo.com/volta")], [True, False, False, False, False])

    def test_the_document_of_a_client(self):
        """Lido de novo depois de um dia, e de no máximo 5 KB; relido, não tira o lugar de outro."""
        self.assertEqual((O.CIMD_VALID, O.CIMD_MAX), (86400, 5120))
        read = []
        self.a._read_cimd = lambda url: read.append(url) or {"nome": "IA", "redirect_uris": [T.RETURN], "cimd": True, "criado": self.rel.t, "lido": self.rel.t}
        with mock.patch.object(O, "MAX_CLIENTS", 2):
            self.client(client_name="Outra")
            self.rel.t += 1
            self.a._client(DOC)
            for after, times in ((DAY - 1, 1), (DAY, 2)):
                self.rel.t = 1_800_000_001.0 + after
                self.a._client(DOC)
                self.assertEqual(len(read), times)
            self.assertEqual(sorted(c["nome"] for c in self.a._read()["clientes"].values()), ["IA", "Outra"])

    def test_how_big_the_document_may_be(self):
        answer = lambda n: mock.Mock(open=lambda request, timeout: io.BytesIO(b"x" * n))  # noqa: E731
        for n in (5120, 5121):
            with mock.patch.object(O.urllib.request, "build_opener", lambda *a, n=n: answer(n)), \
                    mock.patch.object(O.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("1.1.1.1", 443))]):
                if n == 5120:
                    self.assertEqual(len(O.fetch_cimd(DOC)), 5120)
                else:
                    self.assertIn("grande demais", self.refusal(O.fetch_cimd, DOC).description)


class TheSecret(Base):
    def confidential(self, **form):
        """O cliente que tem um segredo e o que falta para entrar; None tira o campo."""
        c, mine = self.approved(token_endpoint_auth_method="client_secret_post")
        return c, {k: v for k, v in {**mine, **form}.items() if v is not None}

    def test_the_wrong_secret(self):
        """Quem se registrou com um segredo precisa mandar o certo, também sem dizer quem é."""
        for form in ({"client_secret": "errado"}, {"client_secret": "errado", "client_id": None}, {"client_id": None}, {}):
            self.assertEqual(self.refusal(self.trade, self.confidential(**form)[1]).status, 401, form)

    def test_a_secret_nobody_gave(self):
        _, form = self.approved()
        self.assertEqual(self.refusal(self.trade, {**form, "client_secret": "inventado"}).status, 401)

    def test_in_the_header(self):
        """No cabeçalho Basic: quem é e o segredo; sem o nome nele, vale o do formulário."""
        basic = lambda user, secret: "Basic " + base64.b64encode(f"{user}:{secret}".encode()).decode()  # noqa: E731
        c, form = self.confidential(client_id=None)
        self.assertTrue(self.trade(form, basic(urllib.parse.quote(c["client_id"]), c["client_secret"]))["access_token"])
        c, form = self.confidential()
        self.assertTrue(self.trade(form, basic("", c["client_secret"]))["access_token"])
        _, form = self.approved()
        self.assertEqual(self.refusal(self.trade, form, basic("outro", "x")).description, "Cliente desconhecido.")


class TheWords(Base):
    def test_who_approved(self):
        """O registro diz quem aprovou e se é só para ver; sem nome, «alguém»."""
        for person, view, says, connected in ((T.ANA, False, "Claude aprovado por Ana", "(Ana)"), (T.ANA, True, "Claude aprovado por Ana, só ver", "(Ana)"), ({"id": "x"}, False, "Claude aprovado por alguém", "(sem pessoa)"), (None, False, "Claude aprovado por alguém", "(sem pessoa)")):
            self.logs.clear()
            self.trade(self.approved(person, view)[1])
            _, approved, entered = self.logs
            self.assertIn(says, approved)
            self.assertEqual(", só ver" in approved, view)
            self.assertTrue(entered.endswith("Claude conectado " + connected), entered)
        p = self.ask_for(self.client()["client_id"], T.pkce()[1])
        self.a.decide(p["id"], False, T.ANA, True)
        self.assertIn("Claude recusado por Ana", self.logs[-1])
        self.assertNotIn("só ver", self.logs[-1])

    def test_the_state_comes_back(self):
        """O que a IA mandou para reconhecer a volta volta com o erro; sem ele, nada é inventado."""
        cid = self.client()["client_id"]
        back = lambda **k: urllib.parse.parse_qs(urllib.parse.urlparse(self.refusal(self.ask_for, cid, "curto", **k).go_to).query)  # noqa: E731
        self.assertEqual((back()["state"], "state" in back(state="")), (["xyz"], False))

    def test_the_four_numbers(self):
        for n, code in ((0, "1000"), (8999, "9999")):
            with mock.patch.object(O.secrets, "randbelow", lambda most: n if most == 9000 else 0):
                self.assertEqual(self.ask_for(self.client()["client_id"], T.pkce()[1])["codigo"], code)
