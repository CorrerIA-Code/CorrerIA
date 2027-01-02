"""Uma ferramenta da Conversa nos cantos: o que anda por fora dela (o InventarIA lido antes, os mercados da distância nova, o sensor do uso)."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class RunTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.T = importlib.import_module("assistant.run")

    def setUp(self):
        self.steps = []
        for thing, name in ((self.T.at_home, "at_home"), (self.T.usage, "publishes_usage_sensor"), (self.T.find, "_region_logo"), (self.T.list_sync, "_sync_soon")):
            self.swap(thing, name, lambda name=name: self.steps.append(name))
        self.swap(self.T.threading, "Thread", lambda target, daemon: mock.Mock(start=target))

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def use(self, tool, a, changed=True):
        self.steps.clear()
        fake = lambda a, cfg, of, **k: self.steps.append("a ferramenta") or ("feito", {"produto": "Café", "de": 1, "para": 2} if changed else None)  # noqa: E731
        with mock.patch.dict(self.T.TOOL_IMPL, {tool: fake}):
            self.assertEqual(self.T.use_tool(tool, a), "feito")
        return self.steps

    def test_the_inventory_is_read_before(self):
        """Fora da trava das opções, para não segurar a tela."""
        self.assertEqual(self.use("por_na_lista", {"produto": "Café"}), ["at_home", "a ferramenta"])
        self.assertEqual(self.use("tirar_da_lista", {"produto": "Café"}), ["a ferramenta"])

    def test_what_the_options_start(self):
        for a, changed, after in (({"distancia_entrega_km": 5}, True, ["_region_logo"]), ({"mercados_que_entregam": True}, True, ["_region_logo"]), ({"distancia_entrega_km": 5}, False, []),
                                  ({"sensores": True}, True, ["publishes_usage_sensor"]), ({"sensores": True}, False, [])):
            self.assertEqual(self.use("mudar_opcoes", a, changed), ["a ferramenta", *after], a)


if __name__ == "__main__":
    unittest.main()
