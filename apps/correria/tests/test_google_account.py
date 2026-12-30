"""CorrerIA 1.169.0: a conta do Google (google_account.py) contra um Google de mentira: o login com o PKCE e o state, a permissão que faltou, o ID e a
chave secreta do Gemini Notebook, o login que venceu, e a frase de cada recusa das APIs. A permissão do Gmail, que a pessoa pode não dar. Nada de
verdade: nenhum token, conta ou e-mail."""
import http.client
import io
import json
import os
import stat
import unittest
import urllib.error
import urllib.parse
import unittest.mock as mock

from tests.base import temp_folder
from tests.fake_google import CID, DISABLED_ONE, EMAIL, GMAIL, READ_GMAIL, SECRET, FakeGoogle, error
from integrations import gov_mailbox  # noqa: E402
from integrations import google_account as G


class Base(unittest.TestCase):
    def setUp(self):
        self.g = FakeGoogle()
        self.addCleanup(self.g.close)
        self.file = os.path.join(temp_folder(self), "google.json")
        self.t, self.naps, self.log = [1_800_000_000.0], [], []
        self.do_nb = ["", ""]
        self.c = G.Account(self.file, lambda: tuple(self.do_nb), log=lambda *a: self.log.append(" ".join(map(str, a))), now=lambda: self.t[0],
                         snooze=self.naps.append, token=self.g.url + "/token")

    def enter(self):
        self.c.save_client(CID, SECRET)
        self.g.enter(self.c)

    def refusal(self, excerpt, f, *a, **k):
        with self.assertRaises(ValueError) as e:
            f(*a, **k)
        self.assertIn(excerpt, str(e.exception))
        return e.exception

    def ask_for(self, method="GET", full_path="/drive/v3/files/x"):
        return self.c.ask_for(method, self.g.url + full_path)


class TestLogin(Base):
    def test_entrar_com_o_pkce_e_nenhum_segredo_na_tela(self):
        self.c.save_client(f"  {CID} ", SECRET)
        url = self.c.login_address()
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
        self.assertTrue(url.startswith("https://accounts.google.com/o/oauth2/v2/auth?"))
        self.assertEqual(q["scope"], "https://www.googleapis.com/auth/drive.file openid email")
        self.assertEqual((q["access_type"], q["prompt"], q["redirect_uri"], q["code_challenge_method"]), ("offline", "consent", "http://127.0.0.1:8765", "S256"))
        self.assertNotIn(self.c.read()["verificador"], url)
        self.c.complete_login(self.g.consent(url))
        p = self.c.public_item()
        self.assertEqual((p["conectado"], p["email"], p["vencido"], p["cliente"], p["do_notebook"]), (True, "a…@exemplo.com", "", "••••tado", False))
        kept = json.dumps(p, ensure_ascii=False)
        for secret in (SECRET, CID, EMAIL, self.g.refresh, self.g.access):
            self.assertNotIn(secret, kept)
        self.assertNotIn("verificador", self.c.read())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)
        self.assertEqual(self.log, [])

    def test_o_id_e_a_chave_do_gemini_notebook(self):
        self.assertEqual(self.c.public_item()["cliente"], "")
        self.refusal("Primeiro o ID", self.c.login_address)
        self.do_nb[:] = [CID, SECRET]
        self.assertEqual((self.c.public_item()["do_notebook"], self.c.public_item()["tem_notebook"]), (True, True))
        self.g.enter(self.c)
        self.do_nb[:] = ["", ""]  # saiu de lá: o login daqui continua
        self.t[0] += 7200
        self.assertEqual(self.c.access(), self.g.access)
        self.assertEqual(self.c.client(), (CID, SECRET, True))
        # sair da conta só esquece o login
        self.c.leave()
        p = self.c.public_item()
        self.assertEqual((p["conectado"], p["email"], p["cliente"], p["do_notebook"]), (False, "", "••••tado", True))
        self.refusal("Entre com o Google em Mais", self.c.access)

    def test_usar_outro_id_no_lugar_do_dele(self):
        self.do_nb[:] = [CID.replace("1234", "9999", 1), SECRET]
        self.c.use_other(True)
        self.assertEqual((self.c.public_item()["cliente"], self.c.public_item()["tem_notebook"]), ("", True))
        self.refusal("Primeiro o ID", self.c.login_address)
        self.c.save_client(CID, SECRET)
        self.assertEqual(self.c.client(), (CID, SECRET, False))
        self.c.use_other(False)
        self.assertEqual(self.c.client()[2], True)
        # com o login feito pelo ID de lá, voltar a ele não tira o login
        self.do_nb[:] = [CID, SECRET]
        self.g.enter(self.c)
        self.c.use_other(True)
        self.c.use_other(False)
        self.assertTrue(self.c.is_connected())

    def test_outro_id_tira_o_login_de_antes(self):
        self.enter()
        self.c.save_client(CID, SECRET)
        self.assertTrue(self.c.is_connected())
        self.c.save_client(CID.replace("1234", "9999", 1), SECRET)
        self.assertFalse(self.c.is_connected())
        self.refusal("termina em .apps.googleusercontent.com", self.c.save_client, "x", SECRET)
        self.refusal("chave secreta do cliente não parece certa", self.c.save_client, CID, "x")

    def test_os_enderecos_que_nao_servem(self):
        self.c.save_client(CID, SECRET)
        bom = self.g.consent(self.c.login_address())
        for bad in ("", None, "codigo-bom", "http://127.0.0.1:8765/?state=x"):
            self.refusal("Cole o endereço inteiro", self.c.complete_login, bad)
        self.refusal("de um login antigo", self.c.complete_login, bom.replace("state=", "state=x"))
        state = self.c.read()["estado"]
        self.refusal("não deu a permissão", self.c.complete_login, f"http://127.0.0.1:8765/?error=access_denied&state={state}")
        self.refusal("de um login antigo", self.c.complete_login, "http://127.0.0.1:8765/?error=access_denied")
        self.refusal("já foi usado ou venceu", self.c.complete_login, bom.replace("codigo-bom", "codigo-velho"))
        self.assertFalse(self.c.public_item()["vencido"])
        self.c.complete_login(bom)
        self.assertTrue(self.c.is_connected())
        self.refusal("de um login antigo", self.c.complete_login, bom)  # vale uma vez só

    def test_sem_o_id_no_meio_do_login(self):
        self.do_nb[:] = [CID, SECRET]
        bom = self.g.consent(self.c.login_address())
        self.do_nb[:] = ["", ""]
        self.refusal("Primeiro o ID", self.c.complete_login, bom)

    def test_a_permissao_que_faltou(self):
        self.c.save_client(CID, SECRET)
        correct = self.g.scopes
        self.g.scopes = "openid https://www.googleapis.com/auth/userinfo.email"
        self.refusal("Faltou a permissão de criar planilhas", self.g.enter, self.c)
        self.g.scopes = "openid https://www.googleapis.com/auth/drive.file"
        self.refusal("Faltou a permissão de ver o seu e-mail", self.g.enter, self.c)
        self.assertFalse(self.c.is_connected())
        self.g.scopes = correct
        self.g.refresh = ""
        self.refusal("não mandou o acesso duradouro", self.g.enter, self.c)
        self.g.refresh, self.g.scopes = "rt-inventado-2", ""  # sem o scope na resposta, é o que foi pedido
        self.g.enter(self.c)
        self.assertTrue(self.c.is_connected())

    def test_o_id_que_o_google_nao_conhece(self):
        self.c.save_client(CID, SECRET + "x")
        self.refusal("não reconheceu o cliente", self.g.enter, self.c)

    def test_quem_entrou(self):
        self.assertEqual(self.c.who(), "")
        self.enter()
        ana = self.c.who()
        self.g.sub = "2002"
        self.g.enter(self.c)
        self.assertNotEqual(self.c.who(), ana)
        self.assertNotIn("1001", ana)
        for jwt in (None, "", "sem-pontos", "a.%%%.c", "a.W10.c"):
            self.assertEqual(G._inner(jwt), {})
        self.assertEqual((G.mask(""), G.mask("sem-arroba")), ("", ""))

    def test_esquecer_tudo(self):
        self.enter()
        self.c.forget()
        self.assertFalse(os.path.exists(self.file))
        self.c.forget()  # de novo, sem nada
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("[1")
        self.assertEqual(self.c.read(), {})


class TestAccess(Base):
    def test_o_acesso_renova_sozinho(self):
        self.enter()
        self.g.files["x"] = {"trashed": False}
        self.ask_for()
        self.assertEqual(self.g.swaps, 0)
        self.t[0] += 3600
        self.ask_for()
        self.assertEqual(self.g.swaps, 1)
        self.g.access = "at-inventado-2"  # o Google trocou antes da hora: o 401 renova uma vez
        self.ask_for()
        self.assertEqual(self.g.swaps, 2)

    def test_o_login_que_venceu_para_de_tentar(self):
        self.enter()
        self.g.refresh = "outro"
        self.t[0] += 3600
        e = self.refusal("O login do Google venceu", self.ask_for)
        self.assertTrue(e.login)
        n = len(self.g.requests)
        e = self.refusal("O login do Google venceu", self.ask_for)
        self.assertTrue(e.login)
        self.assertEqual(len(self.g.requests), n)
        p = self.c.public_item()
        self.assertEqual((p["conectado"], p["vencido"], p["email"]), (False, G.EXPIRED, "a…@exemplo.com"))
        self.g.refresh = "rt-inventado-3"
        self.g.enter(self.c)
        self.assertEqual((self.c.is_connected(), self.c.public_item()["vencido"]), (True, ""))

    def test_a_chave_secreta_trocada_no_gemini_notebook(self):
        """A pessoa trocou a chave secreta no Google Cloud e colou a nova no Gemini Notebook: vale ela, sem entrar de novo."""
        self.do_nb[:] = [CID, SECRET]
        self.g.enter(self.c)
        self.g.files["x"] = {"trashed": False}
        self.do_nb[1] = self.g.secret = "GOCSPX-a_nova_inventada"
        self.t[0] += 3600
        self.ask_for()
        self.assertEqual((self.g.swaps, self.c.read()["client_secret"], self.c.is_connected()), (1, self.do_nb[1], True))
        # nenhuma das duas serve: diz onde conferir, e não tenta mais até ela entrar de novo
        self.g.secret = "GOCSPX-outra_inventada"
        self.t[0] += 3600
        sentence = "O Google não reconheceu o cliente. Confira o cartão do Gemini Notebook e entre com o Google de novo."
        self.assertTrue(self.refusal(sentence, self.ask_for).login)
        n = len(self.g.requests)
        self.refusal(sentence, self.ask_for)
        self.assertEqual((len(self.g.requests), self.c.public_item()["vencido"], self.c.is_connected()), (n, sentence, False))
        self.do_nb[1] = self.g.secret
        self.g.enter(self.c)
        self.assertEqual((self.c.is_connected(), self.c.public_item()["vencido"]), (True, ""))

    def test_o_cliente_apagado_no_google(self):
        sentence = "O Google não reconheceu o cliente. Toque em Apagar o ID do cliente e cole o ID e a chave secreta do Google Cloud."
        for error_ in ("deleted_client", "disabled_client", "unauthorized_client", "invalid_client"):
            self.g.no_client = ""
            self.enter()
            self.g.no_client = error_
            self.t[0] += 3600
            self.assertTrue(self.refusal(sentence, self.ask_for).login, error_)
            self.assertEqual((self.c.is_connected(), self.c.public_item()["vencido"]), (False, sentence), error_)
            self.c.forget()

    def test_a_conta_dentro_e_o_cliente_trocado(self):
        """Falta só permitir o Gmail, e a tela não mostra o Apagar o ID do cliente: ele aparece depois do Sair da conta."""
        self.enter()
        self.g.secret = "GOCSPX-outra_inventada"
        self.refusal("O Google não reconheceu o cliente. Toque em Sair da conta, depois em Apagar o ID do cliente, e cole o ID e a chave secreta do Google Cloud.",
                    lambda: self.g.enter(self.c))
        self.assertTrue(self.c.is_connected(), "o que já valia continua valendo")

    def test_o_google_fora_do_ar_na_hora_de_renovar(self):
        """Sem resposta, o login continua valendo: não é a chave secreta."""
        self.do_nb[:] = [CID, SECRET]
        self.g.enter(self.c)
        self.do_nb[1] = "GOCSPX-a_nova_inventada"
        self.t[0] += 3600
        with mock.patch.object(self.g, "_token", return_value=(503, {})):
            self.assertTrue(self.refusal("O Google não respondeu agora", self.ask_for).after)
        self.assertEqual((self.c.is_connected(), self.c.read()["client_secret"]), (True, SECRET))

    def test_dois_401_seguidos_e_login_vencido(self):
        self.enter()
        self.g.errors = [error(401), error(401)]
        self.assertTrue(self.refusal("O login do Google venceu", self.ask_for).login)
        self.assertFalse(self.c.is_connected())

    def test_a_permissao_tirada_depois_pede_o_login(self):
        self.enter()
        self.g.errors = [error(403, "insufficientPermissions")]
        self.assertTrue(self.refusal("Faltou a permissão", self.ask_for).login)
        self.assertEqual((self.c.is_connected(), self.c.public_item()["vencido"]), (False, G.WAS_MISSING))
        self.refusal("Faltou a permissão", self.ask_for)

    def test_o_google_fora_do_ar_no_login(self):
        self.enter()
        self.t[0] += 3600
        for response, excerpt, after in (((503, {}), "não respondeu agora", True), ((429, {}), "não respondeu agora", True), ((400, {"error": "outra"}), "recusou o login (400)", False),
                                         ((400, "isto não é json"), "recusou o login (400)", False)):
            self.g._token = lambda f, r=response: r
            self.assertEqual(self.refusal(excerpt, self.ask_for).after, after)
        self.assertTrue(self.c.is_connected())
        self.c.token_url = "http://127.0.0.1:9/token"
        self.c.open_ = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("sem rede"))
        self.assertTrue(self.refusal("Não consegui falar com o Google", self.ask_for).after)


class TestRefusals(Base):
    def setUp(self):
        super().setUp()
        self.enter()
        self.g.files["x"] = {"trashed": False}

    def test_o_429_espera_e_tenta_de_novo(self):
        self.g.errors = [(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED"}}), error(403, "userRateLimitExceeded")]
        self.assertEqual(self.ask_for()["id"], "x")
        self.assertEqual(self.naps, [5, 10])
        self.g.errors = [(429, {})] * 3
        e = self.refusal("pediu para esperar", self.ask_for)
        self.assertEqual((e.after, len(self.naps)), (True, 4))

    def test_cada_recusa_com_o_proximo_passo(self):
        cases = (((403, DISABLED_ONE), "/v4/spreadsheets/x", "Falta ativar a API do Google Planilhas", False, "sheets.googleapis.com"),
                 (error(403, "accessNotConfigured"), "/drive/v3/files/x", "Falta ativar a API do Google Drive", False, "drive.googleapis.com"),
                 (error(403, "storageQuotaExceeded"), "/drive/v3/files/x", "Drive está cheio", False, ""),
                 (error(403, "insufficientFilePermissions"), "/drive/v3/files/x", "não deixou mudar este arquivo. Confira no Google Drive se você pode editar e toque em Atualizar agora.", False, ""),
                 (error(413), "/drive/v3/files/x", "grande demais para o Google: desmarque esta lista ou este bloco.", False, ""),
                 (error(400, "badRequest"), "/drive/v3/files/x", "recusou. Resposta dele: «erro inventado» (erro 400). Toque em Atualizar agora para tentar de novo.", False, ""),
                 ((502, "<html>"), "/drive/v3/files/x", "não respondeu agora", True, ""), ((500, {"error": "texto"}), "/drive/v3/files/x", "não respondeu agora", True, ""))
        for response, full_path, excerpt, after, api in cases:
            self.g.errors = [response]
            e = self.refusal(excerpt, self.ask_for, full_path=full_path)
            self.assertEqual((e.after, e.login), (after, False), excerpt)
            self.assertEqual(e.link, ("Ativar a API", G.ACTIVATE + api) if api else None, excerpt)
        self.assertEqual(self.refusal("(erro 404)", self.ask_for, full_path="/drive/v3/files/y").code, 404)
        self.assertNotIn(EMAIL, " ".join(self.log))

    def test_sem_rede(self):
        self.c.open_ = lambda *a, **k: (_ for _ in ()).throw(TimeoutError("demorou"))
        self.assertTrue(self.refusal("Não consegui falar com o Google", self.ask_for).after)

    def test_a_resposta_cortada_no_meio(self):
        """O IncompleteRead do Python não é OSError: sem tratar, passava por tudo e a tela mostrava um erro sem frase."""
        class Truncated(io.BytesIO):
            def read(self, *a):
                raise http.client.IncompleteRead(b'{"id"')

        def refused(req, **k):
            raise urllib.error.HTTPError(req.full_url, 503, "fora", {}, Truncated())
        for renews in (False, True):  # no pedido e no acesso que se renova
            self.t[0] += 3600 if renews else 0
            self.c.open_ = lambda *a, **k: Truncated()
            self.assertTrue(self.refusal("Não consegui falar com o Google", self.ask_for).after)
            self.c.open_ = refused
            self.assertTrue(self.refusal("não respondeu agora", self.ask_for).after)
        self.assertTrue(self.c.is_connected())


class TestGmail(Base):
    """Os e-mails do governo."""

    def test_so_pede_o_gmail_com_os_emails_ligados(self):
        self.c.save_client(CID, SECRET)
        request = lambda url: urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["scope"][0]  # noqa: E731
        self.assertEqual(request(self.c.login_address()), G.SCOPE)
        self.assertEqual(request(self.c.login_address([gov_mailbox.READ])), f"{G.SCOPE} {READ_GMAIL}")
        self.assertEqual(gov_mailbox.READ, READ_GMAIL)
        self.assertFalse(self.c.allows(G.DRIVE_FILE), "antes de entrar, nada")
        self.g.enter(self.c, [gov_mailbox.READ])
        self.assertTrue(self.c.allows(READ_GMAIL) and self.c.allows(G.DRIVE_FILE))
        self.assertNotIn("pedido", self.c.read())
        self.assertEqual(self.ask_for(full_path=GMAIL + "?q=from:(gov.br)+after:1&maxResults=100"), {"resultSizeEstimate": 0})
        self.c.leave()
        self.assertFalse(self.c.allows(READ_GMAIL))

    def test_quem_desmarca_o_gmail_entra_assim_mesmo(self):
        self.g.gmail_mark = False
        self.c.save_client(CID, SECRET)
        self.g.enter(self.c, [gov_mailbox.READ])
        self.assertEqual((self.c.is_connected(), self.c.allows(G.DRIVE_FILE), self.c.allows(READ_GMAIL)), (True, True, False))
        # marcando depois, vale
        self.g.gmail_mark = True
        self.g.enter(self.c, [gov_mailbox.READ])
        self.assertTrue(self.c.allows(READ_GMAIL))

    def test_o_login_da_1_169_so_tem_as_das_planilhas(self):
        self.enter()
        d = self.c.read()
        del d["escopos"]
        self.c.write(d)
        self.assertEqual((self.c.allows(G.DRIVE_FILE), self.c.allows(READ_GMAIL)), (True, False))
        # e continua valendo enquanto a pessoa não termina o login novo
        self.c.login_address([gov_mailbox.READ])
        self.assertEqual((self.c.is_connected(), self.c.allows(G.DRIVE_FILE), self.c.allows(READ_GMAIL)), (True, True, False))

    def test_sem_o_scope_na_resposta_vale_o_que_foi_pedido(self):
        self.c.save_client(CID, SECRET)
        token = self.g._token
        self.g._token = lambda f: (200, {**token(f)[1], "scope": ""})
        self.g.enter(self.c, [gov_mailbox.READ])
        self.assertTrue(self.c.allows(READ_GMAIL))
        self.g.enter(self.c)
        self.assertFalse(self.c.allows(READ_GMAIL))

    def test_o_gmail_que_o_google_deixou_de_permitir(self):
        self.c.save_client(CID, SECRET)
        self.g.enter(self.c, [gov_mailbox.READ])
        self.g.gmail_result = False
        e = self.refusal(gov_mailbox.ALLOW, self.ask_for, full_path=GMAIL + "/m1?format=full")
        self.assertEqual((e.login, e.after, e.code, e.link), (True, False, 403, None))
        # o login continua para as planilhas
        self.assertEqual((self.c.is_connected(), self.c.allows(READ_GMAIL), self.c.allows(G.DRIVE_FILE), self.c.public_item()["vencido"]), (True, False, True, ""))

    def test_cada_recusa_do_gmail(self):
        self.enter()
        of_gmail = GMAIL + "?q=x"
        self.g.errors = [(403, DISABLED_ONE)]
        e = self.refusal("Falta ativar a API do Gmail. Depois de ativar, espere alguns minutos e toque em Conferir agora.", self.ask_for, full_path=of_gmail)
        self.assertEqual(e.link, ("Ativar a API", "https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com"))
        for response, sentence in ((error(403, "forbidden"), "O Google não deixou ler o Gmail. Toque em Conferir agora para tentar de novo."),
                                (error(400, "failedPrecondition", "Mail service not enabled"), "Essa conta do Google não tem o Gmail. Entre com a conta que recebe os e-mails."),
                                (error(400, "invalidArgument", "Invalid query"), "O Google recusou. Resposta dele: «Invalid query» (erro 400). Toque em Conferir agora para tentar de novo.")):
            self.g.errors = [response]
            e = self.refusal(sentence, self.ask_for, full_path=of_gmail)
            self.assertEqual((e.login, e.after), (False, False))
        self.g.errors = [error(403, "rateLimitExceeded")] * 3
        self.assertTrue(self.refusal("O Google pediu para esperar um pouco.", self.ask_for, full_path=of_gmail).after)

    def test_qual_e_a_api_do_endereco(self):
        for url, api in ((gov_mailbox.GMAIL + "?q=sheets", "Gmail"), ("https://sheets.googleapis.com/v4/spreadsheets/abc", "Google Planilhas"),
                         ("https://www.googleapis.com/drive/v3/files?q=name='gmail'", "Google Drive"), ("https://www.googleapis.com/upload/drive/v3/files", "Google Drive")):
            self.assertEqual(G.APIS[G._api(url)], api, url)


if __name__ == "__main__":
    unittest.main()
