"""O tools/tool_count.py: o módulo que chega perto do teto de ferramentas do CorrerIA reprova antes de alguma sumir para a IA."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import tool_count as T


class TestToolCount(unittest.TestCase):
    def test_every_module_has_room(self):
        found = T.counts()
        self.assertEqual(set(found), {"gerencia", "inventaria", "economia", "odisseia", "resolvia", "cronologia", "memoria"})
        self.assertEqual(T.problems(found, T.ceiling()), [])

    def test_the_one_that_gets_near_is_said(self):
        self.assertEqual(T.problems({"gerencia": 82, "memoria": 28}, 100), [f"gerencia tem 82 ferramentas, e o CorrerIA aceita 100: suba o MAX_TOOLS do {T.CEILING}"])
        self.assertIn("não achei as ferramentas do memoria", T.problems({"memoria": 0}, 300)[0])

    def test_the_list_is_counted_from_the_code(self):
        self.assertEqual(T.count_python('OTHER = [{"a": 1}]\nTOOLS = [{"nome": "x"}, _f("y")]\nTOOLS += [_f("z")]\n', "TOOLS"), 3)


if __name__ == "__main__":
    unittest.main()
