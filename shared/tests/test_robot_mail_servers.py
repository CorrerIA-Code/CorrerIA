"""A conferência semanal dos servidores de e-mail: a lista do Thunderbird e a resposta de cada servidor, de mentira. O provedor é inventado."""
import contextlib
import imaplib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import mail_servers  # noqa: E402
import update  # noqa: E402

MOON = {"nome": "Lua", "dominios": ["lua.exemplo.com.br"], "servidor": "imap.lua.exemplo.com.br", "porta": 993, "senha": "app", "thunderbird": "lua.exemplo.com.br"}
LISTED = """<clientConfig><emailProvider id="lua.exemplo.com.br"><domain>lua.exemplo.com.br</domain>
<incomingServer type="pop3"><hostname>pop.lua.exemplo.com.br</hostname><port>995</port><socketType>SSL</socketType><authentication>password-cleartext</authentication></incomingServer>
<incomingServer type="imap"><hostname>{host}</hostname><port>993</port><socketType>SSL</socketType><authentication>OAuth2</authentication>{password}</incomingServer>
<incomingServer type="imap"><hostname>velho.lua.exemplo.com.br</hostname><port>143</port><socketType>plain</socketType></incomingServer></emailProvider></clientConfig>"""


class MailServersTest(unittest.TestCase):
    def setUp(self):
        self.host, self.password, self.accepts, self.asked = MOON["servidor"], "<authentication>password-cleartext</authentication>", True, []

    def get(self, url, limit=0):
        self.asked.append(url)
        return LISTED.format(host=self.host, password=self.password).encode()

    def ask(self, server, port):
        self.asked.append((server, port))
        if isinstance(self.accepts, Exception):
            raise self.accepts
        return self.accepts

    def run_it(self, row=None, due=lambda name: True, get=None):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "mail-servers.json"), json.dumps({"data": {"provedores": [row or MOON]}}))
            return update.run_mail_servers(folder, "2026-12-30", True, due, lambda r: mail_servers.compare(r, get or self.get, self.ask))[:2]

    def test_everything_as_the_table_says(self):
        self.assertEqual(self.run_it(), ([], []))
        self.assertEqual(self.asked, [("imap.lua.exemplo.com.br", 993), "https://raw.githubusercontent.com/thunderbird/autoconfig/master/ispdb/lua.exemplo.com.br.xml"])
        self.assertEqual(self.run_it(due=lambda name: False), ([], []), "não é a vez dele")

    def test_what_changed_becomes_one_issue(self):
        for change, said in ((lambda: setattr(self, "host", "caixa.lua.exemplo.com.br"), "o Thunderbird usa caixa.lua.exemplo.com.br, porta 993, e a tabela diz imap.lua.exemplo.com.br, porta 993"),
                             (lambda: setattr(self, "password", ""), "na lista do Thunderbird, imap.lua.exemplo.com.br não aceita mais senha"), (lambda: setattr(self, "accepts", False), "imap.lua.exemplo.com.br não aceita mais senha")):
            self.setUp()
            change()
            with self.subTest(said):
                found, failed = self.run_it()
                self.assertEqual((len(found), found[0]["title"], failed), (1, "E-mail do Lua: mudou", []))
                self.assertIn(said, found[0]["body"])
                self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"], "o mesmo problema, a mesma issue")

    def test_the_provider_that_took_no_password_and_takes_it_again(self):
        found = self.run_it({**MOON, "senha": "nao"})[0]
        self.assertIn("voltou a aceitar", found[0]["body"])
        self.accepts, self.password = False, ""
        self.assertEqual(self.run_it({**MOON, "senha": "nao"}), ([], []))

    def test_a_file_of_another_shape(self):
        self.assertIn("não achei o servidor", self.run_it(get=lambda url, limit: b"<html>")[0][0]["body"])

    def test_a_server_that_did_not_answer_waits(self):
        self.accepts = fetch.FetchError("o servidor não respondeu (TimeoutError)")
        self.assertEqual(self.run_it(), ([], ["E-mail do Lua: o servidor não respondeu (TimeoutError)"]))

    def test_the_question_to_the_server(self):
        class Server:
            def __init__(self, *offers):
                self.capabilities = offers

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass
        for offers, yes in ((("IMAP4REV1", "AUTH=PLAIN"), True), (("IMAP4REV1",), True), (("IMAP4REV1", "AUTH=XOAUTH2", "LOGINDISABLED"), False), (("LOGINDISABLED", "AUTH=PLAIN"), True)):
            self.assertIs(mail_servers.takes_password("x", 993, lambda offers=offers: Server(*offers)), yes, offers)
        tries = []

        def offline():
            tries.append(1)
            raise imaplib.IMAP4.abort("caiu")
        with self.assertRaisesRegex(fetch.FetchError, "não respondeu"):
            mail_servers.takes_password("x", 993, offline)
        self.assertEqual(len(tries), 3)

    def test_every_provider_of_the_real_table_has_a_reading(self):
        folder = os.path.join(ROOT, "shared", "tables")
        pages = update.sources(folder)
        for row in update.mail_providers(folder):
            self.assertEqual(pages[mail_servers.reading(row)], (f"https://{row['servidor']}", ("mail-servers",)))


if __name__ == "__main__":
    unittest.main()
