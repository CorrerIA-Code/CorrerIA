"""As cotas juntas (ai/app_tools.py): a conta de cada serviço, o que aparece sem uso nenhum e o módulo que respondeu torto. E o site sem o Home Assistant."""
import contextlib
import json
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from ai import app_tools as T  # noqa: E402


class TheQuotas(unittest.TestCase):
    def quotas(self, cfg=None, notebook=None, used=(), ready=True, apps=()):
        """{o app: as APIs dele}, com os serviços de mentira."""
        fake = mock.Mock()
        fake.NB.is_ready.return_value, fake.NB.public_item.return_value = ready, notebook or {}
        fake.CENTRAL.used.return_value, fake.TRACKED.quota.return_value = list(used), None
        fake.APPS.item_list.return_value = [{"id": n, "nome": n, "ferramentas": True} for n, _ in apps]
        fake.APPS.tools.return_value = {"ferramentas": [{"nome": "cotas"}]}
        fake.APPS.use.side_effect = lambda app, *a, **k: json.dumps(dict(apps)[app["nome"]])
        with mock.patch.object(T, "context", fake), mock.patch.object(T.config, "load_config", lambda: cfg or {}), mock.patch.object(T.settings, "log", lambda *a: None):
            return {g["app"]: g["apis"] for g in json.loads(T.quotas_text())["apps"]}

    def notebook(self, **item):
        (api,) = self.quotas({"notebook_on": True}, item)["CorrerIA"]
        return api["usadas"], api["limite"], api["restam"], api["real"]

    def test_how_much_fits_in_the_notebook(self):
        """50, 300 ou 600 fontes, pelo que já está nele; quando o Google disse o número, é esse."""
        for sources, most in ((0, 50), (50, 50), (51, 300), (300, 300), (301, 600), (601, 600)):
            self.assertEqual(self.notebook(fontes=sources), (sources, most, max(0, most - sources), False))
        self.assertEqual(self.notebook(fontes=40, cheio_em=45), (40, 45, 5, True))
        self.assertEqual(self.notebook(fontes=40, cheio_em=45, cheio=True), (40, 45, 0, True))
        self.assertEqual(self.notebook(), (0, 50, 50, False))

    def test_what_is_off_does_not_show(self):
        self.assertEqual([self.quotas(c, {"fontes": 1}, ready=r) for c, r in (({}, True), ({"notebook_on": True}, False))], [{}, {}])
        self.assertEqual(self.quotas({"central_apps": True}), {}, "sem nenhuma chave, não há o que dividir")
        self.assertEqual(self.quotas({"claude_chave": "chave-inventada"}), {}, "a central desligada")

    def test_the_module_that_used_the_most(self):
        """O limite é por módulo: mostra o que mais usou hoje naquele serviço, e ninguém quando não houve uso."""
        cfg = {"central_apps": True, "claude_chave": "chave-inventada", "central_limites": {"gerar": 10, "buscar": 20}}
        rows = [{"servico": "gerar", "nome": "GerencIA", "hoje": 1}, {"servico": "gerar", "nome": "EconomIA", "hoje": 4}, {"servico": "gerar", "nome": "MemorIA"}, {"servico": "buscar", "nome": "OdisseIA", "hoje": 0},
                {"servico": "buscar", "nome": "MemorIA"}]
        with mock.patch.object(T.central, "limits", lambda limits: limits):
            shown = [(a["nome"], a["usadas"], a["limite"], a["restam"]) for a in self.quotas(cfg, used=rows)["CorrerIA"]]
            self.assertEqual(shown, [("Chaves · Perguntas (EconomIA)", 4, 10, 6), ("Chaves · Pesquisas", 0, 20, 20)])
            shown = [(a["nome"], a["usadas"], a["restam"]) for a in self.quotas(cfg, used=[rows[0]])["CorrerIA"]]
            self.assertEqual(shown, [("Chaves · Perguntas (GerencIA)", 1, 9), ("Chaves · Pesquisas", 0, 20)])

    def test_what_each_module_answers(self):
        """O nome que o módulo deu, ou o do cartão dele; o que respondeu torto fica de fora, e os outros seguem."""
        apps = (("gerencia", {"app": "GerencIA", "apis": [1]}), ("torto", [1, 2]), ("vazio", {"app": "Vazio"}), ("economia", {"apis": [2]}))
        self.assertEqual(self.quotas(apps=apps), {"GerencIA": [1], "economia": [2]})


class TheHouse(unittest.TestCase):
    def test_the_site_without_devices(self):
        for base, without in (("site", True), ("http://supervisor/core/api", False)):
            with mock.patch.object(T.context, "CALENDARS", mock.Mock(base=base)):
                self.assertIs(T.HOME.no_devices(), without)

    def test_what_alexa_says(self):
        said = []
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(T.alexa_devices.ALEXA, "say", lambda *a: said.append(a)))
            stack.enter_context(mock.patch.object(T.alexa_devices.ALEXA, "per_name", lambda name: name.upper()))
            T.tool_speak_alexa({"onde": "sala", "texto": "Jantar", "sino": True})
            T.tool_speak_alexa({"onde": "sala", "sino": "sim"})
        self.assertEqual(said, [("Jantar", "SALA", True), ("", "SALA", False)])


if __name__ == "__main__":
    unittest.main()
