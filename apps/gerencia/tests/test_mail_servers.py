"""O servidor de cada provedor de e-mail, da tabela viva (services/mail_servers.py): o que entra, o que é recusado, o servidor novo sem reiniciar, o que a pessoa escreveu e o
provedor que deixou de aceitar senha. O servidor IMAP é de mentira; os e-mails e as senhas, inventados."""
import copy
import imaplib
import json
import os
import tempfile
import unittest

from tests.base import import_server
from tests.fake_imap import FakeImap

S = import_server()
from data import tables  # noqa: E402
from integrations import mailbox  # noqa: E402
from services import mail_servers  # noqa: E402

TABLE = tables.TABLES.data(mail_servers.TABLE)


def changed(name, **fields):
    """A tabela com um provedor mudado."""
    data = copy.deepcopy(TABLE)
    next(row for row in data["provedores"] if row["nome"] == name).update(fields)
    return data


class CheckTest(unittest.TestCase):
    def test_the_bundled_table(self):
        mail_servers.check_table(TABLE)
        for row in TABLE["provedores"]:
            self.assertEqual(row["porta"], 993, row["nome"])

    def test_a_good_change_enters(self):
        for data in (changed("Gmail", servidor="mail.google.com"), changed("iCloud", servidor="imap.icloud.com", porta=1993), changed("BOL", servidor="imap.uol.com.br"), changed("Gmail", senha="nao"),
                     changed("Terra", novidade="um campo que esta versão não conhece"), {"provedores": [*TABLE["provedores"], {"nome": "Lua", "dominios": ["lua.exemplo.com.br"], "servidor": "imap.lua.exemplo.com.br"}]}):
            mail_servers.check_table(data)

    def test_a_server_of_someone_else_never_enters(self):
        """O e-mail e a senha vão para lá."""
        for name, server in (("Gmail", "imap.exemplo.com"), ("Gmail", "imap.gmail.com.exemplo.com"), ("Gmail", "maugmail.com"), ("UOL", "imap.terra.com.br"), ("Outlook", "imap.gmail.com"), ("Terra", "com.br")):
            with self.subTest(server=server), self.assertRaisesRegex(ValueError, "o servidor"):
                mail_servers.check_table(changed(name, servidor=server))
        with self.assertRaisesRegex(ValueError, "o servidor"):
            mail_servers.check_table(changed("Terra", dominios=["terra.com.br", "gmail.com"]))

    def test_a_wrong_table_does_not_enter(self):
        for fields in ({"nome": ""}, {"nome": " Gmail"}, {"nome": "G" * 31}, {"nome": None}, {"dominios": []}, {"dominios": "gmail.com"}, {"dominios": ["Gmail.com"]}, {"dominios": ["gmail"]}, {"dominios": ["*.com"]},
                       {"servidor": None}, {"servidor": "https://imap.gmail.com"}, {"servidor": "imap.gmail.com:993"}, {"servidor": "127.0.0.1"}, {"porta": 143}, {"porta": 80}, {"porta": "993"}, {"porta": True}, {"porta": 70000},
                       {"senha": "talvez"}, {"ativar": "sim"}, {"pagina": "http://myaccount.google.com/x"}, {"pagina": "https://exemplo.com/senha"}, {"dominios": ["gmail.com", "icloud.com"]}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                mail_servers.check_table(changed("Gmail", **fields))
        for data in (None, [], {}, {"provedores": []}, {"provedores": TABLE["provedores"][:3]}, {"provedores": ["gmail.com"] * 9}, {"provedores": TABLE["provedores"] * 2}):
            with self.assertRaises(ValueError):
                mail_servers.check_table(data)


class FindTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mail_servers.use_table, TABLE)

    def test_the_provider_of_an_email(self):
        for email, server in (("a@gmail.com", "imap.gmail.com"), ("a@Yahoo.com.br", "imap.mail.yahoo.com"), ("a@icloud.com", "imap.mail.me.com"), ("a@exemplo.com", ""), ("", ""), (None, "")):
            self.assertEqual(mail_servers.server_for(email), server)
        for email, no in (("a@outlook.com", True), ("a@hotmail.co.uk", True), ("a@live.nl", True), ("a@msn.com.br", True), ("a@live.exemplo.com", False), ("a@outlook.exemplo.com.br", False), ("a@gmail.com", False)):
            self.assertEqual(mail_servers.refuses_password(email), no, email)

    def test_the_new_table_is_worth_right_away(self):
        mail_servers.use_table(changed("Terra", servidor="caixa.terra.com.br", porta=1993))
        self.assertEqual((mail_servers.server_for("ana@terra.com.br"), mail_servers.port_of("caixa.terra.com.br"), mail_servers.port_of("imap.exemplo.com")), ("caixa.terra.com.br", 1993, 993))

    def test_what_the_person_does_next(self):
        mail_servers.use_table(changed("Gmail", senha="nao"))
        self.assertEqual(mail_servers.no_password_text("ana@gmail.com"), "O Gmail não deixa o GerencIA entrar com senha. Encaminhe as faturas para um e-mail de outro provedor, como o iCloud, e ligue esse e-mail aqui.")
        self.assertIn("Este provedor não deixa o GerencIA entrar com senha.", mail_servers.no_password_text("ana@exemplo.com"))
        self.assertIn("a do próprio e-mail", mail_servers.refused_text("ana@terra.com.br"))
        self.assertIn("a de app, não a da conta", mail_servers.refused_text("ana@icloud.com"))


class AccountTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mail_servers.use_table, TABLE)
        self.imap = FakeImap(email="ana@terra.com.br", password="inventada")
        self.addCleanup(self.imap.close)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file, self.servers, self.log = os.path.join(folder.name, "caixa_email.json"), [], []
        self.boxes = mailbox.Mailboxes(self.file, self.save, lambda *a: self.log.append(" ".join(map(str, a))), self.connect)

    def save(self, text):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write(text)

    def connect(self, server):
        self.servers.append(server)
        return imaplib.IMAP4("127.0.0.1", self.imap.port, timeout=5)

    def turn(self):
        self.boxes.one_lap(lambda: True, None)
        return self.servers[-1]

    def test_the_account_follows_the_table_and_what_the_person_wrote_stays(self):
        account = self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": ""})
        mail_servers.use_table(changed("Terra", servidor="caixa.terra.com.br"))
        self.assertEqual(self.turn(), "caixa.terra.com.br")
        self.assertEqual(self.boxes.public_item()[0]["servidor"], "", "a tela só mostra o que a pessoa escreveu")
        self.assertEqual(self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": "imap.exemplo.com"}), account)
        mail_servers.use_table(TABLE)
        self.assertEqual((self.turn(), self.boxes.public_item()[0]["servidor"]), ("imap.exemplo.com", "imap.exemplo.com"))
        self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": ""})
        self.assertEqual(self.servers[-1], "imap.exemplo.com", "a senha nova não troca o servidor escrito")
        self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": "imap.terra.com.br"})
        self.assertEqual(self.boxes.public_item()[0]["servidor"], "", "de volta ao do provedor")

    def test_the_accounts_from_before_the_table(self):
        self.save(json.dumps({"contas": [{"id": "caixa-1", "email": "ana@terra.com.br", "senha": "inventada", "servidor": "imap.terra.com.br"},
                                         {"id": "caixa-2", "email": "beto@lua.exemplo.com.br", "senha": "inventada", "servidor": "imap.exemplo.com"}]}))
        self.boxes.marcar_proprios()
        self.assertEqual([c["servidor_proprio"] for c in self.boxes.accounts()], [False, True])
        mail_servers.use_table({"provedores": [*changed("Terra", servidor="caixa.terra.com.br")["provedores"], {"nome": "Lua", "dominios": ["lua.exemplo.com.br"], "servidor": "imap.lua.exemplo.com.br"}]})
        self.boxes.marcar_proprios()
        self.turn()
        self.assertEqual(self.servers, ["caixa.terra.com.br", "imap.exemplo.com"])

    def test_the_server_itself_says_it_takes_no_password(self):
        """O provedor parou de aceitar antes de a tabela dizer: a senha nem sai daqui."""
        self.imap.oferece = "IMAP4rev1 AUTH=XOAUTH2 LOGINDISABLED"
        with self.assertRaisesRegex(mailbox.Err, "O Terra não deixa o GerencIA entrar com senha"):
            self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": ""})
        self.assertFalse([x for x in self.imap.requests if x.startswith("LOGIN")])
        self.assertEqual(self.boxes.accounts(), [])

    def test_a_connected_account_whose_provider_stopped(self):
        self.boxes.enable({"email": "ana@terra.com.br", "senha": "inventada", "servidor": ""})
        self.imap.oferece = "IMAP4rev1 AUTH=XOAUTH2 LOGINDISABLED"
        self.turn()
        now = self.boxes.public_item()[0]
        self.assertEqual((now["ok"], now["recusada"]), (False, True))
        self.assertIn("O Terra não deixa o GerencIA entrar com senha", now["erro"])
        self.assertFalse([x for x in self.log if "inventada" in x or "ana@" in x], "nem o e-mail nem a senha no registro")


if __name__ == "__main__":
    unittest.main()
