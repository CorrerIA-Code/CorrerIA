"""As peças ligadas no context.py: o que é de mentira só no computador de quem programa, e quando cada ferramenta aparece para a IA. Casa inventada (Ana, Beto)."""
import os
import subprocess
import sys
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder
import_server()
import context as X  # noqa: E402

APP = os.path.dirname(os.path.abspath(X.__file__))
SAYS = """import context as c
from ai import provider_apis as p
print(c.AIR.simulated, c.SPEECH.simulated, c.AGENT.simulated, [c.CHROME.token], [c.VOICE_PT.token], [c.PLAN.timezone], c.nasa.PHOTO.address())
print(p.GEMINI_API, p.CLAUDE_API, [p.OPENAI_API])"""
COMPANIES = ("CORRERIA_GEMINI_API", "CORRERIA_CLAUDE_API", "CORRERIA_OPENAI_API")


class TheStart(unittest.TestCase):
    def start(self, **env):
        base = temp_folder()
        full = {k: v for k, v in os.environ.items() if k not in ("CORRERIA_DEV", "SUPERVISOR_TOKEN", "TZ", "CORRERIA_NASA", *COMPANIES)}
        for k, sub in (("CORRERIA_DATA", "data"), ("CORRERIA_SHARE", "share"), ("CORRERIA_SSL", "ssl")):
            full[k] = os.path.join(base, sub)
            os.makedirs(full[k])
        r = subprocess.run([sys.executable, "-B", "-c", SAYS.replace("c.nasa.PHOTO", "__import__('board.nasa', fromlist=['x']).PHOTO")], cwd=APP, env={**full, **env}, capture_output=True, text=True, check=True)
        return [line.split() for line in r.stdout.splitlines()[-2:]]

    def test_what_is_made_up(self):
        """A casa de mentira só vale no computador, sem o Home Assistant: nem numa casa de verdade sem ele, nem com ele ligado."""
        on_computer, companies = self.start(CORRERIA_DEV="1", **dict.fromkeys(COMPANIES, "http://ia.exemplo"), TZ="America/Manaus", CORRERIA_NASA="http://nasa.exemplo")
        self.assertEqual(on_computer, ["True", "True", "True", "['']", "['']", "['America/Manaus']", "http://nasa.exemplo"])
        self.assertEqual(companies, ["http://ia.exemplo", "http://ia.exemplo", "['http://ia.exemplo']"], "nos testes, nenhuma IA de verdade")
        with_home, companies = self.start(CORRERIA_DEV="1", SUPERVISOR_TOKEN="inventado")
        self.assertEqual(with_home[:6], ["False", "False", "False", "['inventado']", "['inventado']", "['']"])
        self.assertTrue(with_home[6].startswith("https://"))
        self.assertEqual(companies, ["https://generativelanguage.googleapis.com/{v}", "https://api.anthropic.com", "['']"])
        self.assertEqual(self.start()[0][:3], ["False"] * 3)


class TheTools(unittest.TestCase):
    def setUp(self):
        self.config = {"planilhas_on": True, "casa": True}
        self.swap(X.config, "load_config", lambda: self.config)

    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)

    def own(self, tool):
        return next(x for x in X.TOOL_DEF.own if x[0] is tool)

    def test_when_each_one_appears(self):
        """Cada condição sozinha não basta."""
        yes_no = ((True, True, True), (True, False, False), (False, True, False))
        for a, b, appears in yes_no:
            self.config["planilhas_on"] = a
            self.swap(X.GOOGLE, "is_connected", lambda b=b: b)
            self.swap(X.notebooks, "is_notebook_enabled", lambda a=a: a)
            self.swap(X.NB, "send_on", lambda what, b=b: b)
            self.swap(X.coding.PROG, "has", lambda a=a: a)
            self.swap(X.outside_mcp, "admin_request", lambda b=b: b)
            for tool in (X.app_tools.REFRESH_SPREADSHEET_F, X.app_tools.NOTEBOOK_F, X.app_tools.SCHEDULE_F, X.app_tools.PROGRESS_F):
                self.assertIs(bool(self.own(tool)[2]()), appears, tool["nome"])
            self.swap(X.settings, "TOKEN", "x" if a else None)
            self.config["casa"] = b
            self.assertIs(X.TOOL_DEF._home() is not None, appears)

    def test_who_kept_it_in_the_notebook(self):
        kept = []
        self.swap(X.NB, "stash", lambda *a: kept.append(a))
        for person in ({"nome": "Ana"}, {"nome": None}, None):
            self.own(X.app_tools.NOTEBOOK_F)[1]({"titulo": "Chá", "texto": "de hortelã"}, person)
        self.assertEqual(kept, [("Chá", "de hortelã", "Ana"), ("Chá", "de hortelã", ""), ("Chá", "de hortelã", "")])

    def test_the_account_of_google(self):
        """O ID e a chave do Gemini Notebook; sem eles, vazio."""
        for saved, got in (({"client_id": "id-inventado", "client_secret": "segredo-inventado"}, ("id-inventado", "segredo-inventado")), ({}, ("", ""))):
            self.swap(X.NB, "read", lambda saved=saved: saved)
            self.assertIn(got, [v() for v in vars(X.GOOGLE).values() if callable(v) and getattr(v, "__name__", "") == "<lambda>" and v.__code__.co_argcount == 0])
