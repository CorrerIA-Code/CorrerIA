"""O mesmo ícone para a mesma coisa: cada papel da tela com o desenho combinado para os 8 apps, e nenhum ícone usado na tela sem o desenho dele
(sairia um quadrado vazio)."""
import re
import unittest

from tests.support import fonte_da_tela

JS = fonte_da_tela()
IC = JS[JS.index("const IC = {"):]
IC = IC[:IC.index("\n};")]
CONJUNTO = dict(re.findall(r"""\b([A-Z][A-Z0-9_]*) = '(<[^']*)'""", JS))  # o shared/icons/icon-set.js, que vem junto com as partes da tela
DRAWING = {n: CONJUNTO[c] for n, c in re.findall(r"""['"]?([\w-]+)['"]?: icons\.([A-Z][A-Z0-9_]*)\b""", IC) if c in CONJUNTO}

# o começo do desenho de cada um: o bastante para saber que é ele
DEFAULT = {"relatorio": '<rect width="8" height="4" x="8" y="2"', "chart": '<path d="M3 3v16a2', "blocks": '<path d="M10 22V7',
          "archive": '<rect width="20" height="5" x="2" y="3"', "archive-restore": '<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h2"',
          "sparkles": '<path d="M11.017 2.814', "chat": '<path d="M2.992 16.342', "sliders": '<path d="M10 5H3"', "activity": '<path d="M22 12h-2.48',
          "baixar": '<path d="M12 15V3"', "subir": '<path d="M12 3v12"'}
PAPER_ROLES = [("'Relatório': 'relatorio'", 1), ("'Gráficos': 'chart'", 1), ("'Configurações': 'ajustes'", 1),
          ("['integracoes', 'Integrações', 'blocks']", 1), ("['dados', 'Dados', 'archive']", 1), ("['aparencia', 'Aparência', 'palette']", 1),
          ("${ic('archive-restore', 'ic-s')}Ver backups", 2), ("${ic('archive-restore', 'ic-s')}Ver versões", 2),
          ("${ic('sparkles', 'ic-s')}Usar IA", 1), ("card('memoria-ia', 'sparkles', 'Memória da IA'", 1),
          ("card('sensores', 'activity', 'Sensores no Home Assistant'", 1)]


class IconTests(unittest.TestCase):
    def test_o_desenho_combinado(self):
        for name, ini in DEFAULT.items():
            self.assertTrue(DRAWING.get(name, "").startswith(ini), name)

    def test_cada_papel_com_o_seu(self):
        for excerpt, n in PAPER_ROLES:
            self.assertEqual(JS.count(excerpt), n, excerpt)

    def test_todo_icone_usado_tem_desenho(self):
        # A.ic('seta') é da parte comum (o Uso da IA): o USAGE_APP.ic daqui troca o nome pelo do app
        used_items = set(re.findall(r"(?<![\w.])(?:ic|mini)\('([\w-]+)'", JS)) | set(re.findall(r"\bcard\('[\w-]+', '([\w-]+)'", JS))
        swap = dict(re.findall(r"(\w+): '([\w-]+)'", re.search(r"\bic\(\{([^}]+)\}\[n\]", JS).group(1)))
        self.assertEqual(set(re.findall(r"\b(?:A|USAGE_APP)\.ic\('([\w-]+)'", JS)) - set(swap), set())
        used_items |= set(swap.values())
        self.assertGreater(len(used_items), 40)
        self.assertEqual(sorted(used_items - set(DRAWING)), [])


if __name__ == "__main__":
    unittest.main()
