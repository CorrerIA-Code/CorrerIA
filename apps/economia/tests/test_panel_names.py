"""As partes da tela (a web/) viram um script só: duas funções com o mesmo nome no mesmo nível, a segunda vale para
as duas, sem erro nenhum. Foi o que a 1.17.0 fez com in_list (a das Ofertas, "Está na sua lista", virou a das listas
prontas, e as ofertas da lista saíram do alto). Aqui, nenhum nome repetido no nível de cima do script."""
import os
import re
import unittest
from collections import Counter

from support import ROOT, read_screen


class PageNames(unittest.TestCase):
    def test_nenhuma_funcao_ou_variavel_repetida(self):
        text = read_screen()
        names = re.findall(r"^function ([A-Za-z0-9_$]+)\(", text, re.M) + re.findall(r"^var ([A-Za-z0-9_$]+)\s*=", text, re.M)
        repeated_items = sorted(n for n, k in Counter(names).items() if k > 1)
        self.assertGreater(len(names), 300, "achou as funções da página")
        self.assertEqual(repeated_items, [], "nomes declarados duas vezes no nível de cima do script")

    def test_parts_run_in_main_order(self):
        """Umas importam as outras em círculo: sem a corrente do tools/build_web.mjs, o esbuild muda a ordem, e uma parte acha vazio o que a outra põe."""
        def read(*path):
            with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
                return f.read()
        listed = re.findall(r'^import "\./([^"]+)";$', read("web", "main.js"), re.M)
        built = re.findall(r"^ *// apps/economia/web/(\S+\.js)$", read("page", "app.js"), re.M)
        self.assertGreater(len(listed), 70)
        numbers = {"shared/text-sizes.js"}  # só constantes: o esbuild põe o número no lugar do nome, e o arquivo some da página
        self.assertEqual([p for p in built if not p.startswith("vendor/") and p != "main.js" and p not in numbers], [p for p in listed if p not in numbers])


if __name__ == "__main__":
    unittest.main()
