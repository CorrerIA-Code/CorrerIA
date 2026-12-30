"""As faturas por e-mail sem o Home Assistant (mailbox.py): a conta digitada na tela, a caixa de entrada aberta só para ler, o que chegou, o
Procurar faturas agora e o PDF. O servidor IMAP é de mentira; os e-mails, as senhas e as faturas, inventados."""
import imaplib
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
import unittest.mock as mock

from tests import test_emails as T
from tests.fake_imap import FakeImap, message

S = T.S
from integrations import mailbox as C  # noqa: E402

PASSWORD = "abcd efgh ijkl mnop"


class Fake(unittest.TestCase):
    def setUp(self):
        self.imap = FakeImap()
        self.addCleanup(self.imap.close)
        self.log = []

    def connect(self, server):
        self.server = server
        return imaplib.IMAP4("127.0.0.1", self.imap.port, timeout=5)

    def speakers(self, file):
        def write(t):
            with open(file, "w", encoding="utf-8") as f:
                f.write(t)
        return C.Mailboxes(file, write, lambda *a: self.log.append(" ".join(map(str, a))), self.connect)


class TestBoxes(Fake):
    def setUp(self):
        super().setUp()
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.file = os.path.join(d.name, "caixa_email.json")
        self.x = self.speakers(self.file)

    def enable(self, **k):
        return self.x.enable(dict({"email": "Ana@Exemplo.com", "senha": PASSWORD, "servidor": "imap.exemplo.com"}, **k))

    def test_liga_e_a_tela_nao_ve_a_senha(self):
        self.imap.box = {3: message(), 9: message()}
        cid = self.enable()
        self.assertEqual(self.x.public_item(), [{"id": cid, "nome": "ana@exemplo.com", "ok": True, "recusada": False, "servidor": "imap.exemplo.com", "erro": ""}])
        c = self.x.account(cid)
        self.assertEqual((c["senha"], c["servidor"], c["ultimo"], c["validade"]), ("abcdefghijklmnop", "imap.exemplo.com", 9, 7), "a senha do Google sem os espaços; começa do mais novo")
        self.assertTrue(self.x.has(cid) and not self.x.has("imap-ana") and not self.x.has(None))
        self.imap.password = "outra senha"
        self.assertEqual(self.enable(senha="outra senha", servidor=""), cid, "o mesmo e-mail troca a senha, no servidor de antes")
        self.assertEqual(len(self.x.accounts()), 1)
        self.x.remove(cid)
        self.assertEqual(self.x.public_item(), [])
        with self.assertRaisesRegex(C.Err, "não está mais aqui"):
            self.x.remove(cid)

    def test_o_servidor_dos_conhecidos(self):
        self.imap.email = "ana@gmail.com"
        self.enable(email="ana@gmail.com", servidor="")
        self.assertEqual(self.server, "imap.gmail.com")

    def test_o_que_nao_vale(self):
        for k, sentence in (({"email": "ana"}, "Escreva o e-mail inteiro"), ({"email": "ana@hotmail.com", "servidor": ""}, "O Outlook não deixa o GerencIA entrar com senha"), ({"email": "ana@outlook.com.br", "servidor": "outlook.office365.com"}, "como o Gmail, e ligue"),
                         ({"senha": " "}, "Cole a senha de app"), ({"email": "ana@terra.com.br", "servidor": "", "senha": ""}, "Escreva a senha do e-mail"), ({"servidor": ""}, "Escreva o servidor IMAP"), ({"servidor": "http://x"}, "Escreva o servidor IMAP"),
                         ({"senha": "errada"}, "não foi aceito"), ({"senha": "não"}, "não foi aceito")):
            with self.assertRaisesRegex(C.Err, sentence):
                self.enable(**k)
        self.imap.no_box = True
        with self.assertRaisesRegex(C.Err, "não deixou abrir a caixa"):
            self.enable()
        self.imap.no_box, self.imap.fall_in = False, "LOGIN"
        with self.assertRaisesRegex(C.Err, "parou de responder"):
            self.enable()
        self.assertEqual(self.x.accounts(), [], "nada disso se guarda")
        self.imap.fall_in = ""
        with mock.patch.object(C, "MAX_ACCOUNTS", 0), self.assertRaisesRegex(C.Err, "São até 0 contas"):
            self.enable()
        with self.assertRaisesRegex(C.Err, "Não consegui abrir o servidor imap.exemplo.invalid"), mock.patch.object(C.imaplib, "IMAP4_SSL", side_effect=OSError):
            C.Folder({"servidor": "imap.exemplo.invalid", "email": "a", "senha": "b"}, C._connect)

    def test_so_o_que_chegou_e_so_com_pdf(self):
        self.imap.box = {1: message(pdf=b"%PDF-1")}
        cid, came = self.enable(), []
        self.assertEqual(self.x.look_at(cid, came.append), 0, "o de antes de ligar não conta")
        self.imap.box.update({4: message(), 6: message(src="=?UTF-8?Q?L=C3=BAcia?= <lucia@exemplo.com>", subject="=?UTF-8?B?Q29icmFuw6dh?=", pdf=b"%PDF-6", data="", kind="octet-stream"),
                                8: message(pdf=b"%PDF-8", file="fatura de março.pdf")})
        self.assertEqual(self.x.look_at(cid, came.append), 2)
        self.assertEqual([(e["uid"], e["sender"], e["subject"], e["date"]) for e in came],
                         [("6", "Lúcia <lucia@exemplo.com>", "Cobrança", ""), ("8", "Banco Azul <fatura@bancoazul.com.br>", "Sua fatura de novembro", "2026-11-07T08:30:00-03:00")])
        self.assertEqual(T.E.pdf_attachment(came[1]["parts"]), ("2", "fatura de março.pdf"))
        self.assertEqual(self.x.part(cid, "8", "2"), b"%PDF-8")
        self.assertEqual(self.x.look_at(cid, came.append), 0)
        self.assertFalse([p for p in self.imap.requests if p.startswith(("SELECT", "UID STORE", "STORE")) or "BODY[" in p], "nada muda na caixa")
        self.assertEqual([p for p in self.imap.requests if p.startswith("UID FETCH 4")], ["UID FETCH 4 (RFC822.SIZE BODYSTRUCTURE)"], "o sem PDF nem é baixado")
        with mock.patch.object(C, "MAX_BYTES", 10):
            self.imap.box[9] = message(pdf=b"%PDF-9")
            self.assertEqual(self.x.look_at(cid, came.append), 0, "grande demais")
        for part, uid in (("9", "8"), ("1", "77")):
            with self.assertRaisesRegex(C.Err, "não está mais na caixa"):
                self.x.part(cid, uid, part)
        self.assertTrue(self.x.public_item()[0]["ok"], "o e-mail que saiu não é problema da conta")
        with self.assertRaisesRegex(C.Err, "não está mais ligada"):
            self.x.part("caixa-0", "8", "2")

    def test_uma_fatura_com_problema_nao_segura_as_outras(self):
        cid = self.enable()
        self.imap.box = {1: message(pdf=b"%PDF-1", subject="segredo"), 2: message(pdf=b"%PDF-2")}
        came = []

        def arrived(ev):
            came.append(ev["uid"])
            if len(came) == 1:
                raise RuntimeError("segredo")
        self.assertEqual(self.x.look_at(cid, arrived), 2)
        self.assertEqual((came, self.x.account(cid)["ultimo"]), (["1", "2"], 2))
        self.assertEqual(self.log, ["E-mail: a fatura que chegou: RuntimeError"], "o registro não leva o assunto")

    def test_a_pasta_que_o_provedor_refez(self):
        self.imap.box = {50: message()}
        cid, came = self.enable(), []
        self.imap.validity, self.imap.box = 8, {1: message(pdf=b"%PDF-1"), 2: message()}
        self.assertEqual(self.x.look_at(cid, came.append), 1, "os números recomeçaram: olha os mais novos")
        self.imap.validity, self.imap.box = 9, {}
        self.assertEqual(self.x.look_at(cid, came.append), 0)
        self.assertEqual((self.x.account(cid)["ultimo"], self.x.account(cid)["validade"]), (0, 9))

    def test_senha_que_deixou_de_valer_para_de_tentar(self):
        cid = self.enable()
        self.imap.password = "trocada"
        self.x.one_lap(lambda: True, None)
        p = self.x.public_item()[0]
        self.assertEqual((p["ok"], p["recusada"], p["erro"]), (False, True, "O e-mail ou a senha não foi aceito. Se o provedor tiver senha de app, crie uma e use aqui. Se não, use a senha do e-mail."))
        n = len(self.imap.requests)
        self.x.one_lap(lambda: True, None)
        with self.assertRaisesRegex(C.Err, "não foi aceito"):
            self.x.newest_items(cid, 30)
        self.assertEqual(len(self.imap.requests), n, "não insiste com a senha errada")
        self.imap.box = {5: message(pdf=b"%PDF-5")}
        self.enable(senha="trocada")
        came = []
        self.x.one_lap(lambda: True, came.append)
        self.assertEqual(([e["uid"] for e in came], self.x.public_item()[0]["ok"]), (["5"], True), "o que chegou enquanto isso vem")
        self.assertNotIn("trocada", " ".join(self.log))

    def test_fora_do_ar_volta_sozinho(self):
        cid = self.enable()
        self.imap.fall_in = "UID SEARCH"
        self.x.one_lap(lambda: True, None)
        self.assertIn("parou de responder", self.x.public_item()[0]["erro"])
        self.imap.fall_in = ""
        self.x.one_lap(lambda: True, None)
        self.assertEqual(self.x.public_item()[0]["erro"], "")
        n = len(self.imap.requests)
        self.x.one_lap(lambda: False, None)
        self.x.one_lap(lambda: 1 / 0, None)
        self.assertEqual(len(self.imap.requests), n, "desligada, nem abre")
        with mock.patch.object(self.x, "look_at", side_effect=RuntimeError("x")):
            self.x.one_lap(lambda: True, None)
        self.assertEqual(self.log[-1], "E-mail: a caixa de entrada: RuntimeError")
        self.assertIsNone(self.x._do_change("caixa-0", ultimo=1), cid)

    def test_a_volta_e_o_acordar(self):
        self.enable()
        laps, ev = [], threading.Event()

        def is_enabled():
            laps.append(1)
            ev.set()
            return False
        self.x.begin(is_enabled, None, waits=60)
        self.assertTrue(ev.wait(5))
        self.x.begin(is_enabled, None)
        ev.clear()
        self.x.wake_up()
        self.assertTrue(ev.wait(5), "acorda sem esperar")

    def test_arquivo_estragado_e_cabecalho_estranho(self):
        for t in ("{", "[]", '{"contas": [1, {"id": "caixa-1"}]}'):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(t)
            self.assertEqual(self.x.accounts(), [])
        self.assertEqual(C._text("=?nao-existe?Q?x?="), "=?nao-existe?Q?x?=")
        self.assertEqual(C._text(None), "")


class InServer(Fake, T.WithServer):
    def setUp(self):
        Fake.setUp(self)
        T.WithServer.setUp(self)
        if os.path.exists(S.MAILBOXES.file):
            os.remove(S.MAILBOXES.file)
        S.MAILBOXES.errors.clear()
        p = mock.patch.object(S.MAILBOXES, "connect", self.connect)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lambda: os.path.exists(S.MAILBOXES.file) and os.remove(S.MAILBOXES.file))

    def test_da_caixa_ate_a_conferencia(self):
        pdf = T.file("fatura-azul.pdf")
        r = S.box_change({"email": "ana@exemplo.com", "senha": PASSWORD, "servidor": "imap.exemplo.com"})
        cid = r["caixas"][0]["id"]
        self.assertNotIn("abcdefgh", json.dumps(r))
        if sys.platform != "win32":
            self.assertEqual(stat.S_IMODE(os.stat(S.MAILBOXES.file).st_mode), 0o600)
        self.imap.box = {2: message(pdf=pdf), 3: message(src="Loja <oi@loja.com>", subject="Catálogo", pdf=pdf)}
        S.MAILBOXES.one_lap(S._email_enabled, S.email_arrived)
        self.assertEqual({x["uid"]: x["estado"] for x in self.items()}, {"2": "conferir", "3": "fora"})
        self.assertEqual(self.requests, [], "nada passa pelo Home Assistant")
        other = next(x["id"] for x in self.items() if x["uid"] == "3")
        self.assertEqual(S.email_read(other)["estado"], "conferir", "o Ler do que não parecia fatura")
        S.box_change({"tirar": cid})
        self.assertEqual(S.emails_state()["caixas"], [])
        self.adjust(email=False)
        self.assertEqual(S.emails_state()["caixas"], [])

    def test_procurar_faturas_agora(self):
        S.box_change({"email": "ana@exemplo.com", "senha": PASSWORD, "servidor": "imap.exemplo.com"})
        self.imap.box = {1: message(pdf=T.file("fatura-azul.pdf")), 2: message(), 3: message(src="Loja <oi@loja.com>", subject="Catálogo", pdf=b"%PDF-3")}
        with mock.patch.object(S, "imap_accounts", lambda force=False: None):
            S.email_search()
            self.assertTrue(T.wait(lambda: not S.SEARCH["rodando"], s=60))
        self.assertEqual({k: S.SEARCH[k] for k in ("vistos", "pdfs", "achados", "erro")}, {"vistos": 3, "pdfs": 2, "achados": 1, "erro": ""})
        S.box_change({"tirar": S.MAILBOXES.accounts()[0]["id"]})
        with mock.patch.object(S, "imap_accounts", lambda force=False: None), self.assertRaisesRegex(ValueError, "Nenhuma conta de e-mail funcionando"):
            S.email_search()


class OsDoisArquivos(unittest.TestCase):
    def test_as_contas_dos_dois_ficam_e_a_repetida_e_a_ultima(self):
        """O caixa_email.json e o que umas versões gravaram com o nome errado (misnamed_files.py)."""
        old = {"contas": [{"id": "caixa-1", "email": "ana@exemplo.com", "senha": "antiga"}, {"id": "caixa-2", "email": "beto@exemplo.com", "senha": "b"}]}
        new = {"contas": [{"id": "caixa-3", "email": "ana@exemplo.com", "senha": "nova"}]}
        self.assertEqual([(c["id"], c["senha"]) for c in C.join_accounts(old, new)["contas"]], [("caixa-2", "b"), ("caixa-3", "nova")])
        self.assertEqual(C.join_accounts({}, new), new)

if __name__ == "__main__":
    unittest.main()
