"""O esbuild junta as partes da tela num arquivo só e troca o nome de uma de duas que se chamam igual: o teste, que pede uma função pelo nome (T.x),
pegaria a outra."""
import collections
import os
import re
import unittest

from tests.base import RAIZ, screen_source


class TestNomes(unittest.TestCase):
    def test_nenhuma_funcao_ou_constante_com_o_mesmo_nome(self):
        texto = screen_source()
        nomes = re.findall(r"^(?:async )?function\s+([A-Za-z_$][\w$]*)", texto, re.M)
        nomes += re.findall(r"^(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=", texto, re.M)
        with open(os.path.join(RAIZ, "web", "core", "shared-html.js"), encoding="utf-8") as f:
            wrappers = re.findall(r"^export function (\w+)", f.read(), re.M)  # as partes comuns, com o mesmo nome, em marcação
        repetidos = sorted(n for n, k in collections.Counter(nomes).items() if k > 1 and n not in wrappers)
        self.assertEqual(repetidos, [])
        self.assertGreater(len(nomes), 500, "achou as funções do arquivo")


if __name__ == "__main__":
    unittest.main()
