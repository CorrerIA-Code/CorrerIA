"""O Gemini Notebook, no limite: o acesso que vence, a espera entre os envios, a lista em várias páginas, o arquivo do tamanho exato e o que há de novo na API. Google de mentira, sem rede."""
import io
import json
import os
import unittest
import unittest.mock as mock
import urllib.error
import urllib.parse
from datetime import date

from integrations import notebook as N
from tests.base import temp_folder

NOW = 1_800_000_000.0
MB = 1048576


class Base(unittest.TestCase):
    def setUp(self):
        self.time, self.slept, self.asked, self.logs, self.answers = [NOW], [], [], [], {}
        self.share = temp_folder()
        self.n = N.Notebook(os.path.join(temp_folder(), "notebook.json"), self.share, log=lambda *a: self.logs.append(" ".join(map(str, a))), open_=self.open, now=lambda: self.time[0], snooze=self.sleep,
                            api="http://api", upload="http://upload", token="http://token", discovery="http://novidades")
        self.kept = {"client_id": "id-inventado", "client_secret": "segredo", "refresh_token": "renova", "access_token": "acesso", "expira": NOW + 9999, "notebook": {"id": "nb1", "nome": "Casa"}}
        self.n.write(dict(self.kept))

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.time[0] += seconds

    def open(self, req, timeout):
        """A resposta pelo pedaço do endereço: um dict, um número (o erro) ou (número, o corpo)."""
        body = urllib.parse.parse_qs(req.data.decode()) if req.full_url.startswith("http://token") else req.data
        self.asked.append((req.get_method(), req.full_url, body, req.headers.get("Authorization")))
        a = next(v for k, v in self.answers.items() if k in req.full_url)
        a = a.pop(0) if isinstance(a, list) else a
        if isinstance(a, (int, tuple)):
            code, says = a if isinstance(a, tuple) else (a, {})
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(json.dumps(says).encode()))
        return io.BytesIO(json.dumps(a).encode())

    def refusal(self, f, *a, **k):
        with self.assertRaises(N.NotebookError) as e:
            f(*a, **k)
        return str(e.exception)


class TheLogin(Base):
    def test_the_access_until_the_second(self):
        """Vale até um minuto antes da hora que o Google disse; sem ela, uma hora."""
        for said, lasts in (({"access_token": "novo", "expires_in": 600}, 540), ({"access_token": "novo"}, 3540)):
            self.answers = {"http://token": said}
            self.time[0] = NOW
            self.n.write({**self.kept, "expira": NOW})
            self.asked.clear()
            self.assertEqual((self.n._access(), self.n.read()["expira"]), ("novo", NOW + lasts))
            for after, times in ((lasts - 1, 1), (lasts, 2)):
                self.time[0] = NOW + after
                self.n._access()
                self.assertEqual(len(self.asked), times)
            self.assertEqual(self.n.read()["expira"], NOW + lasts + lasts)

    def test_the_end_of_the_login(self):
        for said, token, lasts in (({"refresh_token": "r", "access_token": "a", "expires_in": 600}, "a", 540), ({"refresh_token": "r"}, "", 3540)):
            self.answers = {"http://token": said}
            self.n.complete_login("codigo-inventado-123")
            d = self.n.read()
            self.assertEqual((d["refresh_token"], d["access_token"], d["expira"]), ("r", token, NOW + lasts))

    def test_another_client(self):
        """Trocar o ID desfaz o login de antes; mudar só o segredo, não."""
        first, other = ("123-abc.apps.googleusercontent.com", "456-def.apps.googleusercontent.com")
        with mock.patch.object(N, "check_client", lambda i, s: (i, s)):
            self.n.write({**self.kept, "client_id": first})
            self.n.save_client(first, "outro-segredo")
            self.assertTrue(self.n.is_connected())
            self.n.save_client(other, "outro-segredo")
            self.assertFalse(self.n.is_connected())

    def test_what_the_login_says(self):
        for error, says in (("invalid_grant", "venceu ou foi tirado"), ("invalid_client", "não reconheceu o cliente"), ("outro", "recusou o login (400)")):
            self.answers = {"http://token": (400, {"error": error})}
            self.assertIn(says, self.refusal(self.n._token, {}))

    def test_the_end_of_a_secret(self):
        self.assertEqual([N.end(s) for s in ("", None, "1234567", "12345678", "123456789")], ["", "", "••••", "••••5678", "••••6789"])
        self.n.do_change(erro="caiu")
        self.assertEqual(self.n.public_item()["erro"], "caiu")


class TheRequests(Base):
    def test_when_google_asks_to_wait(self):
        """Três tentativas, com 5 e 10 segundos entre elas."""
        self.answers = {"http://api": 429}
        self.assertIn("pediu para esperar", self.refusal(self.n._ask_for, "GET", "http://api/x"))
        self.assertEqual((len(self.asked), self.slept), (3, [5, 10]))

    def test_what_each_refusal_says(self):
        no_account = {"error": {"message": "Account not found"}}
        for answer, says in (((404, no_account), "Abra o notebook.google.com"), (404, "não foi achado"), ((400, no_account), "O Google recusou"), (405, "O Google recusou"), (401, "entre com o Google de novo"), (402, "O Google recusou")):
            self.n.write(dict(self.kept))
            self.answers = {"http://api": answer}
            self.assertIn(says, self.refusal(self.n._ask_for, "GET", "http://api/x"))
            self.assertEqual(self.n.read()["access_token"], "" if answer == 401 else "acesso", answer)

    def test_the_lists_in_pages(self):
        """Cada página pede a seguinte; a linha torta e a que está saindo não contam."""
        self.answers = {"http://api": [{"notebooks": [5, {"name": "notebooks/a", "displayName": "Casa"}, {"displayName": "sem nome dele"}], "nextPageToken": "p2"}, {"notebooks": [{"name": "notebooks/b", "display_name": "Obra"}, {"name": "notebooks/c"}]}]}
        self.assertEqual(self.n.notebooks(), [{"id": "a", "nome": "Casa"}, {"id": "b", "nome": "Obra"}, {"id": "c", "nome": "Sem nome"}])
        self.assertIn("pageToken=p2", self.asked[1][1])
        self.answers = {"http://api": [{"sources": [5, {"state": "ACTIVE"}, {"state": "DELETING"}], "nextPageToken": "p2"}, {"sources": [{"state": "FAILED"}, {}]}]}
        self.n.count_sources()
        self.assertEqual(self.n.read()["fontes"], 3)

    def test_the_name_google_gave(self):
        for said, name in (({"displayName": "A"}, "A"), ({"display_name": "B"}, "B"), ({}, "Casa")):
            self.answers = {"http://api": {"name": "notebooks/x", **said}}
            self.assertEqual(self.n.create_notebook("Casa"), {"id": "x", "nome": name})


class TheSending(Base):
    def test_so_many_in_a_minute(self):
        """Com a conta do minuto cheia, espera até a primeira sair dela: sessenta segundos depois."""
        with mock.patch.object(N.tables, "service_limit", lambda *a: 2):
            self.n._turn()
            self.time[0] += 10
            self.n._turn()
            self.time[0] += 20
            self.n._turn()
        self.assertEqual((self.slept, self.n._created), ([30], [NOW + 10, NOW + 60]))

    def test_how_long_it_waits_for_the_reading(self):
        """Um segundo na primeira vez, e um a mais em cada uma, até dez."""
        self.answers = {"http://api": {"state": "PROCESSING"}}
        self.assertEqual(self.n._wait("nb1", "s1", times=12), "PROCESSING")
        self.assertEqual(self.slept, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10])

    def limit(self, **k):
        real = N.tables.service_limit
        p = mock.patch.object(N.tables, "service_limit", lambda service, name: k.get(name, real(service, name)))
        p.start()
        self.addCleanup(p.stop)

    def test_the_exact_size(self):
        """O arquivo de 1 MB certo vai; com uma letra a mais, a frase diz o máximo."""
        self.limit(arquivo_mb=1, texto_bytes=1_500_000)
        self.answers = {"http://upload": {}}
        self.assertEqual(self.n.do_send("Foto", b"x" * MB, "image/png")["estado"], "enviado")
        self.assertIn("passa de 1 MB", self.refusal(self.n.do_send, "Foto", b"x" * (MB + 1), "image/png"))
        self.assertIn("passa de 1,5 MB", self.refusal(self.n.do_send, "Texto", "x" * 1_500_001))

    def test_the_source_it_made(self):
        """O id da fonte, em qualquer dos dois lugares em que o Google o põe."""
        for k, (said, i) in enumerate((({"name": "notebooks/nb1/sources/s1"}, "s1"), ({"source": {"name": "notebooks/nb1/sources/s2"}}, "s2"), ({}, ""))):
            self.answers = {"/sources/": {"state": "ACTIVE"}, "http://api": said}
            self.assertEqual(self.n.do_send("Texto", f"oi {'abc'[k]}")["fonte_id"], i)

    def test_the_folder_of_the_modules(self):
        """O arquivo do tamanho certo vai inteiro; o que passa não vai cortado. Cheio, a pasta espera meia hora."""
        self.limit(arquivo_mb=1)
        folder = os.path.join(self.share, "memoria", "notebook", "entrada")
        os.makedirs(folder)
        self.answers = {"http://upload": {}}

        def scan(size):
            with open(os.path.join(folder, "foto.pdf"), "wb") as f:
                f.write(b"x" * size)
            self.asked.clear()
            return self.n.scan(["memoria"]), [len(body) for _, _, body, _ in self.asked]
        self.assertEqual((scan(MB), scan(MB + 1)), ((1, [MB]), (0, [])))
        for after, sent in ((1799, 0), (1800, 1)):
            self.time[0] = NOW
            self.n.do_change(cheio_em=50, cheio_tentou=NOW, hashes={})
            self.time[0] = NOW + after
            self.assertEqual(scan(10)[0], sent)
            os.path.exists(os.path.join(folder, "foto.pdf")) and os.remove(os.path.join(folder, "foto.pdf"))

    def test_what_comes_with_the_file(self):
        file = os.path.join(self.share, "x.json")
        for said, got in (({"titulo": " A  folha ", "app": "memoria", "pedido_em": "2026-11-08"}, {"titulo": "A folha", "app": "memoria", "pedido_em": "2026-11-08"}), ({}, {"titulo": "", "app": "", "pedido_em": ""}), ([1], {})):
            with open(file, "w", encoding="utf-8") as f:
                json.dump(said, f)
            self.assertEqual(N._read_meta(file), got)


class TheNews(Base):
    DOC = {"resources": {"notebooks": {"methods": {"torto": 5, "create": {"id": "notebooks.create"}, "ask": {"id": "notebooks.ask"}, "sem": {}}}}}

    def test_once_a_day(self):
        """Os métodos novos vão ao registro uma vez, e ficam no cartão enquanto não são lidos de novo."""
        self.answers = {"http://novidades": self.DOC}
        for after, times in ((0, 1), (86_399, 1), (86_400, 2)):
            self.time[0] = NOW + after
            self.assertEqual((self.n.discover(), len(self.asked)), (["notebooks.ask"], times))
        self.assertEqual(len([t for t in self.logs if "métodos novos" in t]), 1)
        self.answers = {"http://novidades": 500}
        self.time[0] += 86_400
        self.assertEqual(self.n.discover(), ["notebooks.ask"], "sem resposta, valem os de antes")
        self.answers = {"http://novidades": {}}
        self.assertEqual((self.n.discover(), len([t for t in self.logs if "métodos novos" in t])), ([], 1))

    def test_the_small_sums(self):
        self.assertEqual([N.last_month(date(y, m, 1)) for y, m in ((2026, 1), (2026, 2), (2026, 12))], [(2025, 12), (2026, 1), (2026, 11)])
        self.assertEqual(N.json_to_md(list(range(9)), limit=4).count("\n") + 1, 4)
