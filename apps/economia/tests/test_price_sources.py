"""As linhas de Mais fontes de preço saem de uma tabela (web/screens/price-sources.js): cada linha da tela está nela, com o que os botões usam, e cada uma é um serviço que o servidor guarda."""
import os
import re
import unittest

from page_functions import HAS_NODE, HERE, on_screen

with open(os.path.join(HERE, "..", "web", "markup", "integrations.html"), encoding="utf-8") as f:
    MARKUP = f.read()
with open(os.path.join(HERE, "..", "app", "integrations", "keys.py"), encoding="utf-8") as f:
    KEYS = f.read()


@unittest.skipUnless(HAS_NODE, "precisa do Node")
class PriceSources(unittest.TestCase):
    def test_each_row_is_in_the_table(self):
        rows = re.findall(r'<div class="grouping source[^>]*data-fonte="(\w+)"[^>]*>(</div>)?', MARKUP)
        table = on_screen({"cfg": {}, "run": "Object.entries(PRICE_SOURCES).map(([row, s]) => [row, s.p, s.service, s.status, secretField(s), !!(s.who && s.gone), !!(s.name && s.icon && s.text)])"})[0]
        self.assertEqual([t[0] for t in table], [r for r, _ in rows], "na ordem da tela")
        for row, p, service, status, secret, spoken, drawn in table:
            self.assertEqual((status, secret.split("-")[0], spoken), (p + "St", p, True), row)
            self.assertIn(f'"{service}"', KEYS, row)
            self.assertEqual(drawn, bool(dict(rows)[row]), f"{row}: a linha vazia é desenhada pela tabela; a que já tem o seu miolo, não")
            if not drawn:
                self.assertIn(f'id="{secret}"', MARKUP)


if __name__ == "__main__":
    unittest.main()
