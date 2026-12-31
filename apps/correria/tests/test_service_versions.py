"""A versão da API de cada serviço de fora vem da tabela api-versions (shared/python/api_versions.py): cada pedido do CorrerIA sai com a de agora, sem reiniciar."""
import contextlib
import importlib
import re
import tempfile
import unittest
import unittest.mock as mock

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from ai import openrouter, provider_apis
from integrations import air_quality, alexa, google_account, microsoft_account, notebook
from shared import api_versions, key_domains


class TestServiceVersions(unittest.TestCase):
    def test_every_request_uses_the_one_of_now(self):
        opened = []

        def opens(req, timeout=0):
            opened.append(req.full_url.split("?")[0])
            raise OSError("sem rede")
        new = dict(anthropic="v2", openai="v3", openrouter="v4", open_meteo_air="v5")
        with mock.patch.dict(api_versions._now, new), mock.patch.object(key_domains, "_opener", lambda _service: mock.Mock(open=opens)), mock.patch("time.sleep"), \
                mock.patch.object(provider_apis, "CLAUDE_API", "https://api.anthropic.com"), mock.patch.object(provider_apis, "OPENAI_API", ""), \
                mock.patch.object(openrouter, "API", "https://openrouter.ai/api/{v}"), mock.patch.object(air_quality, "API", ""):
            for call in (lambda: provider_apis.claude_ask("k", "GET", "/models", attempts=0), lambda: provider_apis.openai_request("k", "GET", "/models", attempts=0),
                         lambda: openrouter.request("k", "GET", "/models"), lambda: air_quality.fetch(-23.5, -46.6, opener=opens)):
                with self.assertRaises(Exception):
                    call()
        self.assertEqual(opened, ["https://api.anthropic.com/v2/models", "https://api.openai.com/v3/models", "https://openrouter.ai/api/v4/models", "https://air-quality-api.open-meteo.com/v5/air-quality"])

    def test_the_logins(self):
        asked = []

        def opens(req, timeout=0):
            asked.append(req.full_url)
            raise OSError("sem rede")
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(api_versions._now, google_login="v3", microsoft_login="v3.0"):
            account = microsoft_account.Account(f"{folder}/microsoft.json", open_=opens)
            with contextlib.suppress(Exception):
                account._speak("common", "devicecode", {})
            self.assertEqual(asked, ["https://login.microsoftonline.com/common/oauth2/v3.0/devicecode"])
            google = google_account.Account(f"{folder}/google.json", lent=lambda: ("cliente", "segredo", "x"), open_=opens)
            with mock.patch.object(google, "client", lambda _d: ("cliente", "segredo", "")):
                self.assertTrue(google.login_address().startswith("https://accounts.google.com/o/oauth2/v3/auth?"))
            book = notebook.Notebook(f"{folder}/notebook.json", folder, open_=opens)
            with mock.patch.object(book, "read", lambda: {"client_id": "cliente"}):
                self.assertTrue(book.login_address().startswith("https://accounts.google.com/o/oauth2/v3/auth?"))

    def test_the_alexa(self):
        seen = []
        fake = mock.Mock(_d={"site": "amazon.com.br"}, _alarm_site=lambda: "https://na-api-alexa.amazon.com")
        fake._api = lambda name, method, url, *more: seen.append(url)
        with mock.patch.dict(api_versions._now, alexa_lists="v3"):
            alexa.Alexa._list_api(fake, "as listas", "POST", "/fetch")
        self.assertEqual(seen, ["https://www.amazon.com.br/alexashoppinglists/api/v3/lists/fetch"])
        self.assertTrue(re.fullmatch(r"v\d+", api_versions.version("alexa_alarms")))
