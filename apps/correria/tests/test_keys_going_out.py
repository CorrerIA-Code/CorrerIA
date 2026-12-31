"""Uma chave, um token ou um login só sai para o domínio do dono dele (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre."""
import importlib
import tempfile
import unittest
import unittest.mock as mock

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from ai import openrouter, provider_apis
from data import tables
from integrations import alexa, crawl4ai, google_account, microsoft_account, notebook, pacotevicio, safe_browsing, spotify_account, tavily, telegram, whatsapp, youtube
from shared import key_domains

AWAY, KEY = "https://exemplo.com", "segredo-inventado"


class TestKeysGoingOut(unittest.TestCase):
    def setUp(self):
        opened = mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("a chave saiu"))
        opened.start()
        self.addCleanup(opened.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file, self.logged = f"{folder.name}/conta.json", []

    def log(self, *words):
        self.logged.append(" ".join(map(str, words)))

    def refuses(self, call, error, said):
        with self.assertRaises(error) as e:
            call()
        self.assertIn(said, str(e.exception))
        self.assertNotIn(KEY, f"{e.exception} {getattr(e.exception, 'technical', '')} {self.logged}")

    def test_the_ais(self):
        for module, name, call, said in ((provider_apis, "GEMINI_API", lambda: provider_apis.gemini_request(KEY, "GET", "models"), "O Google não respondeu agora."),
                                         (provider_apis, "CLAUDE_API", lambda: provider_apis.claude_ask(KEY, "GET", "/models"), "A Anthropic não respondeu agora."),
                                         (provider_apis, "OPENAI_API", lambda: provider_apis.openai_request(KEY, "GET", "/models"), "A OpenAI não respondeu agora."),
                                         (openrouter, "API", lambda: openrouter.request(KEY, "GET", "/key"), "O OpenRouter não respondeu agora.")):
            with self.subTest(name), mock.patch.object(module, name, AWAY):
                self.refuses(call, provider_apis.ProviderError, said)

    def test_the_accounts(self):
        google = google_account.Account(self.file, log=self.log, token=f"{AWAY}/token")
        self.refuses(lambda: google._token({"client_secret": KEY}), google_account.GoogleError, "Não consegui falar com o Google agora.")
        with mock.patch.object(google, "access", return_value=KEY):
            self.refuses(lambda: google.ask_for("GET", f"{AWAY}/calendar"), google_account.GoogleError, "Não consegui falar com o Google agora.")
        microsoft = microsoft_account.Account(self.file, log=self.log, login=AWAY)
        self.refuses(lambda: microsoft._speak("common", "token", {"refresh_token": KEY}), google_account.GoogleError, "Não consegui falar com a Microsoft agora.")
        with mock.patch.object(microsoft, "access", return_value=KEY):
            self.refuses(lambda: microsoft.ask_for(f"{AWAY}/me"), google_account.GoogleError, "Não consegui falar com a Microsoft agora.")
        notes = notebook.Notebook(self.file, self.file, log=self.log, token=f"{AWAY}/token")
        self.refuses(lambda: notes._token({"client_secret": KEY}), notebook.NotebookError, "Não consegui falar com o Google agora.")
        spotify = spotify_account.SpotifyAccounts(self.file, log=self.log)
        with mock.patch.object(spotify_account, "LOGIN", AWAY):
            self.refuses(lambda: spotify._ask_token({"refresh_token": KEY}), spotify_account.SpotifyError, "")
        with mock.patch.object(spotify_account, "API", AWAY), mock.patch.object(spotify, "access", return_value=(KEY, 60)):
            self.refuses(lambda: spotify.call("ana", "GET", "/me"), spotify_account.SpotifyError, "")

    def test_the_services_with_a_key(self):
        for module, name, call, error in ((tavily, "API", lambda: tavily._ask(KEY, "/usage"), tavily.TavilyError), (safe_browsing, "API", lambda: safe_browsing._ask(KEY, [b"abcd"]), safe_browsing.SafeBrowsingError),
                                          (pacotevicio, "API", lambda: pacotevicio.couriers(KEY), pacotevicio.TrackingError), (youtube, "API", lambda: youtube.fetch(KEY, "farol"), youtube.YouTubeError),
                                          (crawl4ai, "CLOUD", lambda: crawl4ai._read_cloud(KEY, "https://exemplo.org"), OSError)):
            with self.subTest(module.__name__), mock.patch.object(module, name, AWAY):
                self.refuses(call, error, "")

    def test_the_messages(self):
        bot = telegram.Bot(KEY, AWAY)
        self.refuses(lambda: bot.call("getMe"), telegram.TelegramError, telegram.NO_ANSWER)
        self.refuses(lambda: whatsapp.WhatsApp("1", KEY, base=AWAY)._ask_for("GET", "1"), whatsapp.WhatsAppError, whatsapp.NO_ANSWER)
        meta = whatsapp.WhatsApp("1", KEY)
        with mock.patch.object(meta, "_ask_for", return_value={"url": f"{AWAY}/foto"}):  # o endereço do arquivo vem na resposta
            self.refuses(lambda: meta.media("9"), whatsapp.WhatsAppError, "A Meta não deu o arquivo.")

    def test_the_file_of_whatsapp_comes_from_the_place_of_meta(self):
        self.assertTrue(key_domains.is_allowed("meta", "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1"))

    def test_amazon(self):
        account = alexa.Alexa(self.file, self.log)
        self.refuses(lambda: account._do_send("GET", f"{AWAY}/api", None, {"Cookie": KEY}), alexa.AlexaError, alexa.NOT_UNDERSTOOD)
        self.assertEqual({site for site in alexa.SITES.values() if not key_domains.is_allowed("amazon", f"https://alexa.{site}/api")}, set())
        self.assertTrue(set(tables.amazon()["paises"]) <= set(alexa.SITES))


if __name__ == "__main__":
    unittest.main()
