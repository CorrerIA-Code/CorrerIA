"""A lista de um sensor do Home Assistant (shared/python/sensor_lists.py): inteira enquanto cabe, e o resto dito. O tamanho dos nomes e dos textos, igual no Python e no Node."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "shared", "python"))
import sensor_lists  # noqa: E402
import text_sizes  # noqa: E402

TABLE = {"home_assistant": {"atributos_bytes": 16_384}}


class SensorLists(unittest.TestCase):
    def test_a_lista_vai_inteira_ate_onde_cabe(self):
        small = {"friendly_name": "Ex.", "itens": [f"Tarefa {i}" for i in range(300)]}
        self.assertEqual(sensor_lists.fit(small, "itens", TABLE), small, "300 cabem: nada some, nada é dito")
        big = {"friendly_name": "Ex.", "itens": [{"titulo": f"Título inventado {i} com acentuação", "data": "2026-12-30"} for i in range(2_000)]}
        cut = sensor_lists.fit(big, "itens", TABLE)
        size = lambda x: len(json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode())  # noqa: E731
        self.assertLessEqual(size(cut), 16_384)
        self.assertGreater(size({**cut, "itens": big["itens"][:len(cut["itens"]) + 1]}), 16_384, "não para antes da hora")
        self.assertEqual((len(cut["itens"]) + cut["mais"], cut["itens"][0]), (2_000, big["itens"][0]))
        self.assertEqual(sensor_lists.fit({"itens": ["a" * 20_000]}, "itens", TABLE), {"itens": [], "mais": 1})

    def test_a_tabela(self):
        with open(os.path.join(ROOT, "shared", "tables", "service-limits.json"), encoding="utf-8") as f:
            sensor_lists.check_limits(json.load(f)["data"])
        for wrong in (None, {}, {"home_assistant": 1}, {"home_assistant": {"atributos_bytes": "16384"}}, {"home_assistant": {"atributos_bytes": True}}, {"home_assistant": {"atributos_bytes": 10}}):
            with self.subTest(wrong), self.assertRaises(ValueError):
                sensor_lists.check_limits(wrong)

    def test_o_tamanho_dos_textos_e_um_so(self):
        for folder in ("node", "browser"):
            with self.subTest(folder), open(os.path.join(ROOT, "shared", folder, "text-sizes.js"), encoding="utf-8") as f:
                self.assertEqual(tuple(map(int, re.search(r"NAME = ([\d_]+), TEXT = ([\d_]+)", f.read()).groups())), (text_sizes.NAME, text_sizes.TEXT))


if __name__ == "__main__":
    unittest.main()
