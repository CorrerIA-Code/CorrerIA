"""O esbuild junta as partes da tela num arquivo só e troca o nome de uma de duas que se chamam igual: o teste, que pede uma função pelo nome (T.x),
pegaria a outra."""
import collections
import re
import unittest

from tests.base import screen_source


class TestNames(unittest.TestCase):
    def test_nenhuma_funcao_ou_constante_com_o_mesmo_nome(self):
        text = screen_source()
        names = re.findall(r"^(?:async )?function\s+([A-Za-z_$][\w$]*)", text, re.M)
        names += re.findall(r"^(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=", text, re.M)
        repeated_items = sorted(n for n, k in collections.Counter(names).items() if k > 1)
        self.assertEqual(repeated_items, [])
        self.assertGreater(len(names), 500, "achou as funções do arquivo")


if __name__ == "__main__":
    unittest.main()
