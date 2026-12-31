"""O Google Safe Browsing no «É golpe?» (safe_browsing.py): o que sai do computador (só o começo do código), o que a lista responde, o que fica guardado, a
chave e a falta de resposta. O Google é de mentira, com a forma da documentação do v5; os sites são inventados."""
import base64
import hashlib
import unittest
import unittest.mock as mock
import urllib.parse

from integrations import safe_browsing as B
from services import scam_signs
from tests import test_server as TS
from tests.base import FakeServer

S = TS.S
KEY = "AIzaChaveInventadaDoSafeBrowsing1234567"
BAD = "http://entrega-lojaazul.com.br/pagar?x=1"


def code(expression):
    return hashlib.sha256(expression.encode()).digest()


class FakeGoogle(FakeServer):
    def __init__(self, *listed, kind="SOCIAL_ENGINEERING", attributes=()):
        self.listed, self.kind, self.attributes, self.status, self.duration = [code(x) for x in listed], kind, list(attributes), 200, "300s"
        super().__init__({"/hashes:search": self.search})

    def search(self, h, body):
        if self.status != 200:
            return self.status, {"error": {"code": self.status, "message": "x"}}
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
        prefixes = [base64.urlsafe_b64decode(p + "==") for p in q["hashPrefixes"]]
        return 200, {"fullHashes": [{"fullHash": base64.b64encode(c).decode(), "fullHashDetails": [{"threatType": self.kind, **({"attributes": self.attributes} if self.attributes else {})}]}
                                    for c in self.listed if c[:4] in prefixes], "cacheDuration": self.duration}


class Expressions(unittest.TestCase):
    def test_the_examples_of_the_documentation(self):
        for url, wanted in (
                ("http://a.b.com/1/2.html?param=1", {"a.b.com/1/2.html?param=1", "a.b.com/1/2.html", "a.b.com/", "a.b.com/1/", "b.com/1/2.html?param=1", "b.com/1/2.html", "b.com/", "b.com/1/"}),
                ("http://a.b.c.d.e.f.com/1.html", {f"{h}/{p}" for h in ("a.b.c.d.e.f.com", "c.d.e.f.com", "d.e.f.com", "e.f.com", "f.com") for p in ("1.html", "")}),
                ("http://1.2.3.4/1/", {"1.2.3.4/1/", "1.2.3.4/"}),
                ("http://example.co.uk/1", {"example.co.uk/1", "example.co.uk/"})):
            with self.subTest(url):
                self.assertEqual(set(B.expressions(url)), wanted)

    def test_the_same_address_written_in_other_ways(self):
        for url, first in (("HTTP://WWW.Loja.com.br", "www.loja.com.br/"), ("loja.com.br/a//b/../c#fim", "loja.com.br/a/c"), ("http://loja.com.br./%2541", "loja.com.br/A"),
                           ("http://loja.com.br/a b", "loja.com.br/a%20b"), ("http://ana:1@loja.com.br:8080/", "loja.com.br/"), ("http://3221225989/x", "192.0.2.5/x"),
                           ("http://loja.com.br/a/.", "loja.com.br/a/"), ("http://loja.com.br/x\t?q=%25", "loja.com.br/x?q=%25")):
            with self.subTest(url):
                self.assertEqual(B.expressions(url)[0], first)

    def test_never_more_than_thirty(self):
        self.assertEqual(len(B.expressions("http://a.b.c.d.e.f.g.com/1/2/3/4/5/6.html?x=1")), 30)


class Check(unittest.TestCase):
    def use(self, *listed, **more):
        self.google = FakeGoogle(*listed, **more)
        self.addCleanup(self.google.close)
        p = mock.patch.object(B, "API", self.google.url)
        p.start()
        self.addCleanup(p.stop)
        self.logs = []
        return B.Checker(lambda: KEY, lambda *a: self.logs.append(" ".join(map(str, a))))

    def test_listed_with_the_credit_and_nothing_of_the_address_leaves(self):
        checker = self.use("entrega-lojaazul.com.br/")
        bad, facts = checker.lines(f"Sua encomenda foi taxada. Pague em {BAD}")
        self.assertEqual((len(bad), facts), (1, []))
        self.assertIn("entrega-lojaazul․com․br", bad[0])
        self.assertIn("suspeito de golpe", bad[0])
        self.assertTrue(bad[0].endswith("Aviso dado pelo Google: https://developers.google.com/safe-browsing/v4/advisory"), "o crédito que os termos pedem")
        for page, end in (("https://developers.google.com/safe-browsing/v5/advisory", "pelo Google: https://developers.google.com/safe-browsing/v5/advisory"), ("", "Aviso dado pelo Google.")):
            with mock.patch.object(B.tables, "address", {B.ADVISORY: page}.get):
                self.assertTrue(checker.lines(f"Pague em {BAD}")[0][0].endswith(end), page or "a página saiu do ar")
        sent = self.google.requests[0][1]
        self.assertNotIn("lojaazul", sent)
        self.assertNotIn("pagar", sent)
        self.assertEqual({len(p) for p in urllib.parse.parse_qs(sent.split("?")[1])["hashPrefixes"]}, {6}, "4 bytes de cada código")

    def test_not_listed_never_says_it_is_safe(self):
        checker = self.use()
        self.assertEqual(checker.lines("veja https://loja-comum.com.br/x"), ([], ["O link não está na lista de sites suspeitos do Google. Isso não prova que é seguro."]))
        self.assertIn("Os links não estão", checker.lines("https://loja-comum.com.br e https://outra-loja.com.br")[1][0])
        many = " ".join(f"https://loja-{n}.com.br" for n in "abcdef")
        self.assertIn("Só conferi os 5 primeiros links, e eles não estão na lista", checker.lines(many)[1][0], "o sexto não foi conferido")
        self.assertEqual(checker.lines("oi, tudo bem?"), ([], []), "sem link, nada a perguntar")

    def test_a_prefix_alone_is_not_enough(self):
        checker = self.use()
        near = code("loja-comum.com.br/")[:4] + b"x" * 28
        self.google.listed = [near]
        self.assertEqual(checker.check(["https://loja-comum.com.br"]), {})

    def test_unknown_kinds_and_attributes_do_not_count(self):
        for kind, attributes in (("COISA_NOVA", ()), ("MALWARE", ("CANARY",)), ("MALWARE", ("FRAME_ONLY",))):
            with self.subTest(kind=kind, attributes=attributes):
                self.assertEqual(self.use("entrega-lojaazul.com.br/", kind=kind, attributes=attributes).check([BAD]), {})
        self.assertEqual(self.use("entrega-lojaazul.com.br/", kind="MALWARE").check([BAD]), {BAD: "MALWARE"})

    def test_kept_for_as_long_as_google_says(self):
        checker = self.use("entrega-lojaazul.com.br/")
        checker.check([BAD])
        checker.check([BAD])
        self.assertEqual(len(self.google.requests), 1)
        with mock.patch.object(B.time, "time", return_value=B.time.time() + 301):
            self.assertEqual(checker.check([BAD]), {BAD: "SOCIAL_ENGINEERING"})
        self.assertEqual(len(self.google.requests), 2)
        self.google.duration = ""
        checker.kept.clear()
        self.assertEqual((checker.check([BAD]), checker.kept), ({BAD: "SOCIAL_ENGINEERING"}, {}), "sem o tempo, não guarda")

    def test_silent_limit_and_wrong_format(self):
        checker = self.use()
        for status in (500, 429, 403):
            self.google.status = status
            with self.subTest(status):
                self.assertEqual(checker.lines(BAD), ([], ["Não consegui ver agora se o link está na lista de sites suspeitos do Google."]))
        self.google.status, self.google.route_list["/hashes:search"] = 200, (200, "[1]")
        self.assertIn("Não consegui", checker.lines(BAD)[1][0])
        self.assertNotIn(KEY, " ".join(self.logs))
        self.assertNotIn("lojaazul", " ".join(self.logs))
        self.assertEqual(B.Checker(lambda: "", None).lines(BAD), ([], []), "sem a chave, some")

    def test_the_version_that_left_the_air(self):
        """O Google tirou a versão do ar: esta conferência para, a tela diz, e o resto do «É golpe?» continua."""
        checker = self.use("entrega-lojaazul.com.br/")
        for status in (404, 410):
            self.google.status = status
            with self.subTest(status):
                bad, facts = checker.lines(BAD)
                self.assertEqual((bad, checker.is_stopped), ([], True))
                self.assertIn("está parada", facts[0])
        r = scam_signs.check(f"Sua encomenda foi taxada. Pague em {BAD}", lambda site: None, of_list=(bad, facts))
        self.assertIn("está parada", r["texto"])
        self.google.status = 500
        checker.lines(BAD)
        self.assertTrue(checker.is_stopped, "sem resposta não é a volta dela")
        versions = dict(S.tables.OTHERS.data("api-versions"))
        self.addCleanup(B.api_versions.use_table, versions)
        B.api_versions.use_table({**versions, "safe_browsing": "v6"})
        self.assertFalse(checker.is_stopped, "a tabela trouxe a versão nova")
        B.api_versions.use_table(versions)
        self.google.status = 200
        self.assertEqual((len(checker.lines(BAD)[0]), checker.is_stopped), (1, False), "voltou")

    def test_the_version_comes_from_the_table(self):
        self.assertEqual(B.api_versions.address("safe_browsing", "https://safebrowsing.googleapis.com/{v}"), "https://safebrowsing.googleapis.com/v5")

    def test_in_the_answer(self):
        checker = self.use("entrega-lojaazul.com.br/")
        r = scam_signs.check(f"Pague em {BAD}", lambda site: "2013-05-02", of_list=checker.lines(BAD))
        self.assertIn("**1 sinal de golpe**", r["texto"])
        self.assertIn("Não toque no link", r["texto"])


class Key(TS.Base):
    def test_only_a_key_that_works_is_saved_and_only_the_end_comes_back(self):
        google = FakeGoogle()
        self.addCleanup(google.close)
        with mock.patch.object(B, "API", google.url):
            for key, status, says in (("curta", 200, "Cole a chave inteira"), (KEY, 400, "Ative a Safe Browsing API"), (KEY, 429, "acabaram por hoje"), (KEY, 503, "não respondeu"), (KEY, 404, "está parada")):
                google.status = status
                with self.subTest(says), self.assertRaisesRegex(ValueError, says):
                    S.outside_keys.tested({"service": "safe_browsing", "key": key})
            google.status = 200
            S.save_config(S.outside_keys.tested({"service": "safe_browsing", "key": f" {KEY} "}))
        self.assertEqual(S.app_state()["services"]["safe_browsing"], {"key": "••••4567"})
        with mock.patch.object(S.context.SAFE_BROWSING, "gone", "v5"):
            self.assertEqual(S.app_state()["services"]["safe_browsing"], {"key": "••••4567", "stopped": True})
        S.save_config(S.outside_keys.tested({"service": "safe_browsing", "key": ""}))
        self.assertEqual(S.app_state()["services"]["safe_browsing"], {"key": ""})
        with self.assertRaises(ValueError):
            S.outside_keys.tested({"service": "outro", "key": "x"})
        with self.assertRaises(ValueError):
            S.save_config({"safe_browsing_key": "curta"})
        self.assertTrue(S.touches_key({"safe_browsing_key": ""}))

    def test_the_tool_and_the_chat_use_the_list(self):
        S.save_config({"ia_on": False, "safe_browsing_key": KEY})
        google = FakeGoogle("entrega-lojaazul.com.br/")
        self.addCleanup(google.close)
        with mock.patch.object(B, "API", google.url), mock.patch.object(scam_signs, "created_at", return_value=None):
            self.assertIn("está na lista do Google", S.is_scam_text({"mensagem": f"Pague em {BAD}"}))


del TS
