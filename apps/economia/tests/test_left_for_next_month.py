"""Deixar para depois: o que não cabe no limite do mês espera e volta à lista sozinho no dia em que o limite recomeça (As outras telas 29). Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario


class Later(Scenario):
    def test_o_item_espera_e_volta_no_dia(self):
        self.config(lista=[{"produto": "Café", "a_partir": "2026-12-01"}])
        cfg, item = self.S.load_config(), self.S.load_config()["lista"][0]
        self.assertEqual(self.S.why_waits(cfg, item, "2026-11-30"), "depois")
        self.assertNotEqual(self.S.why_waits(cfg, item, "2026-12-01"), "depois")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_marca_o_dia_seguinte_ao_fim_do_limite(self):
        said, item, day = on_screen({"cfg": {"lista": [{"produto": "Café", "falta": "2026-11-01"}]}, "run":
                                     "(() => { var d = total('2026-11-30', 1); return [leavesUntil(state.lista, d), state.lista[0], d]; })()"})[0]
        self.assertEqual((said, day), ("1 item volta à lista em 01/12", "2026-12-01"))
        self.assertEqual(item["a_partir"], "2026-12-01")
        self.assertNotIn("falta", item)


if __name__ == "__main__":
    unittest.main()
