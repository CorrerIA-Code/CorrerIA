"""A pilha de cada aparelho (do InventarIA) no quadro Baterias fracas."""
import json
import unittest
import unittest.mock as mock

from tests.test_rounds import S

from ai import tools_correria as tools
from tests.base import BOARD as Q


def bat(eid, value, name):
    return {"entity_id": eid, "state": str(value), "attributes": {"device_class": "battery", "unit_of_measurement": "%", "friendly_name": name}}


HOME = [bat("sensor.porta_bat", 12, "Porta"), bat("sensor.controle_bat", 9, "Controle"), bat("sensor.janela_bat", 80, "Janela")]


def do_inventaria(*rows):
    return {"inventario:pilhas": json.dumps({"aparelhos": list(rows)})}


class TheScreen(unittest.TestCase):
    def rows(self, extras=None):
        return [(l["nome"], l["valor"], (l.get("cartao") or {}).get("pequeno")) for l in Q.model_rows("baterias", HOME, {}, extras)][1:]

    def test_a_pilha_ao_lado_do_que_falta(self):
        r = self.rows(do_inventaria({"nome": "Sensor da porta", "pilha": "2 CR2032", "sensores": ["sensor.porta_bat"]}, {"nome": "Janela", "pilha": "AA", "sensores": ["sensor.janela_bat"]}))
        self.assertEqual(r, [("Controle", "9%", None), ("Porta", "12% · 2 CR2032", "2 CR2032")], "a que o InventarIA não conhece fica como antes")

    def test_sem_o_inventaria_fica_como_antes(self):
        before = [("Controle", "9%", None), ("Porta", "12%", None)]
        for extras in (None, {}, {"inventario:pilhas": ""}, {"inventario:pilhas": "não é json"}, {"inventario:pilhas": "[]"}, {"inventario:pilhas": '{"aparelhos": [1]}'},
                       do_inventaria({"nome": "x", "pilha": "", "sensores": ["sensor.porta_bat"]}, {"nome": "y", "pilha": "AA"})):
            self.assertEqual(self.rows(extras), before, extras)

    def test_na_previa(self):
        self.assertIn("CR2032", S.EXTRAS_BOARD_SAMPLE["inventario:pilhas"])


class WhoAsks(unittest.TestCase):
    """O quadro é da casa: um InventarIA de antes, ou com a opção desligada, não recebe o pedido."""

    def asks(self, dele):
        calls = []
        item_list = mock.Mock(side_effect=dele) if isinstance(dele, Exception) else mock.Mock(return_value={"ferramentas": [{"nome": n} for n in dele]})
        S._extras_cache.clear()
        self.addCleanup(S._extras_cache.clear)
        with mock.patch.object(S.APPS, "item_list", lambda: [{"app": "inventario", "nome": "InventarIA"}]), mock.patch.object(S.APPS, "tools", item_list), \
                mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S.APPS, "use", side_effect=lambda a, name, *r, **k: calls.append(name) or "{}"):
            r = S.extras_board(["baterias"])
        return r, calls

    def test_so_com_a_ferramenta(self):
        self.assertEqual(self.asks(["resumo", "pilhas"]), ({"inventario:pilhas": "{}"}, ["pilhas"]))
        self.assertEqual(self.asks(["resumo"]), ({}, []))
        self.assertEqual(self.asks(OSError("fora do ar")), ({}, []))

    def test_o_nome_do_recurso(self):
        self.assertEqual(tools.ONLY_WITH["inventario"]["pilhas"], "aparelhos")
        self.assertEqual(Q.EXTRAS["baterias"], (("inventario", "pilhas", {}),))


if __name__ == "__main__":
    unittest.main()
